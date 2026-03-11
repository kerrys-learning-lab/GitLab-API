import pytest
from unittest.mock import MagicMock
from gitlab_api.cli.utils import filter_by_exclude_project


def _make_item(project_path):
    """Create a mock item with a project.path attribute."""
    item = MagicMock()
    item.project.path = project_path
    return item


class TestFilterByExcludeProject:

    def test_empty_exclude_returns_all(self):
        items = [_make_item("group/project-a"), _make_item("group/project-b")]
        result = filter_by_exclude_project(items, ())
        assert len(result) == 2

    def test_exact_match_excludes(self):
        items = [
            _make_item("group/subgroup/project-a"),
            _make_item("group/subgroup/project-b"),
        ]
        result = filter_by_exclude_project(items, ("group/subgroup/project-a",))
        assert len(result) == 1
        assert result[0].project.path == "group/subgroup/project-b"

    def test_suffix_match_excludes(self):
        items = [
            _make_item("kerrys-learning-lab/claude/claude-test-project"),
            _make_item("kerrys-learning-lab/devsecops/gitlab-api"),
        ]
        result = filter_by_exclude_project(items, ("claude-test-project",))
        assert len(result) == 1
        assert result[0].project.path == "kerrys-learning-lab/devsecops/gitlab-api"

    def test_multiple_excludes(self):
        items = [
            _make_item("group/project-a"),
            _make_item("group/project-b"),
            _make_item("group/project-c"),
        ]
        result = filter_by_exclude_project(items, ("project-a", "project-c"))
        assert len(result) == 1
        assert result[0].project.path == "group/project-b"

    def test_no_match_returns_all(self):
        items = [_make_item("group/project-a"), _make_item("group/project-b")]
        result = filter_by_exclude_project(items, ("nonexistent",))
        assert len(result) == 2

    def test_partial_name_does_not_match(self):
        """Suffix matching requires the pattern after a '/' boundary."""
        items = [_make_item("group/my-project")]
        result = filter_by_exclude_project(items, ("project",))
        assert len(result) == 1

    def test_all_excluded(self):
        items = [_make_item("group/project-a")]
        result = filter_by_exclude_project(items, ("project-a",))
        assert len(result) == 0
