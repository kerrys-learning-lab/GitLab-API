import datetime
import humanize
from .base import *

class Job(Base):

    DEFAULT_TABLE_ATTRIBUTES = [
        'Name',
        'Stage',
        'Status',
        'Duration',
    ]

    class Status(str, enum.Enum):
        CREATED = 'created'
        WAITING = 'waiting_for_resource'
        PREPARING = 'preparing'
        PENDING = 'pending'
        RUNNING = 'running'
        SUCCESS = 'success'
        FAILED = 'failed'
        CANCELED = 'canceled'
        SKIPPED = 'skipped'
        BLOCKED = 'blocked'
        SCHEDULED = 'scheduled'

        def __str__(self) -> str:
            return self.value

    def __init__(self, gl_data, pipeline):
        import gitlab_api as glapi
        super().__init__(gl_data)
        self.pipeline: 'glapi.Pipeline' = pipeline
        self._duration: datetime.timedelta = None

    @property
    def id(self) -> int:
        return int(self.gl_data.id)

    @property
    def name(self) -> str:
        return self.gl_data.name

    @property
    def stage(self) -> str:
        return self.gl_data.stage

    @property
    def status(self) -> 'Job.Status':
        return Job.Status(self.gl_data.status)

    @property
    def duration(self) -> datetime.timedelta:
        if not self._duration:
            seconds = getattr(self.gl_data, 'duration', None)
            self._duration = datetime.timedelta(seconds=seconds) if seconds is not None else seconds
        return self._duration

    def table(self, attributes: list[str] = None, **kwargs) -> rich.table:
        table = self._create_table(f'Job {self.id} for Pipeline \'{self.pipeline.iid}\'',
                                   attributes or Job.DEFAULT_TABLE_ATTRIBUTES,
                                   **kwargs)

        return table

    def nested_table(self, attributes: list[str] = None, **kwargs) -> rich.table:
        return self._nested_table(attributes or Job.DEFAULT_TABLE_ATTRIBUTES,
                                  **kwargs)
