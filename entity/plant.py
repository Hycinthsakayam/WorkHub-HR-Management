"""Plant entity."""

from __future__ import annotations

from entity.base_entity import BaseEntity
from exception import ValidationError


class Plant(BaseEntity):
    """A manufacturing plant or site of Ferrovia Industrial Group."""

    def __init__(self, plant_id: int | None = None, plant_name: str = "", city: str = "") -> None:
        self._plant_id = plant_id
        self._plant_name = plant_name
        self._city = city

    @property
    def entity_id(self) -> int | None:
        return self._plant_id

    @property
    def plant_id(self) -> int | None:
        return self._plant_id

    @plant_id.setter
    def plant_id(self, value: int | None) -> None:
        self._plant_id = value

    @property
    def plant_name(self) -> str:
        return self._plant_name

    @plant_name.setter
    def plant_name(self, value: str) -> None:
        if not value or not value.strip():
            raise ValidationError("Plant name is required.")
        if len(value.strip()) > 100:
            raise ValidationError("Plant name must be at most 100 characters.")
        self._plant_name = value.strip()

    @property
    def city(self) -> str:
        return self._city

    @city.setter
    def city(self, value: str) -> None:
        if not value or not value.strip():
            raise ValidationError("City is required.")
        if len(value.strip()) > 50:
            raise ValidationError("City must be at most 50 characters.")
        self._city = value.strip()

    def validate(self) -> None:
        self.plant_name = self._plant_name
        self.city = self._city

    def describe(self) -> str:
        return f"[Plant] #{self._plant_id} {self._plant_name} ({self._city})"

    def __repr__(self) -> str:
        return f"Plant(plant_id={self._plant_id!r}, plant_name={self._plant_name!r})"
