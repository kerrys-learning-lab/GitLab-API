"""Integration tests for ``gl mrs`` commands.

Tests are ordered to respect dependencies: create branch -> create MR -> get -> comment -> merge.
The ``test_branch`` and ``created_mr_iid`` fixtures are module-scoped.
"""

import json

import pytest

from .conftest import run_gl, run_gl_json, READONLY_PROJECT

pytestmark = pytest.mark.integration


# ── ls (read-only) ───────────────────────────────────────────────────────


class TestMrsLsReadOnly:
    """Tests for ``gl mrs ls`` (read-only)."""

    def test_mrs_ls_global(self):
        """``gl mrs ls`` (no project) runs without error."""
        result = run_gl("mrs", "ls")
        assert result.returncode == 0

    def test_mrs_ls_project(self):
        """``gl mrs ls PROJECT`` scoped to a project."""
        result = run_gl("mrs", "ls", "--project", READONLY_PROJECT)
        assert result.returncode == 0

    def test_mrs_ls_state_merged(self):
        """``gl mrs ls --state merged`` filters by merged state."""
        result = run_gl("mrs", "ls", "--state", "merged")
        assert result.returncode == 0

    def test_mrs_ls_state_all(self):
        """``gl mrs ls --state all`` includes all MRs."""
        result = run_gl("mrs", "ls", "--state", "all")
        assert result.returncode == 0

    def test_mrs_ls_assignee(self):
        """``gl mrs ls --assignee kerry`` filters by assignee."""
        result = run_gl("mrs", "ls", "--assignee", "kerry")
        assert result.returncode == 0

    def test_mrs_ls_limit(self):
        """``gl mrs ls --limit 2`` restricts result count."""
        result = run_gl("mrs", "ls", "--limit", "2")
        assert result.returncode == 0

    def test_mrs_ls_format_json(self):
        """``gl mrs ls --output-format json`` outputs valid JSON."""
        result = run_gl("mrs", "ls", "--output-format", "json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)

    def test_mrs_ls_format_yaml(self):
        """``gl mrs ls --output-format yaml`` outputs valid YAML."""
        import yaml

        result = run_gl("mrs", "ls", "--output-format", "yaml")
        assert result.returncode == 0
        data = yaml.safe_load_all(result.stdout)
        assert len(list(data)) > 0

    def test_mrs_ls_columns(self):
        """``gl mrs ls --columns iid,title`` restricts columns."""
        result = run_gl("mrs", "ls", "--columns", "iid,title")
        assert result.returncode == 0

    def test_mrs_ls_exclude_project(self):
        """``gl mrs ls --exclude-project ...`` runs without error."""
        result = run_gl("mrs", "ls", "--exclude-project", "nonexistent-project")
        assert result.returncode == 0


# ── create / get / comment / merge (mutating, against sandbox) ───────────


class TestMrsCreateGetCommentMerge:
    """End-to-end MR lifecycle in the sandbox project."""

    def test_mr_created(self, sandbox_project, created_mr_iid):
        """MR was created successfully with a valid IID."""
        assert isinstance(created_mr_iid, int)
        assert created_mr_iid > 0

    def test_mrs_get_table(self, sandbox_project, created_mr_iid):
        """``gl mrs get PROJECT IID`` returns MR detail."""
        result = run_gl("mrs", "get", sandbox_project, str(created_mr_iid))
        assert result.returncode == 0
        combined = result.stdout + result.stderr
        assert "Integration test MR" in combined or "test-branch" in combined

    def test_mrs_get_format_json(self, sandbox_project, created_mr_iid):
        """``gl mrs get --output-format json`` returns valid JSON.

        Note: ``Base.dump()`` writes to stderr by default.
        """
        result = run_gl(
            "mrs", "get",
            sandbox_project, str(created_mr_iid),
            "--output-format", "json",
        )
        assert result.returncode == 0
        text = result.stdout.strip() or result.stderr.strip()
        data = json.loads(text)
        assert isinstance(data, dict)
        assert "title" in data

    def test_mrs_get_format_yaml(self, sandbox_project, created_mr_iid):
        """``gl mrs get --output-format yaml`` returns valid YAML.

        Note: ``Base.dump()`` writes to stderr by default.
        """
        import yaml

        result = run_gl(
            "mrs", "get",
            sandbox_project, str(created_mr_iid),
            "--output-format", "yaml",
        )
        assert result.returncode == 0
        text = result.stdout.strip() or result.stderr.strip()
        data = yaml.safe_load(text)
        assert isinstance(data, dict)

    def test_mrs_get_show_notes(self, sandbox_project, created_mr_iid):
        """``gl mrs get --show-notes`` runs without error."""
        result = run_gl(
            "mrs", "get",
            sandbox_project, str(created_mr_iid),
            "--show-notes",
        )
        assert result.returncode == 0

    def test_mrs_ls_finds_created_mr(self, sandbox_project, created_mr_iid):
        """``gl mrs ls PROJECT`` finds the MR we created."""
        data = run_gl_json("mrs", "ls", "--project", sandbox_project)
        iids = [m.get("iid") for m in data]
        assert created_mr_iid in iids

    def test_mrs_comment(self, sandbox_project, created_mr_iid):
        """``gl mrs comment PROJECT IID MESSAGE`` posts a comment."""
        result = run_gl(
            "mrs", "comment",
            sandbox_project, str(created_mr_iid),
            "Integration test MR comment",
        )
        assert result.returncode == 0

    def test_mrs_merge_now(self, sandbox_project, created_mr_iid):
        """``gl mrs merge PROJECT IID --now`` merges the MR immediately."""
        result = run_gl(
            "mrs", "merge",
            sandbox_project, str(created_mr_iid),
            "--now",
            "--no-squash",
            allow_fail=True,
        )
        # The merge may fail if the MR isn't in a mergeable state (e.g., pipeline
        # hasn't finished). We check the command ran and produced output.
        combined = result.stdout + result.stderr
        # Accept success OR a known failure state (not ready to merge)
        assert result.returncode == 0 or "cannot be merged" in combined.lower() or "not yet ready" in combined.lower(), (
            f"Unexpected failure:\nstdout: {result.stdout}\nstderr: {result.stderr}"
        )


class TestMrsCreateWithOptions:
    """Test ``gl mrs create`` with various options."""

    def test_create_with_assignee(self, sandbox_project, sandbox_project_id):
        """``gl mrs create --assignee claude`` assigns on creation."""
        import urllib.request
        import urllib.parse
        import json as json_mod
        import ssl
        import uuid

        branch_name = f"test-assignee-{uuid.uuid4().hex[:8]}"

        # Create branch via API
        from .conftest import GITLAB_URL, GITLAB_TOKEN
        encoded_path = urllib.parse.quote(f"test-{branch_name}.txt", safe="")
        url = f"{GITLAB_URL}/api/v4/projects/{sandbox_project_id}/repository/files/{encoded_path}"
        payload = json_mod.dumps({
            "branch": branch_name,
            "start_branch": "main",
            "content": "test\n",
            "commit_message": f"Test file for {branch_name}",
        }).encode()
        req = urllib.request.Request(url, data=payload, method="POST")
        req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)
        req.add_header("Content-Type", "application/json")
        ctx = ssl.create_default_context()
        urllib.request.urlopen(req, context=ctx)

        result = run_gl(
            "mrs", "create",
            sandbox_project,
            branch_name,
            "main",
            f"MR with assignee ({branch_name})",
            "--assignee", "claude",
        )
        assert result.returncode == 0

    def test_create_with_labels(self, sandbox_project, sandbox_project_id):
        """``gl mrs create --label ...`` adds labels on creation."""
        import urllib.request
        import urllib.parse
        import json as json_mod
        import ssl
        import uuid

        branch_name = f"test-labels-{uuid.uuid4().hex[:8]}"

        from .conftest import GITLAB_URL, GITLAB_TOKEN
        encoded_path = urllib.parse.quote(f"test-{branch_name}.txt", safe="")
        url = f"{GITLAB_URL}/api/v4/projects/{sandbox_project_id}/repository/files/{encoded_path}"
        payload = json_mod.dumps({
            "branch": branch_name,
            "start_branch": "main",
            "content": "test\n",
            "commit_message": f"Test file for {branch_name}",
        }).encode()
        req = urllib.request.Request(url, data=payload, method="POST")
        req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)
        req.add_header("Content-Type", "application/json")
        ctx = ssl.create_default_context()
        urllib.request.urlopen(req, context=ctx)

        result = run_gl(
            "mrs", "create",
            sandbox_project,
            branch_name,
            "main",
            f"MR with labels ({branch_name})",
            "--label", "test-label-a",
            "--label", "test-label-b",
        )
        assert result.returncode == 0
