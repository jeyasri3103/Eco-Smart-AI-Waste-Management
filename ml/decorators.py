"""
utils/decorators.py
===================
Access-control decorators for ECO SMART AI routes.

Usage in a route file:
    from utils.decorators import login_required, admin_required, anonymous_only

    @bp.route("/dashboard")
    @login_required
    def dashboard_page(): ...

    @bp.route("/admin")
    @admin_required
    def admin_home(): ...

They rely on g.user, which utils.helpers.load_logged_in_user() fills on
every request from the DATABASE (not from the cookie), so a demoted or
deactivated user loses access immediately.

Browser requests are redirected with a flash message.
Requests to /api/... or sending JSON receive a JSON error instead.
"""

from functools import wraps
from urllib.parse import urlparse

from flask import flash, g, redirect, request, url_for

from utils.helpers import api_response


def wants_json():
    """True when the caller expects JSON rather than an HTML page."""
    return (
        request.path.startswith("/api/")
        or request.is_json
        or request.accept_mimetypes.best == "application/json"
    )


def safe_next_url(target, fallback_endpoint="dashboard.dashboard_page"):
    """
    Return `target` only if it is a safe, local path (blocks open redirects
    such as ?next=https://evil.example). Otherwise return the fallback URL.
    """
    fallback = url_for(fallback_endpoint)
    if not target:
        return fallback
    parsed = urlparse(target)
    if (parsed.scheme or parsed.netloc or not target.startswith("/")
            or target.startswith("//") or "\\" in target):
        return fallback
    return target


def login_required(view):
    """Allow only logged-in users."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            if wants_json():
                return api_response(False, "Please log in to continue.", status=401)
            flash("Please log in to continue.", "warning")
            if request.method == "GET":
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    """Allow only users whose role is in `roles` (also requires login)."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] not in roles:
                if wants_json():
                    return api_response(False, "You do not have permission to do that.",
                                        status=403)
                flash("You do not have permission to access that page.", "danger")
                return redirect(url_for("dashboard.dashboard_page"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


# Convenience decorator for the admin area
admin_required = role_required("admin")


def anonymous_only(view):
    """Pages such as login/register: logged-in users are sent to the dashboard."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is not None:
            return redirect(url_for("dashboard.dashboard_page"))
        return view(*args, **kwargs)
    return wrapped