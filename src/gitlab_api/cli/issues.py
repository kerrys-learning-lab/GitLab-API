import click
import copy
import logging
import pathlib
import gitlab_api as glapi
import rich
import sys
from .utils import *

LOGGER = logging.getLogger('gitlab-api.cli')


@click.group()
def issues():
    """Manage GitLab issues."""
    pass


@issues.command("ls")
@click.option("--project", default=None, help="Project ID or path (e.g. group/project). Omit for cross-project listing.")
@click.option("--state", default=glapi.Issue.State.OPENED.value, type=click.Choice(m.value for m in glapi.Issue.State), show_default=True, help="Filter by issue state.")
@click.option("--assignee", "assignee_username", default=None, help="Filter by assignee username.")
@click.option("--label", "labels", multiple=True, help="Filter by label (repeatable).")
@click.option("--limit", default=50, show_default=True, help="Maximum number of issues to return.")
@click.option("--format", "format", type=click.Choice(m.value for m in glapi.OutputFormat), help="Output formatted to the given directory, one file for each Issue.")
@click.option("--output-dir", type=pathlib.Path, default=None, help="Directory for file output. Required with --format to write files; omit to print to stdout.")
@click.option("--columns", default=None, help="Comma-separated list of columns to display (e.g. iid,title,labels).")
@click.option("--exclude-project", "exclude_projects", multiple=True, help="Exclude issues from this project (repeatable). Supports suffix matching.")
def issues_ls(project, state, assignee_username, labels, limit, format, output_dir, columns, exclude_projects):
    """List issues for a project, or globally if --project is omitted."""
    global_query = project is None

    kwargs = copy.deepcopy(glapi.Issue.DEFAULT_SEARCH_CRITERIA)
    if state != "all":
        kwargs["state"] = state
    if labels:
        kwargs["labels"] = list(labels)
    if assignee_username:
        kwargs["assignee_id"] = glapi.User.get(assignee_username).id
    if global_query:
        kwargs["scope"] = "all"

    if global_query:
        func = glapi.Issue.search
    else:
        proj = glapi.Project.get(project)
        func = proj.search_issues

    issue_list = rich_generator_progress('Retrieving issues',
                                         func,
                                         per_page=limit,
                                         get_all=True,
                                         **kwargs)

    issue_list = filter_by_exclude_project(issue_list, exclude_projects)

    if not issue_list:
        state_label = "open" if state == "opened" else state
        click.echo(f"No {state_label} issues found.")
    elif format and output_dir is not None:
        [issue.write(output_dir, glapi.OutputFormat(format)) for issue in issue_list]
        click.echo(f'Wrote {len(issue_list)} Issues to {output_dir}', err=True)
        return
    elif format:
        dump_to_stdout(issue_list, glapi.OutputFormat(format))
        return
    else:
        if columns:
            table_columns = parse_columns(columns, glapi.Issue.DEFAULT_TABLE_COLUMNS)
        else:
            table_columns = copy.deepcopy(glapi.Issue.DEFAULT_TABLE_COLUMNS)
            if not global_query: table_columns.remove('Project')
        glapi.Issue.print_table('GitLab Issues',
                                table_columns,
                                issue_list)

@issues.command("get")
@click.option("--format", "format", type=click.Choice(m.value for m in glapi.OutputFormat), help="Output formatted to the given directory, one file for each Issue.")
@click.option("--show-notes", is_flag=True, help='Show Issue notes')
@click.argument("project", required=True)
@click.argument("iid", required=True, type=int)
def issues_get(project, iid, format, show_notes):
    """Show full detail for a single issue."""

    try:
        proj = glapi.Project.get(project)
        issue = proj.get_issue(iid)

        if format:
            issue.dump(glapi.OutputFormat(format))
        else:
            console = rich.console.Console(stderr=True)
            table = issue.table(show_notes=show_notes, show_lines=True)
            console.print(table)
    except glapi.ProjectNotFoundError:
        click.echo(f"Error: Project not found: '{project}'.", err=True)
        sys.exit(1)
    except glapi.PipelineNotFoundError:
        click.echo(f"Error: pipeline #{iid} not found in project '{project}'.", err=True)
        sys.exit(1)


@issues.command("create")
@click.option("--description", default=None, help="Issue description. Use '--' to read from stdin.")
@click.option("--assignee", "assignee_username", default=None, help="Username to assign the issue to.")
@click.option("--label", "labels", multiple=True, help="Label to add (repeatable).")
@click.argument("project", required=True)
@click.argument("title", required=True)
def issues_create(project, title, description, assignee_username, labels):
    """Create a new issue."""
    try:
        proj = glapi.Project.get(project)
        assignee = glapi.User.get(assignee_username) if assignee_username else None
        description = glapi.read_stdin(description, 'Provide a description')

        proj.create_issue(title,
                          description=description,
                          assignee=assignee,
                          labels=list(labels) if labels else None)
    except glapi.ProjectNotFoundError:
        LOGGER.error(f"Project '{project}' not found.")
    except glapi.UserNotFoundError:
        LOGGER.error(f"Assignee '{assignee_username}' not found")


@issues.command("edit")
@click.option("--title", default=None, help="New title.")
@click.option("--description", default=None, help="New description. Use '--' to read from stdin.")
@click.option("--state", default=None, type=click.Choice(m.value for m in glapi.Issue.StateEvent), help="New state.")
@click.option("--assignee", "assignee_username", default=None, help="New assignee username.")
@click.option("--label", "labels", metavar='[+][-]LABEL', multiple=True, help="Label to add or remove (repeatable).  Use '--label -LABEL' to remove (--label +LABEL is a synonym for add)")
@click.argument("project", required=True)
@click.argument("iid", required=True, type=int)
def issues_edit(project, iid, title, description, state, assignee_username, labels):
    """Edit an existing issue. Only provided fields are updated."""

    try:
        proj = glapi.Project.get(project)
        issue = proj.get_issue(iid)

        with issue.edit() as editor:
            editor.title = title
            editor.description = glapi.read_stdin(description, 'Provide a description')
            editor.state = state
            editor.assignee = glapi.User.get(assignee_username) if assignee_username else None

            for lbl in labels:
                lbl_prefix  = lbl[0]
                action_func = editor.labels.remove if lbl_prefix == '-' else editor.labels.add
                lbl         = lbl[1:] if (lbl_prefix in ('+', '-')) else lbl

                try:
                    action_func(lbl)
                except KeyError:
                    LOGGER.warning(f'Cannot remove label \'{lbl}\' from Issue #{iid} (not found)')

    except glapi.ProjectNotFoundError:
        LOGGER.error(f"Project '{project}' not found.")
    except glapi.IssueNotFoundError:
        LOGGER.error(f"Issue #{iid} not found in project '{project}'")
        sys.exit(1)


@issues.command("comment")
@click.argument("project", required=True)
@click.argument("iid", required=True, type=int)
@click.argument("message", required=True)
def issues_comment(project, iid, message):
    """Post a comment on an issue.  Use '--' to read MESSAGE from stdin."""

    try:
        proj = glapi.Project.get(project)
        issue = proj.issues.get(iid)

        body = glapi.read_stdin(message, 'Provide a message')
        note = issue.notes.create({"body": body})
        click.echo(f"Posted comment #{note.id} on issue #{iid}.")

    except glapi.ProjectNotFoundError:
        LOGGER.error(f"Project '{project}' not found.")
    except glapi.IssueNotFoundError:
        LOGGER.error(f"Issue #{iid} not found in project '{project}'")
        sys.exit(1)
