"""DBConnection - creates and caches the pyodbc connection to SQL Server."""

from __future__ import annotations

import threading
from typing import Any

from exception import DataAccessError
from util.property_util import PropertyUtil


class DBConnection:
    """Holds a static (class-level) shared connection.

    ``get_connection()`` lazily creates the shared connection with the string from
    ``PropertyUtil.get_property_string()``. ``open_new_connection()`` returns an
    independent connection for worker threads (pyodbc connections must not be
    shared between threads that run statements concurrently).
    """

    connection: Any = None
    _lock = threading.Lock()

    @staticmethod
    def _connect() -> Any:
        try:
            import pyodbc
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise DataAccessError("pyodbc is not installed. Run: pip install -r requirements.txt") from exc
        connection_string = PropertyUtil.get_property_string()
        try:
            # autocommit off: the service layer owns transaction boundaries.
            return pyodbc.connect(connection_string, autocommit=False)
        except pyodbc.Error as exc:
            raise DataAccessError(f"Could not connect to SQL Server: {exc}") from exc

    @staticmethod
    def get_connection() -> Any:
        with DBConnection._lock:
            if DBConnection.connection is None:
                DBConnection.connection = DBConnection._connect()
            return DBConnection.connection

    @staticmethod
    def open_new_connection() -> Any:
        """A fresh, unshared connection - the caller must close it."""
        return DBConnection._connect()

    @staticmethod
    def close_connection() -> None:
        with DBConnection._lock:
            if DBConnection.connection is not None:
                try:
                    DBConnection.connection.close()
                finally:
                    DBConnection.connection = None
