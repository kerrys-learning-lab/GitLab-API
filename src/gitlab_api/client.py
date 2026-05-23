import collections.abc
import os
import gitlab


class _Client:
    _GL: gitlab.Gitlab|None = None

    def __init__(self, token: str|None = None) -> None:
        self.token = token
        self.callbacks: list[collections.abc.Callable[[], None]] = []


    def reset(self, token: str|None = None):
        Client._GL = None
        self.token = token
        [c() for c in self.callbacks]

    def register(self, callback: collections.abc.Callable[[], None]):
        self.callbacks.append(callback)

    @property
    def connection(self) -> gitlab.Gitlab:
        """Return an authenticated Gitlab client using environment variables.

        Raises:
            KeyError: if GITLAB_URL or GITLAB_TOKEN are not set.
            gitlab.exceptions.GitlabAuthenticationError: if the token is invalid.
        """
        if not Client._GL:
            url = os.environ["GITLAB_URL"]
            Client._GL = gitlab.Gitlab(url,
                                       private_token=self.token or os.environ["GITLAB_TOKEN"])
            Client._GL.auth()
        return Client._GL


Client = _Client()
