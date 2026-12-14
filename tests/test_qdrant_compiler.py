from datetime import datetime
from typing import Any

import pytest
from conftest import Memory

from caucel import UnsupportedFeatureError
from caucel.adapters.qdrant import compile_filter
from caucel.expressions import Condition


def compiled(*conditions: Condition) -> dict[str, Any]:
    result = compile_filter(conditions)
    assert result is not None
    return result.model_dump(mode="json", exclude_none=True)


def test_no_conditions_means_no_filter() -> None:
    assert compile_filter(()) is None


def test_equality_and_ranges() -> None:
    assert compiled(Memory.kind == "fact", Memory.importance >= 3) == {
        "must": [
            {"key": "kind", "match": {"value": "fact"}},
            {"key": "importance", "range": {"gte": 3.0}},
        ]
    }


def test_and_or_not() -> None:
    fact = {"key": "kind", "match": {"value": "fact"}}
    event = {"key": "kind", "match": {"value": "event"}}
    a, b = Memory.kind == "fact", Memory.kind == "event"
    assert compiled(a | b) == {"must": [{"should": [fact, event]}]}
    assert compiled(a & ~b) == {"must": [{"must": [fact, {"must_not": [event]}]}]}


def test_dates_without_timezone_are_utc() -> None:
    assert compiled(Memory.created_at < datetime(2026, 6, 1)) == {
        "must": [{"key": "created_at", "range": {"lt": "2026-06-01T00:00:00Z"}}]
    }


def test_sorting_needs_an_indexed_number_or_date(db: None) -> None:
    for field in (Memory.confidence, Memory.kind):
        with pytest.raises(UnsupportedFeatureError, match="can only sort by"):
            Memory.query().order_by(field).all()
