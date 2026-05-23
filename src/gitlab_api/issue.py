import dataclasses
import datetime
import enum
import logging
import slugify
import types
import typing

from .base import *
from .client import *
from .exceptions import *
from .merge_request import *
from .note import *
from .reaction import *
from .user import *
import command_line_utilities as clu


@dataclasses.dataclass
class MrStatus:
    """Status of the merge request linked to an issue.

    Captures the MR lifecycle signals that drive triage decisions
    (existence, merge state, review  feedback, and pipeline health)."""

    exists: bool
    merged: bool
    has_feedback: bool
    pipeline_failing: bool


class Issue(Base):
    DEFAULT_SEARCH_CRITERIA = {
        "order_by": "created_at",
        "sort": clu.SortOrder.DESCENDING.value,
    }

    DEFAULT_TABLE_ATTRIBUTES = [
        "IID",
        "Title",
        "Description",
        "Labels",
        "State",
        "Assignee",
        "Created at",
        "Updated at",
    ]

    DEFAULT_TABLE_COLUMNS = [
        "IID",
        "Project",
        "Title",
        "State",
        "Assignee",
        "Created at",
        "Updated at"]

    VALID_WORKFLOW_LABELS = (
        "workflow::triage",
        "workflow::ready",
        "workflow::in-progress",
        "workflow::agent-stuck",
        "workflow::in-review",
        "workflow::stuck",
        "workflow::deferred",
    )

    class State(str, enum.Enum):
        OPENED = "opened"
        CLOSED = "closed"
        ALL = "all"

    class StateEvent(str, enum.Enum):
        REOPEN = "reopen"
        CLOSE = "close"

    @staticmethod
    def search(**filter) -> typing.Generator[clu.ProgressUpdate["Issue"], None, None]:
        import gitlab_api.project

        issues = Client.connection.issues.list(**filter)

        for i, issue in enumerate(issues, 1):
            try:
                project = gitlab_api.project.Project.get(issue.project_id)

                issue = project.get_issue(issue.iid)

                yield clu.ProgressUpdate(issue, i, len(issues))
            except InvalidGitlabProjectError:
                pass

    @staticmethod
    def get_all(issue_list: list[dict]|list[types.SimpleNamespace]) -> typing.Generator[clu.ProgressUpdate["Issue"], None, None]:
        ''' Retrieves all Issues described in the given list, where each Issue
            be a member of a different Project '''
        import gitlab_api.project

        for i, issue in enumerate(issue_list):
            try:
                project = gitlab_api.project.Project.get(issue['project'] if isinstance(issue, dict) else issue.project)
                issue = project.get_issue(issue['iid'] if isinstance(issue, dict) else issue.iid)

                yield clu.ProgressUpdate(issue, i, len(issue_list))
            except InvalidGitlabProjectError:
                pass


    def __init__(self, gl_data, project):
        import gitlab_api as glapi

        super().__init__(gl_data)
        self.project: "glapi.Project" = project
        self._labels: list[str]|None = None
        self._mrs: list["glapi.MR"]|None = None
        self._notes: list["glapi.Note"]|None = None
        self._reactions: list["glapi.Reaction"]|None = None
        self._updated_at: datetime.datetime|None = None
        self._created_at: datetime.datetime|None = None

    @property
    def iid(self) -> int:
        return self.gl_data.iid

    @property
    def ref(self) -> str:
        return f"{self.project.path}#{self.iid}"

    @property
    def title(self) -> str:
        return self.gl_data.title

    @property
    def description(self) -> str|None:
        return self.gl_data.description.strip() if self.gl_data.description else None

    @property
    def assignee(self) -> User|None:
        if self.gl_data.assignee:
            return User.get(self.gl_data.assignee["username"])

    @property
    def state(self) -> "Issue.State":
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
            self._labels = sorted(getattr(self.gl_data, "labels", []))
        return self._labels

    @property
    def filestem(self) -> str:
        return f"{self.project.safe_path}/Issue-{self.iid}"

    @property
    def default_table_attributes(self):
        return Issue.DEFAULT_TABLE_ATTRIBUTES

    def scoped_label(self, scope: str) -> str|None:
        scope = f"{scope}::"
        for label in self.gl_data.labels:
            if label.startswith(scope):
                return label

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
    def reactions(self) -> list[Reaction]:
        if self._reactions is None:
            reaction_data = self.gl_data.awardemojis.list(order_by="created_at", sort="asc", get_all=True)
            self._reactions = []
            for reaction in reaction_data:
                reaction = Reaction(reaction, self)
                self._reactions.append(reaction)

        return self._reactions

    @property
    def last_note(self) -> Note|None:
        if len(self.notes) > 0:
            return self.notes[-1]

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def slug(self) -> str:
        return slugify.slugify(self.title)

    @property
    def mrs(self) -> list[MergeRequest]:
        """Get merge requests related to an gl_data."""
        if self._mrs is None:
            import gitlab_api.project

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
                # NOTE: The MR may actually be associated with another project
                #       (e.g., the Issue may be in a meta-project, whereas the
                #       MR is in the affected repository's project)
                mr_project_id = mr["project_id"]
                mr_iid = mr["iid"]

                try:
                    project = gitlab_api.Project.get(mr_project_id)
                    mr =  project.get_mr(mr_iid)

                    self._mrs.append(mr)
                except MergeRequestNotFoundError as ex:
                    self.logger.warning(f'{self.project.iid}#{self.iid}: Unable to retrieve MR !{mr_iid}')
                    self.logger.warning(mr)

        return self._mrs

    def create_comment(self, comment: str):
        gl_note = self.gl_data.notes.create({"body": comment})
        return Note(gl_note, self)

    def create_reaction(self, name: str):
        gl_reaction = self.gl_data.awardemojis.create({"name": name})
        return Reaction(gl_reaction, gl_reaction)

    def edit(self) -> "Editor":
        return Issue.Editor(self)

    def to_table(self,
                 attributes: list[str]|None = None,
                 nested: bool = False,
                 show_notes=False,
                 show_reactions=False,
                 **kwargs) -> clu.ObjectTable:
        table = super().to_table(attributes=attributes, nested=nested, **kwargs)

        if show_notes:
            for n in self.notes:
                table.add_row(n.title, clu.to_string(n.body))
        if show_reactions:
            for r in self.reactions:
                table.add_row(r.title, clu.to_string(r.name))

        return table

    def print_table(self, attributes: list[str]|None = None, show_notes=False, **kwargs):
        self.to_table(attributes=attributes, show_notes=show_notes, **kwargs).print()

    def __str__(self) -> str:
        return f"{self.project.path}#{self.iid}"

    def delete(self):
        self.gl_data.delete()

    class Editor:
        def __init__(self, issue: "Issue"):
            import gitlab_api as glapi

            self._issue: "Issue" = issue
            self.title: str|None = None
            self.description: str|None = None
            self.state: "Issue.StateEvent|None" = None
            self.assignee: glapi.User|None = None
            self.labels: set["str"] = set(issue.labels)

        def set_scoped_label(self, scoped_label: str):
            try:
                scope, _ = scoped_label.split('::')

                self.labels = set([lbl for lbl in self.labels if not lbl.startswith(f'{scope}::')])
                self.labels.add(scoped_label)

            except ValueError:
                raise RuntimeError(f'Expected argument to be like <scope>::<label>.  Got: {scoped_label}')


        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            if exc_type is not None:
                return

            if self.title:
                self._issue.gl_data.title = self.title
            if self.description:
                self._issue.gl_data.description = self.description
            if self.state:
                self._issue.gl_data.state_event = self.state
            if self.assignee:
                self._issue.gl_data.assignee_ids = [self.assignee.id]

            self._issue.gl_data.labels = sorted(self.labels)

            self._issue.gl_data.save()
            self._issue.logger.info(f"Updated issue #{self._issue.iid}: {self._issue.title}")
