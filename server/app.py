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

import logging
import os

from flask import Flask, jsonify, request, send_from_directory

from . import auth, config, middleware, public, shell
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
        """The UI shell must never be cached stale; API responses and the public pages keep the headers they set."""
        if not request.path.startswith("/api/") and "Cache-Control" not in r.headers:
            r.headers["Cache-Control"] = "no-store"
        return r

    @app.errorhandler(FileNotFoundError)
    def _missing(_e):
        """A run or file that does not exist is a 404, not a server error."""
        return jsonify({"error": "That item was not found. It may have been removed.", "code": "not_found"}), 404

    register_blueprints(app)
    app.register_blueprint(public.bp)

    @app.errorhandler(404)
    def _not_found(_e):
        """A real 404: JSON for ``/api``, a small page with ways back for everything else."""
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found.", "code": "not_found"}), 404
        return shell.not_found_page(), 404

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def ui(path: str):
        """Serve the built single-page UI: built files as they are, the known app routes as the (titled) shell, 404 otherwise."""
        if path.startswith("api/"):  # an unknown API path must not fall back to the HTML shell
            return jsonify({"error": "Not found.", "code": "not_found"}), 404
        if path and (UI_DIR / path).is_file():
            return send_from_directory(UI_DIR, path)
        if not (UI_DIR / "index.html").exists():
            return "UI not built - run ui/build.sh", 404
        if not shell.is_app_route("/" + path):
            return shell.not_found_page(), 404
        return shell.render("/" + path)

    try:
        from . import retention, showcase

        showcase.install()
        retention.prune()
        import multiprocessing
        import sys

        # prepare the cited spreadsheet views once, in the server process only (not in pool workers or under tests)
        if multiprocessing.current_process().name == "MainProcess" and "pytest" not in sys.modules:
            showcase.warm_sources()
    except Exception as e:  # housekeeping must never stop the server from starting
        logging.getLogger(__name__).warning("startup housekeeping skipped: %s", e)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),  # all interfaces only when asked (HOST=0.0.0.0, as the container does)
        port=int(os.environ.get("PORT", 8080)),
        threaded=True,
        use_reloader=os.environ.get("DRISHTI_DEBUG") == "1",  # reloader is a development aid only
    )
