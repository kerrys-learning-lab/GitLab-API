import datetime
import rich.table
from .base import *
from .user import *

class Note(Base):

    DEFAULT_TABLE_ATTRIBUTES = [
        'ID',
        'Author',
        'Created at',
        'Body',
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
    def body(self) -> str:
        return self.gl_data.body

    @property
    def author(self) -> User:
        return User.get(self.gl_data.author['username'])

    @property
    def system(self) -> bool:
        return self.gl_data.system

    @property
    def resolvable(self) -> bool:
        return self.gl_data.get("resolvable")

    @property
    def resolved(self) -> bool:
        return self.gl_data.get("resolved")

    @property
    def created_at(self) -> datetime.datetime:
        if not self._created_at:
            self._created_at = self._extract_date(self.gl_issue.created_at)
        return self._created_at

    @property
    def updated_at(self) -> datetime.datetime:
        if not self._updated_at:
            self._updated_at = self._extract_date(self.gl_issue.updated_at)
        return self._updated_at

    @property
    def title(self) -> str:
        return f'{self.author.username} - {self.created_at}'

    def table(self, attributes: list[str] = None, title=None, **kwargs) -> rich.table:
        return self._create_table(title,
                                  attributes or Note.DEFAULT_TABLE_ATTRIBUTES,
                                  **kwargs)

    def nested_table(self, attributes: list[str] = None, **kwargs) -> rich.table:
        return self._nested_table(attributes or Note.DEFAULT_TABLE_ATTRIBUTES,
                                  **kwargs)
