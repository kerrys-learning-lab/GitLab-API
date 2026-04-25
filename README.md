# GitLab API

## Installation

### User install

For someone who just wants the `gl` CLI:

1. Configure `~/.netrc` with credentials for the self-hosted GitLab PyPI
   registry. The file must be mode `600`:

   ```
   machine gitlab.westsidestreet.net
     login __token__
     password <your-gitlab-personal-access-token>
   ```

2. Install the tool:

   ```bash
   uv tool install "git+ssh://git@gitlab.westsidestreet.net/kerrys-learning-lab/devsecops/gitlab-api.git@main"
   ```

3. Upgrade to the latest `main`:

   ```bash
   uv tool upgrade gitlab-api
   ```

The `[[tool.uv.index]]` block in `pyproject.toml` plus credentials in
`~/.netrc` are sufficient — no `--no-sources` or `--index` flags are
required.

### Developer setup

For someone hacking on `gitlab-api` (and possibly the sibling
[`command-line-utilities`](https://gitlab.westsidestreet.net/kerrys-learning-lab/libraries/command-line-utilities)
library):

1. Clone this repo and (optionally) `command-line-utilities` next to each
   other so the relative path resolves:

   ```
   ~/dev/kerrys-learning-lab/devsecops/gitlab-api
   ~/dev/kerrys-learning-lab/libraries/command-line-utilities
   ```

2. By default, `command-line-utilities` resolves from the GitLab PyPI
   registry like any other dependency:

   ```bash
   uv sync
   uv run pytest
   ```

3. **(Optional)** For live editing of `command-line-utilities`, activate
   the `local` dependency group. This swaps `command-line-utilities` for
   the editable local-path source declared in `[tool.uv.sources]` of
   `pyproject.toml`:

   ```bash
   uv sync --group local
   uv run --group local pytest
   ```

   Tip: a shell alias (e.g. `alias uvl='uv --group local'`) keeps it
   ergonomic across many commands.

   Without `--group local`, the source override is inert and the
   dependency comes from the registry.

## Design

### Domain Objects and Child Objects

#### Domain Objects

- Group
- Project
- User
- Issue
- MergeRequest (MR)
- Pipeline

#### Child Objects

- Discussion
- Note

### Design Decisions

### All GitLab Domain Objects Have Classes

Each domain object (Group, Project, Issue, etc) have a corresponding class
used to interact with the underlying object from the raw `gitlab` module.

### Use Python Generators for Searches

Searches of the GitLab API may take an arbitrarily long amount of time.  In
order to support feedback to the caller, it is better to use Python generator
semantics (which support yielding intermediate results) instead of returning
the entire search results only after the entire operation completes.

### All Domain Objects Support Dump and Write

Each domain object can write itself to a file (including `stdout`, `stderr`).
Supported formats are `json` and `yaml`.

- Operations which involve dumping a single object are generally dumped to
  `stderr` (which can be redirected by the caller).
- Operations which involve dumping multiple objects generally create a file
  per object in a directory specified by the caller.

### All Domain- and Child- Objects Use Typed Returns

Each attribute and method of Domain- and Child- Objects use Python type hinted
returns to provide an informative API to the user.

###  Domain- and Child- Object Attributes

1.  Where possible, values from the underlying library are converted
    to the appropriate Python type or the equivalent Domain- or Child- Object:

    | GitLab Type       | Coerced Return Type   |
    | ---               | ---                   |
    | Date/time string  | `datetime.datetime`   |
    | Duration string   | `datetime.timedelta`  |
    | Note              | `gitlab_api.Note`     |
    | User              | `gitlab_api.User`     |
    | etc               | etc                   |

2.  All Domain- and Child- Object attributes are declared.

    In order to have a complete and well-documented interface, all public
    attributes and methods are declared.  A fallback call using `__getattr__`
    exists, but produces a warning.

3.  Naming Conventions:

    - `search*` methods returns (possibly empty) lists of Domain- or Child-
      Objects
    - `get*` methods return singular objects, or raise if the requested
      object is not found

4. Attribute Name Suffixes

Attribute names may be suffixed to apply certain transformations to the
original value:

    | Suffix  | Data transformation       |
    | ---     | ---                       |
    | `_md`   | `rich.markdown.Markdown`  |



### Domain- and Child- Objects are Cached

When Domain- and Child- Objects are retrieved from the remote API, they are
cached.  The cache location depends on the `owner` of the object.


| GitLab API Type   | Cache Owner | Cache Type    |
| ---               | ---         | ---           |
| Group             | `Group`     | static/global |
| Project           | `Project`   | static/global |
| Issue             | `Project`   | instance      |
| MergeRequest      | `Project`   | instance      |


### Errors are Propagated

Explicit errors are propagated via exceptions.

For example, if a user attempts to retrieve an item by ID/IID, it is assumed
to be an error if the item does not exist.  Therefore, an exception is
raised.  (this is different from a `search`, where a list of zero results is an
expected condition).

### CLI Decisions

#### Required Parameters Use Positional Arguments

When a CLI command requires an input, the nominal approach is to use required
positional arguments (`@click.argument(<name>, required=True)`) vice an
option (`@click.option(--<switch>, required=True)`).

#### CLI is the First User of the Library

The `gitlab_api.cli` sub-module acts as the first user for the `gitlab_api`
module.  I.e., it is not only functional, it also "dogfood's" the public API
of the `gitlab_api` module.

#### Rich Tables

The CLI uses Rich Tables (Python module `rich.table`) to produce lists of
objects to `stderr` (vice manually creating and formatting tables using string
operations)
