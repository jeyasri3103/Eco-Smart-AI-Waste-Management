
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image, UnidentifiedImageError

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, classification_report

import joblib


# Project folders
BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset" / "raw"
MODEL_DIR = BASE_DIR / "models"

MODEL_PATH = MODEL_DIR / "waste_classifier.pkl"
CLASSES_PATH = MODEL_DIR / "class_names.json"

IMAGE_SIZE = (64, 64)

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}


def extract_features(image_path):
    """
    Extract simple image features:
    - Resized grayscale pixel values
    - RGB colour histograms
    """

    try:
        image = Image.open(image_path).convert("RGB")
        image = image.resize(IMAGE_SIZE)

        rgb = np.asarray(image, dtype=np.float32) / 255.0

        # Grayscale image features
        gray = np.asarray(
            image.convert("L"),
            dtype=np.float32
        ) / 255.0

        gray_features = gray.flatten()

        # Colour histogram features
        color_features = []

        for channel in range(3):
            histogram, _ = np.histogram(
                rgb[:, :, channel],
                bins=16,
                range=(0, 1),
                density=True
            )
            color_features.extend(histogram)

        return np.concatenate([
            gray_features,
            np.array(color_features, dtype=np.float32)
        ])

    except (OSError, UnidentifiedImageError, ValueError) as error:
        print(f"Skipping invalid image {image_path}: {error}")
        return None


def load_dataset():
    features = []
    labels = []

    if not DATASET_DIR.exists():
        print("ERROR: dataset/raw folder not found.")
        sys.exit(1)

    category_folders = sorted(
        folder for folder in DATASET_DIR.iterdir()
        if folder.is_dir()
    )

    if len(category_folders) < 2:
        print("Add images to at least two category folders.")
        sys.exit(1)

    print("\nLoading images...\n")

    for category_folder in category_folders:
        category = category_folder.name.lower()
        count = 0

        for image_path in category_folder.iterdir():
            if image_path.suffix.lower() not in SUPPORTED_FORMATS:
                continue

            image_features = extract_features(image_path)

            if image_features is not None:
                features.append(image_features)
                labels.append(category)
                count += 1

        print(f"{category}: {count} images")

    if not features:
        print("No valid images found.")
        sys.exit(1)

    X = np.array(features, dtype=np.float32)
    y = np.array(labels)

    return X, y


def train_model():
    print("=" * 45)
    print(" ECO SMART AI - WASTE MODEL TRAINING")
    print("=" * 45)

    X, y = load_dataset()

    classes, counts = np.unique(y, return_counts=True)

    print("\nTotal images:", len(X))
    print("Categories:", list(classes))

    # Need at least 2 images per category for a split
    if np.min(counts) < 2:
        print(
            "\nEach category needs at least 2 valid images. "
            "Add more images and try again."
        )
        sys.exit(1)

    # Split data into training and testing
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y
    )

    # Build machine learning model
    model = Pipeline([
        ("scaler", StandardScaler()),
        ("classifier", SVC(
            kernel="rbf",
            C=3,
            gamma="scale",
            probability=True,
            random_state=42
        ))
    ])

    print("\nTraining model...")

    model.fit(X_train, y_train)

    # Evaluate using unseen test images
    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)

    print("\nTraining completed!")
    print(f"Test accuracy: {accuracy * 100:.2f}%")

    print("\nClassification Report:")
    print(classification_report(
        y_test,
        predictions,
        zero_division=0
    ))

    # Save trained model
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    joblib.dump(model, MODEL_PATH)

    with open(CLASSES_PATH, "w", encoding="utf-8") as file:
        json.dump(list(classes), file, indent=4)

    print("\nModel saved successfully!")
    print("Model:", MODEL_PATH)
    print("Classes:", CLASSES_PATH)


if __name__ == "__main__":
    train_model()
