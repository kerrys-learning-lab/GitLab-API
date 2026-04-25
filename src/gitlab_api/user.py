import datetime
import logging
import typing
import command_line_utilities as clu
import gitlab

from .base import *
from .client import *
from .exceptions import *

LOGGER = logging.getLogger("gitlab-api")


class User(Base):
    _CACHE: dict[str, "User"] = {}

    DEFAULT_TABLE_COLUMNS = [
        "ID",
        "Name",
        "Username",
        "Email",
    ]

    DEFAULT_TABLE_ATTRIBUTES = [
        'ID',
        'Name',
        'Username',
        'Email',
    ]

    @staticmethod
    def search(**kwargs) -> typing.Generator[clu.ProgressUpdate["User"], None, None]:
        search_results = Client.connection.users.list(get_all=True, **kwargs)
        LOGGER.debug(f"Found {len(search_results)} users. Fetching...")

        for i, user_gl_data in enumerate(search_results, 1):
            user = User.get(user_gl_data.id)
            yield clu.ProgressUpdate(user, i, len(search_results))

    @staticmethod
    def get(user_id_or_name: int | str) -> "User":
        user = User._get_cached_user(user_id_or_name)
        if not user:
            try:
                LOGGER.debug(f"Retrieving user: {user_id_or_name}")
                if isinstance(user_id_or_name, str):
                    gl_datas = Client.connection.users.list(username=user_id_or_name)
                    if len(gl_datas) < 1:
                        raise UserNotFoundError(user_id_or_name)
                    gl_data = gl_datas[0]
                else:
                    gl_data = Client.connection.users.get(user_id_or_name)

                user = User(gl_data)

                User._CACHE[user.username] = user
                LOGGER.debug(f"Retrieved user: {user.username} [{user.id}]")
            except gitlab.exceptions.GitlabGetError as ex:
                raise UserNotFoundError(str(ex))

        return user

    def __init__(self, gl_data):
        super().__init__(gl_data)
        self._updated_at = None
        self._last_signin = None

    @property
    def id(self) -> int:
        return self.gl_data.id

    @property
    def username(self) -> str:
        return "<place-holder>" if "placeholder" in self.gl_data.username else self.gl_data.username

    @property
    def title(self) -> str:
        return self.username

    @property
    def name(self) -> str:
        return self.gl_data.name

    @property
    def email(self) -> str:
        return self.gl_data.email

    @property
    def locked(self) -> bool:
        return self.gl_data.locked

    @property
    def admin(self) -> bool:
        return self.gl_data.is_admin

    @property
    def state(self) -> str:
        # Like: 'active'
        return self.gl_data.state

    @property
    def created_at(self) -> datetime.datetime:
        if not self._created_at:
            self._created_at = self._extract_date(self.gl_data.created_at)
        return self._created_at

    @property
    def last_signin(self) -> datetime.datetime:
        if not self._last_signin:
            self._last_signin = self._extract_date(self.gl_data.last_sign_in_at)
        return self._last_signin

    @property
    def filestem(self) -> str:
        return f"User-{self.username}"

    @property
    def default_table_attributes(self) -> list[str]:
        return User.DEFAULT_TABLE_ATTRIBUTES

    def __str__(self) -> str:
        return self.username

    @staticmethod
    def _get_cached_user(user_id_or_name: int | str) -> "User":
        if isinstance(user_id_or_name, str):
            return User._CACHE.get(user_id_or_name)

        for p in User._CACHE.values():
            if p.id == user_id_or_name:
                return p
