"""Public Blueprints"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, Flask

from ...jobs_workers.workers_lists import jobs_data_public
from ...templates_markups import NavigationBar
from ...templates_markups.navbar_list import main_nav_list
from ..objects import RouteModule
from .newupdater.route import NewUpdaterRoutes
from .shared_jobs_registrar import SharedJobRoutesRegistrar
from .views import (
    AuthView,
    FixRedView,
    MainView,
    ProfileView,
)

PUBLIC_ROUTE_MODULES: list[RouteModule] = [
    RouteModule(route_cls=MainView, name=MainView.NAME, url_prefix=MainView.URL_PREFIX),
    RouteModule(route_cls=AuthView, name=AuthView.NAME, url_prefix=AuthView.URL_PREFIX),
    RouteModule(route_cls=ProfileView, name=ProfileView.NAME, url_prefix=ProfileView.URL_PREFIX),
    RouteModule(FixRedView, "fixred", "/fixred"),
    RouteModule(NewUpdaterRoutes, "newupdater", "/newupdater"),
    RouteModule(
        route_cls=SharedJobRoutesRegistrar,
        name="public_jobs",
        url_prefix="/jobs",
        extra_kwargs={
            "jobs_data_infos": jobs_data_public,
            "bp_name": "public_jobs",
            "register_all_jobs_list": True,
        },
    ),
]


class PublicRouteRegister:
    """Registers all route blueprints on a Flask app."""

    @staticmethod
    def inject_navbar() -> dict[str, Any]:
        main_navbar = NavigationBar(main_nav_list)

        return {
            "main_navbar": main_navbar,
        }

    @classmethod
    def register(cls, app: Flask) -> None:
        app.context_processor(cls.inject_navbar)

        for module in PUBLIC_ROUTE_MODULES:
            bp = Blueprint(module.name, __name__, url_prefix=module.url_prefix)

            instance = module.route_cls()
            instance.register(bp, **module.extra_kwargs)

            app.register_blueprint(bp)


__all__ = [
    "PublicRouteRegister",
]
