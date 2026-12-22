"""
Defines the main routes for the application, such as the homepage.
"""

from __future__ import annotations

from ...base import BaseViewsRegistrar
from ..newupdater.route import NewUpdaterRoutes
from .auth_route import AuthView
from .fixred import FixRedView
from .main_view import MainView
from .profile_view import ProfileView
from .public_jobs_view import PublicJobsRoutesRegistrar

PUBLIC_ROUTE_MODULES: list[type[BaseViewsRegistrar]] = [
    MainView,
    AuthView,
    ProfileView,
    FixRedView,
    NewUpdaterRoutes,
    PublicJobsRoutesRegistrar,
]


__all__ = [
    "PUBLIC_ROUTE_MODULES",
]
