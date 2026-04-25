"""Shared fixtures for integration tests.

All mutating tests use a sandbox project created under kerrys-learning-lab/claude.
The sandbox is created once per session and deleted at teardown.
"""

import json
import os
import subprocess
import uuid

import pytest

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SANDBOX_NAMESPACE = "kerrys-learning-lab/claude"
READONLY_PROJECT = "kerrys-learning-lab/devsecops/gitlab-api"
GITLAB_URL = os.environ.get("GITLAB_URL", "https://gitlab.westsidestreet.net")
GITLAB_TOKEN = os.environ.get("GITLAB_TOKEN", "")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run_gl(*args, check=True, allow_fail=False):
    """Run a ``gl`` CLI command and return a CompletedProcess.

    Parameters
    ----------
    *args : str
        Arguments passed after ``gl --silent``.
    check : bool
        If True (default), raise on non-zero exit code unless *allow_fail*.
    allow_fail : bool
        If True, never raise — just return the result regardless of exit code.
    """
    cmd = ["gl", "--silent", *args]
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


# ---------------------------------------------------------------------------
# Session-scoped sandbox project
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sandbox_project_name():
    """Unique name for this test run's sandbox project."""
    return f"gl-test-{uuid.uuid4().hex[:12]}"


@pytest.fixture(scope="session")
def sandbox_project(sandbox_project_name):
    """Create a sandbox project and yield its full path; delete on teardown."""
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
