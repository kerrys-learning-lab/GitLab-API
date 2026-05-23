import abc
import command_line_utilities as clu
import datetime
import logging
import pathlib
import sys
import typing
import zoneinfo

import rich.markdown

import command_line_utilities as clu
from .enums import *


class Base(abc.ABC):

    FIELD_TRANSFORMATIONS = {
        "md": rich.markdown.Markdown,
        "str": clu.to_string,
    }

    def __init__(self, gl_data):
        self.logger = clu.Logger.get("gitlab-api")
        self.gl_data = gl_data

    def __getattr__(self, name: str):
        for suffix, transform in Base.FIELD_TRANSFORMATIONS.items():
            real_field_name = name.removesuffix(f"_{suffix}")
            if real_field_name != name:
                real_field_value = getattr(self, real_field_name)
                return transform(real_field_value)

        self.logger.warning(
            f"Derived class '{self.__class__.__name__}' should declare all attributes "
            f"public attributes, including '{name}'."
        )

        return self.gl_data.__getattr__(name)

    @property
    def entity_type(self) -> EntityType:
        return EntityType(self.__class__.__name__)

    def asdict(self) -> dict:
        return self.gl_data.asdict()

    def _extract_date(self, value: str) -> datetime.datetime:
        dt = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        dt = dt.replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
        dt = dt.astimezone(zoneinfo.ZoneInfo("America/Denver"))
        return dt

    def to_table(self,
                 attributes: list[str]|None = None,
                 nested: bool = False,
                 **kwargs) -> clu.ObjectTable:
        table = clu.ObjectTable.create_nested(self.title) if nested else clu.ObjectTable.create(self.title)
        table.add_attributes(self,
                             attributes or self.default_table_attributes)
        return table

    def print_table(self, attributes: list[str]|None = None, **kwargs):
        self.to_table(attributes=attributes, **kwargs).print()

    def dump(self, format: clu.OutputFormat) -> str:
        return clu.dump(self.asdict(), format)

    def write(self, format: clu.OutputFormat, path: pathlib.Path) -> pathlib.Path:
        return clu.write(self.asdict(), format, path / self.filestem)

    def stream(self, format: clu.OutputFormat, stream: typing.IO = sys.stdout):
        clu.stream(self.asdict(), format, stream=stream)

    @property
    @abc.abstractmethod
    def filestem(self) -> str:
        ''' Filesystem-safe stem used when persisting this object to disk '''

    @property
    @abc.abstractmethod
    def title(self) -> str:
        ''' Human-readable title of this object '''

    @property
    @abc.abstractmethod
    def default_table_attributes(self) -> list[str]:
        ''' Default attributes to list when an object is printed using a Table '''
