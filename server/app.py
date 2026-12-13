"""Flask application factory and WSGI entry point.

@module   server.app
@layer    api
@stability stable

``create_app()`` builds the application: configuration, blueprints (see :mod:`server.api`), error handling
and the
static single-page UI. The module-level ``app`` keeps ``server.app:app`` importable for gunicorn:

    gunicorn -w 1 --threads 8 -t 300 -b 0.0.0.0:$PORT server.app:app

Run exactly **one** worker process: jobs and run locks live in memory (see docs/ARCHITECTURE.md).
"""

from __future__ import annotations

import os

from flask import Flask, jsonify, request, send_from_directory

from . import auth, config, middleware
from .api import register_blueprints
from .api.state import UI_DIR


def create_app() -> Flask:
    """Create and configure the DPR Drishti Flask application.

    Returns:
        A Flask app with every API blueprint, the SPA fallback route and the built-in baseline profile installed.
        Pinned showcase analyses are loaded into the store (idempotent) and the retention policy is applied.
    """
    from .profile import ensure_baseline

    app = Flask(__name__, static_folder=None)
    # One request can carry several large drawing PDFs (two plan-and-profile sets were ~640 MB together).
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
    ensure_baseline()
    auth.install(app)
    middleware.install(app)

    @app.after_request
    def _nocache(r):
        """The UI shell must never be cached stale; API responses keep default caching headers."""
        if not request.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        return r

    @app.errorhandler(FileNotFoundError)
    def _missing(_e):
        """A run or file that does not exist is a 404, not a server error."""
        return jsonify({"error": "That item was not found. It may have been removed.", "code": "not_found"}), 404

    register_blueprints(app)

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def ui(path: str):
        """Serve the built single-page UI; unknown paths fall back to ``index.html`` (hash router)."""
        if path.startswith("api/"):  # an unknown API path must not fall back to the HTML shell
            return jsonify({"error": "Not found.", "code": "not_found"}), 404
        if path and (UI_DIR / path).exists():
            return send_from_directory(UI_DIR, path)
        if (UI_DIR / "index.html").exists():
            return send_from_directory(UI_DIR, "index.html")
        return "UI not built – run ui/build.sh", 404

    try:
        from . import retention, showcase

        showcase.install()
        retention.prune()
    except Exception as e:  # housekeeping must never stop the server from starting
        print("startup housekeeping skipped:", e)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8080)),
        threaded=True,
        use_reloader=os.environ.get("DRISHTI_DEBUG") == "1",  # reloader is a development aid only
    )
