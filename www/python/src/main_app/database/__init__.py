from __future__ import annotations

from typing import TYPE_CHECKING

from .db_base import (
    BaseModel,
    db,
    db_session,
    safe_session,
)
from .db_builder import DatabaseBuilder
from .exceptions import DatabaseInitError
from .services import SESSION_VAR, CRUDService

if TYPE_CHECKING:
    Model = BaseModel
else:
    Model = db.Model

__all__ = [
    "SESSION_VAR",
    "CRUDService",
    "DatabaseInitError",
    "DatabaseBuilder",
    "Model",
    "db",
    "db_session",
    "safe_session",
    "BaseModel",
]
