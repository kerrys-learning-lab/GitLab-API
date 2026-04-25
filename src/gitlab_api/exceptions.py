import re


class GitlabError(RuntimeError):
    """Raised when an error occurs thru interaction with GitLab"""


class GroupNotFoundError(GitlabError):
    """Raised when an expected Group is not found"""


class ProjectNotFoundError(GitlabError):
    """Raised when an expected Project is not found"""


class UserNotFoundError(GitlabError):
    """Raised when an expected User is not found"""


class IssueNotFoundError(GitlabError):
    """Raised when an expected Issue is not found"""


class MergeRequestNotFoundError(GitlabError):
    """Raised when an expected MergeRequest is not found"""


class JobNotFoundError(GitlabError):
    """Raised when an expected Job is not found"""


class PipelineNotFoundError(GitlabError):
    """Raised when an expected Pipeline is not found"""


class InvalidGitlabProjectError(GitlabError):
    """Raised when a Project returned by the GitLab API is invalid
    (usually an internal project)"""

    # Pattern for the GitLab instance project (omnibus install)
    _INVALID_PROJECT_PATTERN = re.compile(r"^gitlab-instance-\w+/")

    @staticmethod
    def assert_valid(project):
        if InvalidGitlabProjectError._INVALID_PROJECT_PATTERN.match(project.path):
            raise InvalidGitlabProjectError()
