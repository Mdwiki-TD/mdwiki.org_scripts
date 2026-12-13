"""
Worker module for duplicate_redirect.

Migrated from src/main_app/jobs/workers/fix_duplicate.py.

https://mdwiki.org/wiki/Special:DoubleRedirects:
WPM:Wiki Project Med/Board (redirect) → WikiProjectMed:Wiki Project Med/Board (redirect) → WikiProjectMed:Board (not redirect)

"""

from __future__ import annotations

import logging

from ....app_services.replace_wikilink import WikilinkReplacer
from ....clients.api_services import MediaWikiQueryService, MwClientPage
from ....database import SESSION_VAR
from ....jobs import BaseObjectsJobWorker, JobsRunner
from ....jobs.shared_objects import SharedworkerObject
from .objects import RedirectUpdaterOutcome

logger = logging.getLogger(__name__)


def resolve_redirect_chains(redirects: list[dict[str, str]]) -> list[dict[str, str]]:
    """
    Resolves a list of redirects into a dictionary tracking the immediate
    and final targets, excluding any intermediate or final pages from the root keys.
    """
    # Create a fast lookup mapping and track all pages that are pointed 'to'
    redirect_map = {item["from"]: item["to"] for item in redirects if "from" in item and "to" in item}
    all_targets = set(redirect_map.values())

    resolved_dict: list[dict[str, str]] = []

    # Process only the root starting pages
    for start_page in redirect_map.keys():
        if start_page in all_targets:
            continue  # Skip intermediate or final pages

        immediate_redirect = redirect_map[start_page]

        # Follow the chain to the absolute final destination
        final_target = immediate_redirect
        seen = {start_page, final_target}
        while final_target in redirect_map:
            next_target = redirect_map[final_target]
            if next_target in seen:
                break
            seen.add(next_target)
            final_target = next_target

        page_data = {
            "title": start_page,
            "redirect_to": immediate_redirect,
            "final_target": final_target,
        }
        resolved_dict.append(page_data)

    return resolved_dict


class DuplicateRedirectWorker(BaseObjectsJobWorker[SharedworkerObject]):
    """Fix double redirects on mdwiki."""

    JOB_TYPE = "duplicate_redirect"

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

        service = MediaWikiQueryService(site=self.site)
        # Get all double redirects
        redirects_data = service.get_double_redirects()
        redirects = resolve_redirect_chains(redirects_data)

        total = len(redirects)
        self.result.summary.total = total
        per_item = self.get_priority(total) if total else 1

        logger.info(f"Job {self.job_id}: Loaded {len(redirects)} redirects, processing {total}")

        # for nu, (from_title, data) in enumerate(results.items(), start=1):
        for i, entry in enumerate(redirects, start=1):
            if self.is_cancelled():
                break

            # { "title": start_page, "redirect_to": immediate_redirect, "final_target": final_target }
            from_title = entry["title"]
            redirect_to = entry["redirect_to"]
            final_target = entry["final_target"]

            info = RedirectUpdaterOutcome(
                title=from_title,
                redirect_to=redirect_to,
                final_target=final_target,
            )

            self._process_one(info)

            self.update_status(info)

            # Check DB if the job cancelled every N successful edits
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

    def _process_one(self, info: RedirectUpdaterOutcome) -> RedirectUpdaterOutcome:
        title = info.title

        redirect_to = info.redirect_to
        final_target = info.final_target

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

        if redirect_to is None:
            info.status = "skipped"
            info.msg = "redirect_to is None"
            return info

        if final_target is None:
            info.status = "skipped"
            info.msg = "final_target is None"
            return info

        new_text, summary = self._make_new_text(text, redirect_to, final_target)

        if new_text == text:
            info.status = "skipped"
            info.msg = "No changes"
            return info

        try:
            result = page.edit(new_text, summary)
        except Exception as exc:
            logger.exception("job failed for %s", info.title)
            info.status = "failed"
            info.msg = str(exc)
            return info

        if result.success:
            info.status = "updated"
            info.newrevid = result.newrevid
            return info

        info.status = "failed"
        info.msg = result.error or "Unknown error"
        return info

    def _make_new_text(self, text: str, redirect_to: str, final_target: str) -> tuple[str, str]:
        new_text = WikilinkReplacer.replace_wikilink_destinations(text, redirect_to, final_target)
        summary = f"fix duplicate redirect to [[{final_target}]]"

        return new_text, summary

    def update_status(self, info: RedirectUpdaterOutcome) -> None:
        self.result.summary.processed += 1
        if info.status in ["pending", "running"]:
            info.status = "completed"

        if info.status == "updated":
            self.result.pages_updated.append(info)

        elif info.status == "missing":
            self.result.pages_missing.append(info)

        elif info.status == "skipped":
            self.result.pages_skipped.append(info)

        elif info.status == "failed":
            self.result.pages_failed.append(info)

        else:
            self.result.pages_processed.append(info)


__all__ = [
    "DuplicateRedirectWorker",
]
