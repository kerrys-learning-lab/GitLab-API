import click
import copy
import command_line_utilities as clu
import gitlab_api as glapi
import pathlib

@click.group()
def users():
    """Manage GitLab users."""
    pass


@users.command("ls")
@glapi.click.search_option
@glapi.click.columns_option
@clu.click.output_format_option
@clu.click.output_dir_option
def users_ls(search: str,
             output_format: clu.OutputFormat,
             output_dir: pathlib.Path,
             columns: list[str]):
    """List accessible GitLab users."""
    kwargs = {"order_by": "name", "sort": "asc"}
    if search:
        kwargs["search"] = search

    columns = columns or copy.deepcopy(glapi.User.DEFAULT_TABLE_COLUMNS)

    output_formatter = clu.OutputFormatter.create(title="GitLab Users",
                                                  format=output_format,
                                                  columns=columns,
                                                  root=output_dir,
                                                  filestem_cb=lambda issue: issue.filestem)
    with output_formatter:
        with clu.Progress("Retrieving users", glapi.User.search, show_each=True) as progress:
            for user in progress.invoke(**kwargs):
                output_formatter.append(user)

    if not output_formatter.values:
        click.echo("No users found.")

@users.command("show-properties")
def users_show_properties():
    table = clu.ClassPropertyTable.create(glapi.User)
    table.print()
