import datetime
import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from gitlab_api.note import Note
from gitlab_api.user import User
from tests.conftest import make_gl_note, make_gl_user


@pytest.fixture
def mock_client():
    with patch('gitlab_api.client._Client.connection', new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        gl_user = make_gl_user(username='testuser')
        gl.users.list.return_value = [gl_user]
        yield gl


class TestNote:
    def test_id(self, mock_client):
        gl_note = make_gl_note(id=42)
        note = Note(gl_note, MagicMock())
        assert note.id == 42

    def test_body(self, mock_client):
        gl_note = make_gl_note(body='Hello world')
        note = Note(gl_note, MagicMock())
        assert note.body == 'Hello world'

    def test_system(self, mock_client):
        gl_note = make_gl_note(system=True)
        note = Note(gl_note, MagicMock())
        assert note.system is True

        gl_note2 = make_gl_note(system=False)
        note2 = Note(gl_note2, MagicMock())
        assert note2.system is False

    def test_author(self, mock_client):
        gl_note = make_gl_note(author={'username': 'testuser'})
        note = Note(gl_note, MagicMock())
        assert note.author.username == 'testuser'

    def test_resolvable(self, mock_client):
        gl_note = make_gl_note(resolvable=True)
        note = Note(gl_note, MagicMock())
        assert note.resolvable is True

    def test_resolved(self, mock_client):
        gl_note = make_gl_note(resolved=True)
        note = Note(gl_note, MagicMock())
        assert note.resolved is True

    def test_created_at_uses_gl_data(self, mock_client):
        """Verify bug fix: created_at uses self.gl_data, not self.gl_issue."""
        gl_note = make_gl_note(created_at='2024-02-01T10:00:00Z')
        note = Note(gl_note, MagicMock())
        result = note.created_at
        assert isinstance(result, datetime.datetime)

    def test_updated_at_uses_gl_data(self, mock_client):
        """Verify bug fix: updated_at uses self.gl_data, not self.gl_issue."""
        gl_note = make_gl_note(updated_at='2024-02-01T12:00:00Z')
        note = Note(gl_note, MagicMock())
        result = note.updated_at
        assert isinstance(result, datetime.datetime)
