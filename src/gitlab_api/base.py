import datetime
import logging
import pathlib
import sys
import zoneinfo

import rich.box
import rich.markdown
import rich.table

from .utils import *

LOGGER = logging.getLogger("gitlab-api")


class Base:
    DEFAULT_NESTED_TABLE_KWARGS = {
        "show_header": False,
        "box": rich.box.SIMPLE,
    }

    FIELD_TRANSFORMATIONS = {
        "md": rich.markdown.Markdown,
        "str": to_string,
    }

    def __init__(self, gl_data):
        self.gl_data = gl_data

    def __getattr__(self, name: str):
        for suffix, transform in Base.FIELD_TRANSFORMATIONS.items():
            real_field_name = name.removesuffix(f"_{suffix}")
            if real_field_name != name:
                real_field_value = getattr(self, real_field_name)
                return transform(real_field_value)

        LOGGER.warning(
            f"Derived class '{self.__class__.__name__}' should declare all attributes "
            f"public attributes, including '{name}'."
        )
        return self.gl_data.__getattr__(name)

    def asdict(self) -> dict:
        return self.gl_data.asdict()

    def _extract_date(self, value: str) -> datetime.datetime:
        dt = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        dt = dt.replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
        dt = dt.astimezone(zoneinfo.ZoneInfo("America/Denver"))
        return dt

    def dump(self, format: OutputFormat, file=sys.stderr):
        print(format.to_string(self.gl_data.asdict()), file=file)

    def _write(self, path: pathlib.Path, format: OutputFormat) -> pathlib.Path:
        with open(path, "w") as fd:
            self.dump(format, file=fd)
        return path

    def _create_table(self, title, attributes: list[str], **kwargs) -> rich.table:
        # Allow title=False to disable the title, but title=None uses default
        title = None if title is False else (title or self.title)
        table = rich.table.Table("Attribute", "Value", title=title, **kwargs)
        return self._add_to_table(table, attributes)

    def _nested_table(self, attributes, **kwargs) -> rich.table:
        kwargs = Base.DEFAULT_NESTED_TABLE_KWARGS | kwargs
        return self._create_table(False, attributes, **kwargs)

    def _add_to_table(self, table: rich.table, attributes: list[str], prefix: str = None) -> rich.table:
        for attr in attributes:
            attr_column_text = f"{prefix} - {attr}" if prefix else attr
            attr_name = Base.sanitize_attr_name(attr)
            attr_value = getattr(self, attr_name)
            attr_value = to_string(attr_value)

            table.add_row(attr_column_text, attr_value)

        return table

    @staticmethod
    def sanitize_attr_name(attr_name: str) -> str:
        return attr_name.lower().replace(" ", "_")

    @staticmethod
    def print_table(title: str, attributes: list[str], values: list, stderr=False):
        console = rich.console.Console(stderr=stderr)
        table = rich.table.Table(*attributes, title=title)

        for v in values:
            row = []
            for attr in attributes:
                attr = Base.sanitize_attr_name(attr)
                row.append(getattr(v, f"{attr}_str", None))
            table.add_row(*row)
        console.print(table)
