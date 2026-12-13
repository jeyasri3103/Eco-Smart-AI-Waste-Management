"""
ml/evaluate_model.py
====================
Measures the trained model on the TEST split, which the model never saw
during training, so the numbers are an honest estimate of real-world accuracy.

Outputs:
    models/evaluation_metrics.json        accuracy, precision, recall, F1, matrix
    models/reports/confusion_matrix.png   confusion-matrix image

Prerequisites:  python ml/prepare_dataset.py  and  python ml/train_model.py
Usage:          python ml/evaluate_model.py
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import tensorflow as tf  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    classification_report,
    confusion_matrix,
)

from config import Config  # noqa: E402
from ml.predictor import get_model_info  # noqa: E402


def save_confusion_matrix_plot(matrix, class_names, path):
    """Draw the confusion matrix as a green heat-map image."""
    size = len(class_names)
    fig, axis = plt.subplots(figsize=(6.8, 5.8))
    image = axis.imshow(matrix, cmap="Greens")
    axis.set_xticks(range(size))
    axis.set_yticks(range(size))
    axis.set_xticklabels(class_names, rotation=45, ha="right")
    axis.set_yticklabels(class_names)
    axis.set_xlabel("Predicted class")
    axis.set_ylabel("True class")
    axis.set_title("Confusion Matrix (test set)")
    threshold = matrix.max() / 2 if matrix.max() else 0
    for row in range(size):
        for col in range(size):
            axis.text(col, row, int(matrix[row, col]), ha="center", va="center",
                      color="white" if matrix[row, col] > threshold else "black")
    fig.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def evaluate(batch_size=Config.BATCH_SIZE):
    """Run the evaluation and return the metrics dictionary."""
    test_dir = Config.DATASET_PROCESSED_DIR / "test"
    if not Config.MODEL_PATH.exists():
        raise SystemExit("ERROR: no trained model found. Run:  python ml/train_model.py")
    if not test_dir.exists():
        raise SystemExit("ERROR: test split not found. Run:  python ml/prepare_dataset.py")

    class_names = list(Config.WASTE_CLASSES)
    model = tf.keras.models.load_model(Config.MODEL_PATH, compile=False)

    # shuffle=False keeps predictions aligned with the true labels
    test_ds = tf.keras.utils.image_dataset_from_directory(
        test_dir, labels="inferred", label_mode="int", class_names=class_names,
        image_size=Config.IMG_SIZE, batch_size=batch_size, shuffle=False)

    y_true = np.concatenate([labels.numpy() for _, labels in test_ds])
    probabilities = model.predict(test_ds, verbose=0)
    y_pred = np.argmax(probabilities, axis=1)

    label_ids = list(range(len(class_names)))
    report = classification_report(y_true, y_pred, labels=label_ids,
                                   target_names=class_names, output_dict=True,
                                   zero_division=0)
    matrix = confusion_matrix(y_true, y_pred, labels=label_ids)
    info = get_model_info() or {}

    metrics = {
        "evaluated_at": datetime.now().isoformat(timespec="seconds"),
        "model_version": info.get("model_version", "unknown"),
        "test_samples": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(report["macro avg"]["precision"], 4),
        "macro_recall": round(report["macro avg"]["recall"], 4),
        "macro_f1": round(report["macro avg"]["f1-score"], 4),
        "weighted_f1": round(report["weighted avg"]["f1-score"], 4),
        "class_names": class_names,
        "per_class": {
            name: {
                "precision": round(report[name]["precision"], 4),
                "recall": round(report[name]["recall"], 4),
                "f1": round(report[name]["f1-score"], 4),
                "support": int(report[name]["support"]),
            }
            for name in class_names
        },
        "confusion_matrix": matrix.tolist(),
    }

    Config.METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    save_confusion_matrix_plot(matrix, class_names, Config.REPORTS_DIR / "confusion_matrix.png")
    return metrics


def print_metrics(metrics):
    print("\n" + "=" * 62)
    print(f"Test samples: {metrics['test_samples']}    Model: {metrics['model_version']}")
    print(f"Accuracy:     {metrics['accuracy'] * 100:.2f}%")
    print(f"Macro F1:     {metrics['macro_f1']:.4f}    Weighted F1: {metrics['weighted_f1']:.4f}")
    print("-" * 62)
    print(f"{'class':<10}{'precision':>11}{'recall':>9}{'f1-score':>10}{'support':>9}")
    for name, row in metrics["per_class"].items():
        print(f"{name:<10}{row['precision']:>11.3f}{row['recall']:>9.3f}"
              f"{row['f1']:>10.3f}{row['support']:>9}")
    print("=" * 62)
    print(f"Metrics saved to: {Config.METRICS_PATH}")
    print(f"Matrix image:     {Config.REPORTS_DIR / 'confusion_matrix.png'}")
    if metrics["test_samples"] < 50:
        print("NOTE: the test set is small, so these numbers are only a rough guide.")


def main():
    parser = argparse.ArgumentParser(description="Evaluate the ECO SMART AI model.")
    parser.add_argument("--batch-size", type=int, default=Config.BATCH_SIZE)
    args = parser.parse_args()
    print_metrics(evaluate(args.batch_size))


if __name__ == "__main__":
    main()