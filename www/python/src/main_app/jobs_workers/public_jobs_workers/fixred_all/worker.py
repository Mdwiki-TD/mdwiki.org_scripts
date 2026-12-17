"""
Worker module for fixred_all.

Migrated from src/main_app/jobs/workers/fixred_all.py.
"""

from __future__ import annotations

import logging

from ....app_services.fixref_shared.fixred_worker import FixRedirectWorker
from ....app_services.fixref_shared.objects import RunState
from ....clients.api_services import MwClientPage
from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from ....jobs.shared_objects import SharedworkerObject, UpdaterOutcome

logger = logging.getLogger(__name__)


class FixRedAllWorker(BaseObjectsJobWorker[SharedworkerObject]):
    """Fix redirect links in all mdwiki pages."""

    JOB_TYPE = "fixred_all"

    def __init__(
        self,
        data: JobsRunner,
        session: SESSION_VAR | None = None,
    ) -> None:
        super().__init__(data, session=session)

    # ------------------------------------------------------------------
    # BaseObjectsJobWorker hooks
    # ------------------------------------------------------------------

    def create_result(self) -> SharedworkerObject:
        """Create and return the specific result object instance."""
        return SharedworkerObject()

    def process(self) -> SharedworkerObject:
        if not self._check_site():
            return self.result

        state = RunState()
        titles = list(
            self.site.allpages(  # type: ignore
                start="!",
                namespace="0",
                filterredir="nonredirects",
                dir="ascending",
                generator=True,
            )
        )

        total = len(titles)
        self.result.summary.total = total
        per_item = self.get_priority(total) if total else 1

        logger.info(f"Job {self.job_id}: Processing {total} pages")

        for i, page in enumerate(titles, start=1):
            logger.debug(f"i: {i}/{total}, page: {page}.")
            if self.is_cancelled():
                break

            title = page.name if hasattr(page, "name") else str(page)

            info = UpdaterOutcome(title=title)
            self._process_one(info, state)

            self.result.update_status(info)

            if info.status == "updated" and self.check_cancel_db_periodic():
                break

            if i == 1 or i % per_item == 0:
                self.save_progress()

        if self.result.status in ("pending", "running"):
            self.result.status = "completed"

        return self.result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _process_one(self, info: UpdaterOutcome, state: RunState) -> UpdaterOutcome:
        title = info.title
        if not self.site:
            info.status = "failed"
            info.msg = "Site is not available"
            return info

        page = MwClientPage(title, self.site)
        if not page.exists():
            logger.info(f"Job {self.job_id}: {title!r}: missing!")
            info.status = "missing"
            info.msg = "Page is missing"
            return info

        text = page.get_text()
        if not text or not text.strip():
            info.status = "skipped"
            info.msg = "Page is empty"
            return info

        new_text, summary = self._make_new_text(title, state, text)

        if new_text == text:
            info.status = "skipped"
            info.msg = "No changes"
            return info

        try:
            result = page.edit(new_text, summary)
        except Exception as e:
            info.status = "failed"
            info.msg = str(e)
            return info

        if result.success:
            info.status = "updated"
            info.newrevid = result.newrevid
            return info

        info.status = "failed"
        info.msg = result.error or "Unknown error"
        return info

    def _make_new_text(self, title: str, state: RunState, text: str) -> tuple[str, str]:
        redirect_fixer = FixRedirectWorker(self.site)  # pyright: ignore[reportArgumentType]
        new_text = redirect_fixer.work_on_text(title, text, state)
        summary = "Fix redirects"
        return new_text, summary


__all__ = [
    "FixRedAllWorker",
]
