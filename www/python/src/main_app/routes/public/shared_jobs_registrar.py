from __future__ import annotations

import logging

from flask import Blueprint

from ...jobs.objects import JobData
from ..base import BaseViewsRegistrar
from .shared_jobs_routes import (
    AllJobsListView,
    CancelJobView,
    DeleteJobView,
    DrawResultFileView,
    JobDetailView,
    JobsListView,
    MarkJobCompletedView,
    ReadJobLogFileView,
    ReadJobResultFileView,
    StartJobView,
)

logger = logging.getLogger(__name__)


class SharedJobRoutesRegistrar(BaseViewsRegistrar):
    NAME: str
    URL_PREFIX: str

    register_extra_kwargs = {}

    view_funcs = [
        JobsListView,
        JobDetailView,
        ReadJobResultFileView,
        CancelJobView,
        StartJobView,
        DeleteJobView,
        MarkJobCompletedView,
        ReadJobLogFileView,
        DrawResultFileView,
    ]

    @classmethod
    def register(
        cls,
        bp: Blueprint,
        jobs_data_infos: dict[str, JobData],
        bp_name: str,
        register_all_jobs_list: bool = False,
    ) -> None:
        """Register job rules on the provided blueprint."""
        view_args = (jobs_data_infos, bp_name)

        for x in cls.view_funcs:
            bp.add_url_rule(x.VIEW_PATH, view_func=x.as_view(x.VIEW_NAME, *view_args))

        if register_all_jobs_list:
            bp.add_url_rule(
                AllJobsListView.VIEW_PATH,
                view_func=AllJobsListView.as_view(
                    AllJobsListView.VIEW_NAME,
                    *view_args,
                ),
            )


__all__ = [
    "SharedJobRoutesRegistrar",
]
