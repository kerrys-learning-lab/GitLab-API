"""Integration tests for ``gl jobs log`` command.

These are read-only tests that find a real job from the gitlab-api project's
most recent pipeline and retrieve its log.

Note: ``gl jobs log`` uses ``@click.pass_obj`` to get a raw ``gitlab.Gitlab``
instance from ``ctx.obj["gl"]``, but the main group never populates ``ctx.obj``.
All tests are marked xfail until this is fixed.
"""

import json
import urllib.request
import ssl

import pytest

from .conftest import run_gl, run_gl_json_files, READONLY_PROJECT, GITLAB_URL, GITLAB_TOKEN

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def job_id_and_project():
    """Find a completed job ID from the readonly project's latest pipeline.

    Uses the GitLab API directly since ``gl jobs`` doesn't have a list command.
    Returns (project_path, job_id) or skips if none found.
    """
    # Get the project ID first (projects ls writes to files, not stdout)
    data = run_gl_json_files("projects", "ls", "--search", "gitlab-api")
    project_id = None
    for proj in data:
        path = proj.get("path_with_namespace", "") or proj.get("path", "")
        if "gitlab-api" in str(path):
            project_id = proj["id"]
            break

    if not project_id:
        pytest.skip("Could not find gitlab-api project ID")

    # Get latest pipeline's jobs via API
    url = f"{GITLAB_URL}/api/v4/projects/{project_id}/jobs?per_page=5&scope[]=success"
    req = urllib.request.Request(url)
    req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)
    ctx = ssl.create_default_context()

    try:
        resp = urllib.request.urlopen(req, context=ctx)
        jobs = json.loads(resp.read().decode())
    except Exception:
        pytest.skip("Could not retrieve jobs from API")

    if not jobs:
        pytest.skip("No successful jobs found in readonly project")

    return (READONLY_PROJECT, jobs[0]["id"])


class TestJobsLog:
    """Tests for ``gl jobs log``.

    All tests are xfail because ``jobs_log`` uses ``@click.pass_obj`` with
    ``obj["gl"]`` but the main CLI group never sets ``ctx.obj``.
    """

    def test_jobs_log(self, job_id_and_project):
        """``gl jobs log --project PROJECT --id ID`` shows job output."""
        project, job_id = job_id_and_project
        result = run_gl(
            "jobs", "log",
            project,
            str(job_id),
        )
        assert result.returncode == 0
        # Job log should have some content
        assert len(result.stdout) > 0

    def test_jobs_log_tail(self, job_id_and_project):
        """``gl jobs log --tail 5`` shows only the last 5 lines."""
        project, job_id = job_id_and_project
        result = run_gl(
            "jobs", "log",
            project,
            str(job_id),
            "--tail", "5",
        )
        assert result.returncode == 0
        lines = result.stdout.strip().splitlines()
        assert len(lines) <= 5

    def test_jobs_log_nonexistent(self):
        """``gl jobs log`` with a bogus ID fails gracefully (not with a traceback)."""
        result = run_gl(
            "jobs", "log",
            READONLY_PROJECT,
            "999999999",
            allow_fail=True,
        )
        # Should fail with a user-friendly "not found" message, not a traceback
        assert result.returncode != 0
        combined = result.stdout + result.stderr
        assert "not found" in combined.lower()
        assert "Traceback" not in combined
