import os
from collections.abc import Callable, Iterator
from datetime import datetime

import pytest

import caucel
from caucel import Attr, Field, Vector, VectorModel


class Memory(VectorModel, collection="caucel_test_memories"):
    user_id: Attr[str] = Field(index=True)
    kind: Attr[str] = Field(index=True)
    created_at: Attr[datetime] = Field(index=True)
    importance: Attr[int] = Field(default=1, index=True)
    confidence: Attr[float] = Field(default=1.0)
    source: Attr[str | None] = Field(default=None)
    tags: Attr[list[str]] = Field(default_factory=list)
    content: Attr[str]
    embedding: list[float] = Vector(3)


def make(id: str, **values: object) -> Memory:
    defaults = {
        "user_id": "user-42",
        "kind": "fact",
        "created_at": datetime(2026, 1, 1),
        "content": id,
        "embedding": [1.0, 0.0, 0.0],
    }
    return Memory.model_validate({"id": id, **defaults, **values})


@pytest.fixture
def db() -> Iterator[None]:
    """An empty collection, in-process by default or on the server at CAUCEL_TEST_URL."""
    with caucel.connect(os.environ.get("CAUCEL_TEST_URL", ":memory:")):
        if Memory.collection_exists():
            Memory.drop_collection(confirm=True)
        Memory.create_collection()
        yield
        if Memory.collection_exists():
            Memory.drop_collection(confirm=True)


@pytest.fixture
def memories(db: None) -> None:
    """Four memories: three for user-42, one for user-7."""
    Memory.save_many(
        [
            make("vegetarian", kind="preference", importance=3, tags=["food"], confidence=3.0,
                 created_at=datetime(2026, 1, 1), embedding=[1, 0, 0]),
            make("peanuts", importance=5, tags=["food", "health"], source="chat-1",
                 created_at=datetime(2026, 2, 1), embedding=[0.9, 0.1, 0]),
            make("hiking", kind="event", importance=2,
                 created_at=datetime(2026, 3, 1), embedding=[0, 1, 0]),
            make("passport", user_id="user-7",
                 created_at=datetime(2026, 4, 1), embedding=[0, 0, 1]),
        ]
    )  # fmt: skip


@pytest.fixture
def fresh() -> Iterator[Callable[[type[VectorModel]], None]]:
    """For scenario tests: connect, and give each class passed to fresh(cls) an empty collection.

    Connects in-process by default, or to the server at CAUCEL_TEST_URL. Collections are dropped
    when the test ends.
    """
    used: list[type[VectorModel]] = []

    def start_empty(cls: type[VectorModel]) -> None:
        if cls.collection_exists():
            cls.drop_collection(confirm=True)
        cls.create_collection()
        used.append(cls)

    with caucel.connect(os.environ.get("CAUCEL_TEST_URL", ":memory:")):
        yield start_empty
        for cls in used:
            if cls.collection_exists():
                cls.drop_collection(confirm=True)
