import command_line_utilities as clu
import pathlib

import click

import gitlab_api as glapi


@click.group()
def projects():
    """Manage GitLab projects."""
    pass


@projects.command("ls")
@glapi.click.search_option
@clu.click.output_format_option
@clu.click.output_dir_option
@glapi.click.all_option
@glapi.click.columns_option
@glapi.click.exclude_projects
@glapi.click.archive_option
@glapi.click.limit_option()
def projects_ls(search: str,
                output_format: clu.OutputFormat,
                archived: bool,
                columns: list[str],
                limit: int,
                all: bool,
                output_dir: pathlib.Path,
                exclude_projects: clu.Filter):
    """List accessible GitLab projects."""
    kwargs = {"membership": True, "order_by": "name", "sort": "asc", "archived": archived}
    if search:
        kwargs["search"] = search

    if all:
        kwargs['get_all'] = True
    else:
        kwargs['per_page'] = limit
        kwargs['get_all'] = False

    output_formatter = clu.OutputFormatter.create(title='GitLab Projects',
                                                  format=output_format,
                                                  columns=columns or glapi.Project.DEFAULT_TABLE_COLUMNS,
                                                  filter=exclude_projects,
                                                  root=output_dir,
                                                  filestem_cb=lambda p: p.filestem)

    with output_formatter:
        with clu.Progress('Retrieving projects', glapi.Project.search, show_each=True) as progress:
            for project in progress.invoke(**kwargs):
                output_formatter.append(project)

    if not output_formatter.values:
        click.echo("No matching projects found.")


@projects.command("create")
@glapi.click.project_visibility_option
@glapi.click.group_argument
@click.argument("name", required=True)
@clu.click.stdin_argument('description')
def projects_create(name: str,
                    group: glapi.Group,
                    visibility: glapi.Project.Visibility,
                    description: str):
    """Create a new project in a namespace (group)."""
    project = glapi.Project.create(name,
                                   group,
                                   visibility=visibility,
                                   description=description)

    click.echo(f"Created project #{project.id}: {project.path}")
    click.echo(f"URL: {project.url}")


@projects.command("show-properties")
def projects_show_properties():
    table = clu.ClassPropertyTable.create(glapi.Project)
    table.print()
