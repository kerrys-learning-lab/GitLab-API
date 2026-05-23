import command_line_utilities as clu
import copy
import logging
import pathlib
import sys

import click

import gitlab_api as glapi


@click.group()
def mrs():
    """Manage GitLab merge requests."""
    pass


@mrs.command("ls")
@glapi.click.mr_state_filter
@glapi.click.assignee_option
@glapi.click.limit_option()
@glapi.click.columns_option
@clu.click.output_format_option
@glapi.click.all_option
@clu.click.output_dir_option
@glapi.click.exclude_projects
@glapi.click.project_filter
def mrs_ls(project: glapi.Project,
           state: glapi.MergeRequest.State,
           assignee: glapi.User,
           limit: int,
           all: bool,
           output_format: clu.OutputFormat,
           output_dir: pathlib.Path,
           columns: list[str],
           exclude_projects: clu.Filter):
    """List merge requests for a project, or globally if --project is omitted."""

    kwargs = copy.deepcopy(glapi.MergeRequest.DEFAULT_SEARCH_CRITERIA)
    if state != "all":
        kwargs["state"] = state
    if assignee:
        kwargs["assignee_id"] = assignee.id
    if not project:
        kwargs["scope"] = "all"

    if all:
        kwargs['get_all'] = True
    else:
        kwargs['per_page'] = limit
        kwargs['get_all'] = False

    func = project.search_merge_requests if project else glapi.MergeRequest.search

    columns = columns or copy.deepcopy(glapi.MergeRequest.DEFAULT_TABLE_COLUMNS)

    output_formatter = clu.OutputFormatter.create(title="GitLab Merge Requests",
                                                  format=output_format,
                                                  columns=columns,
                                                  filter=exclude_projects,
                                                  root=output_dir,
                                                  filestem_cb=lambda issue: issue.filestem)

    with output_formatter:
        with clu.Progress("Retrieving MRs", func, show_each=True) as progress:
            for mr in progress.invoke(**kwargs):
                output_formatter.append(mr)

    if not output_formatter.values:
        click.echo("No matching MRs found.")


@mrs.command("get")
@click.option("--show-notes", is_flag=True, help="Show Merge Request notes")
@click.option("--show-pipelines", is_flag=True, help="Show Merge Request pipelines")
@clu.click.output_format_option
@clu.click.output_dir_option
@glapi.click.project_argument
@glapi.click.mr_argument
def mrs_get(project: glapi.Project,
            mr: glapi.MergeRequest,
            output_format: clu.OutputFormat,
            output_dir: pathlib.Path,
            show_notes: bool,
            show_pipelines: bool):
    """Show full detail for a single merge request."""

    if output_format == clu.OutputFormat.TABLE:
        mr.print_table(show_notes=show_notes, show_pipelines=show_pipelines)
    elif output_dir:
        result = mr.write(output_format, output_dir / project.safe_path)
        click.echo(f'Wrote MR {mr.iid} to {result}')
    else:
        mr.stream(output_format)


@mrs.command("create")
@glapi.click.assignee_option
@click.option("--label", "labels", multiple=True, help="Label to add (repeatable).")
@glapi.click.project_argument
@click.argument("source-branch", required=True)
@click.argument("target-branch", required=True)
@click.argument("title", required=True)
@clu.click.stdin_argument('description', required=False)
def mrs_create(project: glapi.Project,
               source_branch: str,
               target_branch: str,
               title: str,
               description: str,
               assignee: glapi.User,
               labels: list[str]):
    """Create a new merge request."""
    project.create_merge_request(title,
                                 source_branch,
                                 target_branch,
                                 description=description,
                                 assignee=assignee,
                                 labels=list(labels) if labels else None)


@mrs.command("merge")
@click.option(
    "--now",
    "now",
    is_flag=True,
    default=False,
    help="Merge immediately rather than waiting for the pipeline to succeed.",
)
@click.option("--no-squash", is_flag=True, default=False, help="Don't squash commits")
@click.option("--keep-source", is_flag=True, default=False, help="Don't remove the source branch")
@glapi.click.project_argument
@glapi.click.mr_argument
def mrs_merge(project: glapi.Project,
              mr: glapi.MergeRequest,
              now: bool,
              no_squash: bool,
              keep_source: bool):
    """Merge a merge request, or set it to merge when pipeline succeeds."""
    mr.merge(auto_merge=not now, remove_source_branch=not keep_source, squash=not no_squash)

    if now:
        click.echo(f"MR !{mr.iid} merged.")
    else:
        click.echo(f"MR !{mr.iid} set to merge when pipeline succeeds.")


@mrs.command("comment")
@glapi.click.project_argument
@glapi.click.mr_argument
@clu.click.stdin_argument("message", required=True)
def mrs_comment(project: glapi.Project,
                mr: glapi.MergeRequest,
                message: str):
    """Post a comment on a merge request."""
    note = mr.create_comment(message)
    click.echo(f"Posted comment #{note.id} on MR !{mr.iid}.")
