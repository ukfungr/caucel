"""Fuzz tests: thousands of random and hostile inputs thrown at caucel's public API.

Hypothesis (https://hypothesis.readthedocs.io) generates the inputs: any unicode text (quotes,
control characters, SQL and JSON fragments), huge and tiny numbers, NaN and infinity. Each test
states a rule that must hold for every input. When one fails, Hypothesis shrinks it to the smallest
input that breaks the rule and prints it.

The rules matter most where a database's own format is built from user values (SQL for pgvector,
from phase 5). They also make caucel behave the same in-process and on a server: in-process Qdrant
accepts values a server rejects or can't read back.
"""

import math
import os
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from conftest import Memory, make
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

import caucel
from caucel import VectorModel
from caucel.fields import INT_MAX, INT_MIN

URL = os.environ.get("CAUCEL_TEST_URL", ":memory:")

# Fewer examples against a server, where each one is a network round trip.
EXAMPLES = 100 if URL == ":memory:" else 30
fuzz = settings(
    max_examples=EXAMPLES,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)

# Text as hostile as Hypothesis can make it, plus fragments of the formats databases speak.
nasty_text = st.text() | st.sampled_from(
    [
        "'; DROP TABLE memories; --",
        '" OR 1=1 --',
        "$where: '1 == 1'",
        '{"$ne": null}',
        "\x00",
        "../../etc/passwd",
        "%s%s%s",
        "Robert'); --",
    ]
)
whole_numbers = st.integers(min_value=-(2**80), max_value=2**80)
any_floats = st.floats(allow_nan=True, allow_infinity=True)


@pytest.fixture(scope="module")
def collection() -> Iterator[None]:
    """One collection for all the examples. Each example uses its own unique ids."""
    with caucel.connect(URL):
        if Memory.collection_exists():
            Memory.drop_collection(confirm=True)
        Memory.create_collection()
        yield
        Memory.drop_collection(confirm=True)


def unique() -> str:
    return f"fuzz-{uuid4()}"


@fuzz
@given(text=nasty_text)
def test_any_text_is_stored_and_matched_exactly(collection: None, text: str) -> None:
    """Text comes back unchanged, and == finds exactly that record: no escaping or injection."""
    owner = unique()
    make(unique(), user_id=owner, kind=text, content=text).save()
    found = Memory.query().where((Memory.user_id == owner) & (Memory.kind == text)).all()
    assert [(m.kind, m.content) for m in found] == [(text, text)]


@fuzz
@given(record_id=nasty_text.filter(bool))
def test_any_id_round_trips(collection: None, record_id: str) -> None:
    """Any non-empty text works as an id, and get() finds exactly that record."""
    owner = unique()
    make(record_id, user_id=owner).save()
    assert Memory.query().get(record_id).user_id == owner
    Memory.query().get(record_id).delete()


def test_an_empty_id_is_rejected() -> None:
    with pytest.raises(caucel.ValidationError, match="at least 1 character"):
        make("")


@fuzz
@given(number=whole_numbers)
# Fixed inputs run every time, on top of the random ones (regression tests for found bugs).
@example(number=2**63)  # found by fuzzing: a server stored it but couldn't read it back
@example(number=-(2**63) - 1)  # just below the smallest allowed number
@example(number=INT_MAX)  # the largest allowed number must still work
@example(number=INT_MIN)  # the smallest allowed number must still work
def test_whole_numbers_are_stored_exactly_or_rejected(collection: None, number: int) -> None:
    """Inside the 64-bit range: stored and loaded exactly. Outside: a clear error, nothing saved."""
    if INT_MIN <= number <= INT_MAX:
        memory = make(unique(), importance=number).save()
        assert Memory.query().get(memory.id).importance == number
        assert memory.id in [m.id for m in Memory.query().where(Memory.importance == number)]
        memory.delete()
    else:
        with pytest.raises(caucel.ValidationError, match="too big"):
            make(unique(), importance=number)
        with pytest.raises(ValueError, match="too big"):
            Memory.importance == number  # noqa: B015


@fuzz
@given(number=any_floats)
@example(number=math.inf)
@example(number=-math.inf)
@example(number=math.nan)
def test_decimal_numbers_are_stored_exactly_or_rejected(collection: None, number: float) -> None:
    """Real numbers come back equal. NaN and infinity are rejected before reaching a database.

    "Equal" allows a change in the 16th-17th significant digit: a Qdrant server alters the last
    digit of about 1 in 10 full-precision decimals (found by this test). In-process Qdrant doesn't.
    """
    if math.isfinite(number):
        memory = make(unique(), confidence=number).save()
        loaded = Memory.query().get(memory.id).confidence
        assert math.isclose(loaded, number, rel_tol=1e-15, abs_tol=1e-307)
        memory.delete()
    else:
        with pytest.raises(caucel.ValidationError, match="isn't a real number"):
            make(unique(), confidence=number)
        with pytest.raises(ValueError, match="isn't a real number"):
            Memory.confidence < number  # noqa: B015


@fuzz
@given(vector=st.lists(any_floats, min_size=3, max_size=3))
@example(vector=[math.inf, 0.0, 0.0])  # found by fuzzing: in-process Qdrant saved it
@example(vector=[0.0, -math.inf, 0.0])
@example(vector=[0.0, 0.0, math.nan])
def test_vectors_with_nan_or_infinity_never_reach_the_database(
    collection: None, vector: list[float]
) -> None:
    if all(math.isfinite(n) for n in vector):
        make(unique(), embedding=vector)  # accepted
        Memory.search(vector=vector)
    else:
        with pytest.raises(caucel.ValidationError, match="isn't a real number"):
            make(unique(), embedding=vector)
        with pytest.raises(ValueError, match="isn't a real number"):
            Memory.search(vector=vector)


@fuzz
@given(values=st.lists(nasty_text, max_size=5))
def test_in_finds_exactly_the_matching_records(collection: None, values: list[str]) -> None:
    owner = unique()
    for value in set(values):
        make(unique(), user_id=owner, kind=value).save()
    found = Memory.query().where((Memory.user_id == owner) & Memory.kind.in_(values)).all()
    assert sorted(m.kind for m in found) == sorted(set(values))


@fuzz
@given(name=st.text())
def test_any_unknown_field_name_is_an_error(name: str) -> None:
    """Filters can only use real fields: a typo or an injected name never reaches a database."""
    if name in Memory.model_fields or name.startswith("_") or hasattr(VectorModel, name):
        return
    with pytest.raises(AttributeError, match="has no field"):
        getattr(Memory, name)


@fuzz
@given(name=st.text(min_size=1).filter(str.isidentifier))
def test_any_unknown_connect_option_is_an_error(name: str) -> None:
    from caucel.adapters.qdrant import _OPTIONS

    if name in _OPTIONS or name in ("backend", "name", "api_key"):
        return
    options: dict[str, Any] = {name: 1}
    with pytest.raises(TypeError, match="Unknown Qdrant option"):
        caucel.connect(":memory:", **options)
