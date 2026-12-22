"""Public Blueprints"""

from __future__ import annotations

from typing import Any

from flask import Flask

from ...jobs_workers.workers_lists import jobs_data_public
from ...templates_markups import NavigationBar
from ...templates_markups.navbar_list import main_nav_list
from ..base import RegistrarRouteModule
from .newupdater.route import NewUpdaterRoutes
from .shared_jobs_registrar import SharedJobRoutesRegistrar
from .views import (
    AuthView,
    FixRedView,
    MainView,
    ProfileView,
)


class PublicJobsRoutesRegistrar(SharedJobRoutesRegistrar):
    NAME = "public_jobs"
    URL_PREFIX = "/jobs"

    register_extra_kwargs = {
        "jobs_data_infos": jobs_data_public,
        "bp_name": "public_jobs",
        "register_all_jobs_list": True,
    }


PUBLIC_ROUTE_MODULES: list[RegistrarRouteModule] = [
    RegistrarRouteModule.from_class(MainView),
    RegistrarRouteModule.from_class(AuthView),
    RegistrarRouteModule.from_class(ProfileView),
    RegistrarRouteModule.from_class(FixRedView),
    RegistrarRouteModule.from_class(NewUpdaterRoutes),
    RegistrarRouteModule.from_class(PublicJobsRoutesRegistrar),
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
            app.register_blueprint(module.create_bp())


__all__ = [
    "PublicRouteRegister",
]
