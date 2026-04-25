import command_line_utilities as clu
import copy
import pathlib
import sys

import click

import gitlab_api as glapi


@click.group()
def pipelines():
    """Manage GitLab CI/CD pipelines."""
    pass


@pipelines.command("ls")
@glapi.click.project_filter
@glapi.click.ref_filter
@glapi.click.pipeline_status_filter
@glapi.click.all_option
@clu.click.output_format_option
@clu.click.output_dir_option
@glapi.click.columns_option
@glapi.click.exclude_projects
@glapi.click.limit_option(default=10)
def pipelines_ls(project: glapi.Project,
                 ref: str,
                 status: glapi.Pipeline.Status,
                 limit: int,
                 all: bool,
                 output_format: clu.OutputFormat,
                 output_dir: pathlib.Path,
                 columns: list[str],
                 exclude_projects: clu.Filter):
    """List recent pipelines for a project, or globally if --project is omitted."""
    kwargs = copy.deepcopy(glapi.Pipeline.DEFAULT_SEARCH_CRITERIA)

    if all:
        kwargs['get_all'] = True
    else:
        kwargs['per_page'] = limit
        kwargs['get_all'] = False

    if ref:
        kwargs['ref']=ref
    if status:
        kwargs['status']=status

    if not project:
        # Retrieving Pipelines is a two-step process:
        #   1 - Retrieving Projects
        #   2 - Retrieving Pipelines
        #
        # The Pipeline API will do both, but it doesn't show intermediate
        # progress.. so, we cheat by retrieving the relevant Projects (and
        # display progress), then hand it off to the Pipeline class
        with clu.Progress('Retrieving projects', glapi.Project.search) as progress1:
            for _ in progress1.invoke():
                pass

    func = project.search_pipelines if project else glapi.Pipeline.search

    output_formatter = clu.OutputFormatter.create(title='GitLab Pipelines',
                                                  format=output_format,
                                                  columns=columns or glapi.Pipeline.DEFAULT_TABLE_COLUMNS,
                                                  filter=exclude_projects,
                                                  root=output_dir,
                                                  filestem_cb=lambda p: p.filestem)

    columns = columns or copy.deepcopy(glapi.Pipeline.DEFAULT_TABLE_COLUMNS)
    if project and 'Project' in columns:
        columns.remove("Project")

    with output_formatter:
        with clu.Progress("Retrieving pipelines", func, show_each=True) as progress2:
            for pipeline in progress2.invoke(**kwargs):
                output_formatter.append(pipeline)

    if not output_formatter.values:
        click.echo("No matching pipelines found.")


@pipelines.command("get")
@clu.click.output_format_option
@clu.click.output_dir_option
@click.option("--show-jobs", is_flag=True, help="Show Pipeline jobs")
@glapi.click.project_argument
@glapi.click.pipeline_argument
def pipelines_get(project: glapi.Project,
                  pipeline: glapi.Pipeline,
                  output_format: clu.OutputFormat,
                  output_dir: pathlib.Path,
                  show_jobs: bool):
    """Show full detail for a single pipeline, optionally including jobs."""

    if output_format == clu.OutputFormat.TABLE:
        pipeline.print_table(show_jobs=show_jobs)
    elif output_dir:
        result = pipeline.write(output_format, output_dir / project.safe_path)
        click.echo(f'Wrote Pipeline {pipeline.iid} to {result}')
    else:
        pipeline.stream(output_format)
