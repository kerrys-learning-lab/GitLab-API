import command_line_utilities as clu
from ..project import Project

class ProjectExclusionFilter(clu.Filter):
    """Filter out items whose project path matches any of the exclude patterns.

    Each item must have a ``project`` attribute with a ``path`` property that
    returns the full project path (e.g. ``group/subgroup/project``).

    Matching is done by suffix: if the user passes ``my-project``, it will
    match ``group/subgroup/my-project``.  A full path also works.
    """

    def __init__(self, exclude_projects: tuple[str, ...]):
        super().__init__()
        self.exclude_projects = exclude_projects

    def accept(self, item) -> bool:
        if not self.exclude_projects:
            return True

        project_path = item.path if isinstance(item, Project) else item.project.path
        for pattern in self.exclude_projects:
            if project_path == pattern or project_path.endswith(f"/{pattern}"):
                return False
        return True
