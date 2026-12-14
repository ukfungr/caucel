import pytest
from conftest import Memory

from caucel import ValidationError
from caucel.expressions import And, Eq, Gte, In, Lte, Not, Or


def test_comparisons_build_a_tree() -> None:
    assert (Memory.importance >= 3) == Gte("importance", 3)
    assert (Memory.kind != "fact") == Not(Eq("kind", "fact"))
    assert Memory.importance.between(2, 4) == And(Gte("importance", 2), Lte("importance", 4))
    assert Memory.kind.in_(["fact", "event"]) == In("kind", ("fact", "event"))
    combined = (Memory.kind == "fact") | ~(Memory.importance >= 3)
    assert combined == Or(Eq("kind", "fact"), Not(Gte("importance", 3)))


def test_python_and_or_not_are_rejected() -> None:
    with pytest.raises(TypeError, match="Use &"):
        (Memory.kind == "fact") and (Memory.importance >= 3)  # noqa: B018
    with pytest.raises(TypeError, match="Use &"):
        1 < Memory.importance < 5  # noqa: B015


def test_wrong_values_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Memory.importance == "high"  # noqa: B015
    with pytest.raises(TypeError, match="is_null"):
        Memory.source == None  # noqa: B015, E711
    with pytest.raises(TypeError, match="list of values"):
        Memory.kind.in_("fact")


def test_where_rejects_a_comparison_made_on_an_object() -> None:
    with pytest.raises(TypeError, match="Use the class"):
        Memory.query().where(True)
