"""Eco Smart AI - image classification model.

The project uses a lightweight K-Nearest-Neighbours classifier on colour and
texture features.  A small synthetic demo dataset is generated automatically
when no trained model exists, so the app works offline on any computer.
The demo mode is always labelled in the user interface and in the database.

Train on your own photos:
    1. Put images in dataset/raw/<class>/ folders.
    2. Run: python models/waste_classifier.py --train
"""
import argparse
import json
import os
import sys
from datetime import datetime

import joblib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import Config  # noqa: E402

CLASSES = Config.CLASSES
IMAGE_SIZE = (96, 96)


# --------------------------------------------------------------------------
# Feature extraction
# --------------------------------------------------------------------------
def extract_features(image):
    """Return a fixed-length numeric feature vector for one PIL image."""
    image = image.convert("RGB").resize(IMAGE_SIZE, Image.BILINEAR)
    arr = np.asarray(image, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    hsv = np.asarray(image.convert("HSV"), dtype=np.float32) / 255.0
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    features = []
    for channel in (r, g, b, h, s, v):
        features.extend([float(channel.mean()), float(channel.std())])

    # Hue histogram, weighted by saturation, so bright colours count more.
    hue_hist, _ = np.histogram(h, bins=12, range=(0.0, 1.0), weights=s)
    hue_hist = hue_hist / (hue_hist.sum() + 1e-6)
    features.extend(hue_hist.tolist())

    # Saturation and brightness histograms.
    sat_hist, _ = np.histogram(s, bins=8, range=(0.0, 1.0))
    sat_hist = sat_hist / (sat_hist.sum() + 1e-6)
    features.extend(sat_hist.tolist())

    val_hist, _ = np.histogram(v, bins=8, range=(0.0, 1.0))
    val_hist = val_hist / (val_hist.sum() + 1e-6)
    features.extend(val_hist.tolist())

    # Colourfulness (Hasler-Susstrunk style).
    rg = r - g
    yb = 0.5 * (r + g) - b
    colorfulness = np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(
        rg.mean() ** 2 + yb.mean() ** 2
    )
    features.append(float(colorfulness))

    # Edge and texture statistics.
    gray = 0.299 * r + 0.587 * g + 0.114 * b
    gx, gy = np.gradient(gray)
    magnitude = np.sqrt(gx ** 2 + gy ** 2)
    features.extend(
        [
            float(magnitude.mean()),
            float(magnitude.std()),
            float((magnitude > 0.12).mean()),
        ]
    )

    gray_hist, _ = np.histogram(gray, bins=16, range=(0.0, 1.0))
    gray_prob = gray_hist / (gray_hist.sum() + 1e-6)
    entropy = -float(np.sum(gray_prob * np.log2(gray_prob + 1e-9)))
    features.append(entropy)

    # Colour family fractions (brown, green, grey, bright, dark).
    features.extend(
        [
            float(((h > 0.02) & (h < 0.14) & (v < 0.72) & (s > 0.2)).mean()),
            float(((h > 0.18) & (h < 0.47) & (s > 0.25)).mean()),
            float((s < 0.18).mean()),
            float((v > 0.72).mean()),
            float((v < 0.28).mean()),
        ]
    )

    # Block-wise brightness variability (four quadrants).
    height, width = gray.shape
    for row in (slice(0, height // 2), slice(height // 2, height)):
        for col in (slice(0, width // 2), slice(width // 2, width)):
            features.append(float(gray[row, col].std()))

    # Hue circularity: compare warm/cool colour fractions.
    features.append(float(((h < 0.12) | (h > 0.9)).mean()))
    features.append(float(((h > 0.5) & (h < 0.75) & (s > 0.2)).mean()))
    features.append(float((b - r).mean()))
    features.append(float((g - b).mean()))

    return np.asarray(features, dtype=np.float32)


# --------------------------------------------------------------------------
# Synthetic demo dataset
# --------------------------------------------------------------------------
def _array_to_image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def generate_demo_image(label, seed=None):
    """Create one synthetic sample image for a waste class.

    These images are only a demonstration aid.  They are clearly marked as
    demo data in the interface.
    """
    rng = np.random.default_rng(seed)
    size = 180
    canvas = np.zeros((size, size, 3), dtype=np.float32)
    image = None

    if label == "organic":
        c1 = np.array([rng.uniform(88, 132), rng.uniform(82, 118), rng.uniform(38, 66)])
        c2 = np.array([rng.uniform(38, 72), rng.uniform(100, 150), rng.uniform(35, 65)])
        gradient = np.linspace(-12, 12, size)[:, None, None]
        canvas = np.tile(c1, (size, size, 1)) + gradient
        image = _array_to_image(canvas)
        draw = ImageDraw.Draw(image)
        for _ in range(rng.integers(9, 15)):
            colour = tuple(int(x) for x in (c2 if rng.random() > 0.45 else c1 + rng.normal(0, 18, 3)))
            x0, y0 = rng.integers(0, size - 30, 2)
            x1 = x0 + rng.integers(25, 80)
            y1 = y0 + rng.integers(25, 80)
            draw.ellipse([int(x0), int(y0), int(x1), int(y1)], fill=colour)
    elif label == "plastic":
        # Plastic is strongly coloured, unlike pale low-saturation glass.
        palette = [
            (225, 55, 45), (35, 105, 220), (245, 185, 30), (245, 125, 30),
            (145, 55, 200), (40, 165, 85), (220, 45, 130), (30, 175, 190),
        ]
        base = np.array(palette[int(rng.integers(0, len(palette)))], dtype=np.float32) / 255.0
        canvas = np.tile(base * rng.uniform(185, 235), (size, size, 1))
        scan = np.sin(np.linspace(0, np.pi, size))[:, None, None]
        canvas += 38 * scan
        image = _array_to_image(canvas)
        draw = ImageDraw.Draw(image, "RGBA")
        for _ in range(rng.integers(3, 6)):
            x0, y0 = rng.integers(0, size - 50, 2)
            draw.rounded_rectangle(
                [int(x0), int(y0), int(x0 + rng.integers(25, 60)), int(y0 + rng.integers(70, 120))],
                radius=12,
                fill=tuple(int(x) for x in base * 255) + (170,),
                outline=(255, 255, 255, 90),
            )
        draw.line([(10, int(rng.integers(20, 90))), (size - 10, int(rng.integers(90, 160)))], fill=(255, 255, 255, 130), width=7)
    elif label == "paper":
        base = np.array([rng.uniform(222, 242), rng.uniform(220, 239), rng.uniform(200, 226)])
        canvas = np.tile(base, (size, size, 1)) + np.linspace(-10, 10, size)[None, :, None]
        image = _array_to_image(canvas)
        draw = ImageDraw.Draw(image)
        for _ in range(rng.integers(30, 50)):
            y = int(rng.integers(0, size))
            shade = int(rng.integers(170, 220))
            draw.line([(int(rng.integers(0, 40)), y), (int(rng.integers(120, size)), y + int(rng.integers(-3, 3)))], fill=(shade, shade - 5, shade - 15), width=1)
        for _ in range(rng.integers(3, 6)):
            x0, y0 = rng.integers(5, 120, 2)
            draw.rectangle([int(x0), int(y0), int(x0 + rng.integers(30, 70)), int(y0 + rng.integers(30, 70))], outline=(190, 186, 172), width=2)
    elif label == "metal":
        left = np.array([rng.uniform(100, 145)] * 3)
        right = np.array([rng.uniform(165, 205)] * 3)
        ramp = np.linspace(0, 1, size)[None, :, None]
        canvas = np.tile(left, (size, size, 1)) * (1 - ramp) + np.tile(right, (size, size, 1)) * ramp
        image = _array_to_image(canvas)
        draw = ImageDraw.Draw(image)
        band_x = int(rng.integers(40, 120))
        draw.polygon([(band_x, 0), (band_x + 40, 0), (band_x + 10, size), (band_x - 30, size)], fill=(235, 238, 240))
        for _ in range(rng.integers(10, 18)):
            y = int(rng.integers(0, size))
            draw.line([(0, y), (size, y + int(rng.integers(-8, 8)))], fill=(80, 84, 88), width=1)
        draw.ellipse([int(rng.integers(20, 100)), int(rng.integers(20, 100)), int(rng.integers(100, 170)), int(rng.integers(100, 170))], outline=(245, 247, 248), width=4)
    elif label == "glass":
        base = np.array([rng.uniform(160, 205), rng.uniform(190, 225), rng.uniform(195, 230)])
        canvas = np.tile(base, (size, size, 1))
        ramp = np.linspace(0, 1, size)[:, None, None]
        canvas = canvas * (0.82 + 0.3 * ramp)
        image = _array_to_image(canvas)
        draw = ImageDraw.Draw(image, "RGBA")
        for _ in range(rng.integers(3, 6)):
            x0, y0 = rng.integers(5, 90, 2)
            draw.rounded_rectangle(
                [int(x0), int(y0), int(x0 + rng.integers(45, 90)), int(y0 + rng.integers(80, 150))],
                radius=14,
                outline=(246, 252, 252, 220),
                width=4,
                fill=(220, 240, 245, 55),
            )
        for _ in range(rng.integers(3, 7)):
            x = int(rng.integers(10, size - 10))
            draw.line([(x, 0), (x + int(rng.integers(-15, 15)), size)], fill=(255, 255, 255, 120), width=2)
    else:
        raise ValueError("Unknown class: %s" % label)

    arr = np.asarray(image, dtype=np.float32)
    arr += rng.normal(0, 5.5, arr.shape)
    image = _array_to_image(arr).filter(ImageFilter.GaussianBlur(radius=float(rng.uniform(0.4, 1.1))))
    return image


def build_demo_dataset(target_dir=None, per_class=80, seed=42):
    """Write synthetic demo samples to disk. Returns (X, y, paths)."""
    target_dir = target_dir or Config.DEMO_DATASET_DIR
    features, labels, paths = [], [], []
    rng = np.random.default_rng(seed)
    for label in CLASSES:
        class_dir = os.path.join(target_dir, label)
        os.makedirs(class_dir, exist_ok=True)
        # Clear old samples so a retrain always uses the current generator.
        for old_name in os.listdir(class_dir):
            if old_name.lower().endswith(('.png', '.jpg', '.jpeg')):
                try:
                    os.remove(os.path.join(class_dir, old_name))
                except OSError:
                    pass
        for index in range(per_class):
            sample_seed = int(rng.integers(0, 10_000_000))
            image = generate_demo_image(label, seed=sample_seed)
            path = os.path.join(class_dir, "%s_%03d.png" % (label, index + 1))
            image.save(path)
            features.append(extract_features(image))
            labels.append(label)
            paths.append(path)
    return np.asarray(features), np.asarray(labels), paths


# --------------------------------------------------------------------------
# Training and prediction
# --------------------------------------------------------------------------
def _make_pipeline():
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("knn", KNeighborsClassifier(n_neighbors=7, weights="distance", metric="minkowski")),
        ]
    )


def train_demo_model(model_path=None, per_class=80):
    """Train and save the clearly-labelled demo model."""
    model_path = model_path or Config.MODEL_PATH
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    X, y, paths = build_demo_dataset(per_class=per_class)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    pipeline = _make_pipeline()
    pipeline.fit(X_train, y_train)
    accuracy = float(accuracy_score(y_test, pipeline.predict(X_test)))
    bundle = {
        "pipeline": pipeline,
        "classes": CLASSES,
        "is_demo": True,
        "accuracy": round(accuracy, 4),
        "samples": int(len(X)),
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "source": "synthetic demo images",
    }
    joblib.dump(bundle, model_path)
    return bundle


def train_from_dataset(dataset_dir=None, model_path=None):
    """Train on real photos placed in dataset/raw/<class>/."""
    dataset_dir = dataset_dir or os.path.join(Config.DATASET_DIR, "raw")
    model_path = model_path or Config.MODEL_PATH
    features, labels = [], []
    extensions = tuple("." + e for e in Config.ALLOWED_EXTENSIONS)
    counts = {}
    for label in CLASSES:
        class_dir = os.path.join(dataset_dir, label)
        if not os.path.isdir(class_dir):
            continue
        files = sorted(f for f in os.listdir(class_dir) if f.lower().endswith(extensions))
        for name in files:
            try:
                with Image.open(os.path.join(class_dir, name)) as image:
                    features.append(extract_features(image))
                    labels.append(label)
            except Exception:
                continue
        counts[label] = len(files)
    if len(features) < 20:
        raise ValueError(
            "Not enough images in dataset/raw. Found %d, need at least 20 across the classes."
            % len(features)
        )
    missing = [c for c in CLASSES if counts.get(c, 0) < 5]
    if missing:
        raise ValueError("Each class needs at least 5 images. Add images for: %s" % ", ".join(missing))

    X = np.asarray(features)
    y = np.asarray(labels)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    pipeline = _make_pipeline()
    pipeline.fit(X_train, y_train)
    accuracy = float(accuracy_score(y_test, pipeline.predict(X_test)))
    bundle = {
        "pipeline": pipeline,
        "classes": CLASSES,
        "is_demo": False,
        "accuracy": round(accuracy, 4),
        "samples": int(len(X)),
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "source": "dataset/raw",
        "counts": counts,
    }
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    joblib.dump(bundle, model_path)
    return bundle


def load_or_train_model(model_path=None):
    """Load a saved model. Train the demo model when none exists or is broken."""
    model_path = model_path or Config.MODEL_PATH
    if os.path.exists(model_path):
        try:
            bundle = joblib.load(model_path)
            if "pipeline" in bundle and hasattr(bundle["pipeline"], "predict"):
                return bundle
        except Exception:
            pass
    return train_demo_model(model_path)


def predict_image(image, bundle):
    """Classify one PIL image. Returns predicted class, confidence and all scores."""
    features = extract_features(image).reshape(1, -1)
    pipeline = bundle["pipeline"]
    probabilities = pipeline.predict_proba(features)[0]
    classes = list(pipeline.classes_)
    scores = {label: round(float(prob) * 100.0, 2) for label, prob in zip(classes, probabilities)}
    for label in CLASSES:
        scores.setdefault(label, 0.0)
    predicted = max(scores, key=scores.get)
    return {
        "predicted_class": predicted,
        "confidence": round(scores[predicted], 2),
        "scores": scores,
        "is_demo": bool(bundle.get("is_demo", True)),
    }


def model_info(bundle):
    """Small serialisable summary for dashboards."""
    return {
        "is_demo": bool(bundle.get("is_demo", True)),
        "accuracy": bundle.get("accuracy"),
        "samples": bundle.get("samples"),
        "trained_at": bundle.get("trained_at"),
        "source": bundle.get("source"),
    }


def main():
    parser = argparse.ArgumentParser(description="Train the Eco Smart AI waste classifier.")
    parser.add_argument("--train", action="store_true", help="Train the model.")
    parser.add_argument("--demo", action="store_true", help="Train on synthetic demo images.")
    parser.add_argument("--model", default=Config.MODEL_PATH, help="Where to save the model.")
    parser.add_argument("--per-class", type=int, default=80, help="Demo images per class.")
    args = parser.parse_args()

    if not args.train:
        parser.print_help()
        return

    if args.demo:
        bundle = train_demo_model(args.model, per_class=args.per_class)
        print("Demo model trained: %d samples, test accuracy %.2f%%"
              % (bundle["samples"], bundle["accuracy"] * 100))
    else:
        bundle = train_from_dataset(model_path=args.model)
        print("Model trained on real images: %d samples, test accuracy %.2f%%"
              % (bundle["samples"], bundle["accuracy"] * 100))
    print("Saved to:", args.model)
    print(json.dumps(model_info(bundle), indent=2))


if __name__ == "__main__":
    main()
