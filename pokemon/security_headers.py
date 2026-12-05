from flask import current_app


def content_security_policy():
    """Only this site's own scripts, styles and images run on our pages.

    The browser may also talk to Supabase (login), and no other site may
    show our pages in a frame. Built per app so it uses the configured
    Supabase URL.
    """
    supabase = current_app.config["SUPABASE_URL"].rstrip("/")
    return "; ".join([
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        f"connect-src 'self' {supabase}",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])


def add_security_headers(response):
    """after_request hook: add security headers to every response."""
    response.headers.setdefault("Content-Security-Policy", content_security_policy())
    # For older browsers that don't know frame-ancestors.
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response
