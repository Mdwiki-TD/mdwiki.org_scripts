"""
Worker module for owidpopup_all.

Replaces OWIDPopup templates with OWID templates on MediaWiki pages belonging to a category.
"""

from __future__ import annotations

import logging

import wikitextparser as wtp

from ....clients.api_services import CategoryMembersService, MwClientPage
from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from ....jobs.shared_objects import SharedworkerObject, UpdaterOutcome
from .mapping import OWID_POPUP_RENAME, TemplateRename, _norm_template_name

logger = logging.getLogger(__name__)


def replace_templates(
    text: str,
    renames: list[TemplateRename],
) -> str:
    """
    Replace wikitext templates and arguments based on configuration rules.
    """
    rename_map: dict[str, TemplateRename] = {name: r for r in renames for name in r._old_names_norm}

    parsed = wtp.parse(text)
    for template in parsed.templates:
        rename = rename_map.get(_norm_template_name(template.name))
        if rename:
            rename.rename_temp(template)

    return parsed.string


class OwidPopupAllWorker(BaseObjectsJobWorker[SharedworkerObject]):
    """Replace OWIDPopup templates with OWID templates in category pages."""

    JOB_TYPE = "owidpopup_all"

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

        category = self.args.get("category")
        if not category or not str(category).strip():
            category = "Category:Gadget:OWIDPopup"
        else:
            category = str(category).strip()
            if not category.lower().startswith("category:"):
                category = f"Category:{category}"

        service = CategoryMembersService(self.site)
        titles: list[str] = service.get_category_members(
            category_title=category,
            namespace=0,
        )

        total = len(titles)
        self.result.summary.total = total
        per_item = self.get_priority(total) if total else 1

        if not titles:
            self.result.status = "skipped"
            self.result.note = "Category is empty"
            return self.result

        logger.info(f"Job {self.job_id}: Processing {total} pages from category {category!r}")

        for i, title in enumerate(titles, start=1):
            logger.debug(f"i: {i}/{total}, page: {title}.")
            if self.is_cancelled():
                break

            info = UpdaterOutcome(title=title)
            self._process_one(info)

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

        new_text, summary = self._make_new_text(title, text)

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

    def _make_new_text(self, title: str, text: str) -> tuple[str, str]:
        new_text = replace_templates(text, [OWID_POPUP_RENAME])
        if new_text == text:
            return new_text, ""

        summary = "Replace OWIDPopup with OWID"
        logger.info("Job %s: %r: %s", self.job_id, title, summary)
        return new_text, summary


__all__ = [
    "OwidPopupAllWorker",
    "TemplateRename",
    "OWID_POPUP_RENAME",
    "replace_templates",
]
