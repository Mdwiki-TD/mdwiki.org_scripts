"""
Worker module for Add unlinkedwikibase.

(TODO: import logic from https://github.com/Mdwiki-TD/mdwiki-python-files/blob/main/src/md_core/unlinked_wb/bot.py)
"""

from __future__ import annotations

import logging

from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from ....jobs.shared_objects import SharedworkerObject

logger = logging.getLogger(__name__)


class AddUnlinkedWikibaseWorker(BaseObjectsJobWorker[SharedworkerObject]):
    """Add unlinkedwikibase tag to pages."""

    JOB_TYPE = "add_unlinkedwikibase"

    def __init__(
        self,
        data: JobsRunner,
        session: SESSION_VAR | None = None,
    ) -> None:
        super().__init__(data, session=session)

    def create_result(self) -> SharedworkerObject:
        """Create and return the specific result object instance."""
        return SharedworkerObject()

    def process(self) -> SharedworkerObject:
        """
        Placeholder process method.
        """
        logger.info(f"Job {self.job_id}: Placeholder for Add unlinkedwikibase processing")

        # In a real scenario, we might scan all pages.
        # For placeholder, we'll just do nothing.

        if self.result.status in ("pending", "running"):
            self.result.status = "completed"

        return self.result


__all__ = [
    "AddUnlinkedWikibaseWorker",
]
