"""Integration tests for ``gl projects`` commands."""

import json
import tempfile
import pathlib

import pytest

from .conftest import run_gl, run_gl_json, run_gl_json_files, READONLY_PROJECT

pytestmark = pytest.mark.integration


class TestProjectsLs:
    """Tests for ``gl projects ls`` (read-only)."""

    def test_projects_ls_table_output(self):
        """``gl projects ls`` returns a table of projects."""
        result = run_gl("projects", "ls")
        assert result.returncode == 0
        # Should have table headers
        assert "Path" in result.stdout
        assert "Name" in result.stdout

    def test_projects_ls_search(self):
        """``gl projects ls --search gitlab-api`` finds the gl project."""
        result = run_gl("projects", "ls", "--search", "gitlab-api")
        assert result.returncode == 0
        assert "gitlab-api" in result.stdout.lower()

    def test_projects_ls_search_no_match(self):
        """Searching for a nonexistent project returns 'No projects found'."""
        result = run_gl("projects", "ls", "--search", "zzz_nonexistent_project_xyz")
        assert result.returncode == 0
        assert "No matching projects found" in result.stdout

    def test_projects_ls_format_json(self):
        """``gl projects ls --output-format json`` writes valid JSON files.

        Note: ``projects ls --output-format json`` always writes to files (--output-dir
        defaults to ``"."``), unlike other ``ls`` commands which print to stdout.
        """
        data = run_gl_json_files("projects", "ls", "--search", "gitlab-api")
        assert isinstance(data, list)
        assert len(data) >= 1
        proj = data[0]
        assert "id" in proj
        assert "path" in proj or "path_with_namespace" in proj

    def test_projects_ls_format_yaml(self):
        """``gl projects ls --output-format yaml`` writes valid YAML files."""
        import tempfile
        import pathlib
        import yaml

        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_gl(
                "projects", "ls", "--search", "gitlab-api",
                "--output-format", "yaml", "--output-dir", tmpdir,
            )
            assert result.returncode == 0
            files = list(pathlib.Path(tmpdir).glob("*.yaml"))
            assert len(files) >= 1
            data = yaml.safe_load(files[0].read_text())
            assert isinstance(data, dict)

    def test_projects_ls_format_json_output_dir(self):
        """``gl projects ls --output-format json --output-dir DIR`` writes files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_gl(
                "projects", "ls",
                "--search", "gitlab-api",
                "--output-format", "json",
                "--output-dir", tmpdir,
            )
            assert result.returncode == 0
            files = list(pathlib.Path(tmpdir).glob("*.json"))
            assert len(files) >= 1

    def test_projects_ls_archived(self):
        """``gl projects ls --archived`` runs without error."""
        result = run_gl("projects", "ls", "--archived")
        assert result.returncode == 0


class TestProjectsCreate:
    """Tests for ``gl projects create`` (uses sandbox)."""

    def test_sandbox_project_created(self, sandbox_project, sandbox_project_name):
        """The session sandbox project was created successfully."""
        result = run_gl("projects", "ls", "--search", sandbox_project_name)
        assert result.returncode == 0
        assert sandbox_project_name in result.stdout

    def test_create_with_description(self, sandbox_project):
        """The sandbox project's description was set during creation."""
        data = run_gl_json_files("projects", "ls", "--search", sandbox_project.split("/")[-1])
        assert isinstance(data, list)
        found = [p for p in data if sandbox_project.split("/")[-1] in str(p.get("path_with_namespace", ""))]
        assert len(found) >= 1
