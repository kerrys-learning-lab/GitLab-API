import copy
import datetime
import enum
import logging
import typing

from .base import *
from .job import *
from .user import *
import command_line_utilities as clu



class Pipeline(Base):
    DEFAULT_SEARCH_CRITERIA = {
        "order_by": "id",
        "sort": clu.SortOrder.DESCENDING.value,
        "get_all": True,
    }

    DEFAULT_TABLE_COLUMNS = [
        "ID",
        "IID",
        "Status",
        "Ref",
        "Source",
        "Duration",
        "Created at",
        "User",
    ]

    DEFAULT_TABLE_ATTRIBUTES = [
        "Status",
        "Ref",
        "Source",
        "Duration",
        "Created at",
        "URL",
    ]

    class Status(str, enum.Enum):
        CREATED = "created"
        WAITING = "waiting_for_resource"
        PREPARING = "preparing"
        PENDING = "pending"
        RUNNING = "running"
        SUCCESS = "success"
        FAILED = "failed"
        CANCELED = "canceled"
        SKIPPED = "skipped"
        BLOCKED = "blocked"
        SCHEDULED = "scheduled"

        def __str__(self) -> str:
            return self.value

    class Source(str, enum.Enum):
        API = "api"
        CHAT = "chat"
        EXTERNAL = "external"
        EXTERNAL_PULL_REQUEST_EVENT = "external_pull_request_event"
        MERGE_REQUEST_EVENT = "merge_request_event"
        ONDEMAND_DAST_SCAN = "ondemand_dast_scan"
        ONDEMAND_DAST_VALIDATION = "ondemand_dast_validation"
        PARENT_PIPELINE = "parent_pipeline"
        PIPELINE = "pipeline"
        PUSH = "push"
        SCHEDULE = "schedule"
        SECURITY_ORCHESTRATION_POLICY = "security_orchestraation_policy"
        TRIGGER = "trigger"
        WEB = "web"
        WEBIDE = "webide"

        def __str__(self) -> str:
            return self.value

    @staticmethod
    def search(**filter) -> typing.Generator[clu.ProgressUpdate["Pipeline"], None, None]:
        """Search pipelines across all accessible projects."""
        import gitlab_api.project as proj_module


        for proj_update in proj_module.Project.search():
            for pipeline_update in proj_update.value.search_pipelines(**filter):
                yield clu.ProgressUpdate(pipeline_update.value, None, None)

    def __init__(self, gl_data, project):
        import gitlab_api as glapi

        super().__init__(gl_data)
        self.project: "glapi.Project" = project
        self._jobs: list[Job] = []
        self._created_at: datetime.datetime|None = None
        self._duration: datetime.timedelta|None = None
        self._latest: Pipeline|None = None
        self._is_superseded: bool|None = None
        self._open_mrs: list[glapi.MergeRequest]|None = None
        self._user: User|None = None

    @property
    def id(self) -> int:
        return int(self.gl_data.id)

    @property
    def iid(self) -> int:
        return int(self.gl_data.iid)

    @property
    def user(self) -> User:
        if not self._user:
            self._user = User.get(self.gl_data.user["username"])
        return self._user

    @property
    def source(self) -> "Pipeline.Source":
        return Pipeline.Source(self.gl_data.source)

    @property
    def ref(self) -> str:
        return self.gl_data.ref

    @property
    def status(self) -> "Pipeline.Status":
        return Pipeline.Status(self.gl_data.status)

    @property
    def created_at(self) -> datetime.datetime:
        if not self._created_at:
            self._created_at = self._extract_date(self.gl_data.created_at)
        return self._created_at

    @property
    def duration(self) -> datetime.timedelta|None:
        if not self._duration:
            seconds = getattr(self.gl_data, 'duration', None)
            self._duration = datetime.timedelta(seconds=seconds) if seconds is not None else None
        return self._duration

    @property
    def sha(self) -> str:
        return self.gl_data.sha

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def duration_since_created(self) -> datetime.timedelta:
        return datetime.datetime.now(datetime.timezone.utc) - self.created_at

    @property
    def is_latest(self) -> bool:
        """Returns true it this Pipelin is the most recent pipeline on this
        ref"""
        return self.latest and self.latest.id == self.id

    @property
    def title(self):
        return f"{self.project.path}+{self.iid}"

    @property
    def latest(self) -> "Pipeline":
        """Returns the most recent pipeline on the same ref, which may or may
        not be this Pipeline"""
        if self._latest is None:
            filter = Pipeline.DEFAULT_SEARCH_CRITERIA | {
                "ref": self.ref,
                "per_page": 1,
                "get_all": False,
            }

            for update in self.project.search_pipelines(**filter):
                self._latest = update.value
                break

            self._latest = self._latest if self._latest is not None else self
        return self._latest

    @property
    def open_mrs(self):
        """Check if an open MR exists for the given ref (source branch). """
        if self._open_mrs is None:
            import gitlab_api

            try:
                mrs = self.project.mergerequests.list(state="opened",
                                                      source_branch=self.ref,
                                                      per_page=1,
                                                      get_all=False)
                self._open_mrs = [gitlab_api.MergeRequest(m, self.project) for m in mrs]
            except Exception:
                self._open_mrs = []

        return self.open_mrs

    @property
    def is_superseded(self) -> bool:
        """Check if a newer successful pipeline exists on the same ref.

        A failed pipeline is "superseded" if the most recent pipeline on
        the same ref has a passing status (success), meaning the failure
        has already been resolved.
        """
        return self.latest and not self.is_latest and self.latest.successful

    @property
    def successful(self) -> bool:
        return self.status == Pipeline.Status.SUCCESS

    @property
    def jobs(self) -> list[Job]:
        if not self._jobs:
            gl_jobs = self.gl_data.jobs.list(get_all=True)
            for gl_job_data in gl_jobs:
                self._jobs.append(Job(gl_job_data, self))
            self._jobs = sorted(self._jobs, key=lambda job: job.id)
        return self._jobs

    @property
    def filestem(self) -> str:
        return f"Pipeline-{self.iid}"

    @property
    def default_table_attributes(self):
        return Pipeline.DEFAULT_TABLE_ATTRIBUTES

    def __str__(self) -> str:
        return self.title

    def to_table(self,
                 attributes: list[str]|None = None,
                 nested: bool=False,
                 show_jobs=False,
                 **kwargs) -> clu.ObjectTable:
        table = super().to_table(attributes=attributes, nested=nested)

        if show_jobs:
            for j in self.jobs:
                table.add_row(j.name, j.to_table(nested=True))

        return table

    def print_table(self, attributes: list[str]|None = None, show_jobs=False, **kwargs):
        self.to_table(attributes=attributes, show_jobs=show_jobs, **kwargs).print()

    @staticmethod
    def create_search_filter(**filter) -> dict:
        criteria = copy.deepcopy(Pipeline.DEFAULT_SEARCH_CRITERIA)

        for key, value in filter.items():
            if value is None:
                continue

            if key == "status":
                value = value.value if isinstance(value, Pipeline.Status) else value

            criteria[key] = value

        return criteria

    @staticmethod
    def deduplicate(pipelines: list["Pipeline"]) -> list["Pipeline"]:
        """Keep only the most recent pipeline per (project_id, ref, source).

        Input is a list of (project, pipeline) tuples.
        Pipelines are assumed to be ordered newest-first within each project.
        """
        seen: dict[tuple[int, str, str], "Pipeline"] = {}
        for p in pipelines:
            key = (p.project.id, p.ref, p.source)

            found = seen.get(key)

            if not found or p.iid > found.iid:
                seen[key] = p

        return list(seen.values())
