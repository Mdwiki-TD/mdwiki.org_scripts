"""Admin/Coordinator blueprint package."""

from __future__ import annotations

from ...base import BaseViewsRegistrar
from .admin_jobs_view import AdminJobsRoutesRegistrar
from .admins import AdminView
from .errors_route import CheckErrorsView
from .request_error_logs import CheckErrorLogsView
from .settings import SettingsRoutes
from .toolforge_jobs_view import ToolforgeJobsView
from .users import UsersRoutes

ADMIN_ROUTE_MODULES: list[type[BaseViewsRegistrar]] = [
    AdminJobsRoutesRegistrar,
    AdminView,
    CheckErrorLogsView,
    CheckErrorsView,
    SettingsRoutes,
    ToolforgeJobsView,
    UsersRoutes,
]

__all__ = [
    "ADMIN_ROUTE_MODULES",
]
