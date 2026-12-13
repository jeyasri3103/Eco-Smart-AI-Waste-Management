"""
utils/helpers.py
================
Shared helper functions used across ECO SMART AI.

Sections
--------
1. JSON API responses
2. CSRF protection
3. Authentication / session helpers
4. Validation helpers
5. Image upload helpers
6. Formatting helpers + Jinja registration
7. Pagination and activity logging
"""

import hmac
import re
import secrets
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from flask import abort, current_app, g, jsonify, request, session
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

from database import execute_db, query_db


# ======================================================================
# 1. JSON API responses
# ======================================================================
def api_response(success, message="", data=None, status=200):
    """Return the standard JSON envelope used by every /api/ endpoint."""
    payload = {"success": bool(success), "message": message, "data": data or {}}
    return jsonify(payload), status


# ======================================================================
# 2. CSRF protection
# ======================================================================
def generate_csrf_token():
    """Return the session's CSRF token, creating it on first use."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)
    return session["_csrf_token"]


def csrf_protect():
    """
    before_request hook: reject unsafe requests without a valid CSRF token.
    The token may come from a form field (csrf_token) or the X-CSRFToken header.
    """
    if not current_app.config.get("CSRF_ENABLED", True):
        return None
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRFToken", "")
        expected = session.get("_csrf_token", "")
        valid = bool(expected) and hmac.compare_digest(
            sent.encode("utf-8"), expected.encode("utf-8")
        )
        if not valid:
            if request.path.startswith("/api/") or request.is_json:
                return api_response(False, "Invalid or missing CSRF token.", status=400)
            abort(400, description="Invalid or missing CSRF token. Please refresh the page.")
    return None


# ======================================================================
# 3. Authentication / session helpers
# ======================================================================
def load_logged_in_user():
    """before_request hook: store the current user (or None) in g.user."""
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    user = query_db(
        """SELECT id, full_name, email, role, is_active, created_at, last_login
           FROM users WHERE id = ?""",
        (user_id,),
        one=True,
    )
    if user is None or not user["is_active"]:
        session.clear()  # deleted or deactivated account -> force logout
    else:
        g.user = user


def login_user(user):
    """Start a fresh session for a user row and record the login time."""
    session.clear()  # prevents session fixation
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session.permanent = True
    generate_csrf_token()
    execute_db(
        "UPDATE users SET last_login = datetime('now', 'localtime') WHERE id = ?",
        (user["id"],),
    )


def logout_user():
    """Clear the session completely."""
    session.clear()


# ======================================================================
# 4. Validation helpers
# ======================================================================
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def validate_email(email):
    """Return True if the email looks valid."""
    return bool(email) and len(email) <= 120 and bool(EMAIL_PATTERN.match(email))


def validate_password(password):
    """Return an error message if the password is weak, otherwise None."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


def validate_registration(full_name, email, password, confirm_password):
    """Validate registration input. Returns a list of error messages (empty = valid)."""
    errors = []
    if len(full_name.strip()) < 2:
        errors.append("Please enter your full name (at least 2 characters).")
    if not validate_email(email.strip()):
        errors.append("Please enter a valid email address.")
    password_error = validate_password(password)
    if password_error:
        errors.append(password_error)
    if password != confirm_password:
        errors.append("Passwords do not match.")
    return errors


def clean_text(value, max_length=500):
    """Trim whitespace and limit length of free-text input."""
    return (value or "").strip()[:max_length]


# ======================================================================
# 5. Image upload helpers
# ======================================================================
def allowed_file(filename):
    """Check the file extension against Config.ALLOWED_EXTENSIONS."""
    if not filename or "." not in filename:
        return False
    extension = filename.rsplit(".", 1)[1].lower()
    return extension in current_app.config["ALLOWED_EXTENSIONS"]


def save_uploaded_image(file_storage):
    """
    Validate and save an uploaded image into static/uploads.

    Returns a dict:
        {"stored_filename": str, "original_filename": str, "path": Path}
    Raises ValueError with a user-friendly message on any problem.
    """
    if file_storage is None or not file_storage.filename:
        raise ValueError("No image selected. Please choose a file.")
    if not allowed_file(file_storage.filename):
        allowed = ", ".join(sorted(current_app.config["ALLOWED_EXTENSIONS"]))
        raise ValueError(f"Unsupported file type. Allowed types: {allowed}.")

    extension = file_storage.filename.rsplit(".", 1)[1].lower()
    original_name = secure_filename(file_storage.filename) or f"upload.{extension}"
    stored_name = f"{uuid.uuid4().hex}.{extension}"  # unguessable, no collisions

    upload_folder = Path(current_app.config["UPLOAD_FOLDER"])
    upload_folder.mkdir(parents=True, exist_ok=True)
    save_path = upload_folder / stored_name
    file_storage.save(save_path)

    # Confirm the file really is an image (not a renamed script, etc.)
    try:
        with Image.open(save_path) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        save_path.unlink(missing_ok=True)
        raise ValueError("The file is not a valid image or is corrupted.")

    return {
        "stored_filename": stored_name,
        "original_filename": original_name,
        "path": save_path,
    }


def delete_upload(stored_filename):
    """Delete a stored upload file. Silent if it does not exist."""
    if not stored_filename:
        return
    # Path(...).name blocks any attempt to escape the upload folder
    target = Path(current_app.config["UPLOAD_FOLDER"]) / Path(stored_filename).name
    try:
        target.unlink(missing_ok=True)
    except OSError:
        current_app.logger.warning("Could not delete upload: %s", target)


# ======================================================================
# 6. Formatting helpers + Jinja registration
# ======================================================================
def _parse_datetime(value):
    """Convert a SQLite timestamp string (or datetime) to a datetime object."""
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    return None


def format_datetime(value, fmt="%d %b %Y, %I:%M %p"):
    """Format a timestamp for display, e.g. '09 Dec 2026, 04:30 PM'."""
    parsed = _parse_datetime(value)
    return parsed.strftime(fmt) if parsed else "-"


def time_ago(value):
    """Return a friendly relative time such as '5 minutes ago'."""
    parsed = _parse_datetime(value)
    if not parsed:
        return ""
    seconds = max(int((datetime.now() - parsed).total_seconds()), 0)
    if seconds < 60:
        return "just now"
    for unit_seconds, name in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= unit_seconds:
            count = seconds // unit_seconds
            return f"{count} {name}{'s' if count != 1 else ''} ago"
    return "just now"


def percent(value, digits=1):
    """Format a 0..1 probability as a percentage string; None becomes a dash."""
    if value is None:
        return "-"
    return f"{float(value) * 100:.{digits}f}%"


def confidence_level(value):
    """
    Classify a 0..1 confidence value.
    Returns {"label": str, "css": bootstrap-colour-name}.
    """
    if value is None:
        return {"label": "N/A", "css": "secondary"}
    high = current_app.config.get("HIGH_CONFIDENCE", 0.85)
    low = current_app.config.get("LOW_CONFIDENCE", 0.60)
    if value >= high:
        return {"label": "High", "css": "success"}
    if value >= low:
        return {"label": "Medium", "css": "warning"}
    return {"label": "Low", "css": "danger"}


def register_template_helpers(app):
    """Register Jinja filters and global template variables on the app."""
    app.jinja_env.filters["datetime_fmt"] = format_datetime
    app.jinja_env.filters["time_ago"] = time_ago
    app.jinja_env.filters["percent"] = percent

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": generate_csrf_token,      # use {{ csrf_token() }}
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "current_year": datetime.now().year,
            "confidence_level": confidence_level,
        }


# ======================================================================
# 7. Pagination and activity logging
# ======================================================================
def paginate(total_items, page, per_page=None):
    """
    Compute pagination values for a list page.
    Returns {"page", "per_page", "total", "pages", "offset", "has_prev", "has_next"}.
    """
    per_page = per_page or current_app.config["ITEMS_PER_PAGE"]
    pages = max((total_items + per_page - 1) // per_page, 1)
    page = min(max(int(page or 1), 1), pages)
    return {
        "page": page,
        "per_page": per_page,
        "total": total_items,
        "pages": pages,
        "offset": (page - 1) * per_page,
        "has_prev": page > 1,
        "has_next": page < pages,
    }


def log_activity(action, details="", user_id=None):
    """Write an audit-trail entry. Never raises: logging must not break a request."""
    if user_id is None:
        user_id = session.get("user_id")
    try:
        execute_db(
            """INSERT INTO activity_logs (user_id, action, details, ip_address)
               VALUES (?, ?, ?, ?)""",
            (user_id, action, details, request.remote_addr),
        )
    except sqlite3.Error:
        current_app.logger.exception("Failed to write activity log: %s", action)