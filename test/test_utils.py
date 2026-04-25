import datetime
import enum
import json
from unittest.mock import patch
import command_line_utilities as clu
import yaml


class TestFirstMatch:
    def test_found(self):
        result = clu.first_match([1, 2, 3, 4], lambda x: x == 3)
        assert result == 3

    def test_not_found_default_none(self):
        result = clu.first_match([1, 2, 3], lambda x: x == 99)
        assert result is None

    def test_not_found_custom_default(self):
        result = clu.first_match([1, 2, 3], lambda x: x == 99, default="missing")
        assert result == "missing"

    def test_empty_collection(self):
        result = clu.first_match([], lambda x: True)
        assert result is None


class TestToString:
    def test_list(self):
        result = clu.to_string(["a", "b", "c"])
        assert result == "a, b, c"

    def test_timedelta(self):
        td = datetime.timedelta(hours=2, minutes=30)
        result = clu.to_string(td)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_datetime(self):
        dt = datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc)
        result = clu.to_string(dt)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_enum(self):
        class Color(str, enum.Enum):
            RED = "red"

        result = clu.to_string(Color.RED)
        assert result == "red"

    def test_plain_string(self):
        result = clu.to_string("hello world")
        assert result == "hello world"

    def test_none(self):
        result = clu.to_string(None)
        assert result == "None"


class TestGuessIsMarkdown:
    def test_plain_text(self):
        assert clu.guess_is_markdown("Just some plain text.") is False

    def test_header(self):
        assert clu.guess_is_markdown("# A Header\nSome text") is True

    def test_link(self):
        # Inline links within a paragraph are still treated as trivial by markdown-it
        # A standalone link on its own line triggers softbreak or other tokens
        assert clu.guess_is_markdown("[link](http://example.com)\n\n---\n\nMore text") is True

    def test_code_block(self):
        assert clu.guess_is_markdown('```python\nprint("hi")\n```') is True


class TestReadStdin:
    def test_passthrough(self):
        result = clu.click.read_stdin("hello", "prompt")
        assert result == "hello"

    def test_stdin_read(self):
        with patch("sys.stdin") as mock_stdin:
            mock_stdin.read.return_value = "from stdin"
            result = clu.click.read_stdin("stdin", "Enter text")
            assert result == "from stdin"


class TestProgressUpdate:
    def test_attributes(self):
        pu = clu.ProgressUpdate("item", 3, 10)
        assert pu.value == "item"
        assert pu.completed == 3
        assert pu.total == 10


class TestSortOrder:
    def test_values(self):
        assert clu.SortOrder.ASCENDING.value == "asc"
        assert clu.SortOrder.DESCENDING.value == "desc"
