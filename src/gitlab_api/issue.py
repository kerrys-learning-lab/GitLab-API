import datetime
import dataclasses
import enum
import logging
import pathlib
import rich
import typing
from .base import *
from .client import *
from .exceptions import *
from .merge_request import *
from .note import *
from .user import *
from .utils import *

LOGGER = logging.getLogger('gitlab-api')


@dataclasses.dataclass
class MrStatus:
    """ Status of the merge request linked to an issue.

        Captures the MR lifecycle signals that drive triage decisions
        (existence, merge state, review  feedback, and pipeline health). """
    mr_exists: bool
    mr_merged: bool
    mr_has_feedback: bool
    pipeline_failing: bool

class Issue(Base):

    DEFAULT_SEARCH_CRITERIA = {
        'order_by': 'created_at',
        'sort': SortOrder.DESCENDING.value,
    }

    DEFAULT_TABLE_ATTRIBUTES = [
        'IID',
        'Title',
        'Description',
        'Labels',
        'State',
        'Assignee',
        'Created at',
        'Updated at',
    ]

    DEFAULT_TABLE_COLUMNS = [
        'IID',
        'Project',
        'Title',
        'State',
        'Assignee',
        'Created at',
        'Updated at'
    ]

    class State(str, enum.Enum):
        OPENED = 'opened'
        CLOSED = 'closed'
        ALL = 'all'

    class StateEvent(str, enum.Enum):
        REOPEN = 'reopen'
        CLOSE = 'close'

    @staticmethod
    def search(**filter) -> typing.Generator[ProgressUpdate['Issue'], None, None]:
        import gitlab_api.project

        issues = Client.connection.issues.list(**filter)

        LOGGER.debug(f"Found {len(issues)} issues. Fetching...")

        results = []
        for i, issue in enumerate(issues, 1):
            try:
                project = gitlab_api.project.Project.get(issue.project_id)

                issue = project.get_issue(issue.iid)

                yield ProgressUpdate(issue, i, len(issues))
            except InvalidGitlabProjectError:
                pass

        return results

    def __init__(self, gl_data, project):
        import gitlab_api as glapi
        super().__init__(gl_data)
        self.project: 'glapi.Project'       = project
        self._labels: list[str]             = None
        self._mrs: list['glapi.MR']         = None
        self._notes: list['glapi.Note']     = None
        self._updated_at: datetime.datetime = None
        self._created_at: datetime.datetime = None

    @property
    def iid(self) -> int:
        return self.gl_data.iid

    @property
    def ref(self) -> str:
        return f'{self.project.path}#{self.iid}'

    @property
    def title(self) -> str:
        return self.gl_data.title

    @property
    def description(self) -> str:
        return self.gl_data.description.strip() if self.gl_data.description else None

    @property
    def assignee(self) -> User:
        if self.gl_data.assignee:
            return User.get(self.gl_data.assignee['username'])

    @property
    def state(self) -> 'Issue.State':
        return Issue.State(self.gl_data.state)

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

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def mrs(self) -> list[MergeRequest]:
        """Get merge requests related to an gl_data."""
        if self._mrs is None:
            try:
                mr_data = self.gl_data.related_merge_requests()
            except Exception:
                # Fall back to checking MRs linked via the API
                try:
                    mr_data = self.gl_data.mergerequests()
                except Exception:
                    mr_data = None

            mr_data = mr_data if mr_data else []

            self._mrs = []
            for mr in mr_data:
                mr = self.project.mr(mr['iid'])

                self._mrs.append(mr)

        return self._mrs

    def write(self, root: pathlib.Path, format: OutputFormat) -> pathlib.Path:
        output_path = root / f'{self.project.safe_path}.issue-{self.iid}.{format.value}'
        return self._write(output_path, format)

    def create_comment(self, comment: str):
        gl_note = self.gl_data.notes.create({"body": comment})
        LOGGER.info(f"Posted comment on {self}[{gl_note.id}]")
        return Note(gl_note, self)

    def edit(self) -> 'Editor':
        return Issue.Editor(self)

    def table(self, attributes: list[str] = None, title=None, show_notes=False, **kwargs) -> rich.table:
        table = self._create_table(title,
                                   attributes or Issue.DEFAULT_TABLE_ATTRIBUTES,
                                   **kwargs)

        if show_notes:
            for n in self.notes:
                table.add_row(n.title, to_string(n.body))

        return table

    def __str__(self) -> str:
        return f'{self.project.path}#{self.iid}'

    class Editor:

        def __init__(self, issue: 'Issue'):
            import gitlab_api as glapi
            self._issue: 'Issue'            = issue
            self.title: str                 = None
            self.description: str           = None
            self.state: 'Issue.StateEvent'  = None
            self.assignee: glapi.User       = None
            self.labels: set['str']         = set(issue.labels)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            if exc_type is not None:
                return

            if self.title:          self._issue.gl_data.title = self.title
            if self.description:    self._issue.gl_data.description = self.description
            if self.state:          self._issue.gl_data.state_event = self.state
            if self.assignee:       self._issue.gl_data.assignee_ids = [self.assignee.id]

            self._issue.gl_data.labels = sorted(self.labels)

            self._issue.gl_data.save()
            LOGGER.info(f"Updated issue #{self._issue.iid}: {self._issue.title}")
