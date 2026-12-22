"""Blueprint for `/fixred/` — single-page redirect fixer, built on MethodView."""

from __future__ import annotations

import logging

from flask import flash, g, render_template, request
from flask.typing import ResponseReturnValue

from ....decorators import oauth_required
from ...base import BaseMethodView, BaseViewsRegistrar
from ..routes_services import fixred_one

logger = logging.getLogger(__name__)


def _normalize_title(raw: str) -> str:
    return (raw or "").replace("_", " ").strip()


class FixRedRoute(BaseMethodView):
    """View to render the redirect-fixer form and to process a submitted title."""

    decorators = [oauth_required]

    VIEW_PATHS = [
        BaseMethodView.url_rule("index", "/"),
        BaseMethodView.url_rule("fixred_post", "/"),
    ]

    def get(self) -> ResponseReturnValue:
        """Render the fix-redirects form for the optional title query argument."""
        title = _normalize_title(request.args.get("title", ""))
        save = 1 if request.args.get("save") == "1" else 0
        return render_template(
            "fixred_one.html",
            title="Fix redirects in page text",
            form_title=title,
            outcome=None,
            save=save,
        )

    def post(self) -> ResponseReturnValue:
        """Rewrite the redirect links on the submitted page and render the result."""
        title = _normalize_title(request.form.get("title", ""))
        save = request.form.get("save") == "1"

        if not title:
            return render_template(
                "fixred_one.html",
                title="Fix redirects in page text",
                form_title="",
                outcome=None,
                save=save,
            )

        user = getattr(g, "_current_user", None)

        try:
            outcome = fixred_one.work_on_title(
                title=title,
                save=save,
                summary="Fix redirects.",
                user=user,
            )
        except Exception as exc:
            logger.exception("work_on_title failed for %s", title)
            flash(f"Error processing {title!r}: {exc!r}", "danger")
            return render_template(
                "fixred_one.html",
                title="Fix redirects in page text",
                form_title=title,
                outcome=None,
                save=save,
            )

        return render_template(
            "fixred_one.html",
            title=f"Fix redirects in page text — {title}",
            form_title=title,
            outcome=outcome,
            save=save,
        )


class FixRedView(BaseViewsRegistrar):
    NAME = "fixred"
    URL_PREFIX = "/fixred"

    view_funcs = [
        FixRedRoute,
    ]


__all__ = [
    "FixRedView",
]
