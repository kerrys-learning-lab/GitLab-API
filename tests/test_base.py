import datetime
import io
import json
import yaml
import zoneinfo
import pytest
from unittest.mock import MagicMock, patch
from gitlab_api.base import Base
from gitlab_api.utils import OutputFormat


class TestGetattr:
    def test_md_suffix(self):
        gl_data = MagicMock()
        gl_data.asdict.return_value = {}
        b = Base(gl_data)
        b.description = '# Hello'
        import rich.markdown
        result = b.description_md
        assert isinstance(result, rich.markdown.Markdown)

    def test_str_suffix(self):
        gl_data = MagicMock()
        gl_data.asdict.return_value = {}
        b = Base(gl_data)
        b.title = 'hello'
        result = b.title_str
        # to_string returns the string itself for plain text
        assert result == 'hello'

    def test_fallthrough_to_gl_data(self):
        gl_data = MagicMock()
        gl_data.asdict.return_value = {}
        b = Base(gl_data)
        # Accessing an unknown attr should delegate to gl_data.__getattr__
        # MagicMock will return a MagicMock for any attribute access
        result = b.some_unknown_attr
        assert result is not None


class TestExtractDate:
    def test_parses_iso_date_with_z(self):
        gl_data = MagicMock()
        b = Base(gl_data)
        result = b._extract_date('2024-01-15T10:30:00Z')
        assert isinstance(result, datetime.datetime)
        assert result.tzinfo == zoneinfo.ZoneInfo('America/Denver')

    def test_parses_iso_date_with_offset(self):
        gl_data = MagicMock()
        b = Base(gl_data)
        result = b._extract_date('2024-01-15T10:30:00+00:00')
        assert isinstance(result, datetime.datetime)
        assert result.tzinfo == zoneinfo.ZoneInfo('America/Denver')


class TestSanitizeAttrName:
    def test_lowercases(self):
        assert Base.sanitize_attr_name('Title') == 'title'

    def test_replaces_spaces(self):
        assert Base.sanitize_attr_name('Created at') == 'created_at'

    def test_combined(self):
        assert Base.sanitize_attr_name('Source Branch') == 'source_branch'


class TestDump:
    def test_json_output(self):
        gl_data = MagicMock()
        gl_data.asdict.return_value = {'key': 'value'}
        b = Base(gl_data)
        output = io.StringIO()
        b.dump(OutputFormat.JSON, file=output)
        result = json.loads(output.getvalue())
        assert result == {'key': 'value'}

    def test_yaml_output(self):
        gl_data = MagicMock()
        gl_data.asdict.return_value = {'key': 'value'}
        b = Base(gl_data)
        output = io.StringIO()
        b.dump(OutputFormat.YAML, file=output)
        result = yaml.safe_load(output.getvalue())
        assert result == {'key': 'value'}


class TestWrite:
    def test_creates_file(self, tmp_path):
        gl_data = MagicMock()
        gl_data.asdict.return_value = {'key': 'value'}
        b = Base(gl_data)
        output_path = tmp_path / 'test.json'
        result = b._write(output_path, OutputFormat.JSON)
        assert result == output_path
        assert output_path.exists()
        content = json.loads(output_path.read_text())
        assert content == {'key': 'value'}
