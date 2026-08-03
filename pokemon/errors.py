from flask import current_app, render_template, request

def page_not_found(e):
    """Render a friendly 404 page and log the missing request."""
    current_app.logger.info(f"'{e.name}' error ({e.code}) at {request.url}")
    return render_template("errors/404.html"), 404