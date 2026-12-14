import pytest
from conftest import Memory, make

from caucel import Attr, Field, ValidationError, Vector, VectorModel


def test_class_attributes_are_fields_and_object_attributes_are_values() -> None:
    assert repr(Memory.kind) == "FieldRef('kind')"
    assert repr(Memory.id) == "FieldRef('id')"
    assert make("a").kind == "fact"


def test_unknown_field_is_an_error() -> None:
    with pytest.raises(AttributeError, match="no field 'usr_id'"):
        Memory.usr_id  # type: ignore[attr-defined]  # noqa: B018  (the typo is the point)


def test_objects_are_validated_on_creation_and_assignment() -> None:
    with pytest.raises(ValidationError):
        make("a", embedding=[1.0, 2.0])
    memory = make("a")
    with pytest.raises(ValidationError):
        memory.importance = "high"  # type: ignore[assignment]  # on purpose


def test_schema_comes_from_the_class() -> None:
    class AgentNote(VectorModel, distance="dot"):
        text: str
        embedding: list[float] = Vector(384)

    schema = AgentNote.__caucel_schema__
    assert (schema.collection, schema.dimensions, schema.distance) == ("agent_note", 384, "dot")
    assert Memory.__caucel_schema__.indexes == {
        "user_id": "str",
        "kind": "str",
        "created_at": "datetime",
        "importance": "int",
    }


def test_subclasses_keep_parent_fields() -> None:
    class Detailed(Memory):
        detail: str = ""

    assert Detailed.model_fields["id"].default_factory is not None
    assert Detailed.model_fields["kind"].is_required()
    assert Detailed.collection_name == "detailed"


def test_exactly_one_vector_is_required() -> None:
    with pytest.raises(TypeError, match="exactly one vector field"):

        class NoVector(VectorModel):
            text: str

    with pytest.raises(TypeError, match="exactly one vector field"):

        class TwoVectors(VectorModel):
            a: list[float] = Vector(3)
            b: list[float] = Vector(3)


@pytest.mark.filterwarnings("ignore:Field name")
def test_names_used_by_caucel_are_rejected() -> None:
    with pytest.raises(TypeError, match="this name is used by caucel"):

        class Bad(VectorModel):
            query: str  # type: ignore[assignment]  # on purpose: a name caucel uses
            embedding: list[float] = Vector(3)


def test_plain_fields_and_attr_fields_behave_the_same() -> None:
    """Attr[...] only helps type checkers. With or without it, filters work the same way."""

    class Plain(VectorModel):
        price: float = 1.0
        embedding: list[float] = Vector(3)

    class Typed(VectorModel):
        price: Attr[float] = Field(default=1.0)
        embedding: list[float] = Vector(3)

    assert Plain.model_fields["price"].annotation is Typed.model_fields["price"].annotation is float
    assert repr(Plain.price.between(1, 2)) == repr(Typed.price.between(1, 2))  # type: ignore[attr-defined]  # plain field
    assert Plain(embedding=[1, 2, 3]).price == Typed(embedding=[1, 2, 3]).price == 1.0


def test_vectors_must_be_declared_clearly() -> None:
    with pytest.raises(TypeError, match="declared as list\\[float\\]"):

        class WrongType(VectorModel):
            embedding: list[str] = Vector(3)

    with pytest.raises(TypeError, match="whole number of dimensions"):
        Vector(0)


def test_default_factory_gives_each_object_its_own_value() -> None:
    first, second = make("a"), make("b")
    first.tags.append("food")
    assert second.tags == []
