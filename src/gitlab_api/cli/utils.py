import rich.progress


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
