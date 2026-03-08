import json
import sys
import click
import gitlab_api as glapi
import pathlib
from .utils import *

@click.group()
def projects():
    """Manage GitLab projects."""
    pass


@projects.command("ls")
@click.option("--search", default=None, help="Filter projects by name.")
@click.option("--format", "format", type=click.Choice(m.value for m in glapi.OutputFormat), help="Output formatted to the given directory, one file for each Issue.")
@click.option("--archived", "archived", is_flag=True, help="Search/list archived projects.")
@click.option("--output-dir", type=pathlib.Path, default=".")
def projects_ls(search, format, archived, output_dir):
    """List accessible GitLab projects."""
    kwargs = {"membership": True, "order_by": "name", "sort": "asc", 'archived': archived}
    if search:
        kwargs["search"] = search

    projects = rich_generator_progress('Retrieving projects',
                                       glapi.Project.search,
                                       **kwargs)

    if not projects:
        click.echo("No projects found.")
    elif format:
        [proj.write(output_dir, glapi.OutputFormat(format)) for proj in projects]
        click.echo(f'Wrote {len(projects)} Projects to {output_dir}', err=True)
    else:
        glapi.Project.print_table('GitLab Projects',
                                  glapi.Project.DEFAULT_TABLE_COLUMNS,
                                  projects)


@projects.command("create")
@click.option("--name", required=True, help="Project name.")
@click.option("--namespace", required=True, help="Group path or ID to create the project in.")
@click.option(
    "--visibility",
    default="internal",
    type=click.Choice(["private", "internal", "public"]),
    show_default=True,
    help="Project visibility.",
)
@click.option("--description", default=None, help="Project description.")
@click.pass_obj
def projects_create(obj, name, namespace, visibility, description):
    """Create a new project in a namespace (group)."""

    try:
        project = glapi.Project.create(name, namespace, visibility, description=description)
        click.echo(f"Created project #{project.id}: {project.path}")
        click.echo(f"URL: {project.web_url}")
    except glapi.GroupNotFoundError:
        click.echo(f"Error: namespace '{namespace}' not found.", err=True)
        sys.exit(1)
