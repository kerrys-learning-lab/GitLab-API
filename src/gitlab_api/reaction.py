import datetime

from .base import *
from .user import *


class Reaction(Base):
    DEFAULT_TABLE_ATTRIBUTES = [
        "ID",
        "User",
        "Created at",
        "Name",
    ]

    def __init__(self, gl_data, parent):
        super().__init__(gl_data)
        self.gl_data = gl_data
        self.parent = parent
        self._updated_at = None
        self._created_at = None

    @property
    def id(self) -> int:
        return self.gl_data.id

    @property
    def name(self) -> str:
        return self.gl_data.name

    @property
    def user(self) -> User:
        return User.get(self.gl_data.user["username"])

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
    def title(self) -> str:
        return f"{self.user.username} - {self.created_at}"

    @property
    def filestem(self) -> str:
        return f"Reaction-{self.id}"

    @property
    def default_table_attributes(self):
        return Reaction.DEFAULT_TABLE_ATTRIBUTES
