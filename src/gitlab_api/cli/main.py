import logging

import click
import rich
import rich.console
import rich.logging

from .groups import groups
from .issues import issues
from .jobs import jobs
from .mrs import mrs
from .pipelines import pipelines
from .projects import projects
from .users import users


def exclusive(ctx_params, exclusive_params):
    if sum([1 if ctx_params[p] else 0 for p in exclusive_params]) > 1:
        raise click.UsageError(f"These options are mutually exclusive: {exclusive_params}")


@click.option("--verbose", is_flag=True, help="Enable DEBUG logging.")
@click.option("--silent", is_flag=True, help="Enable only ERROR logging.")
@click.group()
@click.pass_context
def main(ctx, verbose=False, silent=False):
    """Interact with GitLab via API."""
    exclusive(ctx.params, ("verbose", "silent"))

    logging_level = logging.DEBUG if verbose else logging.ERROR if silent else logging.INFO

    console = rich.console.Console(stderr=True)
    logging.basicConfig(
        format="%(name)15s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        level=logging_level,
        handlers=[rich.logging.RichHandler(console=console)],
    )

    for lgr in ["urllib3.connectionpool", "markdown_it"]:
        logging.getLogger(lgr).setLevel(logging.ERROR)


main.add_command(users)
main.add_command(projects)
main.add_command(issues)
main.add_command(mrs)
main.add_command(pipelines)
main.add_command(jobs)
main.add_command(groups)
