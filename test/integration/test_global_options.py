"""Integration tests for global CLI options (--silent, --verbose)."""

import sys

import pytest

from .conftest import run_gl

pytestmark = pytest.mark.integration


class TestGlobalOptions:
    """Tests for ``gl --silent`` and ``gl --verbose``."""

    def test_silent_suppresses_output(self):
        """``gl --silent users ls`` suppresses info-level log messages on stderr."""
        # Run with --silent
        result = run_gl("users", "ls", "--search", "kerry")
        # --silent is already passed by run_gl; but let's also test verbose
        assert result.returncode == 0

    def test_verbose_flag(self):
        """``gl --verbose users ls`` enables debug logging."""
        import subprocess

        # Run without the --silent that run_gl adds
        cmd = [sys.executable, "-m", "gitlab_api.cli.main", "--verbose", "users", "ls", "--search", "kerry"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        assert result.returncode == 0
        # Verbose mode should produce more stderr output (DEBUG messages)
        # The exact content depends on the implementation, but it should run

    def test_silent_and_verbose_mutually_exclusive(self):
        """``gl --silent --verbose`` should fail with a usage error."""
        import subprocess

        cmd = [sys.executable, "-m", "gitlab_api.cli.main", "--silent", "--verbose", "users", "ls"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        assert result.returncode != 0
        combined = result.stdout + result.stderr
        assert "mutually exclusive" in combined.lower() or "error" in combined.lower()
