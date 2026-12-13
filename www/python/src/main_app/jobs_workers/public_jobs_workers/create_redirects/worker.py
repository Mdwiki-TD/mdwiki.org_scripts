"""
Worker module for create_redirects.

Migrated from src/main_app/jobs/workers/create_redirects.py.
Copies redirects from English Wikipedia to mdwiki.
"""

from __future__ import annotations

import logging

from ....clients.api_services import MediaWikiQueryService, MwClientPage
from ....clients.api_services.enwiki_api import EnwikiApi
from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from .objects import CreateRedirectsWorkerObject, OneTitleInfo

logger = logging.getLogger(__name__)

_FORBIDDEN_PREFIXES: tuple[str, ...] = (
    "category:",
    "file:",
    "template:",
    "user:",
    "wikipedia:",
)


def _valid_title(title: str) -> bool:
    """True iff this title should be copied as a redirect on mdwiki."""
    lower = title.lower().strip()
    if "(disambiguation)" in lower:
        return False
    return not any(lower.startswith(p) for p in _FORBIDDEN_PREFIXES)


class CreateRedirectsWorker(BaseObjectsJobWorker[CreateRedirectsWorkerObject]):
    """Copy redirects from enwiki to mdwiki."""

    JOB_TYPE = "create_redirects"

    def __init__(
        self,
        data: JobsRunner,
        session: SESSION_VAR | None = None,
        enwiki_api: EnwikiApi | None = None,
    ) -> None:
        super().__init__(data, session=session)
        self.enwiki_api = enwiki_api or EnwikiApi()

    # ------------------------------------------------------------------
    # BaseObjectsJobWorker hooks
    # ------------------------------------------------------------------

    def create_result(self) -> CreateRedirectsWorkerObject:
        """Create and return the specific result object instance."""
        return CreateRedirectsWorkerObject()

    def process(self) -> CreateRedirectsWorkerObject:
        if not self._check_site():
            return self.result

        titles = self._resolve_titles()

        total = len(titles)
        self.result.summary.total = total

        per_item = self.get_priority(total) if total else 1

        logger.info(f"Job {self.job_id}: Processing {total} titles")

        for i, title in enumerate(titles, start=1):
            if self.is_cancelled():
                break

            info = OneTitleInfo(title=title)

            self._process_one(info)
            self.update_status(info)

            if i == 1 or i % per_item == 0:
                self.save_progress()

        if self.result.status in ("pending", "running"):
            self.result.status = "completed"

        return self.result

    def _resolve_titles(self) -> list[str]:
        titles_raw = self.args.get("titles", [])

        if isinstance(titles_raw, str):
            return [t.strip() for t in titles_raw.splitlines() if t.strip()]

        return [t.replace("_", " ").strip() for t in titles_raw if t and t.strip()]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _process_one(self, info: OneTitleInfo) -> OneTitleInfo:
        title = info.title

        page = MwClientPage(title, self.site)

        if not page.exists():
            logger.info(f"Job {self.job_id}: {title!r}: missing!")
            info.msg = "target page missing"
            info.status = "skipped"
            info.counts.target_missing = 1
            return info

        redirect_titles = self.enwiki_api.get_redirects_for(title)
        if not redirect_titles:
            info.msg = "no redirects on enwiki"
            logger.info(f"Job {self.job_id}: {title!r}: no redirects on enwiki")
            info.status = "skipped"
            return info

        service = MediaWikiQueryService(site=self.site)

        try:
            existing = service.is_pages_exists(redirect_titles)
        except Exception as e:
            info.counts.errors += 1
            info.msg = f"error checking redirects: {e}"
            logger.error(f"Job {self.job_id}: {title!r}: error checking redirects: {e}")
            info.status = "failed"
            return info

        redirect_text = f"#redirect [[{title}]]"
        summary = f"Redirected page to [[{title}]]"

        for r_title, r_exists in existing.items():
            if r_exists:
                info.counts.already_exists += 1
                continue

            if not _valid_title(r_title):
                info.counts.skipped += 1
                continue

            r_page = MwClientPage(r_title, self.site)

            result = r_page.create(redirect_text, summary)

            if result.success:
                info.counts.created += 1
                logger.info(f"Job {self.job_id}: created {r_title!r} -> {title!r}")
            else:
                info.counts.errors += 1
                logger.warning(f"Job {self.job_id}: create redirect failed: {r_title} -> {title}: {result}")

        info.status = "completed"

        if info.counts.created:
            info.status = "success"

        info.msg = f"created={info.counts.created} exists={info.counts.already_exists}"

        return info

    def update_status(self, info: OneTitleInfo) -> None:
        self.result.summary.processed += 1
        if info.status in ["pending", "running"]:
            info.status = "completed"

        if info.status == "success":
            self.result.pages_created.append(info)

        elif info.status == "skipped":
            self.result.pages_skipped.append(info)

        elif info.status == "failed":
            self.result.pages_failed.append(info)
        else:
            self.result.pages_processed.append(info)

        self.result.summary.update_from_counts(info.counts)


__all__ = [
    "CreateRedirectsWorker",
]
