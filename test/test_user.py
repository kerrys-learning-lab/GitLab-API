from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from gitlab_api.exceptions import UserNotFoundError
from gitlab_api.user import User
from test.conftest import make_gl_user


class TestUser:
    @pytest.fixture
    def mock_client(self):
        with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
            gl = MagicMock()
            mock_conn.return_value = gl
            yield gl

    def test_get_by_username(self, mock_client):
        gl_user = make_gl_user(username="alice")
        mock_client.users.list.return_value = [gl_user]
        user = User.get("alice")
        assert user.username == "alice"

    def test_get_by_id(self, mock_client):
        gl_user = make_gl_user(id=42, username="bob")
        mock_client.users.get.return_value = gl_user
        user = User.get(42)
        assert user.id == 42
        assert user.username == "bob"

    def test_caching(self, mock_client):
        gl_user = make_gl_user(username="alice")
        mock_client.users.list.return_value = [gl_user]
        user1 = User.get("alice")
        user2 = User.get("alice")
        assert user1 is user2
        mock_client.users.list.assert_called_once()

    def test_not_found_raises(self, mock_client):
        mock_client.users.list.return_value = []
        with pytest.raises(UserNotFoundError):
            User.get("nobody")

    def test_placeholder_username(self, mock_client):
        gl_user = make_gl_user(username="placeholder-user-1")
        mock_client.users.list.return_value = [gl_user]
        user = User.get("placeholder-user-1")
        assert user.username == "<place-holder>"

    def test_properties(self, mock_client):
        gl_user = make_gl_user(
            id=5,
            username="testuser",
            name="Test User",
            email="test@example.com",
            locked=False,
            is_admin=True,
            state="active",
        )
        mock_client.users.list.return_value = [gl_user]
        user = User.get("testuser")
        assert user.id == 5
        assert user.name == "Test User"
        assert user.email == "test@example.com"
        assert user.locked is False
        assert user.admin is True
        assert user.state == "active"

    def test_str(self, mock_client):
        gl_user = make_gl_user(username="alice")
        mock_client.users.list.return_value = [gl_user]
        user = User.get("alice")
        assert str(user) == "alice"
