"""Filter expressions: `Memory.importance >= 3` becomes `Gte("importance", 3)`.

Nothing here compares anything or knows about any database. It only describes a filter as a tree
of conditions, which each database adapter translates into its own format.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Generic, TypeVar, get_args

from pydantic import TypeAdapter

from caucel.fields import storable_problem

T = TypeVar("T")
E = TypeVar("E")


class Condition:
    """One node of a filter tree. Combine nodes with & (and), | (or) and ~ (not)."""

    def __and__(self, other: Condition) -> Condition:
        return And(self, other)

    def __or__(self, other: Condition) -> Condition:
        return Or(self, other)

    def __invert__(self) -> Condition:
        return Not(self)

    def __bool__(self) -> bool:
        raise TypeError(
            "Conditions can't be used with and, or, not or if. Use & (and), | (or) and ~ (not), "
            "with parentheses: (Memory.kind == 'fact') & (Memory.importance >= 3)"
        )


@dataclass(frozen=True)
class Eq(Condition):
    field: str
    value: Any


@dataclass(frozen=True)
class Lt(Condition):
    field: str
    value: Any


@dataclass(frozen=True)
class Lte(Condition):
    field: str
    value: Any


@dataclass(frozen=True)
class Gt(Condition):
    field: str
    value: Any


@dataclass(frozen=True)
class Gte(Condition):
    field: str
    value: Any


@dataclass(frozen=True)
class In(Condition):
    field: str
    values: tuple[Any, ...]


@dataclass(frozen=True)
class Contains(Condition):
    field: str
    value: Any


@dataclass(frozen=True)
class IsNull(Condition):
    field: str


@dataclass(frozen=True)
class And(Condition):
    left: Condition
    right: Condition


@dataclass(frozen=True)
class Or(Condition):
    left: Condition
    right: Condition


@dataclass(frozen=True)
class Not(Condition):
    condition: Condition


class FieldRef(Generic[T]):
    """A field on the class, e.g. `Memory.kind`. Comparing it builds a Condition.

    Values are checked against the field's type, so `Memory.importance == "high"` raises a
    ValidationError instead of silently matching nothing.
    """

    def __init__(self, name: str, type_: Any) -> None:
        self.name = name
        self._type = type_

    def __repr__(self) -> str:
        return f"FieldRef({self.name!r})"

    def __eq__(self, value: object) -> Condition:  # type: ignore[override]
        return Eq(self.name, self._check(value))

    def __ne__(self, value: object) -> Condition:  # type: ignore[override]
        return Not(self == value)

    def __lt__(self, value: T) -> Condition:
        return Lt(self.name, self._check(value))

    def __le__(self, value: T) -> Condition:
        return Lte(self.name, self._check(value))

    def __gt__(self, value: T) -> Condition:
        return Gt(self.name, self._check(value))

    def __ge__(self, value: T) -> Condition:
        return Gte(self.name, self._check(value))

    def in_(self, values: Iterable[T]) -> Condition:
        """The field equals any of the values."""
        if isinstance(values, str):
            raise TypeError(f"in_() and not_in() need a list of values, e.g. [{values!r}]")
        return In(self.name, tuple(self._check(value) for value in values))

    def not_in(self, values: Iterable[T]) -> Condition:
        """The field equals none of the values."""
        return Not(self.in_(values))

    def between(self, low: T, high: T) -> Condition:
        """low <= field <= high."""
        return And(self >= low, self <= high)

    def contains(self: FieldRef[list[E]], value: E) -> Condition:
        """A list field includes the value."""
        item_types = get_args(self._type)
        return Contains(self.name, _validate(item_types[0] if item_types else Any, value))

    def is_null(self) -> Condition:
        """The field is empty (None)."""
        return IsNull(self.name)

    def is_not_null(self) -> Condition:
        """The field has a value."""
        return Not(self.is_null())

    def _check(self, value: Any) -> Any:
        if value is None:
            raise TypeError(f"Use {self.name}.is_null() or .is_not_null() to compare with None")
        value = _validate(self._type, value)
        problem = storable_problem(value)
        if problem:
            raise ValueError(f"Can't filter {self.name} by this value: {problem}")
        return value


def _validate(type_: Any, value: Any) -> Any:
    value = TypeAdapter(type_).validate_python(value)
    return value.value if isinstance(value, Enum) else value
