import copy
import logging
import sys
import click
import gitlab_api as glapi
import pathlib
from rich.console import Console
from rich.markdown import Markdown
from .utils import *

LOGGER = logging.getLogger('gitlab-api.cli')

def _read_description(description):
    """If description is '-', read from stdin; otherwise return as-is."""
    if description == "-":
        return click.get_text_stream("stdin").read()
    return description


def _extract_project(item):
    """Extract the project path from a GitLab issue or MR object."""
    ref = getattr(item, "references", None)
    if ref and isinstance(ref, dict) and "full" in ref:
        full = ref["full"]
        for sep in ("#", "!"):
            if sep in full:
                return full.rsplit(sep, 1)[0]
    web_url = getattr(item, "web_url", "")
    if web_url:
        parts = web_url.split("/-/")
        if parts:
            return parts[0].split("//", 1)[-1].split("/", 1)[-1]
    return "unknown"


@click.group()
def mrs():
    """Manage GitLab merge requests."""
    pass


@mrs.command("ls")
@click.option("--state", default=glapi.MergeRequest.State.OPENED.value, type=click.Choice(s.value for s in glapi.MergeRequest.State), show_default=True, help="Filter by MR state.")
@click.option("--assignee", "assignee_username", default=None, help="Filter by assignee username.")
@click.option("--limit", default=50, show_default=True, help="Maximum number of MRs to return.")
@click.option("--format", "format", type=click.Choice(m.value for m in glapi.OutputFormat), help="Output formatted to the given directory, one file for each Issue.")
@click.option("--output-dir", type=pathlib.Path, default=None, help="Directory for file output. Required with --format to write files; omit to print to stdout.")
@click.option("--columns", default=None, help="Comma-separated list of columns to display (e.g. iid,title,state).")
@click.option("--exclude-project", "exclude_projects", multiple=True, help="Exclude MRs from this project (repeatable). Supports suffix matching.")
@click.argument("project", default=None)
def mrs_ls(project, state, assignee_username, limit, format, output_dir, columns, exclude_projects):
    """List merge requests for a project, or globally if --project is omitted."""
    global_query = project is None

    kwargs = copy.deepcopy(glapi.MergeRequest.DEFAULT_SEARCH_CRITERIA)
    if state != "all":
        kwargs["state"] = state
    if assignee_username:
        kwargs["assignee_id"] = glapi.User.get(assignee_username).id
    if global_query:
        kwargs["scope"] = "all"

    if global_query:
        func = glapi.MergeRequest.search
    else:
        proj = glapi.Project.get(project)
        func = proj.search_merge_requests

    merge_requests = rich_generator_progress('Retrieving MRs',
                                             func,
                                             per_page=limit,
                                             get_all=True,
                                             **kwargs)

    merge_requests = filter_by_exclude_project(merge_requests, exclude_projects)

    if not merge_requests:
        state_label = "open" if state == "opened" else state
        click.echo(f"No {state_label} merge requests found.")
    elif format and output_dir is not None:
        [mr.write(output_dir, glapi.OutputFormat(format)) for mr in merge_requests]
        click.echo(f'Wrote {len(merge_requests)} Merge Requests to {output_dir}', err=True)
    elif format:
        dump_to_stdout(merge_requests, glapi.OutputFormat(format))
    else:
        if columns:
            table_columns = parse_columns(columns, glapi.MergeRequest.DEFAULT_TABLE_COLUMNS)
        else:
            table_columns = copy.deepcopy(glapi.MergeRequest.DEFAULT_TABLE_COLUMNS)
            if not global_query: table_columns.remove('Project')
        glapi.Issue.print_table('GitLab Merge Requests',
                                table_columns,
                                merge_requests)

@mrs.command("get")
@click.option("--show-notes", is_flag=True, help='Show Merge Reques notes')
@click.option("--format", "format", type=click.Choice(m.value for m in glapi.OutputFormat), help="Output formatted to the given directory, one file for each Issue.")
@click.argument("project", required=True)
@click.argument("iid", required=True, type=int)
def mrs_get(project, iid, format, show_notes):
    """Show full detail for a single merge request."""

    try:
        proj = glapi.Project.get(project)
        mr = proj.get_mr(iid)

        if format:
            mr.dump(glapi.OutputFormat(format))
        else:
            console = rich.console.Console(stderr=True)
            table = mr.table(show_notes=show_notes, show_lines=True)
            console.print(table)
    except glapi.ProjectNotFoundError:
        click.echo(f"Error: Project not found: '{project}'.", err=True)
        sys.exit(1)
    except glapi.MergeRequestNotFoundError:
        click.echo(f"Error: MR !{iid} not found in project '{project}'.", err=True)
        sys.exit(1)


@mrs.command("create")
@click.option("--description", default=None, help="MR description. Use '--' to read from stdin.")
@click.option("--assignee", "assignee_username", default=None, help="Username to assign the MR to.")
@click.option("--label", "labels", multiple=True, help="Label to add (repeatable).")
@click.argument("project", required=True)
@click.argument("source-branch", required=True)
@click.argument("target-branch", required=True)
@click.argument("title", required=True)
def mrs_create(project, source_branch, target_branch, title, description, assignee_username, labels):
    """Create a new merge request."""
    try:
        proj = glapi.Project.get(project)
        assignee = glapi.User.get(assignee_username) if assignee_username else None
        description = glapi.read_stdin(description, 'Provide a description')

        proj.create_merge_request(title,
                                  source_branch,
                                  target_branch,
                                  description=description,
                                  assignee=assignee,
                                  labels=list(labels) if labels else None)
    except glapi.ProjectNotFoundError:
        LOGGER.error(f"Project '{project}' not found.")
    except glapi.UserNotFoundError:
        LOGGER.error(f"Assignee '{assignee_username}' not found")


@mrs.command("merge")
@click.option("--now", "now", is_flag=True, default=False, help="Merge immediately rathan than waiting for the pipeline to succeed.")
@click.option('--no-squash', is_flag=True, default=False, help="Don't squach commits")
@click.option('--keep-source', is_flag=True, default=False, help="Don't remove the source branch")
@click.argument("project", required=True)
@click.argument("iid", required=True, type=int)
def mrs_merge(project, iid, now, no_squash, keep_source):
    """Merge a merge request, or set it to merge when pipeline succeeds."""

    try:
        proj = glapi.Project.get(project)
        mr = proj.get_mr(iid)
        mr.merge(auto_merge=not now, remove_source_branch=not keep_source, squash=not no_squash)

        if now:
            click.echo(f"MR !{iid} merged.")
        else:
            click.echo(f"MR !{iid} set to merge when pipeline succeeds.")
    except glapi.ProjectNotFoundError:
        LOGGER.error(f"Project '{project}' not found.")
        sys.exit(1)
    except glapi.MergeRequestNotFoundError:
        click.echo(f"Error: MR !{iid} not found in project '{project}'.", err=True)
        sys.exit(1)


@mrs.command("comment")
@click.argument("project", required=True)
@click.argument("iid", required=True, type=int)
@click.argument("message", required=True)
def mrs_comment( project, iid, message):
    """Post a comment on a merge request."""

    try:
        proj = glapi.Project.get( project)
        mr = proj.get_mr(iid)
        message = glapi.read_stdin(message, 'Provide a comment')
        mr.create_comment(message)
    except glapi.ProjectNotFoundError:
        LOGGER.error(f"Project '{project}' not found.")
        sys.exit(1)
    except glapi.MergeRequestNotFoundError:
        click.echo(f"Error: MR !{iid} not found in project '{project}'.", err=True)
        sys.exit(1)
