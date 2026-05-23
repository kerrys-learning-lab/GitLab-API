import datetime
from unittest.mock import MagicMock, PropertyMock, patch
import gitlab.exceptions
import pytest

from gitlab_api.pipeline import Pipeline
from gitlab_api.enums import *
from test.conftest import make_gl_job, make_gl_pipeline, make_gl_project, make_gl_user
import command_line_utilities as clu

@pytest.fixture
def mock_client():
    with patch("gitlab_api.client._Client.connection", new_callable=PropertyMock) as mock_conn:
        gl = MagicMock()
        mock_conn.return_value = gl
        gl_user = make_gl_user(username="testuser")
        gl.users.list.return_value = [gl_user]
        yield gl


@pytest.fixture
def project(mock_client):
    from gitlab_api.project import Project

    gl_proj = make_gl_project()
    mock_client.projects.get.return_value = gl_proj
    return Project.get("group/test-project")


class TestPipeline:
    def test_type(self, project):
        gl_p = make_gl_pipeline(id=100)
        p = Pipeline(gl_p, project)
        assert p.entity_type == EntityType.Pipeline

    def test_id(self, project):
        gl_p = make_gl_pipeline(id=100)
        p = Pipeline(gl_p, project)
        assert p.id == 100

    def test_iid(self, project):
        gl_p = make_gl_pipeline(iid=50)
        p = Pipeline(gl_p, project)
        assert p.iid == 50

    def test_status(self, project):
        gl_p = make_gl_pipeline(status="success")
        p = Pipeline(gl_p, project)
        assert p.status == Pipeline.Status.SUCCESS

    def test_ref(self, project):
        gl_p = make_gl_pipeline(ref="main")
        p = Pipeline(gl_p, project)
        assert p.ref == "main"

    def test_source(self, project):
        gl_p = make_gl_pipeline(source="push")
        p = Pipeline(gl_p, project)
        assert p.source == "push"

    def test_sha(self, project):
        gl_p = make_gl_pipeline(sha="abc123")
        p = Pipeline(gl_p, project)
        assert p.sha == "abc123"

    def test_url(self, project):
        gl_p = make_gl_pipeline(web_url="https://gl.example.com/pipelines/100")
        p = Pipeline(gl_p, project)
        assert p.url == "https://gl.example.com/pipelines/100"

    def test_duration_from_seconds(self, project):
        gl_p = make_gl_pipeline(duration=120)
        p = Pipeline(gl_p, project)
        assert p.duration == datetime.timedelta(seconds=120)

    def test_duration_none(self, project):
        gl_p = make_gl_pipeline()
        # Remove the duration attribute to simulate None
        del gl_p.duration
        gl_p.duration = None
        p = Pipeline(gl_p, project)
        # getattr returns None, timedelta not created
        assert p.duration is None

    def test_successful(self, project):
        gl_p = make_gl_pipeline(status="success")
        p = Pipeline(gl_p, project)
        assert p.successful is True

        gl_p2 = make_gl_pipeline(status="failed")
        p2 = Pipeline(gl_p2, project)
        assert p2.successful is False

    def test_title_format(self, project):
        gl_p = make_gl_pipeline(iid=50)
        p = Pipeline(gl_p, project)
        assert p.title == "group/test-project+50"

    def test_jobs_sorted_by_id(self, project, mock_client):
        gl_p = make_gl_pipeline()
        gl_job1 = make_gl_job(id=3, name="job3", stage="test", status="success")
        gl_job2 = make_gl_job(id=1, name="job1", stage="build", status="success")
        gl_job3 = make_gl_job(id=2, name="job2", stage="test", status="success")
        gl_p.jobs.list.return_value = [gl_job1, gl_job2, gl_job3]
        p = Pipeline(gl_p, project)
        jobs = p.jobs
        assert [j.id for j in jobs] == [1, 2, 3]


class TestCreateSearchFilter:
    def test_defaults(self):
        result = Pipeline.create_search_filter()
        assert result["order_by"] == "id"
        assert result["sort"] == clu.SortOrder.DESCENDING.value
        assert result["get_all"] is True

    def test_status_enum_conversion(self):
        result = Pipeline.create_search_filter(status=Pipeline.Status.FAILED)
        assert result["status"] == "failed"

    def test_skips_none(self):
        result = Pipeline.create_search_filter(ref=None, status="success")
        assert "ref" not in result
        assert result["status"] == "success"


class TestSearch:
    def test_search_aggregates_across_projects(self, mock_client):
        # Set up two projects
        gl_proj1 = make_gl_project(id=1, path_with_namespace="group/proj1")
        gl_proj2 = make_gl_project(id=2, path_with_namespace="group/proj2")
        mock_client.projects.list.return_value = [gl_proj1, gl_proj2]
        mock_client.projects.get.side_effect = lambda pid: {1: gl_proj1, 2: gl_proj2}[pid]

        # Each project returns one pipeline
        gl_p1 = make_gl_pipeline(id=10, iid=1)
        gl_p2 = make_gl_pipeline(id=20, iid=2)
        gl_proj1.pipelines.list.return_value = [gl_p1]
        gl_proj1.pipelines.get.return_value = gl_p1
        gl_proj2.pipelines.list.return_value = [gl_p2]
        gl_proj2.pipelines.get.return_value = gl_p2

        gl_user = make_gl_user(username="testuser")
        mock_client.users.list.return_value = [gl_user]

        results = list(Pipeline.search())
        assert len(results) == 2
        assert all(isinstance(r, clu.ProgressUpdate) for r in results)
        pipeline_ids = {r.value.id for r in results}
        assert pipeline_ids == {10, 20}

    def test_search_skips_failing_projects(self, mock_client):

        # One good project, one that raises on pipeline search
        gl_proj1 = make_gl_project(id=1, path_with_namespace="group/proj1")
        gl_proj2 = make_gl_project(id=2, path_with_namespace="group/proj2")
        mock_client.projects.list.return_value = [gl_proj1, gl_proj2]
        mock_client.projects.get.side_effect = lambda pid: {1: gl_proj1, 2: gl_proj2}[pid]

        gl_p1 = make_gl_pipeline(id=10, iid=1)
        gl_proj1.pipelines.list.return_value = [gl_p1]
        gl_proj1.pipelines.get.return_value = gl_p1
        gl_proj2.pipelines.list.side_effect = gitlab.exceptions.GitlabError("API error")

        gl_user = make_gl_user(username="testuser")
        mock_client.users.list.return_value = [gl_user]

        results = list(Pipeline.search())
        assert len(results) == 1
        assert results[0].value.id == 10


class TestDeduplicate:
    def test_keeps_newest(self, project):
        gl_p1 = make_gl_pipeline(id=1, iid=1, ref="main", source="push")
        gl_p2 = make_gl_pipeline(id=2, iid=2, ref="main", source="push")
        p1 = Pipeline(gl_p1, project)
        p2 = Pipeline(gl_p2, project)
        result = Pipeline.deduplicate([p1, p2])
        assert len(result) == 1
        assert result[0].iid == 2

    def test_different_refs_kept(self, project):
        gl_p1 = make_gl_pipeline(id=1, iid=1, ref="main", source="push")
        gl_p2 = make_gl_pipeline(id=2, iid=2, ref="develop", source="push")
        p1 = Pipeline(gl_p1, project)
        p2 = Pipeline(gl_p2, project)
        result = Pipeline.deduplicate([p1, p2])
        assert len(result) == 2

    def test_different_sources_kept(self, project):
        gl_p1 = make_gl_pipeline(id=1, iid=1, ref="main", source="push")
        gl_p2 = make_gl_pipeline(id=2, iid=2, ref="main", source="schedule")
        p1 = Pipeline(gl_p1, project)
        p2 = Pipeline(gl_p2, project)
        result = Pipeline.deduplicate([p1, p2])
        assert len(result) == 2
