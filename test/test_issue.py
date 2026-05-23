from unittest.mock import MagicMock, PropertyMock, patch

import pytest
from gitlab_api.issue import Issue
from gitlab_api.enums import *
from test.conftest import make_gl_issue, make_gl_note, make_gl_project, make_gl_user


@pytest.fixture
def mock_client():
    with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        # Setup default user
        gl_user = make_gl_user(username="testuser")
        gl.users.list.return_value = [gl_user]
        yield gl


@pytest.fixture
def project(mock_client):
    from gitlab_api.project import Project

    gl_proj = make_gl_project()
    mock_client.projects.get.return_value = gl_proj
    return Project.get("group/test-project")


class TestIssue:
    def test_type(self, project):
        gl_issue = make_gl_issue(iid=42)
        issue = Issue(gl_issue, project)
        assert issue.entity_type == EntityType.Issue

    def test_iid(self, project):
        gl_issue = make_gl_issue(iid=42)
        issue = Issue(gl_issue, project)
        assert issue.iid == 42

    def test_title(self, project):
        gl_issue = make_gl_issue(title="Fix Bug")
        issue = Issue(gl_issue, project)
        assert issue.title == "Fix Bug"

    def test_description_strip(self, project):
        gl_issue = make_gl_issue(description="  some text  ")
        issue = Issue(gl_issue, project)
        assert issue.description == "some text"

    def test_description_none(self, project):
        gl_issue = make_gl_issue(description=None)
        issue = Issue(gl_issue, project)
        assert issue.description is None

    def test_ref(self, project):
        gl_issue = make_gl_issue(iid=5)
        issue = Issue(gl_issue, project)
        assert issue.ref == "group/test-project#5"

    def test_state(self, project):
        gl_issue = make_gl_issue(state="opened")
        issue = Issue(gl_issue, project)
        assert issue.state == Issue.State.OPENED

    def test_url(self, project):
        gl_issue = make_gl_issue(web_url="https://gitlab.example.com/issues/1")
        issue = Issue(gl_issue, project)
        assert issue.url == "https://gitlab.example.com/issues/1"

    def test_assignee_present(self, project, mock_client):
        gl_issue = make_gl_issue(assignee={"username": "testuser"})
        issue = Issue(gl_issue, project)
        assert issue.assignee is not None
        assert issue.assignee.username == "testuser"

    def test_assignee_none(self, project):
        gl_issue = make_gl_issue(assignee=None)
        issue = Issue(gl_issue, project)
        assert issue.assignee is None

    def test_labels_sorted(self, project):
        gl_issue = make_gl_issue(labels=["z-label", "a-label", "m-label"])
        issue = Issue(gl_issue, project)
        assert issue.labels == ["a-label", "m-label", "z-label"]

    def test_scoped_label_found(self, project):
        gl_issue = make_gl_issue(labels=["bug", "priority::high", "workflow::review"])
        issue = Issue(gl_issue, project)
        assert issue.scoped_label("priority") == "priority::high"

    def test_scoped_label_not_found(self, project):
        gl_issue = make_gl_issue(labels=["bug"])
        issue = Issue(gl_issue, project)
        assert issue.scoped_label("priority") is None

    def test_notes_filtering_system(self, project, mock_client):
        gl_note_user = make_gl_note(id=1, system=False, body="user note")
        gl_note_system = make_gl_note(id=2, system=True, body="system note")
        gl_issue = make_gl_issue()
        gl_issue.notes.list.return_value = [gl_note_user, gl_note_system]
        issue = Issue(gl_issue, project)
        assert len(issue.notes) == 1
        assert issue.notes[0].body == "user note"

    def test_last_note(self, project, mock_client):
        gl_note1 = make_gl_note(id=1, system=False, body="first")
        gl_note2 = make_gl_note(id=2, system=False, body="second")
        gl_issue = make_gl_issue()
        gl_issue.notes.list.return_value = [gl_note1, gl_note2]
        issue = Issue(gl_issue, project)
        assert issue.last_note.body == "second"

    def test_last_note_empty(self, project):
        gl_issue = make_gl_issue()
        gl_issue.notes.list.return_value = []
        issue = Issue(gl_issue, project)
        assert issue.last_note is None

    def test_create_comment(self, project, mock_client):
        gl_issue = make_gl_issue()
        gl_note = make_gl_note(id=999, body="new comment")
        gl_issue.notes.create.return_value = gl_note
        issue = Issue(gl_issue, project)
        note = issue.create_comment("new comment")
        assert note.body == "new comment"
        gl_issue.notes.create.assert_called_once_with({"body": "new comment"})

    def test_str(self, project):
        gl_issue = make_gl_issue(iid=7)
        issue = Issue(gl_issue, project)
        assert str(issue) == "group/test-project#7"

    def test_editor_saves_on_exit(self, project):
        gl_issue = make_gl_issue()
        issue = Issue(gl_issue, project)
        with issue.edit() as editor:
            editor.title = "Updated Title"
        gl_issue.save.assert_called_once()
        assert gl_issue.title == "Updated Title"

    def test_editor_updates_labels(self, project):
        gl_issue = make_gl_issue(labels=["bug"])
        issue = Issue(gl_issue, project)
        with issue.edit() as editor:
            editor.labels.add("feature")
        gl_issue.save.assert_called_once()

    def test_editor_no_save_on_exception(self, project):
        gl_issue = make_gl_issue()
        issue = Issue(gl_issue, project)
        with pytest.raises(ValueError):
            with issue.edit() as editor:
                editor.title = "Updated Title"
                raise ValueError("test error")
        gl_issue.save.assert_not_called()
