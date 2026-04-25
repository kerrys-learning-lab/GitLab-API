import command_line_utilities as clu
import datetime
import enum
import logging
import gitlab as gitlab_lib
import typing
from .base import Base
from .client import Client
from .exceptions import *

if typing.TYPE_CHECKING:
    from .project import Project

LOGGER = logging.getLogger("gitlab-api")


class Group(Base):
    _CACHE: dict[int, "Group"] = {}

    DEFAULT_TABLE_COLUMNS = [
        'ID',
        'Name',
        'Path',
        'Parent',
        'Num Projects',
    ]

    DEFAULT_TABLE_ATTRIBUTES = [
        'ID',
        'Name',
        'URL',
        'Path',
        'Parent',
    ]

    class Visibility(str, enum.Enum):
        PRIVATE = "private"
        INTERNAL = "internal"
        PUBLIC = "public"

    @staticmethod
    def create(name: str,
               parent: 'Group',
               visibility: 'Group.Visibility' = None,
               description: str = None) -> 'Group':
        visibility = visibility or Group.Visibility.INTERNAL
        payload = {
            "name": name,
            "parent_id": parent.id,
            "visibility": visibility.value,
            "path": name.lower().replace(' ', '-')
        }
        if description:
            payload["description"] = description

        group = Client.connection.groups.create(payload)

        return Group.get(group.id)

    @staticmethod
    def search(**kwargs) -> typing.Generator[clu.ProgressUpdate["Group"], None, None]:
        search_results = Client.connection.groups.list(**kwargs)

        LOGGER.debug(f"Found {len(search_results)} groups. Fetching...")
        for i, group_gl_data in enumerate(search_results, 1):
            group = Group.get(group_gl_data.id)
            yield clu.ProgressUpdate(group, i, len(search_results))

    @staticmethod
    def get(group_id_or_path) -> "Group":
        group = Group._get_cached_group(group_id_or_path)
        if not group:
            try:
                gl_group = Client.connection.groups.get(group_id_or_path)
                group = Group(gl_group)
                Group._CACHE[group.path] = group
            except gitlab_lib.exceptions.GitlabGetError as ex:
                raise GroupNotFoundError(str(ex))
        return group

    def __init__(self, gl_data):
        super().__init__(gl_data)
        self._projects = None
        self._created_at = None
        self._updated_at = None

    @property
    def title(self) -> str:
        return self.name

    @property
    def id(self) -> int:
        return self.gl_data.id

    @property
    def iid(self) -> int:
        # Groups don't have an IID, so we'll just make it a synonym for ID
        return self.id

    @property
    def name(self) -> str:
        return self.gl_data.name

    @property
    def path(self) -> str:
        return self.gl_data.full_path

    @property
    def safe_path(self) -> str:
        return self.gl_data.full_path.replace("/", "--")

    @property
    def filestem(self) -> str:
        return f"Project-{self.safe_path}"

    @property
    def default_table_attributes(self):
        return Group.DEFAULT_TABLE_ATTRIBUTES

    @property
    def url(self) -> str:
        return self.gl_data.web_url

    @property
    def parent(self) -> 'Group':
        if self.gl_data.parent_id:
            return Group.get(self.gl_data.parent_id)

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

    def __str__(self) -> str:
        return self.title

    @property
    def projects(self) -> typing.Generator[clu.ProgressUpdate['Project'], None, None]:
        from .project import Project
        if self._projects is None:
            self._projects = []
            for i, project_gl_data in enumerate(self.gl_data.projects.list(), 1):
                try:
                    project = Project.get(project_gl_data.id)
                    self._projects.append(project)
                    yield clu.ProgressUpdate(project, i, None)
                except InvalidGitlabProjectError:
                    pass
        else:
            for i, project in enumerate(self._projects, 1):
                yield clu.ProgressUpdate(project, i, len(self._projects))

    @property
    def num_projects(self) -> int:
        return len(list(self.projects))

    def to_table(self, attributes: list[str] = None, show_projects=False, **kwargs) -> clu.ObjectTable:
        table = super().to_table(attributes=attributes, **kwargs)

        if show_projects:
            for p in self.projects:
                table.add_row(p.value.title,
                              p.value.to_table(nested=True))

        return table

    def print_table(self, attributes: list[str] = None, show_projects=False, **kwargs):
        self.to_table(attributes=attributes, show_projects=show_projects, **kwargs).print()

    @staticmethod
    def _get_cached_group(group_id_or_path: int | str) -> "Group":
        if isinstance(group_id_or_path, str):
            return Group._CACHE.get(group_id_or_path)

        for g in Group._CACHE.values():
            if g.id == group_id_or_path:
                return g
