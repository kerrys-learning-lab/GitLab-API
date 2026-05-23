import click
import command_line_utilities as clu
import copy
import pathlib
import gitlab_api as glapi

@click.group()
def issues():
    """Manage GitLab issues."""


@issues.command("ls")
@glapi.click.project_filter
@glapi.click.issue_state_filter
@glapi.click.assignee_option
@glapi.click.label_filter
@glapi.click.all_option
@glapi.click.columns_option
@glapi.click.exclude_projects
@clu.click.output_format_option
@clu.click.output_dir_option
@glapi.click.limit_option()
def issues_ls(project: glapi.Project,
              state: glapi.Issue.State,
              assignee: glapi.User,
              labels: list[str],
              limit: int,
              all: bool,
              output_format: clu.OutputFormat,
              output_dir: pathlib.Path,
              columns: list[str],
              exclude_projects: clu.Filter):
    """List issues for a project, or globally if --project is omitted."""

    kwargs = copy.deepcopy(glapi.Issue.DEFAULT_SEARCH_CRITERIA)
    if state != "all":
        kwargs["state"] = state
    if labels:
        kwargs["labels"] = labels
    if assignee:
        kwargs["assignee_id"] = assignee.id
    if not project:
        kwargs["scope"] = "all"

    if all:
        kwargs['get_all'] = True
    else:
        kwargs['per_page'] = limit
        kwargs['get_all'] = False

    func = project.search_issues if project else glapi.Issue.search

    columns = columns or copy.deepcopy(glapi.Issue.DEFAULT_TABLE_COLUMNS)
    if project and 'Project' in columns:
        columns.remove("Project")

    output_formatter = clu.OutputFormatter.create(title="GitLab Issues",
                                                  format=output_format,
                                                  columns=columns,
                                                  filter=exclude_projects,
                                                  root=output_dir,
                                                  filestem_cb=lambda issue: issue.filestem)

    with output_formatter:
        with clu.Progress("Retrieving issues", func, show_each=True) as progress:
            for issue in progress.invoke(**kwargs):
                output_formatter.append(issue)

    if not output_formatter.values:
        click.echo("No matching issues found.")


@issues.command("get")
@clu.click.output_format_option
@clu.click.output_dir_option
@click.option("--show-notes", is_flag=True, help="Show Issue notes")
@click.option("--show-reactions", is_flag=True, help="Show Issue reactions")
@glapi.click.project_argument
@glapi.click.issue_argument
def issues_get(project: glapi.Project,
               issue: glapi.Issue,
               output_format: clu.OutputFormat,
               output_dir: pathlib.Path,
               show_notes: bool,
               show_reactions: bool):
    """Show full detail for a single issue."""

    if output_format == clu.OutputFormat.TABLE:
        issue.print_table(show_notes=show_notes, show_reactions=show_reactions)
    elif output_dir:
        result = issue.write(output_format, output_dir / project.safe_path)
        click.echo(f'Wrote Issue {issue.iid} to {result}')
    else:
        issue.stream(output_format)


@issues.command("create")
@click.option("--description", default=None, help="Issue description. Use '--' to read from stdin.")
@glapi.click.assignee_option
@click.option("--label", "labels", multiple=True, help="Label to add (repeatable).")
@glapi.click.project_argument
@click.argument("title", required=True)
def issues_create(project: glapi.Project, title, description, assignee: glapi.User, labels):
    """Create a new issue."""

    description = clu.click.read_stdin(description, "Provide a description")

    project.create_issue(title,
                         description=description,
                         assignee=assignee,
                         labels=list(labels) if labels else None)


@issues.command("edit")
@click.option("--title", default=None, help="New title.")
@click.option("--description", default=None, help="New description. Use '--' to read from stdin.")
@click.option("--state", default=None, type=click.Choice(m.value for m in glapi.Issue.StateEvent), help="New state.")
@glapi.click.assignee_option
@glapi.click.label_filter
@glapi.click.project_argument
@glapi.click.issue_argument
def issues_edit(project: glapi.Project,
                issue: glapi.Issue,
                title: str,
                description: str,
                state: glapi.Issue.StateEvent,
                assignee: glapi.User,
                labels: list[str]):
    """Edit an existing issue. Only provided fields are updated."""
    with issue.edit() as editor:
        editor.title = title
        editor.description = clu.click.read_stdin(description, "Provide a description")
        editor.state = state
        editor.assignee = assignee

        for lbl in labels:
            lbl_prefix = lbl[0]
            action_func = editor.labels.remove if lbl_prefix == "-" else editor.labels.add
            lbl = lbl[1:] if (lbl_prefix in ("+", "-")) else lbl

            try:
                action_func(lbl)
            except KeyError:
                click.echo(f"Cannot remove label '{lbl}' from Issue #{issue.iid} (not found)")


@issues.command("comment")
@glapi.click.project_argument
@glapi.click.issue_argument
@click.argument("message", required=True)
def issues_comment(project: glapi.Project,
                   issue: glapi.Issue,
                   message: str):
    """Post a comment on an issue.  Use '-- --' to read MESSAGE from stdin."""

    message = clu.click.read_stdin(message, "Provide a message")
    note = issue.create_comment(message)
    click.echo(f"Posted comment #{note.id} on issue #{issue.iid}.")


@issues.command("react")
@glapi.click.project_argument
@glapi.click.issue_argument
@click.argument("name", required=True)
def issues_react(project: glapi.Project,
                 issue: glapi.Issue,
                 name: str):
    """Post a reaction on an issue. """

    reaction = issue.create_reaction(name)
    click.echo(f"Posted Reaction #{reaction.id} on issue #{issue.iid}.")
