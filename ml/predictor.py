"""
ml/predictor.py
===============
Runtime inference engine used by the Flask app (and testable from the terminal).

Honesty rules enforced here
---------------------------
* Predictions come ONLY from the trained Keras model. There is no random,
  hard-coded or "guessed" fallback anywhere in this file.
* If the model is missing or broken, predict() raises ModelNotAvailableError
  and status() explains why. The web app then offers clearly labelled
  DEMO mode (manual category choice, no confidence value).

Design notes
------------
* TensorFlow is imported lazily, so importing this module (for example from
  prepare_dataset.py or the web app start-up) stays fast.
* The model is loaded once (singleton) and reloaded automatically if the
  model file changes on disk, e.g. after you re-train while the app runs.
* Image preprocessing matches training exactly: RGB -> tf.image.resize
  (bilinear) -> raw 0-255 pixels. Scaling to [-1, 1] happens INSIDE the model.

Terminal test:
    python ml/predictor.py                    # show model status
    python ml/predictor.py path\\to\\photo.jpg  # classify one image
"""

import json
import logging
import os
import sys
import threading
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np  # noqa: E402
from PIL import Image, ImageOps, UnidentifiedImageError  # noqa: E402

from config import Config  # noqa: E402

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Exceptions
# ----------------------------------------------------------------------
class ModelNotAvailableError(Exception):
    """The trained model is missing or could not be loaded."""


class PredictionError(Exception):
    """The image could not be read or the prediction failed."""


# ----------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------
def open_as_rgb(source):
    """
    Open any supported image and return a clean RGB Pillow image.
    Fixes phone-camera rotation (EXIF) and puts transparent PNGs on white.
    Used by BOTH dataset preparation and prediction so they match.
    """
    try:
        with Image.open(source) as img:
            img = ImageOps.exif_transpose(img)
            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info)
            if has_alpha:
                rgba = img.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.split()[-1])
                return background
            return img.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise PredictionError(f"Cannot read image: {exc}") from exc


def classify_confidence(value):
    """Map a 0..1 confidence to 'High' / 'Medium' / 'Low' using Config thresholds."""
    if value >= Config.HIGH_CONFIDENCE:
        return "High"
    if value >= Config.LOW_CONFIDENCE:
        return "Medium"
    return "Low"


def _read_json(path):
    """Read a JSON file; return None if it is missing or unreadable."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def get_model_info():
    """Metadata written by train_model.py (version, accuracy, dates) or None."""
    return _read_json(Config.CLASS_LABELS_PATH)


def get_evaluation_metrics():
    """Test-set metrics written by evaluate_model.py, or None."""
    return _read_json(Config.METRICS_PATH)


def get_training_history():
    """Training curves data written by train_model.py, or None."""
    return _read_json(Config.TRAINING_HISTORY_PATH)


# ----------------------------------------------------------------------
# Predictor
# ----------------------------------------------------------------------
class WastePredictor:
    """Loads the Keras model once and classifies images."""

    def __init__(self, model_path=None, labels_path=None):
        self.model_path = Path(model_path or Config.MODEL_PATH)
        self.labels_path = Path(labels_path or Config.CLASS_LABELS_PATH)
        self._lock = threading.RLock()
        self._loaded_signature = None
        self._reset()

    # ---------------- state management ----------------
    def _reset(self):
        self._model = None
        self._tf = None
        self.state = "not_loaded"      # not_loaded | ready | not_trained | error
        self.error_message = ""
        self.class_names = list(Config.WASTE_CLASSES)
        self.model_version = None
        self.img_size = tuple(Config.IMG_SIZE)

    def _signature(self):
        """Modification times of the model + labels files (detects re-training)."""
        def mtime(path):
            try:
                return path.stat().st_mtime_ns
            except OSError:
                return None
        return (mtime(self.model_path), mtime(self.labels_path))

    # ---------------- loading ----------------
    def load(self, force=False):
        """
        Load (or reload) the model. Returns True when the model is ready.
        Cheap to call repeatedly: it only does real work if files changed.
        """
        with self._lock:
            signature = self._signature()
            if (not force and self.state != "not_loaded"
                    and signature == self._loaded_signature):
                return self.state == "ready"

            self._reset()
            self._loaded_signature = signature

            if not self.model_path.exists():
                self.state = "not_trained"
                self.error_message = (
                    "No trained model found. Add images to dataset/raw, then run "
                    "ml/prepare_dataset.py and ml/train_model.py.")
                return False

            try:
                class_names, version = list(Config.WASTE_CLASSES), None
                if self.labels_path.exists():
                    info = _read_json(self.labels_path)
                    if not info or "class_names" not in info:
                        raise ValueError("class_labels.json is unreadable. Re-train the model.")
                    class_names = list(info["class_names"])
                    version = info.get("model_version")
                if sorted(class_names) != sorted(Config.WASTE_CLASSES):
                    raise ValueError(
                        f"Model classes {class_names} do not match the database "
                        f"categories {list(Config.WASTE_CLASSES)}.")

                import tensorflow as tf  # lazy import: slow, so only when needed
                model = tf.keras.models.load_model(self.model_path, compile=False)

                if model.output_shape[-1] != len(class_names):
                    raise ValueError(
                        f"Model outputs {model.output_shape[-1]} classes but "
                        f"{len(class_names)} labels were found.")

                input_shape = model.input_shape  # (None, height, width, 3)
                self.img_size = (int(input_shape[1]), int(input_shape[2]))

                # Warm-up call builds the graph so the first user request is fast
                model(np.zeros((1, *self.img_size, 3), dtype=np.float32), training=False)

                self._tf = tf
                self._model = model
                self.class_names = class_names
                self.model_version = version or datetime.fromtimestamp(
                    self.model_path.stat().st_mtime).strftime("unknown-%Y%m%d")
                self.state = "ready"
                self.error_message = ""
                logger.info("AI model loaded: %s", self.model_version)
                return True
            except Exception as exc:  # any load problem must not crash the web app
                logger.exception("Failed to load the AI model")
                self._model = None
                self.state = "error"
                self.error_message = (
                    f"The model file exists but could not be loaded: {exc}. "
                    "Re-train it with the same TensorFlow version.")
                return False

    def is_ready(self):
        return self.load()

    def status(self):
        """Describe the model state for the UI (never raises)."""
        ready = self.load()
        if ready:
            message = "AI model loaded and ready."
        else:
            message = self.error_message
        return {
            "ready": ready,
            "state": self.state,
            "message": message,
            "model_version": self.model_version,
            "class_names": list(self.class_names),
            # Demo mode is offered ONLY when real AI predictions are impossible
            "demo_allowed": (not ready) and bool(Config.ALLOW_DEMO_MODE),
        }

    # ---------------- prediction ----------------
    def predict(self, image_path, top_k=None):
        """
        Classify one image file.

        Returns a dict:
            mode              always "ai"
            category          predicted class slug, e.g. "plastic"
            confidence        float 0..1 (softmax probability of that class)
            confidence_label  "High" | "Medium" | "Low"
            is_low_confidence True when below Config.LOW_CONFIDENCE
            probabilities     {slug: probability} for all classes
            top_predictions   [{"category", "confidence"}, ...] best first
            model_version     version string of the model that answered

        Raises ModelNotAvailableError or PredictionError.
        """
        if not self.load():
            raise ModelNotAvailableError(self.error_message or "AI model is not available.")

        top_k = top_k or Config.TOP_K_PREDICTIONS
        image = open_as_rgb(image_path)
        pixels = np.asarray(image, dtype=np.float32)

        try:
            with self._lock:
                resized = self._tf.image.resize(pixels, self.img_size).numpy()
                batch = np.expand_dims(resized, axis=0)
                probabilities = self._model(batch, training=False).numpy()[0]
        except Exception as exc:
            logger.exception("Prediction failed")
            raise PredictionError(f"Prediction failed: {exc}") from exc

        # Safety net: refuse to return garbage instead of inventing a result
        if (not np.all(np.isfinite(probabilities))
                or abs(float(probabilities.sum()) - 1.0) > 0.01):
            raise PredictionError("The model returned invalid probabilities.")

        order = np.argsort(probabilities)[::-1]
        best = int(order[0])
        confidence = float(probabilities[best])

        return {
            "mode": "ai",
            "category": self.class_names[best],
            "confidence": round(confidence, 6),
            "confidence_label": classify_confidence(confidence),
            "is_low_confidence": confidence < Config.LOW_CONFIDENCE,
            "probabilities": {
                name: round(float(probabilities[i]), 6)
                for i, name in enumerate(self.class_names)
            },
            "top_predictions": [
                {"category": self.class_names[int(i)],
                 "confidence": round(float(probabilities[int(i)]), 6)}
                for i in order[:top_k]
            ],
            "model_version": self.model_version,
        }


# ----------------------------------------------------------------------
# Singleton access used by the Flask routes
# ----------------------------------------------------------------------
_predictor = None
_singleton_lock = threading.Lock()


def get_predictor():
    """Return the shared WastePredictor (created on first use)."""
    global _predictor
    with _singleton_lock:
        if _predictor is None:
            _predictor = WastePredictor()
        return _predictor


def reload_model():
    """Force a fresh load of the model (used by the admin panel)."""
    return get_predictor().load(force=True)


# ----------------------------------------------------------------------
# Terminal test:  python ml/predictor.py [image_path]
# ----------------------------------------------------------------------
if __name__ == "__main__":
    predictor = get_predictor()
    print(json.dumps(predictor.status(), indent=2))
    if len(sys.argv) > 1:
        try:
            print(json.dumps(predictor.predict(sys.argv[1]), indent=2))
        except (ModelNotAvailableError, PredictionError) as error:
            print(f"ERROR: {error}")
            sys.exit(1)