import datetime
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from gitlab_api.merge_request import MR, MergeRequest, Pipeline
from gitlab_api.enums import *
from test.conftest import make_gl_mr, make_gl_note, make_gl_project, make_gl_user


@pytest.fixture
def mock_client():
    with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        # Setup default users
        for uname in ["testuser", "reviewer", "merger", "closer"]:
            make_gl_user(username=uname)
            gl.users.list.side_effect = lambda username=None, **kw: (
                [make_gl_user(username=username)] if username else []
            )
        yield gl


@pytest.fixture
def project(mock_client):
    from gitlab_api.project import Project

    gl_proj = make_gl_project()
    mock_client.projects.get.return_value = gl_proj
    return Project.get("group/test-project")


class TestMergeRequest:
    def test_type(self, project):
        gl_mr = make_gl_mr(iid=10)
        mr = MergeRequest(gl_mr, project)
        assert mr.entity_type == EntityType.MergeRequest

    def test_iid(self, project):
        gl_mr = make_gl_mr(iid=10)
        mr = MergeRequest(gl_mr, project)
        assert mr.iid == 10

    def test_title(self, project):
        gl_mr = make_gl_mr(title="Add feature")
        mr = MergeRequest(gl_mr, project)
        assert mr.title == "Add feature"

    def test_description(self, project):
        gl_mr = make_gl_mr(description="Some description")
        mr = MergeRequest(gl_mr, project)
        assert mr.description == "Some description"

    def test_source_branch(self, project):
        gl_mr = make_gl_mr(source_branch="feature-x")
        mr = MergeRequest(gl_mr, project)
        assert mr.source_branch == "feature-x"

    def test_target_branch(self, project):
        gl_mr = make_gl_mr(target_branch="develop")
        mr = MergeRequest(gl_mr, project)
        assert mr.target_branch == "develop"

    def test_url(self, project):
        gl_mr = make_gl_mr(web_url="https://gl.example.com/mr/10")
        mr = MergeRequest(gl_mr, project)
        assert mr.url == "https://gl.example.com/mr/10"

    def test_state(self, project):
        gl_mr = make_gl_mr(state="merged")
        mr = MergeRequest(gl_mr, project)
        assert mr.state == MergeRequest.State.MERGED

    def test_author(self, project, mock_client):
        gl_mr = make_gl_mr(author={"username": "testuser"})
        mr = MergeRequest(gl_mr, project)
        assert mr.author.username == "testuser"

    def test_assignee_present(self, project, mock_client):
        gl_mr = make_gl_mr(assignee={"username": "reviewer"})
        mr = MergeRequest(gl_mr, project)
        assert mr.assignee.username == "reviewer"

    def test_assignee_none(self, project):
        gl_mr = make_gl_mr(assignee=None)
        mr = MergeRequest(gl_mr, project)
        assert mr.assignee is None

    def test_merged_by_present(self, project, mock_client):
        gl_mr = make_gl_mr(merge_user={"username": "merger"})
        mr = MergeRequest(gl_mr, project)
        assert mr.merged_by.username == "merger"

    def test_merged_by_none(self, project):
        gl_mr = make_gl_mr(merge_user=None)
        mr = MergeRequest(gl_mr, project)
        assert mr.merged_by is None

    def test_closed_by_present(self, project, mock_client):
        gl_mr = make_gl_mr(closed_by={"username": "closer"})
        mr = MergeRequest(gl_mr, project)
        assert mr.closed_by.username == "closer"

    def test_closed_by_none(self, project):
        gl_mr = make_gl_mr(closed_by=None)
        mr = MergeRequest(gl_mr, project)
        assert mr.closed_by is None

    def test_labels(self, project):
        gl_mr = make_gl_mr(labels=["z-label", "a-label"])
        mr = MergeRequest(gl_mr, project)
        assert mr.labels == ["a-label", "z-label"]

    def test_scoped_label_found(self, project):
        gl_mr = make_gl_mr(labels=["workflow::review", "type::feature"])
        mr = MergeRequest(gl_mr, project)
        assert mr.scoped_label("workflow") == "workflow::review"

    def test_scoped_label_not_found(self, project):
        gl_mr = make_gl_mr(labels=["bug"])
        mr = MergeRequest(gl_mr, project)
        assert mr.scoped_label("priority") is None

    def test_pipeline_status_present(self, project):
        gl_mr = make_gl_mr(head_pipeline={"status": "success"})
        mr = MergeRequest(gl_mr, project)
        assert mr.pipeline_status == Pipeline.Status.SUCCESS

    def test_pipeline_status_none(self, project):
        gl_mr = make_gl_mr(head_pipeline=None)
        mr = MergeRequest(gl_mr, project)
        assert mr.pipeline_status is None

    def test_is_approved_true(self, project):
        gl_mr = make_gl_mr()
        approvals = MagicMock()
        approvals.approved = True
        gl_mr.approvals.get.return_value = approvals
        mr = MergeRequest(gl_mr, project)
        assert mr.is_approved is True

    def test_is_approved_false(self, project):
        gl_mr = make_gl_mr()
        approvals = MagicMock()
        approvals.approved = False
        gl_mr.approvals.get.return_value = approvals
        mr = MergeRequest(gl_mr, project)
        assert mr.is_approved is False

    def test_has_unresolved_discussions_true(self, project, mock_client):
        gl_mr = make_gl_mr()
        # Create a Discussion object with unresolved notes
        # The MR code accesses d.individual_note (not d.is_individual_note),
        # so we need to create a proper Discussion mock with that attribute.
        disc = MagicMock()
        disc.is_individual_note = False
        note_mock = MagicMock()
        note_mock.resolvable = True
        note_mock.resolved = False
        disc.notes = [note_mock]
        # Bypass the discussions property by setting _discussions directly
        mr = MergeRequest(gl_mr, project)
        mr._discussions = [disc]
        assert mr.has_unresolved_discussions is True

    def test_has_unresolved_discussions_false(self, project):
        gl_mr = make_gl_mr()
        gl_mr.discussions.list.return_value = []
        mr = MergeRequest(gl_mr, project)
        assert mr.has_unresolved_discussions is False

    def test_notes_filtering(self, project, mock_client):
        gl_note_user = make_gl_note(id=1, system=False, body="user note")
        gl_note_system = make_gl_note(id=2, system=True, body="system note")
        gl_mr = make_gl_mr()
        gl_mr.notes.list.return_value = [gl_note_user, gl_note_system]
        mr = MergeRequest(gl_mr, project)
        assert len(mr.notes) == 1
        assert mr.notes[0].body == "user note"

    def test_last_note(self, project, mock_client):
        gl_note1 = make_gl_note(id=1, system=False, body="first")
        gl_note2 = make_gl_note(id=2, system=False, body="second")
        gl_mr = make_gl_mr()
        gl_mr.notes.list.return_value = [gl_note1, gl_note2]
        mr = MergeRequest(gl_mr, project)
        assert mr.last_note.body == "second"

    def test_merge_defaults(self, project):
        gl_mr = make_gl_mr()
        mr = MergeRequest(gl_mr, project)
        mr.merge()
        gl_mr.merge.assert_called_once_with(
            auto_merge=True,
            should_remove_source_branch=True,
            squash=True,
        )

    def test_create_comment(self, project, mock_client):
        gl_mr = make_gl_mr()
        gl_note = make_gl_note(id=555, body="comment text")
        gl_mr.notes.create.return_value = gl_note
        mr = MergeRequest(gl_mr, project)
        note = mr.create_comment("comment text")
        assert note.body == "comment text"

    def test_str(self, project):
        gl_mr = make_gl_mr(iid=15)
        mr = MergeRequest(gl_mr, project)
        assert str(mr) == "group/test-project!15"

    def test_mr_alias(self):
        assert MR is MergeRequest

    def test_merged_at_bug_fixed(self, project):
        """Verify that merged_at assigns to _merged_at, not _updated_at."""
        gl_mr = make_gl_mr(merged_at="2024-05-01T10:00:00Z")
        mr = MergeRequest(gl_mr, project)
        result = mr.merged_at
        assert result is not None
        assert mr._merged_at is not None

    def test_duration_since_last_activity(self, project):
        """Verify datetime.datetime.now is used (not datetime.now)."""
        gl_mr = make_gl_mr(updated_at="2024-01-01T00:00:00Z")
        mr = MergeRequest(gl_mr, project)
        result = mr.duration_since_last_activity
        assert isinstance(result, datetime.timedelta)

    def test_discussions_initialized(self, project):
        """Verify self._discussions is initialized to [] before appending."""
        gl_mr = make_gl_mr()
        disc_mock = MagicMock(spec=[])
        disc_mock.attributes = {"individual_note": True, "notes": []}
        gl_mr.discussions.list.return_value = [disc_mock]
        mr = MergeRequest(gl_mr, project)
        # Should not raise AttributeError
        discussions = mr.discussions
        assert isinstance(discussions, list)
        assert len(discussions) == 1
