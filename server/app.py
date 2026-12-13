"""Flask application factory and WSGI entry point.

@module   server.app
@layer    api
@stability stable

``create_app()`` builds the application: configuration, blueprints (see :mod:`server.api`), error handling
and the
static single-page UI. The module-level ``app`` keeps ``server.app:app`` importable for gunicorn:

    gunicorn -c deploy/gunicorn.conf.py -w 1 --threads 8 -t 300 -b 0.0.0.0:$PORT server.app:app

Run exactly **one** worker process: jobs and run locks live in memory (see docs/ARCHITECTURE.md).
"""

from __future__ import annotations

import logging
import os

from flask import Flask, jsonify, request

from . import auth, config, httpcache, middleware, public, shell, staticfiles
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
        """Anything that sets no cache policy of its own is not stored; API responses, built files, the shell and the public pages set theirs."""
        if not request.path.startswith("/api/") and "Cache-Control" not in r.headers:
            r.headers["Cache-Control"] = "no-store"
        return r

    app.after_request(httpcache.compress)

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
        """Serve the built single-page UI: built files with long caching and compression (:mod:`server.staticfiles`), the known app routes as the (titled) shell, 404 otherwise."""
        if path.startswith("api/"):  # an unknown API path must not fall back to the HTML shell
            return jsonify({"error": "Not found.", "code": "not_found"}), 404
        if path:
            built = staticfiles.serve(path)
            if built is not None:
                return built
        if not (UI_DIR / "index.html").exists():
            return "UI not built - run ui/build.sh", 404
        if not shell.is_app_route("/" + path):
            return shell.not_found_page(), 404
        return staticfiles.html(shell.render("/" + path))

    try:
        from . import retention, showcase

        showcase.install()
        retention.prune()
        # NB: nothing is spawned here. Importing the application must have no side effects beyond its own store: the
        # background preparation starts from an explicit hook (server.prepare.start_at_boot: deploy/gunicorn.conf.py, python -m server.app).
    except Exception as e:  # housekeeping must never stop the server from starting
        logging.getLogger(__name__).warning("startup housekeeping skipped: %s", e)
    return app


app = create_app()

if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":  # not again in the reloader's child
        from . import prepare

        prepare.start_at_boot()
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),  # all interfaces only when asked (HOST=0.0.0.0, as the container does)
        port=int(os.environ.get("PORT", 8080)),
        threaded=True,
        use_reloader=os.environ.get("DRISHTI_DEBUG") == "1",  # reloader is a development aid only
    )
