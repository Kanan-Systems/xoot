"""Project reads: one project, its aliases and paths, or every project."""

import sqlite3

from xoot.models.project.project import Project
from xoot.models.project.project_overview import ProjectOverview
from xoot.repositories.project import project_alias_db, project_db, project_path_db
from xoot.services.id_checks import check_id
from xoot.services.lookups import require_project
from xoot.store.store import Store


def get_project(store: Store, project_id: int) -> Project:
    """
    Fetch a project.

    Args:
        - store (Store): the database.
        - project_id (int): project id.

    Returns:
        - project (Project): the project.

    Raises:
        - InvalidIdError: project_id is not an int id.
        - NotFoundError: no such project.
    """
    check_id("project_id", project_id)
    with store.read() as conn:
        return require_project(conn, project_id)


def get_overview(store: Store, project_id: int) -> ProjectOverview:
    """
    Fetch a project with its aliases and paths.

    Args:
        - store (Store): the database.
        - project_id (int): project id.

    Returns:
        - overview (ProjectOverview): the project, its aliases and paths.

    Raises:
        - InvalidIdError: project_id is not an int id.
        - NotFoundError: no such project.
    """
    check_id("project_id", project_id)
    with store.read() as conn:
        return overview(conn, require_project(conn, project_id))


def list_projects(store: Store) -> list[ProjectOverview]:
    """
    List every project with its aliases and paths, by key prefix.

    Args:
        - store (Store): the database.

    Returns:
        - projects (list[ProjectOverview]): all projects, from one snapshot.
    """
    with store.read() as conn:
        return [overview(conn, p) for p in project_db.list_all(conn)]


def overview(conn: sqlite3.Connection, project: Project) -> ProjectOverview:
    """
    Gather a project's aliases and paths.

    Args:
        - conn (sqlite3.Connection): a connection inside a transaction.
        - project (Project): the project.

    Returns:
        - overview (ProjectOverview): the project with its names and paths.
    """
    return ProjectOverview(
        project=project,
        aliases=tuple(project_alias_db.list_for_project(conn, project.id)),
        paths=tuple(project_path_db.list_for_project(conn, project.id)),
    )
