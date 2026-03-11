from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from gitlab_api.group import Group
from gitlab_api.project import Project
from gitlab_api.user import User


def make_gl_mock(**attrs):
    """Create a MagicMock with given attributes set on .attributes dict and as direct attrs."""
    mock = MagicMock()
    mock.attributes = dict(attrs)
    for key, value in attrs.items():
        setattr(mock, key, value)
    # Make asdict return the attributes dict
    mock.asdict.return_value = dict(attrs)
    return mock


def make_gl_project(**overrides):
    defaults = {
        "id": 1,
        "iid": 1,
        "name": "test-project",
        "path": "test-project",
        "path_with_namespace": "group/test-project",
        "default_branch": "main",
        "tag_list": ["python"],
        "visibility": "private",
        "open_issues_count": 5,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-06-01T00:00:00Z",
        "last_activity_at": "2024-06-01T00:00:00Z",
        "container_registry_image_prefix": "registry.example.com/group/test-project",
        "archived": False,
    }
    defaults.update(overrides)
    return make_gl_mock(**defaults)


def make_gl_issue(**overrides):
    defaults = {
        "iid": 1,
        "title": "Test Issue",
        "description": "  A test issue description  ",
        "state": "opened",
        "web_url": "https://gitlab.example.com/group/test-project/-/issues/1",
        "assignee": {"username": "testuser"},
        "labels": ["bug", "priority::high"],
        "created_at": "2024-01-15T10:00:00Z",
        "updated_at": "2024-02-15T12:00:00Z",
        "project_id": 1,
    }
    defaults.update(overrides)
    return make_gl_mock(**defaults)


def make_gl_mr(**overrides):
    defaults = {
        "iid": 10,
        "title": "Test MR",
        "description": "A test MR description",
        "source_branch": "feature-branch",
        "target_branch": "main",
        "state": "opened",
        "web_url": "https://gitlab.example.com/group/test-project/-/merge_requests/10",
        "author": {"username": "testuser"},
        "assignee": {"username": "reviewer"},
        "merge_user": None,
        "closed_by": None,
        "labels": ["enhancement", "workflow::review"],
        "created_at": "2024-03-01T10:00:00Z",
        "updated_at": "2024-03-15T14:00:00Z",
        "merged_at": None,
        "closed_at": None,
        "project_id": 1,
    }
    defaults.update(overrides)
    mock = make_gl_mock(**defaults)
    # head_pipeline in attributes dict
    mock.attributes["head_pipeline"] = overrides.get("head_pipeline", None)
    return mock


def make_gl_pipeline(**overrides):
    defaults = {
        "id": 100,
        "iid": 50,
        "status": "success",
        "ref": "main",
        "source": "push",
        "sha": "abc123def456",
        "web_url": "https://gitlab.example.com/group/test-project/-/pipelines/100",
        "created_at": "2024-04-01T08:00:00Z",
        "duration": 120,
        "user": {"username": "testuser"},
    }
    defaults.update(overrides)
    return make_gl_mock(**defaults)


def make_gl_user(**overrides):
    defaults = {
        "id": 5,
        "username": "testuser",
        "name": "Test User",
        "email": "test@example.com",
        "locked": False,
        "is_admin": False,
        "state": "active",
        "created_at": "2023-01-01T00:00:00Z",
        "last_sign_in_at": "2024-06-01T00:00:00Z",
    }
    defaults.update(overrides)
    return make_gl_mock(**defaults)


def make_gl_note(**overrides):
    defaults = {
        "id": 200,
        "body": "This is a test note",
        "system": False,
        "author": {"username": "testuser"},
        "created_at": "2024-02-01T10:00:00Z",
        "updated_at": "2024-02-01T10:00:00Z",
        "resolvable": False,
        "resolved": False,
    }
    defaults.update(overrides)
    mock = make_gl_mock(**defaults)
    # Note uses .get() for resolvable/resolved
    mock.get = lambda key, default=None: defaults.get(key, default)
    return mock


def make_gl_job(**overrides):
    defaults = {
        "id": 300,
        "name": "test-job",
        "stage": "test",
        "status": "success",
        "duration": 45.5,
    }
    defaults.update(overrides)
    return make_gl_mock(**defaults)


@pytest.fixture(autouse=True)
def clear_caches():
    """Clear all caches between tests."""
    Project._CACHE.clear()
    User._CACHE.clear()
    Group._CACHE.clear()
    yield
    Project._CACHE.clear()
    User._CACHE.clear()
    Group._CACHE.clear()


@pytest.fixture
def mock_client():
    """Patch Client.connection to return a MagicMock."""
    with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        yield gl
