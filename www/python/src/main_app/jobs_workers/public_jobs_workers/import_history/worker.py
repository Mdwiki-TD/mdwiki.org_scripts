"""
Worker module for import_history.

Migrated from src/main_app/jobs/workers/import_history.py.
Imports revision history from English Wikipedia to mdwiki.
"""

from __future__ import annotations

import logging

from ....clients.api_services import MediaWikiQueryService, MwClientPage
from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from .objects import ImportHistoryWorkerObject, ImportUpdaterOutcome

logger = logging.getLogger(__name__)


class ImportHistoryWorker(BaseObjectsJobWorker[ImportHistoryWorkerObject]):
    """Import revision history from enwiki to mdwiki."""

    JOB_TYPE = "import_history"

    def __init__(
        self,
        data: JobsRunner,
        session: SESSION_VAR | None = None,
    ) -> None:
        super().__init__(data, session=session)

    # ------------------------------------------------------------------
    # BaseObjectsJobWorker hooks
    # ------------------------------------------------------------------

    def create_result(self) -> ImportHistoryWorkerObject:
        """Create and return the specific result object instance."""
        return ImportHistoryWorkerObject()

    def process(self) -> ImportHistoryWorkerObject:
        if not self._check_site():
            return self.result

        titles_raw = self.args.get("titles", [])
        from_lang = self.args.get("from_lang", "en")
        self.result.from_lang = from_lang

        if isinstance(titles_raw, str):
            titles = [t.strip() for t in titles_raw.splitlines() if t.strip()]
        else:
            titles = [t.replace("_", " ").strip() for t in titles_raw if t and t.strip()]

        total = len(titles)
        self.result.summary.total = total
        per_item = self.get_priority(total) if total else 1

        logger.info(f"Job {self.job_id}: Importing history for {total} titles")

        for i, title in enumerate(titles, start=1):
            if self.is_cancelled():
                break

            info = ImportUpdaterOutcome(title=title)
            self._process_one(info)

            self.update_status(info)

            # Check DB if the job cancelled every N successful edits
            if info.status in ("imported", "imported_fallback") and self.check_cancel_db_periodic():
                break

            if i == 1 or i % per_item == 0:
                self.save_progress()

        if self.result.status in ("pending", "running"):
            self.result.status = "completed"

        return self.result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _process_one(self, info: ImportUpdaterOutcome) -> ImportUpdaterOutcome:
        title = info.title

        page = MwClientPage(title, self.site)
        if not page.exists():
            logger.info(f"Job {self.job_id}: {title!r}: missing!")
            info.status = "missing"
            return info

        text = page.get_text()
        if not text or not text.strip():
            info.status = "skipped"
            info.msg = "Page is empty"
            return info

        service = MediaWikiQueryService(site=self.site)
        result = service.import_page_from_wiki(title, family="wikipedia")
        if result.get("error"):
            logger.warning(f"Job {self.job_id}: import_page failed for {title}: {result['error']}")
            info.status = "failed"
            info.msg = result["error"]
            return info

        import_result = result.get("import")
        if not import_result or not isinstance(import_result, list):
            logger.warning(f"Job {self.job_id}: import_page returned invalid result for {title}: {result}")
            info.status = "failed"
            info.msg = "Invalid import result"
            return info

        revisions = import_result[0].get("revisions", 0)

        if not revisions:
            logger.info(f"Job {self.job_id}: {title!r}: import returned 0 revisions")
            info.status = "failed"
            info.msg = "Import returned 0 revisions"
            return info

        logger.info(f"Job {self.job_id}: {title!r}: imported {revisions} revision(s)")

        # Re-save the original body so the page content matches what the operator
        # saw before the import.
        try:
            saved = page.edit(text, "")
        except Exception as e:
            logger.warning(f"Job {self.job_id}: {title!r}: failed to save original body: {e}")
            info.status = "failed"
            info.msg = f"Failed to save original body: {e}"
            return info

        if saved.success:
            info.status = "imported"
            info.newrevid = saved.newrevid
            return info

        # if self.site is None: raise ValueError("site is None")

        username = "Mr._Ibrahem"
        if self.site and self.site.username:
            username = self.site.username

        fallback_title = f"User:{username}/{title}"
        logger.info(f"Job {self.job_id}: {title!r}: top-level save failed; writing to {fallback_title!r}")

        fallback_page = MwClientPage(fallback_title, self.site)

        fallback_result = fallback_page.edit(
            text=text,
            summary="Returns the article text after importing the history",
        )

        if fallback_result.success:
            info.status = "imported_fallback"
            info.newrevid = fallback_result.newrevid
            return info

        logger.warning(f"Job {self.job_id}: fallback save failed too for {fallback_title}")

        info.status = "failed"
        info.msg = fallback_result.error or "Unknown error"
        return info

    def update_status(self, info: ImportUpdaterOutcome) -> None:
        self.result.summary.processed += 1
        if info.status in ["pending", "running"]:
            info.status = "completed"

        if info.status == "imported":
            self.result.pages_imported.append(info)

        elif info.status == "imported_fallback":
            self.result.pages_imported_fallback.append(info)

        elif info.status == "missing":
            self.result.pages_missing.append(info)

        elif info.status == "failed":
            self.result.pages_failed.append(info)
        else:
            self.result.pages_processed.append(info)


__all__ = [
    "ImportHistoryWorker",
]
