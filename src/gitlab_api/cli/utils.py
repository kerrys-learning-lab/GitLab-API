import json
import sys
import yaml

import click
import rich.progress

from gitlab_api.base import Base
from gitlab_api.utils import OutputFormat


def parse_columns(columns_str: str, valid_columns: list[str]) -> list[str]:
    """Parse a comma-separated columns string and validate against valid columns.

    Column matching is case-insensitive and underscore/space-insensitive:
    'created_at', 'Created at', and 'created at' all match 'Created at'.

    Returns the matched column names using their canonical form from valid_columns.
    Raises click.BadParameter for any invalid column names.
    """
    # Build a lookup from sanitized name -> canonical name
    canonical = {}
    for col in valid_columns:
        sanitized = Base.sanitize_attr_name(col)
        canonical[sanitized] = col

    requested = [c.strip() for c in columns_str.split(',') if c.strip()]
    result = []
    invalid = []

    for col in requested:
        sanitized = Base.sanitize_attr_name(col)
        if sanitized in canonical:
            result.append(canonical[sanitized])
        else:
            invalid.append(col)

    if invalid:
        raise click.BadParameter(
            f"Invalid column(s): {', '.join(invalid)}. "
            f"Valid columns: {', '.join(valid_columns)}"
        )

    return result


def dump_to_stdout(items, format: OutputFormat):
    """Serialize a list of model objects to stdout as JSON array or YAML list."""
    dicts = [item.asdict() for item in items]
    if format == OutputFormat.JSON:
        print(json.dumps(dicts, indent=2))
    else:
        yaml.dump(dicts, sys.stdout, default_flow_style=False, sort_keys=False)


def rich_generator_progress(task_title: str, func, *args, **kwargs):
    values = []
    with rich.progress.Progress(rich.progress.TextColumn('[progress.description]{task.description}'),
                                rich.progress.BarColumn(),
                                rich.progress.TaskProgressColumn(),
                                rich.progress.MofNCompleteColumn(),
                                rich.progress.TextColumn('{task.fields[project_name]}'),
                                transient=True) as progress:
        task = progress.add_task(task_title, total=None, project_name='')
        for progress_update in func(*args, **kwargs):
            v = progress_update.value
            values.append(v)
            progress.update(task,
                            completed=progress_update.completed,
                            total=progress_update.total,
                            refresh=True,
                            project_name=f'Processed: \'{v}\'')
    return values
