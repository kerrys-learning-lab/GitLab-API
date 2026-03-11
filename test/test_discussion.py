from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from gitlab_api.discussion import Discussion
from test.conftest import make_gl_user


@pytest.fixture
def mock_client():
    with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        gl_user = make_gl_user(username="testuser")
        gl.users.list.return_value = [gl_user]
        yield gl


def _make_gl_discussion(**attrs):
    """Create a mock that behaves like a python-gitlab discussion object.

    The real object stores data in an `attributes` dict accessible via
    `.attributes` and also exposes keys as direct attributes.
    """
    mock = MagicMock(spec=[])  # spec=[] prevents auto-creating attributes
    data = dict(attrs)
    mock.attributes = data
    return mock


class TestDiscussion:
    def test_notes_from_attributes(self, mock_client):
        gl_disc = _make_gl_discussion(
            individual_note=False,
            notes=[
                {
                    "id": 1,
                    "body": "first note",
                    "system": False,
                    "author": {"username": "testuser"},
                    "created_at": "2024-01-01T00:00:00Z",
                    "updated_at": "2024-01-01T00:00:00Z",
                    "resolvable": False,
                    "resolved": False,
                },
                {
                    "id": 2,
                    "body": "second note",
                    "system": False,
                    "author": {"username": "testuser"},
                    "created_at": "2024-01-02T00:00:00Z",
                    "updated_at": "2024-01-02T00:00:00Z",
                    "resolvable": False,
                    "resolved": False,
                },
            ],
        )
        disc = Discussion(gl_disc, MagicMock())
        assert len(disc.notes) == 2

    def test_empty_notes(self, mock_client):
        gl_disc = _make_gl_discussion(individual_note=True, notes=[])
        disc = Discussion(gl_disc, MagicMock())
        assert len(disc.notes) == 0

    def test_is_individual_note_bug_fixed(self, mock_client):
        """Verify bug fix: uses .attributes.get() not .attributes()."""
        gl_disc = _make_gl_discussion(individual_note=True, notes=[])
        disc = Discussion(gl_disc, MagicMock())
        assert disc.is_individual_note is True

    def test_is_individual_note_false(self, mock_client):
        gl_disc = _make_gl_discussion(individual_note=False, notes=[])
        disc = Discussion(gl_disc, MagicMock())
        assert disc.is_individual_note is False

    def test_is_individual_note_default(self, mock_client):
        """When individual_note is not in attributes, default is True."""
        gl_disc = _make_gl_discussion(notes=[])
        disc = Discussion(gl_disc, MagicMock())
        assert disc.is_individual_note is True
