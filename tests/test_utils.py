import datetime
import enum
import json
import yaml
import pytest
from unittest.mock import patch, MagicMock
from gitlab_api.utils import (
    first_match,
    OutputFormat,
    SortOrder,
    ProgressUpdate,
    read_stdin,
    guess_is_markdown,
    to_string,
)


class TestFirstMatch:
    def test_found(self):
        result = first_match([1, 2, 3, 4], lambda x: x == 3)
        assert result == 3

    def test_not_found_default_none(self):
        result = first_match([1, 2, 3], lambda x: x == 99)
        assert result is None

    def test_not_found_custom_default(self):
        result = first_match([1, 2, 3], lambda x: x == 99, default='missing')
        assert result == 'missing'

    def test_empty_collection(self):
        result = first_match([], lambda x: True)
        assert result is None


class TestOutputFormat:
    def test_json_serialization(self):
        data = {'key': 'value', 'num': 42}
        result = OutputFormat.JSON.to_string(data)
        parsed = json.loads(result)
        assert parsed == data

    def test_yaml_serialization(self):
        data = {'key': 'value', 'num': 42}
        result = OutputFormat.YAML.to_string(data)
        parsed = yaml.safe_load(result)
        assert parsed == data

    def test_enum_values(self):
        assert OutputFormat.JSON.value == 'json'
        assert OutputFormat.YAML.value == 'yaml'


class TestToString:
    def test_list(self):
        result = to_string(['a', 'b', 'c'])
        assert result == 'a, b, c'

    def test_timedelta(self):
        td = datetime.timedelta(hours=2, minutes=30)
        result = to_string(td)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_datetime(self):
        dt = datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc)
        result = to_string(dt)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_enum(self):
        class Color(str, enum.Enum):
            RED = 'red'
        result = to_string(Color.RED)
        assert result == 'red'

    def test_plain_string(self):
        result = to_string('hello world')
        assert result == 'hello world'

    def test_markdown_string(self):
        result = to_string('# Header\nSome text')
        # Returns a Markdown object
        import rich.markdown
        assert isinstance(result, rich.markdown.Markdown)

    def test_none(self):
        result = to_string(None)
        assert result == 'None'


class TestGuessIsMarkdown:
    def test_plain_text(self):
        assert guess_is_markdown('Just some plain text.') is False

    def test_header(self):
        assert guess_is_markdown('# A Header\nSome text') is True

    def test_link(self):
        # Inline links within a paragraph are still treated as trivial by markdown-it
        # A standalone link on its own line triggers softbreak or other tokens
        assert guess_is_markdown('[link](http://example.com)\n\n---\n\nMore text') is True

    def test_code_block(self):
        assert guess_is_markdown('```python\nprint("hi")\n```') is True


class TestReadStdin:
    def test_passthrough(self):
        result = read_stdin('hello', 'prompt')
        assert result == 'hello'

    def test_stdin_read(self):
        with patch('sys.stdin') as mock_stdin:
            mock_stdin.read.return_value = 'from stdin'
            result = read_stdin('--', 'Enter text')
            assert result == 'from stdin'


class TestProgressUpdate:
    def test_attributes(self):
        pu = ProgressUpdate('item', 3, 10)
        assert pu.value == 'item'
        assert pu.completed == 3
        assert pu.total == 10


class TestSortOrder:
    def test_values(self):
        assert SortOrder.ASCENDING.value == 'asc'
        assert SortOrder.DESCENDING.value == 'desc'
