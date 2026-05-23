import command_line_utilities as clu
import datetime
import enum
import gitlab
import gitlab.exceptions
import logging
import typing

from .base import *
from .client import *
from .exceptions import *
from .issue import *
from .merge_request import *
from .pipeline import *
from .user import *

if typing.TYPE_CHECKING:
    from .group import Group



class Project(Base):
    _CACHE: dict[str, "Project"] = {}

    DEFAULT_TABLE_COLUMNS = [
        "ID",
        "Path",
        "Name",
    ]

    DEFAULT_TABLE_ATTRIBUTES = [
        'ID',
        'Path',
        'Name',
    ]

    class Visibility(str, enum.Enum):
        PRIVATE = "private"
        INTERNAL = "internal"
        PUBLIC = "public"

    @staticmethod
    def create(name: str,
               group: 'Group',
               visibility: 'Project.Visibility|None' = None,
               description: str|None = None) -> "Project":
        visibility = visibility or Project.Visibility.INTERNAL
        payload = {
            "name": name,
            "namespace_id": group.id,
            "visibility": visibility.value,
        }
        if description:
            payload["description"] = description

        project = Client.connection.projects.create(payload)

        return Project.get(project.id)

    @staticmethod
    def search(**kwargs) -> typing.Generator[clu.ProgressUpdate["Project"], None, None]:
        if 'per_page' not in kwargs:
            kwargs['get_all'] = True
        search_results = Client.connection.projects.list(**kwargs)

        for i, project_gl_data in enumerate(search_results, 1):
            try:
                project = Project.get(project_gl_data.id)
                yield clu.ProgressUpdate(project, i, len(search_results))
            except InvalidGitlabProjectError:
                pass

    @staticmethod
    def get(project_id_or_path: int | str) -> "Project":
        try:
            project = Project._get_cached_project(project_id_or_path)
            if not project:
                gl_data = Client.connection.projects.get(project_id_or_path)

                InvalidGitlabProjectError.assert_valid(gl_data)

                project = Project(gl_data)

                Project._CACHE[project.path] = project

            return project
        except gitlab.exceptions.GitlabGetError as ex:
            raise ProjectNotFoundError(f'Project {project_id_or_path} not found ({ex})')

    def __init__(self, gl_data):
        super().__init__(gl_data)
        self.issues: dict[int, Issue] = {}
        self.mrs: dict[int, MergeRequest] = {}
        self.pipelines: dict[int, Pipeline] = {}
        self.jobs: dict[int, Job] = {}
        self._created_at = None
        self._updated_at = None
        self._last_activity_at = None

    @property
    def id(self) -> int:
        return self.gl_data.id

    @property
    def name(self) -> str:
        # Like 'Ansible'
        return self.gl_data.name

    @property
    def path(self) -> str:
        return self.gl_data.path_with_namespace

    @property
    def safe_path(self) -> str:
        return self.gl_data.path_with_namespace.replace("/", "--")

    @property
    def filestem(self) -> str:
        return f"Project-{self.safe_path}"

    @property
    def slug(self) -> str:
        return self.gl_data.path

    @property
    def default_branch(self) -> str:
        return self.gl_data.default_branch

    @property
    def tags(self) -> list[str]:
        return self.gl_data.tag_list

    @property
    def parent(self) -> 'Group|None':
        from .group import Group
        return Group.get(self.gl_data.namespace.full_path) if self.gl_data.namespace else None

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def visibility(self) -> str:
        # Like 'private'
        return self.gl_data.visibility

    @property
    def open_issues_count(self) -> int:
        return self.gl_data.open_issues_count

    @property
    def created_at(self) -> datetime.datetime:
        if not self._created_at:
            self._created_at = self._extract_date(self.gl_data.created_at)
        return self._created_at

    @property
    def updated_at(self) -> datetime.datetime:
        if not self._updated_at:
            self._updated_at = self._extract_date(self.gl_data.updated_at)
        return self._updated_at

    @property
    def last_activity_at(self) -> datetime.datetime:
        if not self._last_activity_at:
            self._last_activity_at = self._extract_date(self.gl_data.last_activity_at)
        return self._last_activity_at

    @property
    def container_registry(self) -> str:
        # Like: registry.westsidestreet.net/kerrys-learning-lab/development-environment/ansible
        return self.gl_data.container_registry_image_prefix

    @property
    def archived(self) -> bool:
        return self.gl_data.archived

    @property
    def title(self):
        return self.name

    @property
    def default_table_attributes(self):
        return Project.DEFAULT_TABLE_ATTRIBUTES

    def create_issue(self,
                     title: str,
                     description: str|None = None,
                     assignee: User|None = None,
                     labels: list[str]|None = None) -> Issue:
        payload: dict[str, typing.Any] = {"title": title}
        if description:
            payload["description"] = description
        if assignee:
            payload["assignee_ids"] = [assignee.id]
        if labels:
            payload["labels"] = list(labels)

        gl_issue = self.gl_data.issues.create(payload)
        issue = Issue(gl_issue, self)
        self.issues[issue.iid] = issue

        self.logger.info(f"Created issue #{issue.iid}: {issue.title}")
        self.logger.info(f"URL: {issue.url}")

        return issue

    def create_merge_request(self,
                             title: str,
                             source_branch: str,
                             target_branch: str,
                             description: str|None = None,
                             assignee: User|None = None,
                             labels: list[str]|None = None) -> MergeRequest:
        payload: dict[str, typing.Any] = {
            "title": title,
            "source_branch": source_branch,
            "target_branch": target_branch,
        }

        if description:
            payload["description"] = description
        if assignee:
            payload["assignee_ids"] = [assignee.id]
        if labels:
            payload["labels"] = list(labels)

        gl_mr = self.gl_data.mergerequests.create(payload)
        mr = MergeRequest(gl_mr, self)
        self.mrs[mr.iid] = mr

        self.logger.info(f"Created Merge Request !{mr.iid}: {mr.title}")
        self.logger.info(f"URL: {mr.url}")

        return mr

    def get_issue(self, iid) -> Issue:
        try:
            issue = self.issues.get(iid)
            if not issue:
                gl_issue = self.gl_data.issues.get(iid)
                issue = Issue(gl_issue, self)
                self.issues[iid] = issue
            return issue
        except gitlab.exceptions.GitlabGetError as ex:
            raise IssueNotFoundError(str(ex))

    def get_mr(self, iid) -> MergeRequest:
        try:
            mr = self.mrs.get(iid)
            if not mr:
                gl_mr = self.gl_data.mergerequests.get(iid)
                mr = MergeRequest(gl_mr, self)
                self.mrs[iid] = mr
            return mr
        except gitlab.exceptions.GitlabGetError as ex:
            raise MergeRequestNotFoundError(str(ex))

    def get_job(self, iid) -> Job:
        try:
            job = self.jobs.get(iid)
            if not job:
                gl_job = self.gl_data.jobs.get(iid)
                job = Job(gl_job, self)
                self.jobs[iid] = job
            return job
        except gitlab.exceptions.GitlabGetError as ex:
            raise JobNotFoundError(str(ex))

    def search_issues(self, **filter) -> typing.Generator[clu.ProgressUpdate[Issue], None, None]:
        search_results = self.gl_data.issues.list(**filter)
        for i, issue_gl_data in enumerate(search_results, 1):
            issue = self.get_issue(issue_gl_data.iid)
            yield clu.ProgressUpdate(issue, i, len(search_results))

    def search_pipelines(self, **filter) -> typing.Generator[clu.ProgressUpdate[Pipeline], None, None]:
        try:
            filter = Pipeline.create_search_filter(**filter)
            search_results = self.gl_data.pipelines.list(**filter)
            for i, pipeline_gl_data in enumerate(search_results, 1):
                pipeline = self._retrieve_pipeline_by_id(pipeline_gl_data.id)
                yield clu.ProgressUpdate(pipeline, i, len(search_results))
        except gitlab.exceptions.GitlabError as ex:
            self.logger.warning(f'Unable to search Pipelines for project {self.name} ({ex})')

    def search_merge_requests(self, **filter) -> typing.Generator[clu.ProgressUpdate[MergeRequest], None, None]:
        search_results = self.gl_data.mergerequests.list(**filter)
        for i, mr_gl_data in enumerate(search_results, 1):
            mr = self.get_mr(mr_gl_data.iid)
            yield clu.ProgressUpdate(mr, i, len(search_results))

    def get_pipeline(self, iid: int) -> Pipeline:
        """Returns the Pipeline identified by the given IID, retrieving it
        from GitLab if necessary"""
        pipeline = self.pipelines.get(iid)
        if pipeline:
            return pipeline

        # NOTE: The `gitlab` library does not provide a way to retrieve a
        #       Pipeline by IID.  Therefore, we use the search mechanism.
        # NOTE: The `search_pipelines` call also caches any returned Pipelines
        search_results: typing.Generator[clu.ProgressUpdate[Pipeline], None, None] = self.search_pipelines(iid=iid)
        for p in search_results:
            if p.value.iid == iid:
                return p.value

        raise PipelineNotFoundError(f"Pipeline '{iid}' not found in Project '{self.name}'")

    def __str__(self) -> str:
        return self.path

    def _retrieve_pipeline_by_id(self, id) -> Pipeline:
        try:
            cached_pipeline = clu.first_match(self.pipelines.values(), lambda x: x.id == id)
            if cached_pipeline:
                self.logger.debug(f"Cache hit for Pipeline {cached_pipeline.iid} ({id})")
                return cached_pipeline

            gl_pipeline = self.gl_data.pipelines.get(id)
            pipeline = Pipeline(gl_pipeline, self)
            self.pipelines[gl_pipeline.iid] = pipeline
            return pipeline
        except gitlab.exceptions.GitlabGetError:
            raise PipelineNotFoundError(f"Pipeline '{id}' not found in Project '{self.name}'")

    @staticmethod
    def _get_cached_project(project_id_or_path: int | str) -> "Project|None":
        if isinstance(project_id_or_path, str):
            return Project._CACHE.get(project_id_or_path)

        for p in Project._CACHE.values():
            if p.id == project_id_or_path:
                return p

Client.register(lambda: Project._CACHE.clear())
