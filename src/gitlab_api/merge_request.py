import command_line_utilities as clu
import datetime
import enum
import logging
import typing

from .base import *
from .client import *
from .discussion import *
from .exceptions import *
from .pipeline import *
from .user import *


class MergeRequest(Base):
    DEFAULT_SEARCH_CRITERIA = {
        "order_by": "updated_at",
        "sort": clu.SortOrder.DESCENDING.value,
    }

    DEFAULT_TABLE_ATTRIBUTES = [
        "IID",
        "Project",
        "Title",
        "Description",
        "Labels",
        "State",
        "Author",
        "Source branch",
        "Target branch",
        "Created at",
        "Updated at",
        "Merged by",
    ]

    DEFAULT_TABLE_COLUMNS = [
        "IID",
        "Project",
        "Title",
        "State",
        "Author",
        "Target branch",
        "Updated at",
    ]

    class State(str, enum.Enum):
        OPENED = "opened"
        CLOSED = "closed"
        MERGED = "merged"
        ALL = "all"

    @staticmethod
    def search(**filter) -> typing.Generator[clu.ProgressUpdate["MergeRequest"], None, None]:
        import gitlab_api.project

        search_results = Client.connection.mergerequests.list(**filter)

        for i, mr_gl_data in enumerate(search_results, 1):
            try:
                project = gitlab_api.project.Project.get(mr_gl_data.project_id)
                mr = project.get_mr(mr_gl_data.iid)
                yield clu.ProgressUpdate(mr, i, len(search_results))
            except InvalidGitlabProjectError:
                pass

    def __init__(self, gl_data, project):
        import gitlab_api.project

        super().__init__(gl_data)
        self.project: gitlab_api.Project = project
        self._labels: list[str]|None = None
        self._discussions: list[Discussion]|None = None
        self._notes: list[Note]|None = None
        self._pipelines: list[Pipeline]|None = None
        self._updated_at: datetime.datetime|None = None
        self._created_at: datetime.datetime|None = None
        self._merged_at: datetime.datetime|None = None
        self._closed_at: datetime.datetime|None = None

    @property
    def iid(self) -> int:
        return int(self.gl_data.iid)

    @property
    def title(self) -> str:
        return self.gl_data.title

    @property
    def description(self) -> str:
        return self.gl_data.description

    @property
    def source_branch(self) -> str:
        return self.gl_data.source_branch

    @property
    def target_branch(self) -> str:
        return self.gl_data.target_branch

    @property
    def state(self) -> "MergeRequest.State":
        return MergeRequest.State(self.gl_data.state)

    @property
    def author(self) -> User:
        return User.get(self.gl_data.author["username"])

    @property
    def assignee(self) -> User|None:
        if self.gl_data.assignee:
            return User.get(self.gl_data.assignee["username"])

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def merged_by(self) -> User|None:
        if self.gl_data.merge_user:
            return User.get(self.gl_data.merge_user["username"])

    @property
    def closed_by(self) -> User|None:
        if self.gl_data.closed_by:
            return User.get(self.gl_data.closed_by["username"])

    @property
    def reviewers(self) -> list[User]:
        return [User.get(rev) for rev in getattr(self.gl_data, "reviewers", [])]

    def is_reviewer(self, reviewer: str) -> bool:
        return any(r.get("username") == reviewer for r in self.reviewers)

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
    def merged_at(self) -> datetime.datetime|None:
        if not self._merged_at and self.gl_data.merged_at:
            self._merged_at = self._extract_date(self.gl_data.merged_at)
        return self._merged_at

    @property
    def closed_at(self) -> datetime.datetime|None:
        if not self._closed_at and self.gl_data.closed_at:
            self._closed_at = self._extract_date(self.gl_data.closed_at)
        return self._closed_at

    @property
    def duration_since_last_activity(self) -> datetime.timedelta:
        return datetime.datetime.now(datetime.timezone.utc) - self.updated_at

    @property
    def pipelines(self) -> list[Pipeline]:
        if self._pipelines is None:
            pipeline_data = self.gl_data.pipelines.list(order_by="created_at",
                                                        sort="asc",
                                                        get_all=True)
            self._pipelines = []
            for p in pipeline_data:
                p = Pipeline(p ,self.project)
                self._pipelines.append(p)

        return self._pipelines

    @property
    def pipeline_status(self) -> Pipeline.Status|None:
        """ Return the most recent (head) pipeline status."""
        try:
            pipeline = self.gl_data.attributes.get("head_pipeline")
            if pipeline:
                return Pipeline.Status(pipeline.get('status'))
        except Exception as ex:
            self.logger.warning(f'Unable to retrieve Pipeline status for MR {self.project}!{self.iid}')

    @property
    def discussions(self) -> list[Discussion]:
        if self._discussions is None:
            self._discussions = []
            d_data = self.gl_data.discussions.list(get_all=True)
            d_data = d_data if d_data else []
            for d in d_data:
                d = Discussion(d, self)
                self._discussions.append(d)
        return self._discussions

    @property
    def labels(self) -> list[str]:
        if self._labels is None:
            self._labels = sorted(getattr(self.gl_data, "labels", []))
        return self._labels

    def scoped_label(self, scope: str) -> str|None:
        scope = f"{scope}::"
        for label in self.gl_data.labels:
            if label.startswith(scope):
                return label

    @property
    def has_unresolved_discussions(self) -> bool:
        """Check if the MR has unresolved resolvable discussions."""
        try:
            for d in self.discussions:
                if not d.is_individual_note:
                    for note in d.notes:
                        if note.resolvable and not note.resolved:
                            return True
            return False
        except Exception:
            return False

    @property
    def is_approved(self) -> bool:
        """Check if the MR has been approved."""
        try:
            approvals = self.gl_data.approvals.get()
            return approvals.approved is True
        except Exception:
            return False

    @property
    def notes(self) -> list[Note]:
        if self._notes is None:
            note_data = self.gl_data.notes.list(order_by="created_at", sort="asc", get_all=True)
            self._notes = []
            for note in note_data:
                if not note.system:
                    note = Note(note, self)
                    self._notes.append(note)

        return self._notes

    @property
    def last_note(self) -> Note|None:
        if len(self.notes) > 0:
            return self.notes[-1]

    @property
    def filestem(self) -> str:
        return f"MergeRequest-{self.iid}"

    @property
    def default_table_attributes(self):
        return MergeRequest.DEFAULT_TABLE_ATTRIBUTES

    def merge(self, auto_merge=True, remove_source_branch=True, squash=True, **kwargs):
        self.gl_data.merge(
            auto_merge=auto_merge, should_remove_source_branch=remove_source_branch, squash=squash, **kwargs
        )

    def create_comment(self, comment: str):
        gl_note = self.gl_data.notes.create({"body": comment})
        self.logger.info(f"Posted comment on {self}[{gl_note.id}]")
        return Note(gl_note, self)

    def __str__(self) -> str:
        return f"{self.project.path}!{self.iid}"

    def to_table(self,
                 attributes: list[str]|None = None,
                 nested: bool = False,
                 show_notes=False,
                 show_pipelines=False,
                 **kwargs) -> clu.ObjectTable:
        table = super().to_table(attributes=attributes, nested=nested)

        if show_pipelines:
            for p in self.pipelines:
                table.add_row(p.title, clu.to_string(p.status))

        if show_notes:
            for n in self.notes:
                table.add_row(n.title, clu.to_string(n.body))

        return table


MR = MergeRequest
