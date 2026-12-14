"""Field options: Field() for plain fields, Vector(n) for the vector, and Attr[...] for typing."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Generic, TypeVar, overload

import pydantic
from pydantic_core import PydanticUndefined

if TYPE_CHECKING:
    from caucel.expressions import FieldRef

T = TypeVar("T")


# Whole numbers every supported database can store: a signed 64-bit integer. Qdrant accepts bigger
# numbers but then can't read them back; Postgres's bigint has exactly this range.
INT_MIN, INT_MAX = -(2**63), 2**63 - 1


def storable_problem(value: Any) -> str | None:
    """Why a value can't be stored the same way in every database, or None if it can."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return None
    if isinstance(value, int):
        if not INT_MIN <= value <= INT_MAX:
            return f"{value} is too big: whole numbers must be between -2**63 and 2**63 - 1"
        return None
    if isinstance(value, float):
        return None if math.isfinite(value) else f"{value} isn't a real number (NaN or infinity)"
    if isinstance(value, dict):
        items: Any = value.values()
    elif isinstance(value, list | tuple | set | frozenset):
        items = value
    elif isinstance(value, pydantic.BaseModel):
        items = vars(value).values()
    else:
        return None
    for item in items:
        problem = storable_problem(item)
        if problem:
            return problem
    return None


@dataclass(frozen=True)
class Indexed:
    """Marks a field that the database should index."""


@dataclass(frozen=True)
class Dimensions:
    """Marks the vector field and says how many numbers each vector has."""

    size: int


def Field(  # noqa: N802 (named like Pydantic's Field)
    default: Any = PydanticUndefined,
    *,
    default_factory: Callable[[], Any] | None = None,
    index: bool = False,
    description: str | None = None,
) -> Any:
    """Extra options for a plain field.

    default_factory makes a fresh default for each object, e.g. Field(default_factory=list).
    index=True makes filtering on the field fast, and is needed to sort by it.
    """
    if default_factory is not None:
        info = pydantic.Field(default_factory=default_factory, description=description)
    else:
        info = pydantic.Field(default=default, description=description)
    if index:
        info.metadata.append(Indexed())
    return info


def Vector(dimensions: int, *, description: str | None = None) -> Any:  # noqa: N802
    """The vector field: `embedding: list[float] = Vector(384)`.

    Every vector must have exactly `dimensions` numbers, all real (no NaN or infinity).
    """
    if not isinstance(dimensions, int) or dimensions < 1:
        raise TypeError(
            f"Vector() needs a whole number of dimensions, e.g. Vector(384), got {dimensions!r}"
        )
    info = pydantic.Field(min_length=dimensions, max_length=dimensions, description=description)
    info.metadata.append(Dimensions(dimensions))
    return info


if TYPE_CHECKING:

    class Attr(Generic[T]):
        """What type checkers see: T on an object, a FieldRef[T] on the class."""

        @overload
        def __get__(self, instance: None, owner: Any) -> FieldRef[T]: ...
        @overload
        def __get__(self, instance: object, owner: Any) -> T: ...
        def __get__(self, instance: object, owner: Any) -> FieldRef[T] | T: ...
        def __set__(self, instance: object, value: T) -> None: ...

else:

    class Attr:
        """Optional: lets type checkers understand filters. `price: Attr[float]`.

        At runtime Attr[float] is just float, so the field behaves exactly like `price: float`.
        It only tells type checkers (mypy, VS Code) that `Product.price` builds filters, such as
        `Product.price.between(10, 50)`, while `product.price` is a float.
        Write defaults as Field(default=...), not `= value`.
        """

        def __class_getitem__(cls, item: Any) -> Any:
            return item
