"""Eco Smart AI Waste Management System - Flask application."""
import json
import math
import os
import uuid
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from PIL import Image, UnidentifiedImageError
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import database
from config import Config
from models.waste_classifier import load_or_train_model, model_info, predict_image

app = Flask(__name__)
app.config.from_object(Config)
app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH

for folder in (Config.UPLOAD_FOLDER, Config.DATABASE_DIR, Config.DEMO_DATASET_DIR):
    os.makedirs(folder, exist_ok=True)

Image.MAX_IMAGE_PIXELS = 30_000_000

database.init_db(app)
database.init_app(app)
MODEL_BUNDLE = load_or_train_model(Config.MODEL_PATH)
MODEL_META = model_info(MODEL_BUNDLE)


# --------------------------------------------------------------------------
# Authentication helpers
# --------------------------------------------------------------------------
@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = database.get_db().execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if g.user is None:
            session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        if not g.user["is_admin"]:
            flash("Admin access is required for that page.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_globals():
    return {
        "current_user": g.get("user"),
        "classes": Config.CLASSES,
        "class_colors": Config.CLASS_COLORS,
        "class_icons": Config.CLASS_ICONS,
        "suggestions": Config.SUGGESTIONS,
        "model_meta": MODEL_META,
        "current_year": datetime.now().year,
    }


@app.template_filter("pretty_date")
def pretty_date(value):
    if not value:
        return "-"
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return str(value)
    return parsed.strftime("%d %b %Y, %I:%M %p")


@app.template_filter("short_date")
def short_date(value):
    if not value:
        return "-"
    try:
        return datetime.fromisoformat(value).strftime("%d %b")
    except (TypeError, ValueError):
        return str(value)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS
    )


def normalise_email(email):
    return (email or "").strip().lower()


def is_valid_email(email):
    if not email or " " in email or email.count("@") != 1:
        return False
    local, domain = email.split("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


def class_counts(where="", params=()):
    query = "SELECT predicted_class, COUNT(*) AS total FROM predictions"
    if where:
        query += " WHERE " + where
    query += " GROUP BY predicted_class"
    rows = database.get_db().execute(query, params).fetchall()
    counts = {label: 0 for label in Config.CLASSES}
    for row in rows:
        if row["predicted_class"] in counts:
            counts[row["predicted_class"]] = row["total"]
    return counts


def month_labels(count=6):
    """Return the last `count` months as (YYYY-MM, label) pairs, oldest first."""
    today = date.today().replace(day=1)
    months = []
    year, month = today.year, today.month
    for _ in range(count):
        months.append((f"{year:04d}-{month:02d}", datetime(year, month, 1).strftime("%b %Y")))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(months))


# --------------------------------------------------------------------------
# Public pages
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = normalise_email(request.form.get("email"))
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        if len(name) < 2:
            flash("Enter your full name (at least 2 characters).", "danger")
        elif not is_valid_email(email):
            flash("Enter a valid email address.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
        elif password != confirm:
            flash("The passwords do not match.", "danger")
        else:
            db = database.get_db()
            existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                flash("An account with this email already exists. Please log in.", "warning")
            else:
                db.execute(
                    "INSERT INTO users (name, email, password_hash, is_admin, created_at) VALUES (?, ?, ?, 0, ?)",
                    (
                        name,
                        email,
                        generate_password_hash(password),
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
                db.commit()
                flash("Account created successfully. You can log in now.", "success")
                return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = normalise_email(request.form.get("email"))
        password = request.form.get("password") or ""
        user = database.get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "danger")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            flash("Welcome back, %s!" % user["name"].split()[0], "success")
            return redirect(url_for("admin_dashboard") if user["is_admin"] else url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))


# --------------------------------------------------------------------------
# Classification
# --------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    db = database.get_db()
    row = db.execute(
        "SELECT COUNT(*) AS total, COALESCE(AVG(confidence), 0) AS avg_confidence FROM predictions WHERE user_id = ?",
        (g.user["id"],),
    ).fetchone()
    counts = class_counts("user_id = ?", (g.user["id"],))
    total = row["total"]
    top_class = max(counts, key=counts.get) if total else None
    recyclable = total - counts["organic"]

    recent = db.execute(
        "SELECT * FROM predictions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 5",
        (g.user["id"],),
    ).fetchall()

    return render_template(
        "dashboard.html",
        total=total,
        avg_confidence=round(row["avg_confidence"], 1),
        counts=counts,
        top_class=top_class,
        recyclable=recyclable,
        recent=recent,
    )


@app.route("/classify", methods=["GET", "POST"])
@login_required
def classify():
    if request.method == "POST":
        file = request.files.get("image")
        if file is None or not file.filename:
            flash("Please choose an image file before classifying.", "danger")
            return redirect(url_for("classify"))

        original_name = secure_filename(file.filename)[:120]
        if not allowed_file(file.filename):
            flash("Invalid file type. Use PNG, JPG, JPEG, GIF or WEBP images only.", "danger")
            return redirect(url_for("classify"))

        try:
            image = Image.open(file.stream)
            image.load()
            image = image.convert("RGB")
            if max(image.size) > 2000:
                image.thumbnail((2000, 2000))
        except (UnidentifiedImageError, OSError, ValueError):
            flash("This file is not a valid image. Please try another photo.", "danger")
            return redirect(url_for("classify"))

        filename = uuid.uuid4().hex + ".jpg"
        path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        try:
            image.save(path, "JPEG", quality=90)
        except OSError:
            flash("The image could not be saved. Please try again.", "danger")
            return redirect(url_for("classify"))

        result = predict_image(image, MODEL_BUNDLE)
        db = database.get_db()
        cursor = db.execute(
            """INSERT INTO predictions
               (user_id, image_filename, original_name, predicted_class, confidence,
                is_demo, scores, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                g.user["id"],
                filename,
                original_name,
                result["predicted_class"],
                result["confidence"],
                1 if result["is_demo"] else 0,
                json.dumps(result["scores"]),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        db.commit()
        return redirect(url_for("result", prediction_id=cursor.lastrowid))

    return render_template("classify.html")


@app.route("/result/<int:prediction_id>")
@login_required
def result(prediction_id):
    prediction = database.get_db().execute(
        "SELECT * FROM predictions WHERE id = ?", (prediction_id,)
    ).fetchone()
    if prediction is None:
        abort(404)
    if prediction["user_id"] != g.user["id"] and not g.user["is_admin"]:
        abort(404)

    try:
        scores = json.loads(prediction["scores"])
    except (TypeError, ValueError):
        scores = {}
    ordered_scores = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    label = prediction["predicted_class"]
    suggestion = Config.SUGGESTIONS.get(label, {})
    return render_template(
        "result.html",
        prediction=prediction,
        suggestion=suggestion,
        ordered_scores=ordered_scores,
    )


@app.route("/history")
@login_required
def history():
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = 8
    selected_class = request.args.get("class", "")
    where = "user_id = ?"
    params = [g.user["id"]]
    if selected_class in Config.CLASSES:
        where += " AND predicted_class = ?"
        params.append(selected_class)

    db = database.get_db()
    total = db.execute("SELECT COUNT(*) AS total FROM predictions WHERE " + where, params).fetchone()["total"]
    pages = max(math.ceil(total / per_page), 1)
    page = min(page, pages)
    rows = db.execute(
        "SELECT * FROM predictions WHERE " + where + " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page],
    ).fetchall()

    return render_template(
        "history.html",
        predictions=rows,
        page=page,
        pages=pages,
        total=total,
        selected_class=selected_class,
    )


@app.route("/history/<int:prediction_id>/delete", methods=["POST"])
@login_required
def delete_prediction(prediction_id):
    db = database.get_db()
    prediction = db.execute("SELECT * FROM predictions WHERE id = ?", (prediction_id,)).fetchone()
    if prediction is None:
        abort(404)
    if prediction["user_id"] != g.user["id"] and not g.user["is_admin"]:
        abort(403)

    file_path = os.path.join(app.config["UPLOAD_FOLDER"], prediction["image_filename"])
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except OSError:
        pass
    db.execute("DELETE FROM predictions WHERE id = ?", (prediction_id,))
    db.commit()
    flash("The classification record was deleted.", "success")
    if g.user["is_admin"] and request.form.get("next") == "admin":
        return redirect(url_for("admin_dashboard"))
    return redirect(url_for("history"))


# --------------------------------------------------------------------------
# Analytics
# --------------------------------------------------------------------------
@app.route("/analytics")
@login_required
def analytics():
    db = database.get_db()
    counts = class_counts("user_id = ?", (g.user["id"],))
    total = sum(counts.values())
    row = db.execute(
        "SELECT COALESCE(AVG(confidence), 0) AS avg_confidence, COALESCE(MAX(confidence), 0) AS best_confidence FROM predictions WHERE user_id = ?",
        (g.user["id"],),
    ).fetchone()

    months = month_labels(6)
    trend_rows = db.execute(
        """SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS total
           FROM predictions
           WHERE user_id = ? AND created_at >= ?
           GROUP BY month""",
        (g.user["id"], months[0][0] + "-01"),
    ).fetchall()
    trend_map = {row["month"]: row["total"] for row in trend_rows}
    trend_labels = [label for _, label in months]
    trend_values = [trend_map.get(key, 0) for key, _ in months]

    top_class = max(counts, key=counts.get) if total else None
    return render_template(
        "analytics.html",
        counts=counts,
        total=total,
        avg_confidence=round(row["avg_confidence"], 1),
        best_confidence=round(row["best_confidence"], 1),
        top_class=top_class,
        trend_labels=trend_labels,
        trend_values=trend_values,
    )


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    db = database.get_db()
    totals = db.execute(
        "SELECT COUNT(*) AS predictions, COALESCE(AVG(confidence), 0) AS avg_confidence FROM predictions"
    ).fetchone()
    user_total = db.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
    demo_total = db.execute("SELECT COUNT(*) AS total FROM predictions WHERE is_demo = 1").fetchone()["total"]
    counts = class_counts()
    recent = db.execute(
        """SELECT p.*, u.name AS user_name, u.email AS user_email
           FROM predictions p JOIN users u ON u.id = p.user_id
           ORDER BY p.created_at DESC, p.id DESC LIMIT 8"""
    ).fetchall()
    users = db.execute(
        """SELECT u.*, COUNT(p.id) AS uploads,
                  COALESCE(ROUND(AVG(p.confidence), 1), 0) AS avg_confidence
           FROM users u LEFT JOIN predictions p ON p.user_id = u.id
           GROUP BY u.id ORDER BY u.created_at ASC"""
    ).fetchall()

    return render_template(
        "admin_dashboard.html",
        predictions_total=totals["predictions"],
        avg_confidence=round(totals["avg_confidence"], 1),
        user_total=user_total,
        demo_total=demo_total,
        counts=counts,
        recent=recent,
        users=users,
    )


# --------------------------------------------------------------------------
# Profile
# --------------------------------------------------------------------------
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = database.get_db()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = normalise_email(request.form.get("email"))
        if len(name) < 2:
            flash("Enter your full name (at least 2 characters).", "danger")
        elif not is_valid_email(email):
            flash("Enter a valid email address.", "danger")
        else:
            other = db.execute(
                "SELECT id FROM users WHERE email = ? AND id != ?", (email, g.user["id"])
            ).fetchone()
            if other:
                flash("Another account already uses this email.", "danger")
            else:
                db.execute("UPDATE users SET name = ?, email = ? WHERE id = ?", (name, email, g.user["id"]))
                db.commit()
                flash("Profile updated successfully.", "success")
                return redirect(url_for("profile"))

    stats = db.execute(
        "SELECT COUNT(*) AS total, COALESCE(AVG(confidence), 0) AS avg_confidence FROM predictions WHERE user_id = ?",
        (g.user["id"],),
    ).fetchone()
    return render_template(
        "profile.html",
        stats=stats,
        counts=class_counts("user_id = ?", (g.user["id"],)),
        avg_confidence=round(stats["avg_confidence"], 1),
    )


@app.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    current = request.form.get("current_password") or ""
    new_password = request.form.get("new_password") or ""
    confirm = request.form.get("confirm_password") or ""
    user = database.get_db().execute("SELECT * FROM users WHERE id = ?", (g.user["id"],)).fetchone()

    if not check_password_hash(user["password_hash"], current):
        flash("Your current password is not correct.", "danger")
    elif len(new_password) < 6:
        flash("The new password must be at least 6 characters long.", "danger")
    elif new_password != confirm:
        flash("The new passwords do not match.", "danger")
    else:
        db = database.get_db()
        db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(new_password), g.user["id"]),
        )
        db.commit()
        flash("Password changed successfully.", "success")
    return redirect(url_for("profile"))


# --------------------------------------------------------------------------
# Files and errors
# --------------------------------------------------------------------------
@app.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(413)
def file_too_large(error):
    flash("The image is too large. The maximum size is 5 MB.", "danger")
    return redirect(request.referrer or url_for("classify"))


@app.errorhandler(500)
def server_error(error):
    return render_template("500.html"), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
