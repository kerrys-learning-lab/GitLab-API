from unittest.mock import MagicMock

import pytest

from gitlab_api.exceptions import (
    GitlabError,
    GroupNotFoundError,
    InvalidGitlabProjectError,
    IssueNotFoundError,
    MergeRequestNotFoundError,
    PipelineNotFoundError,
    ProjectNotFoundError,
    UserNotFoundError,
)


class TestExceptionHierarchy:
    def test_gitlab_error_is_runtime_error(self):
        assert issubclass(GitlabError, RuntimeError)

    def test_all_exceptions_inherit_from_gitlab_error(self):
        for exc_cls in [
            GroupNotFoundError,
            ProjectNotFoundError,
            UserNotFoundError,
            IssueNotFoundError,
            MergeRequestNotFoundError,
            PipelineNotFoundError,
            InvalidGitlabProjectError,
        ]:
            assert issubclass(exc_cls, GitlabError)
            assert issubclass(exc_cls, RuntimeError)


class TestInvalidGitlabProjectError:
    def test_assert_valid_normal_path(self):
        project = MagicMock()
        project.path = "kerrys-learning-lab/my-project"
        # Should not raise
        InvalidGitlabProjectError.assert_valid(project)

    def test_assert_valid_raises_for_instance_path(self):
        project = MagicMock()
        project.path = "gitlab-instance-abc123/monitoring"
        with pytest.raises(InvalidGitlabProjectError):
            InvalidGitlabProjectError.assert_valid(project)

    def test_assert_valid_various_instance_patterns(self):
        project = MagicMock()
        project.path = "gitlab-instance-xyz789/anything"
        with pytest.raises(InvalidGitlabProjectError):
            InvalidGitlabProjectError.assert_valid(project)
