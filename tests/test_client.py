import pytest
from unittest.mock import patch, MagicMock
from gitlab_api.client import _Client, Client


class TestClient:
    @pytest.fixture(autouse=True)
    def reset_singleton(self):
        """Reset the Client singleton between tests.

        The code does `Client._GL = gitlab.Gitlab(...)` where `Client` is
        a module-level _Client instance. This creates an instance attribute
        that shadows the class attribute. We need to delete both.
        """
        _Client._GL = None
        try:
            del Client._GL
        except AttributeError:
            pass
        yield
        _Client._GL = None
        try:
            del Client._GL
        except AttributeError:
            pass

    def test_uses_env_vars(self):
        with patch.dict('os.environ', {'GITLAB_URL': 'https://gl.example.com', 'GITLAB_TOKEN': 'testtoken'}):
            with patch('gitlab.Gitlab') as MockGitlab:
                mock_gl = MagicMock()
                MockGitlab.return_value = mock_gl
                result = Client.connection
                MockGitlab.assert_called_once_with('https://gl.example.com', private_token='testtoken')
                mock_gl.auth.assert_called_once()

    def test_singleton_behavior(self):
        with patch.dict('os.environ', {'GITLAB_URL': 'https://gl.example.com', 'GITLAB_TOKEN': 'testtoken'}):
            with patch('gitlab.Gitlab') as MockGitlab:
                mock_gl = MagicMock()
                MockGitlab.return_value = mock_gl
                conn1 = Client.connection
                conn2 = Client.connection
                assert conn1 is conn2
                MockGitlab.assert_called_once()

    def test_missing_env_vars_raises(self):
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(KeyError):
                Client.connection
