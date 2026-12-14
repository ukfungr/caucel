"""Qdrant adapter: translates caucel's operations into qdrant-client calls."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from difflib import get_close_matches
from inspect import signature
from itertools import islice
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid5

import httpx
from pydantic_core import to_jsonable_python
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from caucel.adapters.base import Delete, Fetch, Operation, Record, Schema, Search, Update
from caucel.errors import CollectionNotFoundError, UnsupportedFeatureError
from caucel.expressions import (
    And,
    Condition,
    Contains,
    Eq,
    Gt,
    Gte,
    In,
    IsNull,
    Lt,
    Lte,
    Not,
    Or,
)

PAGE_SIZE = 256

# Options connect() can pass on: those of Qdrant's client, plus those of httpx, the HTTP library it
# hands its leftover options to (and three it reads itself). connect() sets url, path and api_key.
_OPTIONS = (
    set(signature(QdrantClient.__init__).parameters)
    | set(signature(httpx.Client.__init__).parameters)
    | {"limits", "http2", "metadata"}
) - {"self", "kwargs", "location", "url", "path", "api_key"}
ID_NAMESPACE = UUID("6f1c1a52-5a0e-4c0b-9a53-0d6f7c1b7a11")  # never change: stored ids depend on it

DISTANCES = {
    "cosine": models.Distance.COSINE,
    "dot": models.Distance.DOT,
    "euclidean": models.Distance.EUCLID,
}
INDEX_TYPES = {
    "str": models.PayloadSchemaType.KEYWORD,
    "int": models.PayloadSchemaType.INTEGER,
    "float": models.PayloadSchemaType.FLOAT,
    "bool": models.PayloadSchemaType.BOOL,
    "datetime": models.PayloadSchemaType.DATETIME,
}


class QdrantAdapter:
    """Talks to a Qdrant server, or to in-process Qdrant (":memory:" or a folder)."""

    def __init__(self, url: str, api_key: str | None = None, **options: Any) -> None:
        _check_options(options)
        self._is_server = "://" in url
        if url == ":memory:":
            self.client = QdrantClient(":memory:", **options)
        elif not self._is_server:
            self.client = QdrantClient(path=url, **options)
        else:
            self.client = QdrantClient(url=url, api_key=api_key, **options)
            try:
                self.client.get_collections()
            except (ResponseHandlingException, UnexpectedResponse) as error:
                raise ConnectionError(
                    f"Can't connect to Qdrant at {_redact(url)}: {error}"
                ) from error

    def close(self) -> None:
        self.client.close()

    def collection_exists(self, collection: str) -> bool:
        return self.client.collection_exists(collection)

    def create_collection(self, schema: Schema) -> None:
        self.client.create_collection(
            schema.collection,
            vectors_config=models.VectorParams(
                size=schema.dimensions, distance=DISTANCES[schema.distance]
            ),
        )
        if self._is_server:  # in-process Qdrant has no indexes
            for field, type_ in schema.indexes.items():
                self.client.create_payload_index(schema.collection, field, INDEX_TYPES[type_])

    def drop_collection(self, collection: str) -> None:
        with self._explain_missing(collection):
            if not self.client.delete_collection(collection):
                raise ValueError(f"Qdrant did not delete {collection}")

    def upsert(self, schema: Schema, records: Sequence[Record]) -> None:
        points = [
            models.PointStruct(
                id=_point_id(record.id),
                vector=record.vector,
                payload={"id": record.id, **record.payload},
            )
            for record in records
        ]
        with self._explain_missing(schema.collection):
            self.client.upsert(schema.collection, points)

    def search(self, schema: Schema, operation: Search) -> list[tuple[Record, float]]:
        with self._explain_missing(schema.collection):
            points = self.client.query_points(**_search_request(schema, operation)).points
        sign = _score_sign(schema)
        return [(_to_record(point), sign * point.score) for point in points]

    def fetch(self, schema: Schema, operation: Fetch) -> Iterator[Record]:
        request = _fetch_request(schema, operation)
        pages: Iterator[models.Record | models.ScoredPoint] = (
            self._scroll_pages(request) if operation.order_by is None else self._pages(request)
        )
        # Sorted pages already start at the offset. Scrolling can't skip, so skip here.
        start = operation.offset if operation.order_by is None else 0
        stop = None if operation.limit is None else start + operation.limit
        with self._explain_missing(schema.collection):
            for point in islice(pages, start, stop):
                yield _to_record(point)

    def count(self, schema: Schema, conditions: tuple[Condition, ...]) -> int:
        with self._explain_missing(schema.collection):
            return self.client.count(
                schema.collection, count_filter=compile_filter(conditions)
            ).count

    def update(self, schema: Schema, operation: Update) -> None:
        with self._explain_missing(schema.collection):
            self.client.set_payload(**_update_request(schema, operation))

    def delete(self, schema: Schema, operation: Delete) -> None:
        with self._explain_missing(schema.collection):
            self.client.delete(**_delete_request(schema, operation))

    def explain(self, schema: Schema, operation: Operation) -> dict[str, Any]:
        if isinstance(operation, Search):
            request = _search_request(schema, operation)
        elif isinstance(operation, Fetch):
            request = _fetch_request(schema, operation)
        elif isinstance(operation, Update):
            request = _update_request(schema, operation)
        else:
            request = _delete_request(schema, operation)
        explained: dict[str, Any] = to_jsonable_python(request, exclude_none=True)
        return {name: value for name, value in explained.items() if value is not None}

    def _scroll_pages(self, request: dict[str, Any]) -> Iterator[models.Record]:
        cursor = None
        while True:
            points, cursor = self.client.scroll(**request, offset=cursor)
            yield from points
            if cursor is None:
                return

    def _pages(self, request: dict[str, Any]) -> Iterator[models.ScoredPoint]:
        offset = request["offset"]
        while True:
            points = self.client.query_points(**{**request, "offset": offset}).points
            yield from points
            if len(points) < request["limit"]:
                return
            offset += len(points)

    @contextmanager
    def _explain_missing(self, collection: str) -> Iterator[None]:
        """Turn Qdrant's error into a clear one when the cause is a missing collection."""
        try:
            yield
        except (UnexpectedResponse, ValueError) as error:
            if self.client.collection_exists(collection):
                raise
            raise CollectionNotFoundError(
                f"Collection {collection!r} doesn't exist. Call create_collection() first."
            ) from error


def _search_request(schema: Schema, operation: Search) -> dict[str, Any]:
    min_score = operation.min_score
    return {
        "collection_name": schema.collection,
        "query": operation.vector,
        "query_filter": compile_filter(operation.conditions),
        "limit": operation.limit,
        "offset": operation.offset,
        "score_threshold": None if min_score is None else _score_sign(schema) * min_score,
        "with_vectors": True,
    }


def _fetch_request(schema: Schema, operation: Fetch) -> dict[str, Any]:
    conditions = compile_filter(operation.conditions)
    if operation.order_by is None:
        wanted = PAGE_SIZE if operation.limit is None else operation.offset + operation.limit
        return {
            "collection_name": schema.collection,
            "scroll_filter": conditions,
            "limit": min(PAGE_SIZE, wanted),
            "with_vectors": True,
        }
    if schema.indexes.get(operation.order_by) not in ("int", "float", "datetime"):
        raise UnsupportedFeatureError(
            f"Qdrant can only sort by int, float or datetime fields that have an index. "
            f"Declare it as {operation.order_by}: ... = Field(index=True)"
        )
    direction = models.Direction.DESC if operation.descending else models.Direction.ASC
    return {
        "collection_name": schema.collection,
        "query": models.OrderByQuery(
            order_by=models.OrderBy(key=operation.order_by, direction=direction)
        ),
        "query_filter": conditions,
        "limit": PAGE_SIZE if operation.limit is None else min(PAGE_SIZE, operation.limit),
        "offset": operation.offset,
        "with_vectors": True,
    }


def _update_request(schema: Schema, operation: Update) -> dict[str, Any]:
    return {
        "collection_name": schema.collection,
        "payload": operation.values,
        "points": compile_filter(operation.conditions),
    }


def _delete_request(schema: Schema, operation: Delete) -> dict[str, Any]:
    return {
        "collection_name": schema.collection,
        "points_selector": compile_filter(operation.conditions),
    }


def _score_sign(schema: Schema) -> int:
    """Qdrant's euclidean score is a distance (lower is closer); caucel scores are the opposite."""
    return -1 if schema.distance == "euclidean" else 1


def _point_id(id_: str) -> str:
    """Qdrant only accepts UUIDs as ids, so any other id gets a UUID computed from its text."""
    try:
        is_uuid = str(UUID(id_)) == id_
    except ValueError:
        is_uuid = False
    return id_ if is_uuid else str(uuid5(ID_NAMESPACE, id_))


def _to_record(point: models.Record | models.ScoredPoint) -> Record:
    payload = dict(point.payload or {})
    vector: Any = point.vector
    return Record(id=payload.pop("id", str(point.id)), vector=vector, payload=payload)


def compile_filter(conditions: tuple[Condition, ...]) -> models.Filter | None:
    """Translate conditions that must all match into a Qdrant filter."""
    if not conditions:
        return None
    return models.Filter(must=[_compile(condition) for condition in conditions])


def _compile(condition: Condition) -> models.Condition:
    match condition:
        case And(left, right):
            return models.Filter(must=[_compile(left), _compile(right)])
        case Or(left, right):
            return models.Filter(should=[_compile(left), _compile(right)])
        case Not(inner):
            return models.Filter(must_not=[_compile(inner)])
        case Eq("id", value):
            return models.HasIdCondition(has_id=[_point_id(value)])
        case In("id", values):
            return models.HasIdCondition(has_id=[_point_id(value) for value in values])
        case Eq(field, value) | Contains(field, value):
            return _equals(field, value)
        case In(_, ()):
            return models.HasIdCondition(has_id=[])  # matches nothing
        case In(field, values):
            return models.Filter(should=[_equals(field, value) for value in values])
        case Lt(field, value):
            return _range(field, lt=value)
        case Lte(field, value):
            return _range(field, lte=value)
        case Gt(field, value):
            return _range(field, gt=value)
        case Gte(field, value):
            return _range(field, gte=value)
        case IsNull(field):
            return models.IsNullCondition(is_null=models.PayloadField(key=field))
    raise UnsupportedFeatureError(f"The Qdrant adapter doesn't support {condition!r}")


def _equals(field: str, value: Any) -> models.Condition:
    if isinstance(value, str | int):  # includes bool
        return models.FieldCondition(key=field, match=models.MatchValue(value=value))
    return _range(field, gte=value, lte=value)  # Qdrant can't match floats and dates exactly


def _range(field: str, **bounds: Any) -> models.Condition:
    value = next(iter(bounds.values()))
    if isinstance(value, datetime):
        utc = {name: _as_utc(bound) for name, bound in bounds.items()}
        return models.FieldCondition(key=field, range=models.DatetimeRange(**utc))
    if isinstance(value, int | float):
        return models.FieldCondition(key=field, range=models.Range(**bounds))
    raise UnsupportedFeatureError(f"Qdrant can't compare {field} with {value!r}")


def _as_utc(value: datetime) -> datetime:
    """Qdrant reads stored dates without a timezone as UTC, so filters must do the same."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _check_options(options: dict[str, Any]) -> None:
    """Reject misspelled options. In-process Qdrant would silently ignore them."""
    for name in options:
        if name not in _OPTIONS:
            close = get_close_matches(name, _OPTIONS, n=1)
            hint = f" Did you mean {close[0]!r}?" if close else ""
            raise TypeError(f"Unknown Qdrant option {name!r}.{hint}")


def _redact(url: str) -> str:
    """The URL without its password, so it's safe in error messages and logs."""
    parts = urlsplit(url)
    if parts.password is None:
        return url
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit(parts._replace(netloc=f"{parts.username}:***@{host}"))
