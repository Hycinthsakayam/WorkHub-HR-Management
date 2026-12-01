"""Generic SQL Server CRUD implementation shared by every table DAO."""

from __future__ import annotations

from abc import abstractmethod
from typing import Any, ClassVar, Generic, TypeVar

from dao.database_context import DatabaseContext

T = TypeVar("T")


class BaseSqlDao(Generic[T]):
    """Builds the five CRUD statements from class-level table metadata.

    Table and column names come from these constants (never from user input);
    every *value* is passed as a ``?`` parameter, so the statements are safe
    from SQL injection.
    """

    TABLE: ClassVar[str]
    ID_COLUMN: ClassVar[str]
    COLUMNS: ClassVar[tuple[str, ...]]          # every column except the identity key

    def __init__(self, db: DatabaseContext) -> None:
        self._db = db

    # ---------------------------------------------------- mapping hooks
    @abstractmethod
    def _to_entity(self, row: Any) -> T: ...

    @abstractmethod
    def _to_params(self, entity: T) -> tuple[Any, ...]:
        """Values for COLUMNS, in the same order."""

    @abstractmethod
    def _get_id(self, entity: T) -> int | None: ...

    # ------------------------------------------------------- SQL builders
    @property
    def _select(self) -> str:
        return f"SELECT {self.ID_COLUMN}, {', '.join(self.COLUMNS)} FROM dbo.{self.TABLE}"

    def _find_where(self, where: str, params: tuple[Any, ...] = (), order_by: str | None = None) -> list[T]:
        sql = f"{self._select} WHERE {where} ORDER BY {order_by or self.ID_COLUMN}"
        return [self._to_entity(row) for row in self._db.fetch_all(sql, params)]

    # --------------------------------------------------------------- CRUD
    def find_by_id(self, entity_id: int) -> T | None:
        row = self._db.fetch_one(f"{self._select} WHERE {self.ID_COLUMN} = ?", (entity_id,))
        return None if row is None else self._to_entity(row)

    def find_all(self) -> list[T]:
        rows = self._db.fetch_all(f"{self._select} ORDER BY {self.ID_COLUMN}")
        return [self._to_entity(row) for row in rows]

    def insert(self, entity: T) -> int:
        placeholders = ", ".join("?" for _ in self.COLUMNS)
        # SCOPE_IDENTITY() instead of "OUTPUT INSERTED.id": SQL Server rejects a bare OUTPUT
        # clause on tables that have triggers (see sql/07_triggers.sql). SET NOCOUNT ON makes
        # the SELECT the first result set pyodbc sees.
        sql = (f"SET NOCOUNT ON; INSERT INTO dbo.{self.TABLE} ({', '.join(self.COLUMNS)}) "
               f"VALUES ({placeholders}); SELECT CAST(SCOPE_IDENTITY() AS INT);")
        return int(self._db.execute_scalar(sql, self._to_params(entity)))

    def update(self, entity: T) -> bool:
        assignments = ", ".join(f"{column} = ?" for column in self.COLUMNS)
        sql = f"UPDATE dbo.{self.TABLE} SET {assignments} WHERE {self.ID_COLUMN} = ?"
        return self._db.execute(sql, (*self._to_params(entity), self._get_id(entity))) > 0

    def delete(self, entity_id: int) -> bool:
        sql = f"DELETE FROM dbo.{self.TABLE} WHERE {self.ID_COLUMN} = ?"
        return self._db.execute(sql, (entity_id,)) > 0
