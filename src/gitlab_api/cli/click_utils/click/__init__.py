import click
import command_line_utilities as clu
import gitlab_api as glapi
from ... import filter

def _click_type_group(group_id_or_path: str):
    try:
        return glapi.Group.get(group_id_or_path)
    except glapi.GroupNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_type_project(project_id_or_path: str):
    try:
        return glapi.Project.get(project_id_or_path)
    except glapi.ProjectNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_type_user(user_name: str):
    try:
        return glapi.User.get(user_name)
    except glapi.UserNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_callback_issue(ctx: click.Context, param: click.Parameter, value: str) -> glapi.Issue:
    try:
        if value:
            return ctx.params['project'].get_issue(value)
    except glapi.IssueNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_callback_job(ctx: click.Context, param: click.Parameter, value: str) -> glapi.Job:
    try:
        return ctx.params['project'].get_job(value)
    except glapi.JobNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_callback_mr(ctx: click.Context, param: click.Parameter, value: str) -> glapi.MergeRequest:
    try:
        return ctx.params['project'].get_mr(value)
    except glapi.MergeRequestNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_callback_pipeline(ctx: click.Context, param: click.Parameter, value: str) -> glapi.Pipeline:
    try:
        return ctx.params['project'].get_pipeline(value)
    except glapi.PipelineNotFoundError as ex:
        raise click.BadParameter(str(ex))

def _click_callback_project_exclude_filter(ctx: click.Context, param: click.Parameter, value: str) -> filter.ProjectExclusionFilter:
    return filter.ProjectExclusionFilter(value)

def all_option(decorated_function):
    decorate = click.option(
        "--all",
        "all",
        is_flag=True,
        help="Return all results (overrides --limit)."
    )
    return decorate(decorated_function)

def archive_option(decorated_function):
    decorate = click.option(
        "--archived",
        "archived",
        is_flag=True,
        help="Include archived entities in search/list results."
    )
    return decorate(decorated_function)

def assignee_option(decorated_function):
    decorate = click.option(
        "--assignee",
        "assignee",
        default=None,
        type=_click_type_user,
        metavar='USERNAME',
        help="Specify the assignee by username."
    )
    return decorate(decorated_function)

def columns_option(decorated_function):
    decorate = click.option(
        "--columns",
        default=None,
        type=clu.click.comma_separated_list,
        metavar='LBL1,LBL2...',
        help="Comma-separated list of columns to display (e.g. iid,title,labels)."
    )
    return decorate(decorated_function)

def exclude_projects(decorated_function):
    decorate = click.option(
        "--exclude-project",
        "exclude_projects",
        metavar='EXCLUSION_FILTER',
        multiple=True,
        callback=_click_callback_project_exclude_filter,
        help="Exclude results from this project (repeatable). Supports suffix matching.",
    )
    return decorate(decorated_function)

def group_argument(decorated_function):
    decorate = click.argument(
        "group",
        required=True,
        type=_click_type_group,
        metavar='GROUP',
        is_eager=True,
    )
    return decorate(decorated_function)

def group_visibility_option(decorated_function):
    decorate = click.option(
        "--visibility",
        default=glapi.Group.Visibility.INTERNAL,
        type=click.Choice(glapi.Group.Visibility, case_sensitive=False),
        show_default=True,
        help="Group visibility.",
    )
    return decorate(decorated_function)

def issue_argument(decorated_function):
    decorate = click.argument(
        'issue',
        required=True,
        type=int,
        callback=_click_callback_issue,
    )
    return decorate(decorated_function)

def issue_option(decorated_function):
    decorate = click.option(
        '--issue',
        default=None,
        type=int,
        callback=_click_callback_issue,
    )
    return decorate(decorated_function)

def issue_state_filter(decorated_function):
    decorate = click.option(
        "--state",
        default=glapi.Issue.State.OPENED,
        type=click.Choice(glapi.Issue.State, case_sensitive=False),
        show_default=True,
        help="Filter by issue state.",
    )
    return decorate(decorated_function)

def job_argument(decorated_function):
    decorate = click.argument(
        'job',
        required=True,
        type=int,
        callback=_click_callback_job,
    )
    return decorate(decorated_function)

def label_filter(decorated_function):
    decorate = click.option(
        "--label",
        "labels",
        multiple=True,
        help="Filter by label (repeatable)."
    )
    return decorate(decorated_function)

def limit_option(default:int = 50):

    def decorator(decorated_function):
        decorate = click.option(
            '--limit',
            default=default,
            show_default=True,
            type=int,
            help="Maximum number of results to return.",
        )
        return decorate(decorated_function)
    return decorator

def mr_argument(decorated_function):
    decorate = click.argument(
        'mr',
        required=True,
        type=int,
        callback=_click_callback_mr,
    )
    return decorate(decorated_function)


def mr_state_filter(decorated_function):
    decorate = click.option(
        "--state",
        default=glapi.MergeRequest.State.OPENED,
        type=click.Choice(glapi.MergeRequest.State, case_sensitive=False),
        show_default=True,
        help="Filter by MR state.",
    )
    return decorate(decorated_function)

def name_argument(decorated_function):
    decorate = click.argument(
        "name",
        required=True,
    )
    return decorate(decorated_function)

def pipeline_argument(decorated_function):
    decorate = click.argument(
        'pipeline',
        required=True,
        type=int,
        callback=_click_callback_pipeline,
    )
    return decorate(decorated_function)

def pipeline_status_filter(decorated_function):
    decorate = click.option(
        "--status",
        default=None,
        type=click.Choice(glapi.Pipeline.Status, case_sensitive=False),
        help="Filter by pipeline status.",
    )
    return decorate(decorated_function)

def project_argument(decorated_function):
    decorate = click.argument(
        "project",
        required=True,
        type=_click_type_project,
        metavar='PROJECT',
        is_eager=True,
    )
    return decorate(decorated_function)

def project_filter(decorated_function):
    decorate = click.option(
        "--project",
        default=None,
        is_eager=True,
        type=_click_type_project,
        metavar='PROJECT',
        help="Project ID or path (e.g. group/project). Omit for cross-project listing."
    )
    return decorate(decorated_function)

def project_visibility_option(decorated_function):
    decorate = click.option(
        "--visibility",
        default=glapi.Project.Visibility.INTERNAL,
        type=click.Choice(glapi.Project.Visibility, case_sensitive=False),
        show_default=True,
        help="Project visibility.",
    )
    return decorate(decorated_function)

def ref_filter(decorated_function):
    decorate = click.option(
        "--ref",
        default=None,
        help="Filter by branch or tag name."
    )
    return decorate(decorated_function)

def search_option(decorated_function):
    decorate = click.option(
        "--search",
        default=None,
        help="Filter by name."
    )
    return decorate(decorated_function)
