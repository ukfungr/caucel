"""VectorModel: the base class for every data class stored in a vector database."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from contextvars import ContextVar
from datetime import datetime
from itertools import islice
from types import UnionType
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Union, get_args, get_origin, overload
from uuid import uuid4

import pydantic
from annotated_types import MinLen
from pydantic import BaseModel, ConfigDict, model_validator
from pydantic._internal._model_construction import ModelMetaclass
from typing_extensions import Self, dataclass_transform

from caucel.adapters.base import Adapter, Distance, IndexType, Record, Schema
from caucel.engine import DEFAULT, Engine, get_engine
from caucel.errors import CollectionExistsError, ConfirmationRequiredError
from caucel.expressions import Eq, FieldRef
from caucel.fields import Attr, Dimensions, Field, Indexed, Vector, storable_problem
from caucel.query import DeleteQuery, M, Query, SearchQuery, UpdateQuery

# True while Pydantic is building a class. Pydantic looks attributes up on the class then, and must
# not mistake a FieldRef for a default value.
_building: ContextVar[bool] = ContextVar("_building", default=False)


def _id_field() -> Any:
    """A random UUID unless you choose one. Never empty: an empty id is almost always a bug."""
    info = Field(default_factory=lambda: str(uuid4()))
    info.metadata.append(MinLen(1))
    return info


@dataclass_transform(kw_only_default=True, field_specifiers=(Field, Vector, pydantic.Field))
class _VectorModelMeta(ModelMetaclass):
    """Makes `Memory.kind` a FieldRef, while `memory.kind` stays a normal value."""

    def __new__(mcs, *args: Any, **kwargs: Any) -> type:
        token = _building.set(True)
        try:
            return super().__new__(mcs, *args, **kwargs)
        finally:
            _building.reset(token)

    if not TYPE_CHECKING:  # hidden from type checkers, so they still report unknown fields

        def __getattr__(cls, name: str) -> Any:
            # Only called when normal lookup fails. Pydantic keeps fields off the class, so fields
            # always end up here.
            if not _building.get() and not name.startswith("_"):
                fields = cls.__pydantic_fields__
                if name in fields:
                    return FieldRef(name, fields[name].annotation)
                raise AttributeError(
                    f"{cls.__name__} has no field {name!r}. Fields: {', '.join(fields)}"
                )
            return super().__getattr__(name)


class _Delete:
    """`Memory.delete()` starts a bulk delete; `memory.delete()` deletes that one record."""

    @overload
    def __get__(self, obj: None, cls: type[M]) -> Callable[[], DeleteQuery[M]]: ...
    @overload
    def __get__(self, obj: M, cls: type[M]) -> Callable[[], None]: ...
    def __get__(self, obj: M | None, cls: type[M]) -> Callable[[], DeleteQuery[M] | None]:
        if obj is None:
            return lambda: DeleteQuery(cls)
        record_id = obj.id

        def delete_one() -> None:
            DeleteQuery(cls).where(Eq("id", record_id)).run()

        return delete_one


class VectorModel(BaseModel, metaclass=_VectorModelMeta):
    """Base class for your data classes. Each class maps to one collection.

    Class keywords: collection (default: the class name in snake case), distance ("cosine", "dot"
    or "euclidean") and engine (the name of a connection, or an Engine; default: "default").
    """

    model_config = ConfigDict(validate_assignment=True)

    __caucel_schema__: ClassVar[Schema]
    __caucel_vector_field__: ClassVar[str]
    __caucel_engine__: ClassVar[Engine | str | None] = None
    collection_name: ClassVar[str] = ""

    id: Attr[str] = _id_field()

    @model_validator(mode="after")
    def _check_storable(self) -> Self:
        # The same rules on every database: in-process Qdrant would accept values a server rejects.
        for name, value in self:
            problem = storable_problem(value)
            if problem:
                raise ValueError(f"{name}: {problem}")
        return self

    def __init_subclass__(cls, **kwargs: Any) -> None:
        # The class keywords are handled below, once Pydantic has collected the fields.
        super().__init_subclass__()

    @classmethod
    def __pydantic_init_subclass__(
        cls,
        *,
        collection: str | None = None,
        distance: Distance = "cosine",
        engine: Engine | str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        fields = cls.__pydantic_fields__
        for name in fields:
            if hasattr(VectorModel, name):
                raise TypeError(f"{cls.__name__}.{name}: this name is used by caucel, pick another")

        vectors = {
            name: mark.size
            for name, info in fields.items()
            for mark in info.metadata
            if isinstance(mark, Dimensions)
        }
        if len(vectors) != 1:
            raise TypeError(
                f"{cls.__name__} needs exactly one vector field, like "
                f"embedding: list[float] = Vector(384). Found {len(vectors)}."
            )
        for name in vectors:
            if fields[name].annotation != list[float]:
                raise TypeError(
                    f"{cls.__name__}.{name}: a vector must be declared as list[float], "
                    f"like {name}: list[float] = Vector(384)"
                )
        if distance not in get_args(Distance):
            raise TypeError(f"distance must be one of {get_args(Distance)}, got {distance!r}")

        [(cls.__caucel_vector_field__, dimensions)] = vectors.items()
        cls.collection_name = collection or _snake_case(cls.__name__)
        if engine is not None:
            cls.__caucel_engine__ = engine
        cls.__caucel_schema__ = Schema(
            collection=cls.collection_name,
            dimensions=dimensions,
            distance=distance,
            indexes={
                name: _index_type(name, info.annotation)
                for name, info in fields.items()
                if any(isinstance(mark, Indexed) for mark in info.metadata)
            },
        )

    # Collections

    @classmethod
    def create_collection(cls, *, if_not_exists: bool = True) -> None:
        """Create the collection for this class, with its indexes."""
        if cls.collection_exists():
            if if_not_exists:
                return
            raise CollectionExistsError(f"Collection {cls.collection_name!r} already exists")
        cls._adapter().create_collection(cls.__caucel_schema__)

    @classmethod
    def collection_exists(cls) -> bool:
        """Check whether the collection exists."""
        return cls._adapter().collection_exists(cls.collection_name)

    @classmethod
    def drop_collection(cls, *, confirm: bool = False) -> None:
        """Permanently delete the collection and every record in it."""
        if not confirm:
            raise ConfirmationRequiredError(
                f"This deletes every record in {cls.collection_name!r}. "
                "Pass confirm=True if you really mean it."
            )
        cls._adapter().drop_collection(cls.collection_name)

    # Saving and deleting

    def save(self) -> Self:
        """Insert this record, or replace the one with the same id."""
        type(self).save_many([self])
        return self

    @classmethod
    def save_many(cls, objects: Iterable[Self], *, batch_size: int = 100) -> int:
        """Insert or replace many records in batches. Returns how many were saved."""
        adapter = cls._adapter()
        remaining = iter(objects)
        saved = 0
        while batch := list(islice(remaining, batch_size)):
            adapter.upsert(cls.__caucel_schema__, [obj._to_record() for obj in batch])
            saved += len(batch)
        return saved

    delete: ClassVar[_Delete] = _Delete()

    # Searching and querying

    @classmethod
    def search(cls, *, vector: Sequence[float]) -> SearchQuery[Self]:
        """Find the records closest to a vector, closest first (10 by default).

        Raises ValueError if the vector has the wrong length or contains NaN or infinity.
        """
        expected = cls.__caucel_schema__.dimensions
        if len(vector) != expected:
            raise ValueError(
                f"{cls.__name__} vectors have {expected} numbers, but this one has {len(vector)}"
            )
        numbers = tuple(float(number) for number in vector)
        problem = storable_problem(numbers)
        if problem:
            raise ValueError(f"The search vector can't be used: {problem}")
        return SearchQuery(cls, _vector=numbers)

    @classmethod
    def query(cls) -> Query[Self]:
        """Find records by field values only."""
        return Query(cls)

    @classmethod
    def update(cls, **values: Any) -> UpdateQuery[Self]:
        """Change plain fields on every matching record. Finish with .where(...).run()."""
        if not values:
            raise ValueError("update() needs at least one field, like update(importance=5)")
        scratch = cls.model_construct()
        for name, value in values.items():
            if name in ("id", cls.__caucel_vector_field__):
                raise ValueError(f"update() can't change {name}. Load the objects and save() them.")
            getattr(cls, name)  # raises a clear AttributeError if there's no such field
            cls.__pydantic_validator__.validate_assignment(scratch, name, value)
        changes = scratch.model_dump(mode="json", include=set(values))
        return UpdateQuery(cls, _values=tuple(changes.items()))

    # Escape hatch

    @classmethod
    def raw_client(cls) -> Any:
        """The database's own client. Anything done with it skips caucel's checks."""
        return cls._adapter().client

    # Internals

    @classmethod
    def _adapter(cls) -> Adapter:
        # Looked up on every use, so a class can be defined before its connection is opened.
        engine = cls.__caucel_engine__
        if not isinstance(engine, Engine):
            engine = get_engine(engine or DEFAULT)
        return engine.adapter

    def _to_record(self) -> Record:
        vector_field = self.__caucel_vector_field__
        return Record(
            id=self.id,
            vector=getattr(self, vector_field),
            payload=self.model_dump(mode="json", exclude={"id", vector_field}),
        )

    @classmethod
    def _from_record(cls, record: Record) -> Self:
        return cls.model_validate(
            {**record.payload, "id": record.id, cls.__caucel_vector_field__: record.vector}
        )


def _snake_case(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name).lower()


def _index_type(name: str, annotation: Any) -> IndexType:
    """Map a Python type to an index type, looking inside `X | None`, list[X] and Literal."""
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, UnionType):
        inner = [arg for arg in args if arg is not type(None)]
        if len(inner) == 1:
            return _index_type(name, inner[0])
    if origin is list:
        return _index_type(name, args[0])
    if origin is Literal:
        return _index_type(name, type(args[0]))
    types: list[tuple[type, IndexType]] = [
        (bool, "bool"),  # before int, because bool is a kind of int
        (int, "int"),
        (float, "float"),
        (str, "str"),
        (datetime, "datetime"),
    ]
    for python_type, index_type in types:
        if isinstance(annotation, type) and issubclass(annotation, python_type):
            return index_type
    raise TypeError(f"{name}: can't index a field of type {annotation}")
