import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from gitlab_api.project import Project
from gitlab_api.issue import Issue
from gitlab_api.merge_request import MergeRequest
from gitlab_api.exceptions import (
    ProjectNotFoundError,
    InvalidGitlabProjectError,
    IssueNotFoundError,
    MergeRequestNotFoundError,
)
from tests.conftest import make_gl_project, make_gl_issue, make_gl_mr, make_gl_user
import gitlab.exceptions


class TestProject:
    @pytest.fixture
    def mock_client(self):
        with patch('gitlab_api.client._Client.connection', new_callable=PropertyMock) as mock_conn:
            gl = MagicMock()
            mock_conn.return_value = gl
            yield gl

    @pytest.fixture
    def mock_user(self, mock_client):
        gl_user = make_gl_user(username='testuser')
        mock_client.users.list.return_value = [gl_user]

    def test_get_by_path(self, mock_client):
        gl_proj = make_gl_project(path_with_namespace='group/test-project')
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')
        assert project.path == 'group/test-project'

    def test_get_by_id(self, mock_client):
        gl_proj = make_gl_project(id=42, path_with_namespace='group/test-project')
        mock_client.projects.get.return_value = gl_proj
        project = Project.get(42)
        assert project.id == 42

    def test_caching(self, mock_client):
        gl_proj = make_gl_project(path_with_namespace='group/test-project')
        mock_client.projects.get.return_value = gl_proj
        p1 = Project.get('group/test-project')
        p2 = Project.get('group/test-project')
        assert p1 is p2
        mock_client.projects.get.assert_called_once()

    def test_not_found_raises(self, mock_client):
        mock_client.projects.get.side_effect = gitlab.exceptions.GitlabGetError('not found')
        with pytest.raises(ProjectNotFoundError):
            Project.get('nonexistent/project')

    def test_rejects_gitlab_instance_path(self, mock_client):
        gl_proj = make_gl_project(path='gitlab-instance-abc123/monitoring',
                                  path_with_namespace='gitlab-instance-abc123/monitoring')
        mock_client.projects.get.return_value = gl_proj
        with pytest.raises(InvalidGitlabProjectError):
            Project.get('gitlab-instance-abc123/monitoring')

    def test_safe_path(self, mock_client):
        gl_proj = make_gl_project(path_with_namespace='group/sub/test-project')
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/sub/test-project')
        assert project.safe_path == 'group--sub--test-project'

    def test_properties(self, mock_client):
        gl_proj = make_gl_project(
            id=1, name='test-project', path_with_namespace='group/test-project',
            default_branch='main', tag_list=['python'], visibility='private',
            open_issues_count=5, archived=False,
        )
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')
        assert project.name == 'test-project'
        assert project.default_branch == 'main'
        assert project.tags == ['python']
        assert project.visibility == 'private'
        assert project.open_issues_count == 5
        assert project.archived is False

    def test_create_issue(self, mock_client, mock_user):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        gl_issue = make_gl_issue(iid=99, title='New Issue')
        project.gl_data.issues.create.return_value = gl_issue

        issue = project.create_issue('New Issue')
        assert issue.iid == 99
        assert issue.title == 'New Issue'

    def test_create_merge_request(self, mock_client, mock_user):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        gl_mr = make_gl_mr(iid=20, title='New MR')
        project.gl_data.mergerequests.create.return_value = gl_mr

        mr = project.create_merge_request('New MR', 'feature', 'main')
        assert mr.iid == 20

    def test_get_issue_cached(self, mock_client, mock_user):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        gl_issue = make_gl_issue(iid=5)
        project.gl_data.issues.get.return_value = gl_issue

        issue1 = project.get_issue(5)
        issue2 = project.get_issue(5)
        assert issue1 is issue2
        project.gl_data.issues.get.assert_called_once()

    def test_get_issue_not_found(self, mock_client):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        project.gl_data.issues.get.side_effect = gitlab.exceptions.GitlabGetError('not found')
        with pytest.raises(IssueNotFoundError):
            project.get_issue(999)

    def test_get_mr_not_found(self, mock_client):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        project.gl_data.mergerequests.get.side_effect = gitlab.exceptions.GitlabGetError('not found')
        with pytest.raises(MergeRequestNotFoundError):
            project.get_mr(999)

    def test_search_issues(self, mock_client, mock_user):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        gl_issue = make_gl_issue(iid=1)
        project.gl_data.issues.list.return_value = [gl_issue]
        project.gl_data.issues.get.return_value = gl_issue

        results = list(project.search_issues(state='opened'))
        assert len(results) == 1
        assert results[0].value.iid == 1

    def test_search_merge_requests(self, mock_client, mock_user):
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        gl_mr = make_gl_mr(iid=10)
        project.gl_data.mergerequests.list.return_value = [gl_mr]
        project.gl_data.mergerequests.get.return_value = gl_mr

        results = list(project.search_merge_requests(state='opened'))
        assert len(results) == 1
        assert results[0].value.iid == 10

    def test_search_pipelines(self, mock_client, mock_user):
        from tests.conftest import make_gl_pipeline
        gl_proj = make_gl_project()
        mock_client.projects.get.return_value = gl_proj
        project = Project.get('group/test-project')

        gl_pipeline = make_gl_pipeline(id=100, iid=50)
        project.gl_data.pipelines.list.return_value = [gl_pipeline]
        project.gl_data.pipelines.get.return_value = gl_pipeline

        results = list(project.search_pipelines())
        assert len(results) == 1
