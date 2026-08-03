import secrets

from flask import abort, request, session


def get_csrf_token():
    """Return the current session CSRF token, generating one if needed."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def validate_csrf():
    """Abort the request if the supplied CSRF token is missing or invalid."""
    submitted = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
    if not submitted or not secrets.compare_digest(submitted, get_csrf_token()):
        abort(400, "Invalid CSRF token.")


def inject_csrf_token():
    """Expose the current CSRF token to templates as `csrf_token`."""
    return {"csrf_token": get_csrf_token()}
