"""Integration tests for ``gl users`` commands."""

import pytest

from .conftest import run_gl, run_gl_json

pytestmark = pytest.mark.integration


class TestUsersLs:
    """Tests for ``gl users ls``."""

    def test_users_ls_table_output(self):
        """``gl users ls`` returns a table with known users."""
        result = run_gl("users", "ls")
        assert result.returncode == 0
        # Should contain at least 'kerry' and 'claude'
        assert "kerry" in result.stdout.lower() or "Kerry" in result.stdout

    def test_users_ls_search_kerry(self):
        """``gl users ls --search kerry`` finds the kerry user."""
        result = run_gl("users", "ls", "--search", "kerry")
        assert result.returncode == 0
        assert "kerry" in result.stdout.lower() or "Kerry" in result.stdout

    def test_users_ls_search_claude(self):
        """``gl users ls --search claude`` finds the claude user."""
        result = run_gl("users", "ls", "--search", "claude")
        assert result.returncode == 0
        assert "claude" in result.stdout.lower() or "Claude" in result.stdout

    def test_users_ls_search_no_match(self):
        """``gl users ls --search nonexistent`` returns no results."""
        result = run_gl("users", "ls", "--search", "zzz_nonexistent_user_xyz")
        assert result.returncode == 0
        assert "No users found" in result.stdout
