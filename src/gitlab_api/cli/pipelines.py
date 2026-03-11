import copy
import pathlib
import sys

import click

import gitlab_api as glapi

from .utils import *


@click.group()
def pipelines():
    """Manage GitLab CI/CD pipelines."""
    pass


@pipelines.command("ls")
@click.option(
    "--project", default=None, help="Project ID or path (e.g. group/project). Omit for cross-project listing."
)
@click.option("--ref", default=None, help="Filter by branch or tag name.")
@click.option(
    "--status",
    default=None,
    type=click.Choice(m.value for m in glapi.Pipeline.Status),
    help="Filter by pipeline status.",
)
@click.option("--limit", default=20, show_default=True, help="Maximum number of pipelines to return.")
@click.option(
    "--format",
    "format",
    type=click.Choice(m.value for m in glapi.OutputFormat),
    help="Output formatted to the given directory, one file for each Issue.",
)
@click.option(
    "--output-dir",
    type=pathlib.Path,
    default=None,
    help="Directory for file output. Required with --format to write files; omit to print to stdout.",
)
@click.option("--columns", default=None, help="Comma-separated list of columns to display (e.g. id,status,ref).")
@click.option(
    "--exclude-project",
    "exclude_projects",
    multiple=True,
    help="Exclude pipelines from this project (repeatable). Supports suffix matching.",
)
def pipelines_ls(project, ref, status, limit, format, output_dir, columns, exclude_projects):
    """List recent pipelines for a project, or globally if --project is omitted."""
    global_query = project is None

    if global_query:
        func = glapi.Pipeline.search
        pipeline_list = rich_generator_progress(
            "Retrieving pipelines", func, per_page=limit, ref=ref, status=status, get_all=False
        )
    else:
        proj = glapi.Project.get(project)
        pipeline_list = rich_generator_progress(
            "Retrieving pipelines", proj.search_pipelines, per_page=limit, ref=ref, status=status, get_all=False
        )

    pipeline_list = filter_by_exclude_project(pipeline_list, exclude_projects)

    if not pipeline_list:
        click.echo("No pipelines found.")
        return

    if format and output_dir is not None:
        [pipeline.write(output_dir, glapi.OutputFormat(format)) for pipeline in pipeline_list]
        click.echo(f"Wrote {len(pipeline_list)} Pipelines to {output_dir}", err=True)
        return
    elif format:
        dump_to_stdout(pipeline_list, glapi.OutputFormat(format))
        return

    if columns:
        table_columns = parse_columns(columns, glapi.Pipeline.DEFAULT_TABLE_COLUMNS)
    else:
        table_columns = copy.deepcopy(glapi.Pipeline.DEFAULT_TABLE_COLUMNS)
        if not global_query:
            # Remove Project column for single-project queries if present
            if "Project" in table_columns:
                table_columns.remove("Project")

    title = "GitLab Pipelines" if global_query else f"Pipelines for Project '{proj.name}'"
    glapi.Pipeline.print_table(title, table_columns, pipeline_list)


@pipelines.command("get")
@click.option(
    "--format",
    "format",
    type=click.Choice(m.value for m in glapi.OutputFormat),
    help="Output formatted to the given directory, one file for each Issue.",
)
@click.option("--show-jobs", is_flag=True, help="Show Pipeline jobs")
@click.argument("project", required=True)
@click.argument("iid", type=int, required=True)
def pipelines_get(project, iid, format, show_jobs):
    """Show full detail for a single pipeline, optionally including jobs."""
    try:
        proj = glapi.Project.get(project)
        pipeline = proj.get_pipeline(iid)

        if format:
            pipeline.dump(glapi.OutputFormat(format))
        else:
            console = rich.console.Console(stderr=True)
            table = pipeline.table(show_jobs=show_jobs, show_lines=True)
            console.print(table)
    except glapi.ProjectNotFoundError:
        click.echo(f"Error: Project not found: '{project}'.", err=True)
        sys.exit(1)
    except glapi.PipelineNotFoundError:
        click.echo(f"Error: pipeline #{iid} not found in project '{project}'.", err=True)
        sys.exit(1)
