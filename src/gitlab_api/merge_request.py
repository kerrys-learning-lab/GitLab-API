import datetime
import logging
import typing
from .base import *
from .client import *
from .discussion import *
from .exceptions import *
from .user import *
from .utils import *

LOGGER = logging.getLogger('gitlab-api')

class MergeRequest(Base):

    DEFAULT_SEARCH_CRITERIA = {
        'order_by': 'updated_at',
        'sort': SortOrder.DESCENDING.value,
    }

    DEFAULT_TABLE_ATTRIBUTES = [
        'IID',
        'Project',
        'Title',
        'Description',
        'Labels',
        'State',
        'Author',
        'Source branch',
        'Target branch',
        'Created at',
        'Updated at',
        'Merged by',
    ]

    DEFAULT_TABLE_COLUMNS = [
        'IID',
        'Project',
        'Title',
        'State',
        'Author',
        'Target branch',
        'Updated at',
    ]

    class State(str, enum.Enum):
        OPENED = 'opened'
        CLOSED = 'closed'
        MERGED = 'merged'
        ALL = 'all'

    @staticmethod
    def search(**filter) -> typing.Generator[ProgressUpdate['MergeRequest'], None, None]:
        import gitlab_api.project

        search_results = Client.connection.mergerequests.list(**filter)
        LOGGER.debug(f"Found {len(search_results)} requests. Fetcing...")

        for i, mr_gl_data in enumerate(search_results, 1):
            try:
                project = gitlab_api.project.Project.get(mr_gl_data.project_id)
                mr = project.get_mr(mr_gl_data.iid)
                yield ProgressUpdate(mr, i, len(search_results))
            except InvalidGitlabProjectError:
                pass

    def __init__(self, gl_data, project):
        import gitlab_api.project
        super().__init__(gl_data)
        self.project: gitlab_api.Project    = project
        self._labels: list[str]             = None
        self._discussions = None
        self._notes = None
        self._updated_at: datetime.datetime = None
        self._created_at: datetime.datetime = None
        self._merged_at:  datetime.datetime = None
        self._closed_at:  datetime.datetime = None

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
    def state(self) -> 'MergeRequest.State':
        return MergeRequest.State(self.gl_data.state)

    @property
    def author(self) -> User:
        return User.get(self.gl_data.author['username'])

    @property
    def assignee(self) -> User:
        if self.gl_data.assignee:
            return User.get(self.gl_data.assignee['username'])

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def merged_by(self) -> User:
        if self.gl_data.merge_user:
            return User.get(self.gl_data.merge_user['username'])

    @property
    def closed_by(self) -> User:
        if self.gl_data.closed_by:
            return User.get(self.gl_data.closed_by['username'])

    @property
    def reviewers(self) -> list[User]:
        return [User.get(rev) for rev in getattr(self.gl_data, 'reviewers', [])]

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
    def merged_at(self) -> datetime.datetime:
        if not self._merged_at and self.gl_data.merged_at:
            self._merged_at = self._extract_date(self.gl_data.merged_at)
        return self._merged_at

    @property
    def closed_at(self) -> datetime.datetime:
        if not self._closed_at and self.gl_data.closed_at:
            self._closed_at = self._extract_date(self.gl_data.closed_at)
        return self._closed_at

    @property
    def duration_since_last_activity(self) -> datetime.timedelta:
        return datetime.datetime.now(datetime.timezone.utc) - self.updated_at

    @property
    def pipeline_status(self) -> str:
        """Check if the head pipeline is passing (status == 'success')."""
        try:
            pipeline = self.gl_data.attributes.get("head_pipeline")
            if pipeline:
                return pipeline.get("status")
            return False
        except Exception:
            return False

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
            self._labels = sorted(getattr(self.gl_data, 'labels', []))
        return self._labels

    def scoped_label(self, scope: str) -> str:
        scope =f'{scope}::'
        for label in self.gl_data.labels:
            if label.startswith(scope):
                return label

    @property
    def has_unresolved_discussions(self) -> bool:
        """Check if the MR has unresolved resolvable discussions."""
        try:
            for d in self.discussions:
                if not d.individual_note:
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
            note_data = self.gl_data.notes.list(order_by="created_at",
                                                sort="asc",
                                                get_all=True)
            self._notes = []
            for note in note_data:
                if not note.system:
                    note = Note(note, self)
                    self._notes.append(note)

        return self._notes

    @property
    def last_note(self) -> Note:
        if len(self.notes) > 0:
            return self.notes[-1]

    def merge(self, auto_merge=True, remove_source_branch=True, squash=True, **kwargs):
        self.gl_data.merge(auto_merge=auto_merge,
                           should_remove_source_branch=remove_source_branch,
                           squash=squash,
                           **kwargs)

    def create_comment(self, comment: str):
        gl_note = self.gl_data.notes.create({"body": comment})
        LOGGER.info(f"Posted comment on {self}[{gl_note.id}]")
        return Note(gl_note, self)

    def __str__(self) -> str:
        return f'{self.project.path}!{self.iid}'

    def write(self, root: pathlib.Path, format: OutputFormat) -> pathlib.Path:
        output_path = root / f'{self.project.safe_path}.mr-{self.iid}.{format.value}'
        return self._write(output_path, format)

    def table(self, attributes: list[str] = None, title=None, show_notes=False, **kwargs) -> rich.table:
        table = self._create_table(title,
                                   attributes or MergeRequest.DEFAULT_TABLE_ATTRIBUTES,
                                   **kwargs)

        if show_notes:
            for n in self.notes:
                table.add_row(n.title, to_string(n.body))

        return table

MR = MergeRequest
