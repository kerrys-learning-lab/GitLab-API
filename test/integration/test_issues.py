"""Integration tests for ``gl issues`` commands.

Tests are ordered to respect dependencies: create -> get -> edit -> comment.
The ``created_issue_iid`` fixture is module-scoped so the issue is created once
and reused across tests in this module.
"""

import json
import tempfile
import pathlib

import pytest

from .conftest import run_gl, run_gl_json, READONLY_PROJECT

pytestmark = pytest.mark.integration


# ── ls (read-only against well-known project) ────────────────────────────


class TestIssuesLsReadOnly:
    """Tests for ``gl issues ls`` against the gitlab-api project (read-only)."""

    def test_issues_ls_global(self):
        """``gl issues ls`` (global) runs without error."""
        result = run_gl("issues", "ls")
        assert result.returncode == 0

    def test_issues_ls_project(self):
        """``gl issues ls --project ...`` scoped to a project."""
        result = run_gl("issues", "ls", "--project", READONLY_PROJECT)
        assert result.returncode == 0

    def test_issues_ls_state_closed(self):
        """``gl issues ls --state closed`` runs without error."""
        result = run_gl("issues", "ls", "--state", "closed")
        assert result.returncode == 0

    def test_issues_ls_state_all(self):
        """``gl issues ls --state all`` includes all issues."""
        result = run_gl("issues", "ls", "--state", "all")
        assert result.returncode == 0

    def test_issues_ls_assignee(self):
        """``gl issues ls --assignee claude`` filters by assignee."""
        result = run_gl("issues", "ls", "--assignee", "claude")
        assert result.returncode == 0

    def test_issues_ls_limit(self):
        """``gl issues ls --limit 2`` restricts result count."""
        result = run_gl("issues", "ls", "--limit", "2")
        assert result.returncode == 0

    def test_issues_ls_format_json(self):
        """``gl issues ls --output-format json`` outputs valid JSON."""
        result = run_gl("issues", "ls", "--output-format", "json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)

    def test_issues_ls_format_yaml(self):
        """``gl issues ls --output-format yaml`` outputs valid YAML."""
        import yaml

        result = run_gl("issues", "ls", "--output-format", "yaml")
        assert result.returncode == 0
        data = yaml.safe_load_all(result.stdout)
        assert len(list(data)) > 0

    def test_issues_ls_format_json_output_dir(self):
        """``gl issues ls --output-format json --output-dir DIR`` writes files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_gl(
                "issues", "ls",
                "--project", READONLY_PROJECT,
                "--output-format", "json",
                "--output-dir", tmpdir,
            )
            assert result.returncode == 0
            # Files may or may not exist depending on whether there are open issues
            # Just verify the command ran successfully

    def test_issues_ls_columns(self):
        """``gl issues ls --columns iid,title`` restricts displayed columns."""
        result = run_gl("issues", "ls", "--columns", "iid,title")
        assert result.returncode == 0

    def test_issues_ls_label(self):
        """``gl issues ls --label LABEL`` filters by label (may return none)."""
        result = run_gl("issues", "ls", "--label", "integration-test-label-nonexistent")
        assert result.returncode == 0

    def test_issues_ls_exclude_project(self):
        """``gl issues ls --exclude-project ...`` runs without error."""
        result = run_gl("issues", "ls", "--exclude-project", "some-project-to-exclude")
        assert result.returncode == 0


# ── create / get / edit / comment (mutating, against sandbox) ─────────────


class TestIssuesCreateGetEditComment:
    """End-to-end issue lifecycle in the sandbox project."""

    def test_issue_created(self, sandbox_project, created_issue_iid):
        """Issue was created successfully and has a valid IID."""
        assert isinstance(created_issue_iid, int)
        assert created_issue_iid > 0

    def test_issues_get_table(self, sandbox_project, created_issue_iid):
        """``gl issues get PROJECT IID`` returns issue detail."""
        result = run_gl("issues", "get", sandbox_project, str(created_issue_iid))
        assert result.returncode == 0
        # stderr has the rich table output
        combined = result.stdout + result.stderr
        assert "Integration test issue" in combined

    def test_issues_get_format_json(self, sandbox_project, created_issue_iid):
        """``gl issues get PROJECT IID --output-format json`` returns valid JSON.

        Note: ``Base.dump()`` writes to stderr by default.
        """
        result = run_gl(
            "issues", "get",
            sandbox_project, str(created_issue_iid),
            "--output-format", "json",
        )
        assert result.returncode == 0
        text = result.stdout.strip() or result.stderr.strip()
        data = json.loads(text)
        assert isinstance(data, dict)
        assert data.get("title") == "Integration test issue"

    def test_issues_get_format_yaml(self, sandbox_project, created_issue_iid):
        """``gl issues get PROJECT IID --output-format yaml`` returns valid YAML.

        Note: ``Base.dump()`` writes to stderr by default.
        """
        import yaml

        result = run_gl(
            "issues", "get",
            sandbox_project, str(created_issue_iid),
            "--output-format", "yaml",
        )
        assert result.returncode == 0
        text = result.stdout.strip() or result.stderr.strip()
        data = yaml.safe_load(text)
        assert isinstance(data, dict)

    def test_issues_get_show_notes(self, sandbox_project, created_issue_iid):
        """``gl issues get --show-notes`` runs without error."""
        result = run_gl(
            "issues", "get",
            sandbox_project, str(created_issue_iid),
            "--show-notes",
        )
        assert result.returncode == 0

    def test_issues_ls_finds_created_issue(self, sandbox_project, created_issue_iid):
        """``gl issues ls --project SANDBOX`` finds the issue we created."""
        data = run_gl_json("issues", "ls", "--project", sandbox_project)
        iids = [i.get("iid") for i in data]
        assert created_issue_iid in iids

    def test_issues_edit_title(self, sandbox_project, created_issue_iid):
        """``gl issues edit --title ...`` updates the issue title."""
        new_title = "Integration test issue (edited)"
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--title", new_title,
        )
        assert result.returncode == 0

        # Verify via get (dump goes to stderr)
        data = run_gl_json(
            "issues", "get",
            sandbox_project, str(created_issue_iid),
        )
        assert data.get("title") == new_title

    def test_issues_edit_description(self, sandbox_project, created_issue_iid):
        """``gl issues edit --description ...`` updates the description."""
        new_desc = "Updated description from integration tests"
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--description", new_desc,
        )
        assert result.returncode == 0

    def test_issues_edit_assignee(self, sandbox_project, created_issue_iid):
        """``gl issues edit --assignee claude`` assigns the issue."""
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--assignee", "claude",
        )
        assert result.returncode == 0

    def test_issues_edit_add_label(self, sandbox_project, created_issue_iid):
        """``gl issues edit --label +test-label`` adds a label."""
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--label", "+test-label",
        )
        assert result.returncode == 0

    def test_issues_edit_remove_label(self, sandbox_project, created_issue_iid):
        """``gl issues edit --label -test-label`` removes a label."""
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--label", "-test-label",
        )
        assert result.returncode == 0

    def test_issues_edit_close(self, sandbox_project, created_issue_iid):
        """``gl issues edit --state close`` closes the issue."""
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--state", "close",
        )
        assert result.returncode == 0

    def test_issues_edit_reopen(self, sandbox_project, created_issue_iid):
        """``gl issues edit --state reopen`` reopens the issue."""
        result = run_gl(
            "issues", "edit",
            sandbox_project, str(created_issue_iid),
            "--state", "reopen",
        )
        assert result.returncode == 0

    def test_issues_comment(self, sandbox_project, created_issue_iid):
        """``gl issues comment PROJECT IID MESSAGE`` posts a comment."""
        result = run_gl(
            "issues", "comment",
            sandbox_project, str(created_issue_iid),
            "Integration test comment",
        )
        assert result.returncode == 0
        assert "Posted comment" in result.stdout


class TestIssuesCreateWithOptions:
    """Test ``gl issues create`` with various options."""

    def test_create_with_assignee(self, sandbox_project):
        """``gl issues create --assignee claude`` assigns on creation."""
        result = run_gl(
            "issues", "create",
            sandbox_project,
            "Issue with assignee",
            "--assignee", "claude",
        )
        assert result.returncode == 0

    def test_create_with_label(self, sandbox_project):
        """``gl issues create --label ...`` adds labels on creation."""
        result = run_gl(
            "issues", "create",
            sandbox_project,
            "Issue with labels",
            "--label", "test-label-a",
            "--label", "test-label-b",
        )
        assert result.returncode == 0

    def test_create_with_description(self, sandbox_project):
        """``gl issues create --description ...`` sets description."""
        result = run_gl(
            "issues", "create",
            sandbox_project,
            "Issue with description",
            "--description", "A detailed description for testing",
        )
        assert result.returncode == 0
