"""BaseService - connection handling, transactions and exception translation for all services."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

from dao.database_context import DatabaseContext
from exception import DataAccessError, RecordNotFoundError, WorkHubError

T = TypeVar("T")


class BaseService:
    """Shared behaviour for every service class.

    * ``connection`` is a static (class-level) variable, assigned in the
      constructor by calling ``DBConnection.get_connection()``. Tests can pass a
      mock connection instead, so no real database is needed.
    * ``_unit_of_work()`` owns the transaction boundary: every DAO call inside it
      is committed together or rolled back together, and any low-level error
      (pyodbc, I/O ...) is converted into a ``DataAccessError`` that keeps the
      original exception as ``__cause__``.
    """

    connection: Any = None

    def __init__(self, connection: Any = None) -> None:
        if connection is None:
            from util.db_connection import DBConnection   # imported lazily: tests never need pyodbc
            connection = DBConnection.get_connection()
        type(self).connection = connection
        self._db = DatabaseContext(connection)

    @contextmanager
    def _unit_of_work(self, action: str) -> Iterator[None]:
        try:
            with self._db.transaction():
                yield
        except WorkHubError:
            raise
        except Exception as exc:  # noqa: BLE001 - any driver / OS error becomes a domain error
            raise DataAccessError(f"Database error while trying to {action}: {exc}") from exc

    @staticmethod
    def _require(entity: T | None, entity_name: str, entity_id: object) -> T:
        if entity is None:
            raise RecordNotFoundError(entity_name, entity_id)
        return entity
