"""DatabaseContext - wraps a DB-API connection: parameterised execution and transactions."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any


class DatabaseContext:
    """Handles database interactions for the SQL DAOs and transactions for the services.

    * Every statement is executed with ``?`` placeholders and a parameter tuple
      (pyodbc), so user input is never concatenated into SQL.
    * DAOs never commit. A service wraps one or more DAO calls in
      ``with context.transaction():`` - all succeed and are committed, or the
      whole unit of work is rolled back. Nested transactions join the outer one.
    """

    def __init__(self, connection: Any) -> None:
        self._connection = connection
        self._depth = 0

    @property
    def connection(self) -> Any:
        return self._connection

    # ----------------------------------------------------------- transactions
    @contextmanager
    def transaction(self) -> Iterator["DatabaseContext"]:
        self._depth += 1
        try:
            yield self
        except BaseException:
            if self._depth == 1:
                self._connection.rollback()
            raise
        else:
            if self._depth == 1:
                self._connection.commit()
        finally:
            self._depth -= 1

    # -------------------------------------------------------------- execution
    def _run(self, sql: str, params: Sequence[Any], handler):  # noqa: ANN001, ANN202
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, tuple(params))
            return handler(cursor)
        finally:
            cursor.close()

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> Any:
        return self._run(sql, params, lambda c: c.fetchone())

    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[Any]:
        return self._run(sql, params, lambda c: c.fetchall())

    def execute_scalar(self, sql: str, params: Sequence[Any] = ()) -> Any:
        def first_value(cursor: Any) -> Any:
            row = cursor.fetchone()
            return None if row is None else row[0]
        return self._run(sql, params, first_value)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Run INSERT / UPDATE / DELETE and return the affected row count."""
        return self._run(sql, params, lambda c: c.rowcount)
