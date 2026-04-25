import datetime
import enum

from .base import *


class Job(Base):
    DEFAULT_TABLE_ATTRIBUTES = [
        "Name",
        "Stage",
        "Status",
        "Duration",
    ]

    class Status(str, enum.Enum):
        CREATED = "created"
        WAITING = "waiting_for_resource"
        PREPARING = "preparing"
        PENDING = "pending"
        RUNNING = "running"
        SUCCESS = "success"
        FAILED = "failed"
        CANCELED = "canceled"
        SKIPPED = "skipped"
        BLOCKED = "blocked"
        SCHEDULED = "scheduled"

        def __str__(self) -> str:
            return self.value

    def __init__(self, gl_data, pipeline):
        import gitlab_api as glapi

        super().__init__(gl_data)
        self.pipeline: "glapi.Pipeline" = pipeline
        self._duration: datetime.timedelta = None
        self._trace: list[str] = None

    @property
    def id(self) -> int:
        return int(self.gl_data.id)

    @property
    def iid(self) -> int:
        # Jobs don't have an IID, so we'll just make it a synonym for ID
        return self.id

    @property
    def name(self) -> str:
        return self.gl_data.name

    @property
    def title(self) -> str:
        return self.name

    @property
    def stage(self) -> str:
        return self.gl_data.stage

    @property
    def status(self) -> "Job.Status":
        return Job.Status(self.gl_data.status)

    @property
    def duration(self) -> datetime.timedelta:
        if not self._duration:
            seconds = getattr(self.gl_data, "duration", None)
            self._duration = datetime.timedelta(seconds=seconds) if seconds is not None else seconds
        return self._duration

    @property
    def default_table_attributes(self):
        return Job.DEFAULT_TABLE_ATTRIBUTES

    @property
    def trace(self) -> list[str]:
        if self._trace is None:
            data: bytes = self.gl_data.trace()
            data = data.decode('utf-8', errors='replace') if isinstance(data, bytes) else data
            self._trace = data.splitlines()
        return self._trace
