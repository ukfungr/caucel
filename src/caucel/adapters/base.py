"""What every database adapter must do, and the plain objects it receives.

Adding a database means writing one class with the methods of `Adapter`.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from caucel.expressions import Condition

Distance = Literal["cosine", "dot", "euclidean"]
IndexType = Literal["str", "int", "float", "bool", "datetime"]


@dataclass(frozen=True)
class Schema:
    """What the database needs to know about a class."""

    collection: str
    dimensions: int
    distance: Distance
    indexes: dict[str, IndexType]


@dataclass(frozen=True)
class Record:
    """One stored record. Payload values are JSON-compatible."""

    id: str
    vector: list[float]
    payload: dict[str, Any]


@dataclass(frozen=True)
class Search:
    """Find the records closest to a vector. All conditions must match."""

    conditions: tuple[Condition, ...]
    vector: list[float]
    limit: int
    offset: int
    min_score: float | None


@dataclass(frozen=True)
class Fetch:
    """Find records by field values only."""

    conditions: tuple[Condition, ...]
    order_by: str | None
    descending: bool
    limit: int | None
    offset: int


@dataclass(frozen=True)
class Update:
    """Set field values on matching records."""

    conditions: tuple[Condition, ...]
    values: dict[str, Any]


@dataclass(frozen=True)
class Delete:
    """Delete matching records."""

    conditions: tuple[Condition, ...]


Operation = Search | Fetch | Update | Delete


class Adapter(Protocol):
    """The interface between caucel and one database.

    caucel.connect() creates an adapter as AdapterClass(url, api_key=..., **options), so the
    constructor must accept those arguments. Register it with caucel.register_adapter().

    options belong to the database's client (pool size, timeouts...): pass them on unchanged,
    and raise TypeError for a name the client doesn't have, so a typo never goes unnoticed.
    The adapter's client owns the connection pool; close() must close it.
    """

    @property
    def client(self) -> Any: ...

    def close(self) -> None: ...

    def collection_exists(self, collection: str) -> bool: ...

    def create_collection(self, schema: Schema) -> None: ...

    def drop_collection(self, collection: str) -> None: ...

    def upsert(self, schema: Schema, records: Sequence[Record]) -> None: ...

    def search(self, schema: Schema, operation: Search) -> list[tuple[Record, float]]: ...

    def fetch(self, schema: Schema, operation: Fetch) -> Iterator[Record]: ...

    def count(self, schema: Schema, conditions: tuple[Condition, ...]) -> int: ...

    def update(self, schema: Schema, operation: Update) -> None: ...

    def delete(self, schema: Schema, operation: Delete) -> None: ...

    def explain(self, schema: Schema, operation: Operation) -> dict[str, Any]: ...
