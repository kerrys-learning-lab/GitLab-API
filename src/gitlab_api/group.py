import gitlab as gitlab_lib
import logging
from .client import *
from .exceptions import *

LOGGER = logging.getLogger('gitlab-api')

class Group:

    _CACHE: dict[int, 'Group'] = {}

    @staticmethod
    def get(group_id_or_path) -> 'Group':
        group = Group._get_cached_group(group_id_or_path)
        if not group:
            try:
                gl_group = Client.connection.groups.get(group_id_or_path)
                group = Group(gl_group, Group._GL)
                Group._CACHE[group.full_path] = group
            except gitlab_lib.exceptions.GitlabGetError as ex:
                raise GroupNotFoundError(str(ex))
        return group

    def __init__(self, gl_group):
        self.gl_group = gl_group

    def __getattr__(self, name):
        return self.gl_group.__getattr__(name)

    @staticmethod
    def _get_cached_group(group_id_or_path: int|str) -> 'Group':
        if isinstance(group_id_or_path, str):
            return Group._CACHE.get(group_id_or_path)

        for g in Group._CACHE.values():
            if g.id == group_id_or_path:
                return g
