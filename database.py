"""SQLite setup and demo data for the Eco Smart AI system."""
import json
import os
import sqlite3
from datetime import datetime, timedelta

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    image_filename TEXT NOT NULL,
    original_name TEXT,
    predicted_class TEXT NOT NULL,
    confidence REAL NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 1,
    scores TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_predictions_user ON predictions (user_id);
CREATE INDEX IF NOT EXISTS idx_predictions_created ON predictions (created_at);
"""

DEMO_USERS = [
    ("Admin", "admin@ecosmart.ai", "Admin@123", 1),
    ("Demo Student", "demo@ecosmart.ai", "Demo@123", 0),
    ("Aarav Sharma", "aarav@example.com", "Student@123", 0),
    ("Priya Nair", "priya@example.com", "Student@123", 0),
]


def get_db():
    """Return the request-scoped SQLite connection."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Create the database file, tables and demo data."""
    os.makedirs(app.config["DATABASE_DIR"], exist_ok=True)
    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA)
        db.commit()
        if app.config.get("SEED_DEMO_DATA", True):
            seed_demo_data(app)


def seed_demo_data(app):
    """Insert demo users, sample images and prediction history once."""
    with app.app_context():
        db = get_db()
        if db.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"] > 0:
            return

        upload_dir = app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_dir, exist_ok=True)

        now = datetime.now()
        for name, email, password, is_admin in DEMO_USERS:
            db.execute(
                "INSERT INTO users (name, email, password_hash, is_admin, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    name,
                    email,
                    generate_password_hash(password),
                    is_admin,
                    (now - timedelta(days=120)).isoformat(timespec="seconds"),
                ),
            )
        db.commit()

        ids = {
            row["email"]: row["id"]
            for row in db.execute("SELECT id, email FROM users").fetchall()
        }

        # Imported here so database setup stays independent of model training.
        from models.waste_classifier import generate_demo_image

        sample_classes = [
            "organic", "plastic", "paper", "metal", "glass",
            "plastic", "paper", "organic", "glass", "metal",
            "plastic", "organic", "paper", "metal", "glass",
            "organic", "plastic", "paper", "metal", "glass",
            "plastic", "paper", "organic", "glass", "metal",
        ]
        distribution = [
            ids["demo@ecosmart.ai"], ids["demo@ecosmart.ai"], ids["demo@ecosmart.ai"],
            ids["aarav@example.com"], ids["aarav@example.com"],
            ids["priya@example.com"], ids["admin@ecosmart.ai"],
        ]

        from models.waste_classifier import load_or_train_model, predict_image
        from PIL import Image

        bundle = load_or_train_model(app.config["MODEL_PATH"])

        for index, label in enumerate(sample_classes):
            filename = "demo_sample_%02d.jpg" % (index + 1)
            path = os.path.join(upload_dir, filename)
            image = generate_demo_image(label, seed=5000 + index)
            image.save(path, "JPEG", quality=90)
            result = predict_image(image, bundle)

            days_ago = 165 - index * 6
            created = now - timedelta(days=days_ago, hours=(index * 3) % 20)
            db.execute(
                """INSERT INTO predictions
                   (user_id, image_filename, original_name, predicted_class, confidence,
                    is_demo, scores, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    distribution[index % len(distribution)],
                    filename,
                    "sample_%s.jpg" % label,
                    result["predicted_class"],
                    max(74.0, result["confidence"]),
                    1,
                    json.dumps(result["scores"]),
                    created.isoformat(timespec="seconds"),
                ),
            )
        db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
