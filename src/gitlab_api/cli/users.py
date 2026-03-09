import json
import sys
import click
import gitlab.exceptions
import gitlab_api as glapi
import rich.console
import rich.table
from .utils import *

@click.group()
def users():
    """Manage GitLab users."""
    pass


@users.command("ls")
@click.option("--search", default=None, help="Filter users by name.")
def users_ls(search):
    """List accessible GitLab users."""
    kwargs = {"order_by": "name", "sort": "asc"}
    if search:
        kwargs["search"] = search

    users = rich_generator_progress('Retrieving users',
                                    glapi.User.search,
                                    **kwargs)

    if not users:
        click.echo("No users found.")
        return

    glapi.Project.print_table('GitLab Users',
                              glapi.User.DEFAULT_TABLE_COLUMNS,
                              users)
