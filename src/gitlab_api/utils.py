import datetime
import enum
import json
import sys
import typing

import humanize
import markdown_it
import rich.markdown
import yaml


def first_match(collection: list, assertion, default=None):
    return next((item for item in collection if assertion(item)), default)


class OutputFormat(str, enum.Enum):
    JSON = "json"
    YAML = "yaml"

    def to_string(self, value: dict) -> str:
        if self.value == "json":
            return json.dumps(value, indent=4)
        else:
            return yaml.dump(value, default_flow_style=False, sort_keys=False)


class SortOrder(str, enum.Enum):
    ASCENDING = "asc"
    DESCENDING = "desc"


T = typing.TypeVar("T")


class ProgressUpdate(typing.Generic[T]):
    def __init__(self, value: T, completed: int, total: int):
        self.value: T = value
        self.completed: int = completed
        self.total: int = total


def read_stdin(value: str, prompt: str) -> str:
    """If value is '--', read from stdin; otherwise return as-is."""
    if value != "--":
        return value

    print(f"{prompt}.  New-line/LF is allowed.  Use CTRL-D on a blank line to end", file=sys.stderr)
    print("-----", file=sys.stderr)
    return sys.stdin.read()


def guess_is_markdown(value: str) -> bool:
    md = markdown_it.MarkdownIt()
    tokens = md.parse(value)
    trivial_types = {"paragraph_open", "inline", "text", "paragraph_close"}
    for t in tokens:
        if t.type not in trivial_types and not (t.type == "inline" and not t.children):
            return True
    return False


def to_string(value) -> str:
    if isinstance(value, list):
        return ", ".join([to_string(v) for v in value])
    if isinstance(value, datetime.timedelta):
        return humanize.naturaldelta(value)
    if isinstance(value, datetime.datetime):
        return humanize.naturaltime(value)
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, str):
        if guess_is_markdown(value):
            return rich.markdown.Markdown(value)
        return value

    return str(value)
