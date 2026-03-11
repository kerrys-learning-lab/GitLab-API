import os

import gitlab
import gitlab.exceptions


class _Client:
    _GL: gitlab.Gitlab = None

    @property
    def connection(self) -> gitlab.Gitlab:
        """Return an authenticated Gitlab client using environment variables.

        Raises:
            KeyError: if GITLAB_URL or GITLAB_TOKEN are not set.
            gitlab.exceptions.GitlabAuthenticationError: if the token is invalid.
        """
        if not Client._GL:
            url = os.environ["GITLAB_URL"]
            token = os.environ["GITLAB_TOKEN"]
            Client._GL = gitlab.Gitlab(url, private_token=token)
            Client._GL.auth()
        return Client._GL


Client = _Client()
