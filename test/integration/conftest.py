"""Shared fixtures for integration tests.

All mutating tests use a sandbox project created under kerrys-learning-lab/claude.
The sandbox is created once per session and deleted at teardown.
"""

import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SANDBOX_NAMESPACE = "kerrys-learning-lab/claude"
READONLY_PROJECT = "kerrys-learning-lab/devsecops/gitlab-api"
GITLAB_URL = os.environ.get("GITLAB_URL", "https://gitlab.westsidestreet.net")
GITLAB_TOKEN = os.environ.get("GITLAB_TOKEN", "")

# Orphan-sandbox cleanup safety net (see #12).
# Sandbox projects whose name matches ORPHAN_PROJECT_NAME_RE and whose
# last_activity_at is older than ORPHAN_PROJECT_AGE_HOURS are deleted at
# session start. The regex is strict on purpose — a wider match could delete
# human-created projects in the namespace.
ORPHAN_PROJECT_AGE_HOURS = 24
ORPHAN_PROJECT_NAME_RE = re.compile(r"^gl-test-[0-9a-f]{12}$")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run_gl(*args, check=True, allow_fail=False):
    """Run a ``gl`` CLI command and return a CompletedProcess.

    This intentionally invokes the CLI via ``python -m gitlab_api.cli.main``
    so that integration tests exercise the **working tree** rather than the
    installed ``gl`` binary. Running the installed binary risks silently
    testing stale code if the developer forgot to ``uv tool upgrade``
    (see issue #11).

    Parameters
    ----------
    *args : str
        Arguments passed after ``--silent``.
    check : bool
        If True (default), raise on non-zero exit code unless *allow_fail*.
    allow_fail : bool
        If True, never raise — just return the result regardless of exit code.
    """
    cmd = [sys.executable, "-m", "gitlab_api.cli.main", "--silent", *args]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if check and not allow_fail and result.returncode != 0:
        raise RuntimeError(
            f"gl command failed (rc={result.returncode}):\n"
            f"  cmd: {' '.join(cmd)}\n"
            f"  stdout: {result.stdout}\n"
            f"  stderr: {result.stderr}"
        )
    return result


def run_gl_json(*args, **kwargs):
    """Run a ``gl`` command with ``--output-format json`` and parse JSON output.

    The ``gl`` CLI is inconsistent about where JSON goes:
    - ``ls`` subcommands (issues, mrs, pipelines) send JSON to **stdout**
    - ``get`` subcommands (issues, mrs, pipelines) send JSON to **stderr**
      (via ``Base.dump(file=sys.stderr)``)
    - ``projects ls`` **always writes files** (no stdout branch); use
      :func:`run_gl_json_files` for that command.

    This helper tries stdout first, then stderr.
    """
    result = run_gl(*args, "--output-format", "json", **kwargs)
    text = result.stdout.strip() or result.stderr.strip()
    return json.loads(text)


def run_gl_json_files(*args, **kwargs):
    """Run a ``gl`` command with ``--output-format json --output-dir DIR``.

    Returns a list of parsed JSON objects (one per output file).
    Use this for commands like ``projects ls`` that always write to files.
    """
    import tempfile
    import pathlib

    with tempfile.TemporaryDirectory() as tmpdir:
        run_gl(*args, "--output-format", "json", "--output-dir", tmpdir, **kwargs)
        results = []
        for f in sorted(pathlib.Path(tmpdir).glob("*.json")):
            results.append(json.loads(f.read_text()))
        return results


def gitlab_api_delete(endpoint):
    """DELETE a GitLab API endpoint directly (used for cleanup)."""
    import urllib.request
    import ssl

    url = f"{GITLAB_URL}/api/v4/{endpoint}"
    req = urllib.request.Request(url, method="DELETE")
    req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)

    ctx = ssl.create_default_context()
    try:
        urllib.request.urlopen(req, context=ctx)
    except Exception:
        # Best-effort cleanup — don't fail the test suite
        pass


def _gitlab_api_get_json(endpoint):
    """GET a GitLab API endpoint and return parsed JSON.

    Raises on HTTP / network errors — callers that need best-effort behavior
    should wrap the call in their own try/except.
    """
    import ssl
    import urllib.request

    url = f"{GITLAB_URL}/api/v4/{endpoint}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)

    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx) as resp:
        return json.loads(resp.read().decode())


def _parse_gitlab_timestamp(ts):
    """Parse a GitLab ISO 8601 timestamp into a timezone-aware datetime.

    GitLab returns timestamps like ``2025-04-25T12:34:56.789Z``. ``fromisoformat``
    in Python 3.11+ accepts the trailing ``Z``, but we normalize for safety.
    """
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    return datetime.fromisoformat(ts)


# ---------------------------------------------------------------------------
# Orphan-sandbox cleanup safety net
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def cleanup_orphan_sandboxes():
    """Delete stale sandbox projects left by interrupted earlier sessions.

    Runs once per session, before ``sandbox_project`` (which takes this
    fixture as an explicit dependency). Best-effort: any failure is logged
    and swallowed so the test session always proceeds.

    A project is considered an orphan if **all** of these hold:
      * It lives in ``SANDBOX_NAMESPACE``.
      * Its ``name`` matches ``ORPHAN_PROJECT_NAME_RE`` (strict regex —
        guards against deleting human-created projects).
      * Its ``last_activity_at`` is more than ``ORPHAN_PROJECT_AGE_HOURS``
        old.
    """
    try:
        import urllib.parse

        encoded_group = urllib.parse.quote(SANDBOX_NAMESPACE, safe="")
        group = _gitlab_api_get_json(f"groups/{encoded_group}")
        group_id = group["id"]

        cutoff = datetime.now(timezone.utc) - timedelta(hours=ORPHAN_PROJECT_AGE_HOURS)

        # Paginate through projects in the group. 100 per page is GitLab's max.
        page = 1
        while True:
            projects = _gitlab_api_get_json(
                f"groups/{group_id}/projects?per_page=100&page={page}"
            )
            if not projects:
                break
            for proj in projects:
                name = proj.get("name", "")
                if not ORPHAN_PROJECT_NAME_RE.match(name):
                    continue
                last_activity_at = proj.get("last_activity_at")
                if not last_activity_at:
                    continue
                try:
                    last_activity_dt = _parse_gitlab_timestamp(last_activity_at)
                except ValueError:
                    continue
                if last_activity_dt >= cutoff:
                    continue
                path = proj.get("path_with_namespace", name)
                gitlab_api_delete(f"projects/{proj['id']}")
                print(
                    f"[cleanup] deleted orphan sandbox: {path} "
                    f"(last_activity_at={last_activity_at})",
                    file=sys.stderr,
                )
            if len(projects) < 100:
                break
            page += 1
    except Exception as e:
        # Cleanup is best-effort — never block the test session.
        print(
            f"[cleanup] WARNING: orphan-sandbox cleanup failed: {e!r}",
            file=sys.stderr,
        )

    yield


# ---------------------------------------------------------------------------
# Session-scoped sandbox project
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sandbox_project_name():
    """Unique name for this test run's sandbox project."""
    return f"gl-test-{uuid.uuid4().hex[:12]}"


@pytest.fixture(scope="session")
def sandbox_project(cleanup_orphan_sandboxes, sandbox_project_name):
    """Create a sandbox project and yield its full path; delete on teardown.

    Depends on ``cleanup_orphan_sandboxes`` (in addition to its autouse
    registration) so that the orphan sweep is guaranteed to run before this
    fixture creates a new project. autouse alone does not pin ordering.
    """
    # Create
    result = run_gl(
        "projects", "create",
        "--visibility", "internal",
        SANDBOX_NAMESPACE,
        sandbox_project_name,
        "Temporary integration-test sandbox (auto-delete)",
    )
    project_path = f"{SANDBOX_NAMESPACE}/{sandbox_project_name}"

    # Verify it shows up
    search = run_gl("projects", "ls", "--search", sandbox_project_name)
    assert sandbox_project_name in search.stdout, (
        f"Sandbox project not found after creation:\n{search.stdout}"
    )

    yield project_path

    # Teardown — delete via URL-encoded path (avoids projects ls JSON quirk)
    import urllib.parse
    encoded = urllib.parse.quote(project_path, safe="")
    gitlab_api_delete(f"projects/{encoded}")


@pytest.fixture(scope="session")
def sandbox_project_id(sandbox_project, sandbox_project_name):
    """Return the numeric ID of the sandbox project."""
    projects_json = run_gl_json_files("projects", "ls", "--search", sandbox_project_name)
    for proj in projects_json:
        if sandbox_project_name in str(proj.get("path_with_namespace", "")) or proj.get("name") == sandbox_project_name:
            return proj["id"]
    raise RuntimeError(f"Could not find project ID for {sandbox_project}")


# ---------------------------------------------------------------------------
# Module-scoped fixtures for issues
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def created_issue_iid(sandbox_project):
    """Create an issue in the sandbox project; return its IID."""
    result = run_gl(
        "issues", "create",
        sandbox_project,
        "Integration test issue",
        "--description", "Created by integration test suite",
    )
    # Parse IID from stderr/stdout — the CLI logs to stderr via LOGGER.info
    # Expected format in stderr: "Created issue #N: ..."
    combined = result.stdout + result.stderr
    for line in combined.splitlines():
        if "Created issue #" in line:
            # Extract N from "Created issue #N: ..."
            fragment = line.split("Created issue #")[1]
            iid = int(fragment.split(":")[0].split()[0])
            return iid

    # Fallback: list issues and find ours
    issues = run_gl_json("issues", "ls", "--project", sandbox_project)
    for issue in issues:
        if issue.get("title") == "Integration test issue":
            return issue["iid"]

    raise RuntimeError(f"Could not determine IID of created issue:\n{combined}")


# ---------------------------------------------------------------------------
# Module-scoped fixtures for merge requests
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_branch(sandbox_project, sandbox_project_id):
    """Push a test branch to the sandbox project via the GitLab API (files API).

    Returns the branch name.
    """
    import urllib.request
    import urllib.parse
    import ssl

    branch_name = f"test-branch-{uuid.uuid4().hex[:8]}"

    # Create a file on a new branch using the repository files API
    encoded_path = urllib.parse.quote(f"test-file-{branch_name}.txt", safe="")
    url = f"{GITLAB_URL}/api/v4/projects/{sandbox_project_id}/repository/files/{encoded_path}"

    import base64
    content = base64.b64encode(b"Integration test content\n").decode()

    payload = json.dumps({
        "branch": branch_name,
        "start_branch": "main",
        "content": "Integration test content\n",
        "commit_message": f"Add test file for branch {branch_name}",
    }).encode()

    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)
    req.add_header("Content-Type", "application/json")

    ctx = ssl.create_default_context()

    # The sandbox project may not have a default branch yet.
    # First ensure there's a main branch by creating an initial file.
    init_url = f"{GITLAB_URL}/api/v4/projects/{sandbox_project_id}/repository/files/{urllib.parse.quote('README.md', safe='')}"
    init_payload = json.dumps({
        "branch": "main",
        "content": "# Sandbox project\n\nTemporary project for integration tests.\n",
        "commit_message": "Initial commit",
    }).encode()
    init_req = urllib.request.Request(init_url, data=init_payload, method="POST")
    init_req.add_header("PRIVATE-TOKEN", GITLAB_TOKEN)
    init_req.add_header("Content-Type", "application/json")

    try:
        urllib.request.urlopen(init_req, context=ctx)
    except Exception:
        # May already exist — that's fine
        pass

    # Now create the test branch with a file
    try:
        urllib.request.urlopen(req, context=ctx)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise RuntimeError(f"Failed to create test branch: {e.code} {body}")

    return branch_name


@pytest.fixture(scope="module")
def created_mr_iid(sandbox_project, test_branch):
    """Create a merge request in the sandbox project; return its IID."""
    result = run_gl(
        "mrs", "create",
        sandbox_project,
        test_branch,
        "main",
        f"Integration test MR ({test_branch})",
        "Created by integration test suite",
    )
    combined = result.stdout + result.stderr
    for line in combined.splitlines():
        if "Created Merge Request !" in line:
            fragment = line.split("Created Merge Request !")[1]
            iid = int(fragment.split(":")[0].split()[0])
            return iid

    # Fallback: list MRs
    mrs = run_gl_json("mrs", "ls", "--project", sandbox_project, "--state", "opened")
    for mr in mrs:
        if test_branch in mr.get("source_branch", ""):
            return mr["iid"]

    raise RuntimeError(f"Could not determine IID of created MR:\n{combined}")
