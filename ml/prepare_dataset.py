"""
ml/prepare_dataset.py
=====================
Turns your raw images into a clean train / validation / test dataset.

Expected input (YOU provide the images):
    dataset/raw/glass/    *.jpg, *.png, ...
    dataset/raw/metal/
    dataset/raw/organic/
    dataset/raw/paper/
    dataset/raw/plastic/

What this script does
---------------------
1. Validates every image (corrupted files are skipped).
2. Removes exact duplicate files (prevents train/test leakage).
3. Converts every image to RGB JPEG with a maximum side of 512 px
   (TensorFlow cannot read WebP, and uniform files train faster).
4. Splits each class separately (stratified) into train / val / test.
5. Writes dataset/processed/{train,val,test}/<class>/ and a summary file.

Usage (from the eco_smart_ai folder):
    python ml/prepare_dataset.py
    python ml/prepare_dataset.py --seed 7 --val-split 0.2 --test-split 0.1

Re-running is safe: only the generated train/val/test folders are rebuilt.
Your raw images are NEVER modified or deleted.
"""

import argparse
import hashlib
import json
import random
import shutil
import sys
from datetime import datetime
from pathlib import Path

# Make "import config" work when this file is run directly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PIL import Image  # noqa: E402

from config import Config  # noqa: E402
from ml.predictor import PredictionError, open_as_rgb  # noqa: E402

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MAX_SIDE = 512            # longest side of saved images, in pixels
JPEG_QUALITY = 92
MIN_IMAGES_TO_SPLIT = 10  # below this a class cannot be split safely
SPLIT_NAMES = ("train", "val", "test")


class DatasetError(Exception):
    """Raised when the raw dataset is missing or too small."""


# ----------------------------------------------------------------------
# Scanning and validation
# ----------------------------------------------------------------------
def find_images(class_dir):
    """Return every supported image file inside a class folder (recursive)."""
    if not class_dir.exists():
        return []
    return sorted(
        p for p in class_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def file_hash(path):
    """MD5 of the file bytes, used only to detect exact duplicates."""
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_valid_image(path):
    """True if Pillow can open and verify the file."""
    try:
        with Image.open(path) as img:
            img.verify()
        return True
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False


def collect_valid_images(class_dir):
    """
    Scan one class folder.
    Returns (valid_paths, stats) where stats counts found/corrupted/duplicates.
    """
    seen_hashes = set()
    valid, corrupted, duplicates = [], 0, 0
    files = find_images(class_dir)
    for path in files:
        if not is_valid_image(path):
            corrupted += 1
            continue
        digest = file_hash(path)
        if digest in seen_hashes:
            duplicates += 1
            continue
        seen_hashes.add(digest)
        valid.append(path)
    stats = {"found": len(files), "corrupted": corrupted,
             "duplicates": duplicates, "usable": len(valid)}
    return valid, stats


# ----------------------------------------------------------------------
# Splitting and writing
# ----------------------------------------------------------------------
def split_items(items, val_split, test_split, rng):
    """Shuffle and split a list into (train, val, test) keeping >= 1 item each."""
    items = list(items)
    rng.shuffle(items)
    total = len(items)
    n_test = max(1, round(total * test_split))
    n_val = max(1, round(total * val_split))
    # Always keep at least one training image
    while total - n_test - n_val < 1:
        if n_val > 1:
            n_val -= 1
        elif n_test > 1:
            n_test -= 1
        else:
            break
    test = items[:n_test]
    val = items[n_test:n_test + n_val]
    train = items[n_test + n_val:]
    return train, val, test


def write_image(source, destination):
    """Convert to RGB, shrink to MAX_SIDE and save as JPEG."""
    image = open_as_rgb(source)
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="JPEG", quality=JPEG_QUALITY)


# ----------------------------------------------------------------------
# Main routine
# ----------------------------------------------------------------------
def prepare_dataset(seed=None, val_split=None, test_split=None,
                    raw_dir=None, processed_dir=None, summary_path=None):
    """
    Build the processed dataset. Returns a summary dictionary.
    Raises DatasetError when the raw dataset is missing or too small.
    """
    seed = Config.RANDOM_SEED if seed is None else seed
    val_split = Config.VALIDATION_SPLIT if val_split is None else val_split
    test_split = Config.TEST_SPLIT if test_split is None else test_split
    raw_dir = Path(raw_dir or Config.DATASET_RAW_DIR)
    processed_dir = Path(processed_dir or Config.DATASET_PROCESSED_DIR)
    summary_path = Path(summary_path or (Config.MODEL_DIR / "dataset_summary.json"))

    if not 0 < val_split < 0.5 or not 0 < test_split < 0.5:
        raise DatasetError("val-split and test-split must each be between 0 and 0.5.")

    Config.ensure_directories()
    rng = random.Random(seed)

    # ---- Step 1: scan and validate ALL classes before touching anything ----
    print("Scanning raw dataset ...")
    valid_by_class, scan_stats, problems, warnings = {}, {}, [], []
    for class_name in Config.WASTE_CLASSES:
        valid, stats = collect_valid_images(raw_dir / class_name)
        valid_by_class[class_name] = valid
        scan_stats[class_name] = stats
        print(f"  {class_name:<8} found={stats['found']:<5} usable={stats['usable']:<5} "
              f"corrupted={stats['corrupted']:<3} duplicates={stats['duplicates']}")
        if stats["usable"] < MIN_IMAGES_TO_SPLIT:
            problems.append(f"'{class_name}' has only {stats['usable']} usable images "
                            f"(minimum {MIN_IMAGES_TO_SPLIT}).")
        elif stats["usable"] < Config.MIN_IMAGES_PER_CLASS:
            warnings.append(f"'{class_name}' has only {stats['usable']} images; "
                            f"{Config.MIN_IMAGES_PER_CLASS}+ recommended (100+ is much better).")

    if problems:
        raise DatasetError(
            "Dataset is not ready:\n  - " + "\n  - ".join(problems) +
            f"\nAdd images to: {raw_dir}\\<class>\\ and run this script again."
        )

    # ---- Step 2: rebuild only the generated split folders ----
    for split in SPLIT_NAMES:
        shutil.rmtree(processed_dir / split, ignore_errors=True)

    counts = {split: {} for split in SPLIT_NAMES}
    write_failures = {name: 0 for name in Config.WASTE_CLASSES}
    for class_name, paths in valid_by_class.items():
        train, val, test = split_items(paths, val_split, test_split, rng)
        for split, files in zip(SPLIT_NAMES, (train, val, test)):
            written = 0
            for index, source in enumerate(files, start=1):
                target = processed_dir / split / class_name / f"{class_name}_{index:05d}.jpg"
                try:
                    write_image(source, target)
                    written += 1
                except (PredictionError, OSError):
                    write_failures[class_name] += 1  # truncated file: skip it
            counts[split][class_name] = written

    summary = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "seed": seed,
        "val_split": val_split,
        "test_split": test_split,
        "classes": list(Config.WASTE_CLASSES),
        "scan": scan_stats,
        "write_failures": write_failures,
        "splits": counts,
        "totals": {s: sum(counts[s].values()) for s in SPLIT_NAMES},
        "warnings": warnings,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def print_summary(summary):
    """Pretty-print the split table."""
    print("\nProcessed dataset:")
    print(f"  {'class':<10}{'train':>8}{'val':>8}{'test':>8}")
    for class_name in summary["classes"]:
        row = [summary["splits"][s][class_name] for s in SPLIT_NAMES]
        print(f"  {class_name:<10}{row[0]:>8}{row[1]:>8}{row[2]:>8}")
    totals = summary["totals"]
    print(f"  {'TOTAL':<10}{totals['train']:>8}{totals['val']:>8}{totals['test']:>8}")
    for message in summary["warnings"]:
        print(f"  WARNING: {message}")
    print("\nNext step:  python ml/train_model.py")


def main():
    parser = argparse.ArgumentParser(description="Prepare the ECO SMART AI dataset.")
    parser.add_argument("--seed", type=int, default=Config.RANDOM_SEED)
    parser.add_argument("--val-split", type=float, default=Config.VALIDATION_SPLIT)
    parser.add_argument("--test-split", type=float, default=Config.TEST_SPLIT)
    args = parser.parse_args()
    try:
        summary = prepare_dataset(args.seed, args.val_split, args.test_split)
    except DatasetError as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)
    print_summary(summary)


if __name__ == "__main__":
    main()