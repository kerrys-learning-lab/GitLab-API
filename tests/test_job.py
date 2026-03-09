import datetime
import pytest
from unittest.mock import MagicMock
from gitlab_api.job import Job
from tests.conftest import make_gl_job


class TestJob:
    def test_id(self):
        gl_job = make_gl_job(id=300)
        job = Job(gl_job, MagicMock())
        assert job.id == 300

    def test_name(self):
        gl_job = make_gl_job(name='build-job')
        job = Job(gl_job, MagicMock())
        assert job.name == 'build-job'

    def test_stage(self):
        gl_job = make_gl_job(stage='deploy')
        job = Job(gl_job, MagicMock())
        assert job.stage == 'deploy'

    def test_status(self):
        gl_job = make_gl_job(status='success')
        job = Job(gl_job, MagicMock())
        assert job.status == Job.Status.SUCCESS

    def test_duration_from_seconds(self):
        gl_job = make_gl_job(duration=90.5)
        job = Job(gl_job, MagicMock())
        assert job.duration == datetime.timedelta(seconds=90.5)

    def test_duration_none(self):
        gl_job = make_gl_job()
        del gl_job.duration
        gl_job.duration = None
        job = Job(gl_job, MagicMock())
        assert job.duration is None
