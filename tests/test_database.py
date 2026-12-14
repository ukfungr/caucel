"""Real saves, searches and deletes against Qdrant."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import httpx
import pytest
from conftest import Memory, make

import caucel
from caucel import Vector, VectorModel


def ids(results: object) -> list[str]:
    return [memory.id for memory in results]  # type: ignore[attr-defined]


def test_save_and_load_gives_back_the_same_object(db: None) -> None:
    saved = make("mem_8f2c", tags=["food"], source=None).save()
    assert Memory.query().get("mem_8f2c") == saved


def test_saving_the_same_id_replaces_the_record(db: None) -> None:
    memory = make("a").save()
    memory.importance = 4
    memory.save()
    assert Memory.query().count() == 1
    assert Memory.query().get("a").importance == 4


@pytest.mark.usefixtures("memories")
class TestReading:
    def test_search_returns_closest_first(self) -> None:
        results = Memory.search(vector=[1, 0, 0]).limit(2).with_scores()
        assert ids(m for m, _ in results) == ["vegetarian", "peanuts"]
        assert results[0][1] == pytest.approx(1.0)

    def test_search_filters_and_min_score(self) -> None:
        search = Memory.search(vector=[1, 0, 0])
        assert ids(search.where(Memory.user_id == "user-7")) == ["passport"]
        assert ids(search.min_score(0.5)) == ["vegetarian", "peanuts"]

    @pytest.mark.parametrize(
        ("condition", "expected"),
        [
            (lambda: Memory.kind == "fact", {"peanuts", "passport"}),
            (lambda: Memory.kind != "fact", {"vegetarian", "hiking"}),
            (lambda: Memory.confidence == 3, {"vegetarian"}),
            (lambda: Memory.importance.between(2, 3), {"vegetarian", "hiking"}),
            (lambda: Memory.created_at == datetime(2026, 3, 1), {"hiking"}),
            (lambda: Memory.created_at > datetime(2026, 2, 1), {"hiking", "passport"}),
            (lambda: Memory.kind.in_(["event", "preference"]), {"vegetarian", "hiking"}),
            (lambda: Memory.kind.in_([]), set()),
            (lambda: Memory.kind.not_in(["fact"]), {"vegetarian", "hiking"}),
            (lambda: Memory.tags.contains("health"), {"peanuts"}),
            (lambda: Memory.source.is_null(), {"vegetarian", "hiking", "passport"}),
            (lambda: Memory.source.is_not_null(), {"peanuts"}),
            (lambda: Memory.id.in_(["hiking", "nope"]), {"hiking"}),
            (lambda: (Memory.kind == "event") | (Memory.importance >= 5), {"hiking", "peanuts"}),
        ],
        ids=[
            "text ==", "text !=", "decimal == whole number", "between", "date ==", "date >",
            "in_", "in_ empty list", "not_in", "list contains", "is_null", "is_not_null",
            "id in_", "or",
        ],
    )  # fmt: skip
    def test_filters(self, condition, expected) -> None:  # type: ignore[no-untyped-def]
        assert set(ids(Memory.query().where(condition()))) == expected

    def test_sorting_and_paging(self) -> None:
        newest = Memory.query().order_by(Memory.created_at, descending=True)
        assert ids(newest) == ["passport", "hiking", "peanuts", "vegetarian"]
        assert ids(newest.limit(2).offset(1)) == ["hiking", "peanuts"]

    def test_paging_without_sorting_covers_everything_once(self) -> None:
        pages = [ids(Memory.query().limit(2).offset(n)) for n in (0, 2, 4)]
        assert [len(page) for page in pages] == [2, 2, 0]
        assert len({id for page in pages for id in page}) == 4

    def test_first_and_get(self) -> None:
        assert Memory.query().where(Memory.kind == "nope").first() is None
        with pytest.raises(caucel.NotFoundError):
            Memory.query().get("nope")

    def test_builders_are_not_changed_by_chaining(self) -> None:
        base = Memory.query()
        base.where(Memory.kind == "event").limit(1)
        assert len(base.all()) == 4


@pytest.mark.usefixtures("memories")
class TestWriting:
    def test_bulk_update(self) -> None:
        assert Memory.update(importance=9).where(Memory.kind == "fact").run() == 2
        assert set(ids(Memory.query().where(Memory.importance == 9))) == {"peanuts", "passport"}

    def test_bulk_update_checks_fields_and_values(self) -> None:
        with pytest.raises(AttributeError):
            Memory.update(importnce=9)
        with pytest.raises(caucel.ValidationError):
            Memory.update(importance="high")
        with pytest.raises(ValueError, match="can't change embedding"):
            Memory.update(embedding=[1, 2, 3])

    def test_bulk_delete(self) -> None:
        assert Memory.delete().where(Memory.user_id == "user-42").run() == 3
        assert ids(Memory.query()) == ["passport"]

    def test_delete_one_object(self) -> None:
        Memory.query().get("hiking").delete()
        assert Memory.query().count() == 3

    def test_bulk_changes_need_a_condition(self) -> None:
        for change in (Memory.delete(), Memory.update(importance=1)):
            with pytest.raises(caucel.ConditionRequiredError):
                change.run()
        assert Memory.query().count() == 4


def test_large_reads_go_through_every_page(db: None) -> None:
    saved = Memory.save_many(make(f"m{n}", importance=n) for n in range(600))
    assert saved == 600
    assert len(set(ids(Memory.query()))) == 600
    in_order = [m.importance for m in Memory.query().order_by(Memory.importance).offset(10)]
    assert in_order == list(range(10, 600))


def test_collection_management(db: None) -> None:
    with pytest.raises(caucel.CollectionExistsError):
        Memory.create_collection(if_not_exists=False)
    with pytest.raises(caucel.ConfirmationRequiredError):
        Memory.drop_collection()
    Memory.drop_collection(confirm=True)
    for action in (
        lambda: make("a").save(),
        lambda: Memory.query().all(),
        lambda: Memory.search(vector=[1, 0, 0]).all(),
        lambda: Memory.drop_collection(confirm=True),
    ):
        with pytest.raises(caucel.CollectionNotFoundError):
            action()


def test_euclidean_scores_are_higher_when_closer() -> None:
    class Point(VectorModel, distance="euclidean"):
        embedding: list[float] = Vector(2)

    with caucel.connect(":memory:"):
        Point.create_collection()
        Point.save_many([Point(id="far", embedding=[9, 0]), Point(id="near", embedding=[1, 0])])
        search = Point.search(vector=[0, 0])
        assert [(p.id, score) for p, score in search.with_scores()] == [("near", -1), ("far", -9)]
        assert ids(search.min_score(-5)) == ["near"]


@pytest.mark.skipif(
    not os.environ.get("CAUCEL_TEST_URL", "").startswith("http"),
    reason="needs a Qdrant server (CAUCEL_TEST_URL): in-process Qdrant has no connection pool",
)
def test_more_requests_than_connections_wait_their_turn() -> None:
    """8 searches at once on a pool of 2 connections: they queue for a connection, none fail."""
    url = os.environ["CAUCEL_TEST_URL"]
    # limits= rather than pool_size=: Qdrant's client ignores pool_size on localhost.
    with caucel.connect(url, limits=httpx.Limits(max_connections=2), timeout=30):
        if Memory.collection_exists():
            Memory.drop_collection(confirm=True)
        Memory.create_collection()
        Memory.save_many(make(f"m{n}", embedding=[1, n, 0]) for n in range(50))

        def search(n: int) -> int:
            return len(Memory.search(vector=[1, n, 0]).limit(5).all())

        with ThreadPoolExecutor(max_workers=8) as pool:
            assert list(pool.map(search, range(40))) == [5] * 40
        Memory.drop_collection(confirm=True)
