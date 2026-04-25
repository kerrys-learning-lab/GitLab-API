from unittest.mock import MagicMock, PropertyMock, patch

import gitlab as gitlab_lib
import pytest

from gitlab_api.exceptions import GroupNotFoundError
from gitlab_api.group import Group


@pytest.fixture
def mock_client():
    with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        yield gl


class FakeGlGroup:
    """A simple fake for a python-gitlab group object that supports __getattr__.

    python-gitlab objects store data in an attributes dict and expose them
    via __getattr__.  We simulate this by storing kwargs as instance attrs
    and having __getattr__ look them up (called explicitly by Group.__getattr__).
    """

    def __init__(self, **kwargs):
        self._data = dict(kwargs)
        for k, v in kwargs.items():
            object.__setattr__(self, k, v)

    def __getattr__(self, name):
        try:
            return self._data[name]
        except KeyError:
            raise AttributeError(f"'{type(self).__name__}' has no attribute '{name}'")


class TestGroup:
    def test_get_by_path(self, mock_client):
        gl_group = FakeGlGroup(full_path="kerrys-learning-lab", id=10)
        mock_client.groups.get.return_value = gl_group
        group = Group.get("kerrys-learning-lab")
        assert group is not None

    def test_caching(self, mock_client):
        gl_group = FakeGlGroup(full_path="kerrys-learning-lab", id=10)
        mock_client.groups.get.return_value = gl_group
        g1 = Group.get("kerrys-learning-lab")
        g2 = Group.get("kerrys-learning-lab")
        assert g1 is g2
        mock_client.groups.get.assert_called_once()

    def test_not_found_raises(self, mock_client):
        mock_client.groups.get.side_effect = gitlab_lib.exceptions.GitlabGetError("not found")
        with pytest.raises(GroupNotFoundError):
            Group.get("nonexistent")

    def test_getattr_delegation(self, mock_client):
        gl_group = FakeGlGroup(full_path="kerrys-learning-lab", id=10, some_attr="test_value")
        mock_client.groups.get.return_value = gl_group
        group = Group.get("kerrys-learning-lab")
        # Group.__getattr__ delegates to gl_group.__getattr__
        # Since some_attr is set on the object, it should be accessible
        assert group.some_attr == "test_value"

    def test_filestem_uses_group_prefix(self, mock_client):
        """Regression test: previously Group.filestem returned 'Project-...'
        (a copy-paste bug from Project.filestem)."""
        gl_group = FakeGlGroup(full_path="kerrys-learning-lab/devsecops", id=10)
        mock_client.groups.get.return_value = gl_group
        group = Group.get("kerrys-learning-lab/devsecops")
        assert group.filestem == "Group-kerrys-learning-lab--devsecops"
