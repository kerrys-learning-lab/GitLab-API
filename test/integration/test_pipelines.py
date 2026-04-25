"""Integration tests for ``gl pipelines`` commands.

These are read-only tests against the well-known gitlab-api project which
should have at least a few pipeline runs.

Note: In the dev version, ``pipelines ls`` uses ``--project`` as an option,
not a positional argument.
"""

import json

import pytest

from .conftest import run_gl, run_gl_json, READONLY_PROJECT

pytestmark = pytest.mark.integration


class TestPipelinesLs:
    """Tests for ``gl pipelines ls``."""

    def test_pipelines_ls_table(self):
        """``gl pipelines ls --project PROJECT`` returns a table."""
        result = run_gl("pipelines", "ls", "--project", READONLY_PROJECT)
        assert result.returncode == 0

    def test_pipelines_ls_global(self):
        """``gl pipelines ls`` (no project) runs without error."""
        result = run_gl("pipelines", "ls")
        assert result.returncode == 0

    def test_pipelines_ls_limit(self):
        """``gl pipelines ls --limit 2`` restricts results."""
        result = run_gl("pipelines", "ls", "--project", READONLY_PROJECT, "--limit", "2")
        assert result.returncode == 0

    def test_pipelines_ls_ref(self):
        """``gl pipelines ls --ref main`` filters by branch."""
        result = run_gl("pipelines", "ls", "--project", READONLY_PROJECT, "--ref", "main")
        assert result.returncode == 0

    def test_pipelines_ls_status_success(self):
        """``gl pipelines ls --status success`` filters by status."""
        result = run_gl(
            "pipelines", "ls", "--project", READONLY_PROJECT,
            "--status", "success",
        )
        assert result.returncode == 0

    def test_pipelines_ls_format_json(self):
        """``gl pipelines ls --output-format json`` outputs valid JSON."""
        data = run_gl_json("pipelines", "ls", "--project", READONLY_PROJECT)
        assert isinstance(data, list)

    def test_pipelines_ls_format_yaml(self):
        """``gl pipelines ls --output-format yaml`` outputs valid YAML."""
        import yaml

        result = run_gl("pipelines", "ls", "--project", READONLY_PROJECT, "--output-format", "yaml")
        assert result.returncode == 0
        data = yaml.safe_load_all(result.stdout)
        assert len(list(data)) > 0

    def test_pipelines_ls_columns(self):
        """``gl pipelines ls --columns id,status,ref`` restricts columns."""
        result = run_gl(
            "pipelines", "ls", "--project", READONLY_PROJECT,
            "--columns", "id,status,ref",
        )
        assert result.returncode == 0

    def test_pipelines_ls_exclude_project(self):
        """``gl pipelines ls --exclude-project ...`` runs without error."""
        result = run_gl(
            "pipelines", "ls",
            "--exclude-project", "nonexistent-project",
        )
        assert result.returncode == 0


class TestPipelinesGet:
    """Tests for ``gl pipelines get PROJECT IID``."""

    @pytest.fixture(scope="class")
    def latest_pipeline_iid(self):
        """Get the IID of the most recent pipeline in the readonly project."""
        data = run_gl_json("pipelines", "ls", "--project", READONLY_PROJECT, "--limit", "1")
        if not data:
            pytest.skip("No pipelines found in readonly project")
        return data[0]["iid"]

    def test_pipelines_get_table(self, latest_pipeline_iid):
        """``gl pipelines get PROJECT IID`` shows pipeline detail."""
        result = run_gl("pipelines", "get", READONLY_PROJECT, str(latest_pipeline_iid))
        assert result.returncode == 0

    def test_pipelines_get_format_json(self, latest_pipeline_iid):
        """``gl pipelines get --output-format json`` returns valid JSON.

        Note: ``Base.dump()`` writes to stderr by default.
        """
        result = run_gl(
            "pipelines", "get",
            READONLY_PROJECT, str(latest_pipeline_iid),
            "--output-format", "json",
        )
        assert result.returncode == 0
        text = result.stdout.strip() or result.stderr.strip()
        data = json.loads(text)
        assert isinstance(data, dict)

    def test_pipelines_get_show_jobs(self, latest_pipeline_iid):
        """``gl pipelines get --show-jobs`` includes job info."""
        result = run_gl(
            "pipelines", "get",
            READONLY_PROJECT, str(latest_pipeline_iid),
            "--show-jobs",
        )
        assert result.returncode == 0
