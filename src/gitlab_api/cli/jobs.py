import click
import gitlab_api as glapi
import rich


@click.group()
def jobs():
    """Manage GitLab CI/CD jobs."""
    pass


@jobs.command("log")
@glapi.click.project_argument
@glapi.click.job_argument
@click.option("--tail", default=None, type=int, help="Show only the last N lines.")
def jobs_log(project: glapi.Project,
             job: glapi.Job,
             tail: bool):
    """Show the log (trace) output of a job."""
    trace = job.trace

    if tail:
        trace = trace[-tail:]

    trace = "\n".join(trace)
    rich.print(trace)
