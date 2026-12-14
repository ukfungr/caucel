"""Query builders. Nothing is sent to the database until .all(), .first(), .run() and so on.

Each builder method returns a new builder, so a shared base query is never changed by accident.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from typing_extensions import Self

from caucel.adapters.base import Adapter, Delete, Fetch, Operation, Search, Update
from caucel.errors import ConditionRequiredError, NotFoundError
from caucel.expressions import Condition, Eq, FieldRef

if TYPE_CHECKING:
    from caucel.model import VectorModel

M = TypeVar("M", bound="VectorModel")


@dataclass(frozen=True)
class _Builder(Generic[M]):
    _model: type[M]
    _conditions: tuple[Condition, ...] = ()

    def where(self, *conditions: Condition | bool) -> Self:
        """Keep only records that match every condition."""
        # Type checkers see `Memory.kind == "fact"` as a bool, so bool is accepted in the signature.
        checked = []
        for condition in conditions:
            if not isinstance(condition, Condition):
                raise TypeError(
                    f"where() needs conditions like {self._model.__name__}.field == value, "
                    f"got {condition!r}. Use the class, not an object, on the left side."
                )
            checked.append(condition)
        return replace(self, _conditions=(*self._conditions, *checked))

    def explain(self) -> dict[str, Any]:
        """The exact query that would be sent to the database, without running it."""
        return self._adapter.explain(self._model.__caucel_schema__, self._operation())

    @property
    def _adapter(self) -> Adapter:
        return self._model._adapter()

    def _operation(self) -> Operation:
        raise NotImplementedError


@dataclass(frozen=True)
class _ReadBuilder(_Builder[M]):
    _limit: int | None = None
    _offset: int = 0

    def limit(self, n: int) -> Self:
        """Return at most n results."""
        if n < 1:
            raise ValueError("limit must be at least 1")
        return replace(self, _limit=n)

    def offset(self, n: int) -> Self:
        """Skip the first n results."""
        if n < 0:
            raise ValueError("offset can't be negative")
        return replace(self, _offset=n)

    def all(self) -> list[M]:
        """Run the query and return a list of objects."""
        return list(self)

    def first(self) -> M | None:
        """Run the query and return the first object, or None."""
        return next(iter(self.limit(1)), None)

    def __iter__(self) -> Iterator[M]:
        raise NotImplementedError


@dataclass(frozen=True)
class SearchQuery(_ReadBuilder[M]):
    """Finds the records closest to a vector. Created by Model.search()."""

    _vector: tuple[float, ...] = ()
    _min_score: float | None = None

    def min_score(self, score: float) -> Self:
        """Drop results whose similarity score is below score."""
        return replace(self, _min_score=score)

    def with_scores(self) -> list[tuple[M, float]]:
        """Run the search and return (object, score) pairs. Higher scores are closer."""
        results = self._adapter.search(self._model.__caucel_schema__, self._operation())
        return [(self._model._from_record(record), score) for record, score in results]

    def __iter__(self) -> Iterator[M]:
        return (obj for obj, _ in self.with_scores())

    def _operation(self) -> Search:
        return Search(
            conditions=self._conditions,
            vector=list(self._vector),
            limit=self._limit or 10,
            offset=self._offset,
            min_score=self._min_score,
        )


@dataclass(frozen=True)
class Query(_ReadBuilder[M]):
    """Finds records by field values only. Created by Model.query()."""

    _order_by: str | None = None
    _descending: bool = False

    def order_by(self, field: FieldRef[Any] | Any, *, descending: bool = False) -> Self:
        """Sort by a field, e.g. order_by(Memory.created_at). Leaves out empty values."""
        return replace(self, _order_by=field.name, _descending=descending)

    def get(self, id: str) -> M:
        """Fetch one record by id. Raises NotFoundError if there isn't one."""
        found = self.where(Eq("id", id)).first()
        if found is None:
            raise NotFoundError(f"No {self._model.__name__} with id {id!r}")
        return found

    def count(self) -> int:
        """Count matching records without loading them."""
        return self._adapter.count(self._model.__caucel_schema__, self._conditions)

    def __iter__(self) -> Iterator[M]:
        records = self._adapter.fetch(self._model.__caucel_schema__, self._operation())
        return map(self._model._from_record, records)

    def _operation(self) -> Fetch:
        return Fetch(
            conditions=self._conditions,
            order_by=self._order_by,
            descending=self._descending,
            limit=self._limit,
            offset=self._offset,
        )


@dataclass(frozen=True)
class _WriteBuilder(_Builder[M]):
    def _count_matches(self) -> int:
        return self._adapter.count(self._model.__caucel_schema__, self._conditions)

    def _require_condition(self) -> None:
        if not self._conditions:
            raise ConditionRequiredError(
                "This would touch every record. Add .where(...), or use "
                "drop_collection(confirm=True) to delete everything."
            )


@dataclass(frozen=True)
class UpdateQuery(_WriteBuilder[M]):
    """Changes fields on matching records. Created by Model.update()."""

    _values: tuple[tuple[str, Any], ...] = ()

    def run(self) -> int:
        """Run the update and return how many records matched."""
        operation = self._operation()
        matches = self._count_matches()
        self._adapter.update(self._model.__caucel_schema__, operation)
        return matches

    def _operation(self) -> Update:
        self._require_condition()
        return Update(self._conditions, dict(self._values))


@dataclass(frozen=True)
class DeleteQuery(_WriteBuilder[M]):
    """Deletes matching records. Created by Model.delete()."""

    def run(self) -> int:
        """Run the delete and return how many records matched."""
        operation = self._operation()
        matches = self._count_matches()
        self._adapter.delete(self._model.__caucel_schema__, operation)
        return matches

    def _operation(self) -> Delete:
        self._require_condition()
        return Delete(self._conditions)
