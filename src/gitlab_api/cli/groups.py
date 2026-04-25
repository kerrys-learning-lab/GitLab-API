import command_line_utilities as clu
import pathlib
import sys

import click

import gitlab_api as glapi


@click.group()
def groups():
    """Manage GitLab groups."""
    pass


@groups.command("ls")
@glapi.click.search_option
@glapi.click.all_option
@glapi.click.columns_option
@glapi.click.archive_option
@glapi.click.limit_option()
def groups_ls(search: str,
                archived: bool,
                columns: list[str],
                limit: int,
                all: bool):
    """List accessible GitLab groups."""
    kwargs = {"membership": True, "order_by": "name", "sort": "asc", "archived": archived}
    if search:
        kwargs["search"] = search

    if all:
        kwargs['get_all'] = True
    else:
        kwargs['per_page'] = limit
        kwargs['get_all'] = False

    output_formatter = clu.OutputFormatter.create(clu.OutputFormat.TABLE,
                                                  title='GitLab Groups',
                                                  columns=columns or glapi.Group.DEFAULT_TABLE_COLUMNS)

    with output_formatter:
        with clu.Progress('Retrieving groups', glapi.Group.search, show_each=True) as progress:
            for group in progress.invoke(**kwargs):
                # NOTE: Retrieving a group's Projects takes a while, so we
                #       'prime the pump' during this iteration (where we're
                #       providing visual feedback to the user)
                with progress.new_task('Retrieving projects') as project_task:
                    for p in group.projects:
                        project_task.update(p)
                output_formatter.append(group)

    if not output_formatter.values:
        click.echo("No matching groups found.")


@groups.command("get")
@glapi.click.group_argument
@click.option('--show-projects', is_flag=True, help='Include the group\'s projects')
def groups_get(group: glapi.Group, show_projects: bool):
    """Show full detail for a single group."""
    group.print_table(show_projects=show_projects)


@groups.command("create")
@glapi.click.group_visibility_option
@glapi.click.group_argument
@glapi.click.name_argument
@clu.click.stdin_argument('description')
def groups_create(group: glapi.Group,
                    name: str,
                    visibility: glapi.Group.Visibility,
                    description: str):
    """Create a new group in a namespace (group).  Use literal 'stdin' to read description from stdin"""
    group = glapi.Group.create(name,
                               group,
                               visibility=visibility,
                               description=description)

    click.echo(f"Created group #{group.id}: {group.path}")
    click.echo(f"URL: {group.url}")
