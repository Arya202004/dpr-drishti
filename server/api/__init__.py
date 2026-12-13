"""HTTP API layer: Flask blueprints, one per concern.

@module   server.api
@layer    api
@stability stable

Each module defines a ``bp`` blueprint registered without a URL prefix, so every route keeps the exact
path the
UI already calls. :func:`register_blueprints` attaches them all to an application created by
:func:`server.app.create_app`.
"""

from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Register every API blueprint on ``app`` (order is irrelevant: paths are disjoint)."""
    from . import (
        alignment,
        approval,
        corridor,
        demo,
        desks,
        exports,
        history,
        insights,
        library,
        officers,
        profiles,
        reports,
        runs,
        reviews,
        structures,
        submissions,
        support,
        system,
        verify,
    )

    for mod in (
        system,
        profiles,
        officers,
        verify,
        demo,
        desks,
        exports,
        runs,
        reviews,
        support,
        reports,
        library,
        approval,
        history,
        insights,
        alignment,
        structures,
        submissions,
        corridor,
    ):
        app.register_blueprint(mod.bp)
