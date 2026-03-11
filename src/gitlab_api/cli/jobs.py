import sys

import click
import gitlab.exceptions


def _resolve_project(gl, project_ref):
    """Return a project object given a numeric ID or namespaced path."""
    try:
        return gl.projects.get(project_ref)
    except gitlab.exceptions.GitlabGetError:
        click.echo(f"Error: project '{project_ref}' not found.", err=True)
        sys.exit(1)


@click.group()
def jobs():
    """Manage GitLab CI/CD jobs."""
    pass


@jobs.command("log")
@click.option("--project", required=True, help="Project ID or path (e.g. group/project).")
@click.option("--id", "job_id", required=True, type=int, help="Job ID.")
@click.option("--tail", default=None, type=int, help="Show only the last N lines.")
@click.pass_obj
def jobs_log(obj, project, job_id, tail):
    """Show the log (trace) output of a job."""
    gl = obj["gl"]
    proj = _resolve_project(gl, project)

    try:
        job = proj.jobs.get(job_id)
    except gitlab.exceptions.GitlabGetError:
        click.echo(f"Error: job #{job_id} not found in project '{project}'.", err=True)
        sys.exit(1)

    trace = job.trace()
    if isinstance(trace, bytes):
        trace = trace.decode("utf-8", errors="replace")

    if tail:
        lines = trace.splitlines()
        trace = "\n".join(lines[-tail:])

    click.echo(trace)
