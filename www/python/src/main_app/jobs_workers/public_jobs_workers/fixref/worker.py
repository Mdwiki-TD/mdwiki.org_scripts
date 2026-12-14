"""
Worker module for fixref.

Migrated from src/main_app/jobs/workers/fixref.py.
Normalizes cite-template formatting on mdwiki pages.
"""

from __future__ import annotations

import logging
from datetime import datetime

from ....app_services.fixref_shared.fixref_text_new import FixRefTextService
from ....clients.api_services import CategoryMembersService, MwClientPage
from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from ....jobs.shared_objects import SharedworkerObject, UpdaterOutcome

logger = logging.getLogger(__name__)

MAX_PAGES_FIXREF = 20000


class FixRefWorker(BaseObjectsJobWorker[SharedworkerObject]):
    """Normalize references on mdwiki pages."""

    JOB_TYPE = "fixref"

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

        titles_raw = self.args.get("titles") or self.args.get("titlelist")
        category = self.args.get("category") or self.args.get("cat")
        number = self.args.get("number")

        self.save_progress()

        pages: list[str] = []

        if titles_raw:
            pages = self._resolve_targets(titles_raw)
        elif category:
            pages = self._resolve_targets_category(category)
        elif number:
            pages = self._resolve_targets_number(number)

        if not pages:
            self.result.status = "failed"
            self.result.error = "Provide at least one of: titles, category, number."
            self.result.failed_at = datetime.now().isoformat()
            return self.result

        total = len(pages)
        self.result.summary.total = total
        per_item = self.get_priority(total) if total else 1

        logger.info(f"Job {self.job_id}: Processing {total} pages")

        for i, title in enumerate(pages, start=1):
            logger.debug(f"i: {i}/{total}, page: {title}.")
            if self.is_cancelled():
                break

            info = UpdaterOutcome(title=title)
            self._process_one(info)

            self.result.update_status(info)

            # Check DB if the job cancelled every N successful edits
            if info.status == "updated" and self.check_cancel_db_periodic():
                break

            if i == 1 or i % per_item == 0:
                self.save_progress()

        if self.result.status in ("pending", "running"):
            self.result.status = "completed"

        return self.result

    def _resolve_targets_category(self, category) -> list:
        cat = category.strip()
        if not cat.lower().startswith("category:"):
            cat = f"Category:{cat}"

        service = CategoryMembersService(self.site)
        members = service.get_category_members(
            category_title=cat,
            limit=500,
        )

        return [m for m in members if not m.startswith("Category:")][:MAX_PAGES_FIXREF]

    def _resolve_targets_number(self, number: int) -> list[str]:

        if self.site is None:
            raise ValueError("site is None")

        try:
            capped = min(int(number), MAX_PAGES_FIXREF)
        except ValueError:
            capped = MAX_PAGES_FIXREF

        titles = list(
            self.site.allpages(
                start="!",
                namespace="0",
                filterredir="nonredirects",
                dir="ascending",
                generator=True,
                limit=capped,
            )
        )
        return [p.name for p in titles]

    def _resolve_targets(
        self,
        titles: str | list[str] | None,
    ) -> list[str]:
        """Resolve which pages to process given the input options."""
        if not titles:
            return []

        if isinstance(titles, str):
            titles = [t.strip() for t in titles.splitlines() if t.strip()]

        cleaned: list[str] = []
        seen: set[str] = set()

        for t in titles:
            t = t.replace("_", " ").strip()
            if not t or t in seen:
                continue
            seen.add(t)
            cleaned.append(t)

        return cleaned[:MAX_PAGES_FIXREF]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _process_one(self, info: UpdaterOutcome) -> UpdaterOutcome:
        title = info.title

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

        new_text, summary = self._make_new_text(text)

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

    def _make_new_text(self, text: str) -> tuple[str, str]:
        try:
            new_text, summary = FixRefTextService().fix_ref_template(text, returnsummary=True)
        except Exception as e:
            logger.error("Error while fixing references: %s", str(e))
            return text, f"Error: {e}"

        summary = summary or "Normalize references"
        return new_text, summary


__all__ = [
    "FixRefWorker",
]
