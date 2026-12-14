"""Scenario: "find photos like this one" in a photo library.

An image embedding model turns each photo into a vector, and similar photos get similar vectors.
Unlike chat memory, the vectors are bigger (512 numbers, as with CLIP-style image models), the
search starts from an existing photo instead of a sentence, and similarity is measured with
"dot" instead of the default "cosine".

Cosine only looks at the direction of two vectors, so its score is at most 1. Dot also counts their
length, so scores can go above 1.

Vector meaning: number 0 is "beach", number 1 is "mountains", number 2 is "cat"; the other 509
numbers are 0.
"""

from collections.abc import Callable
from datetime import datetime

import pytest

import caucel
from caucel import Attr, Field, Vector, VectorModel

SIZE = 512


class Photo(VectorModel, collection="caucel_test_photos", distance="dot"):
    album: Attr[str] = Field(index=True)
    taken_at: Attr[datetime] = Field(index=True)
    favorite: Attr[bool] = Field(default=False)
    embedding: list[float] = Vector(512)


def looks_like(beach: float = 0.0, mountains: float = 0.0, cat: float = 0.0) -> list[float]:
    return [beach, mountains, cat] + [0.0] * (SIZE - 3)


@pytest.fixture
def library(fresh: Callable[[type[VectorModel]], None]) -> None:
    fresh(Photo)
    Photo.save_many(
        [
            Photo(id="beach-1", album="summer", taken_at=datetime(2025, 7, 2),
                  embedding=looks_like(beach=1.0)),
            Photo(id="beach-2", album="summer", taken_at=datetime(2025, 7, 3), favorite=True,
                  embedding=looks_like(beach=0.9, mountains=0.1)),
            Photo(id="alps", album="summer", taken_at=datetime(2025, 8, 15),
                  embedding=looks_like(mountains=1.0)),
            Photo(id="miso", album="home", taken_at=datetime(2026, 1, 10),
                  embedding=looks_like(cat=1.0)),
        ]
    )  # fmt: skip


def ids(photos: object) -> list[str]:
    return [photo.id for photo in photos]  # type: ignore[attr-defined]


pytestmark = pytest.mark.usefixtures("library")


def test_more_like_this_photo() -> None:
    """Start from a saved photo, skip the photo itself, and show the closest ones."""
    photo = Photo.query().get("beach-1")
    similar = Photo.search(vector=photo.embedding).where(Photo.id != photo.id).with_scores()
    (closest, score), *others = similar
    assert closest.id == "beach-2"
    assert score == pytest.approx(0.9)
    assert {p.id for p, _ in others} == {"alps", "miso"}  # both score 0, so either order


def test_dot_scores_grow_with_vector_length() -> None:
    (best, score), *_ = Photo.search(vector=looks_like(beach=2.0)).with_scores()
    assert best.id == "beach-1"
    assert score == pytest.approx(2.0)


def test_vectors_must_have_512_numbers() -> None:
    with pytest.raises(ValueError, match="512"):
        Photo.search(vector=[1.0, 0.0, 0.0])
    with pytest.raises(caucel.ValidationError):
        Photo(album="home", taken_at=datetime(2026, 1, 1), embedding=[1.0] * 384)


def test_photos_from_a_trip_newest_first() -> None:
    trip = (
        Photo.query()
        .where(Photo.taken_at.between(datetime(2025, 7, 1), datetime(2025, 7, 31)))
        .order_by(Photo.taken_at, descending=True)
    )
    assert ids(trip) == ["beach-2", "beach-1"]


def test_similar_photos_within_an_album() -> None:
    near_beach = Photo.search(vector=looks_like(beach=1.0)).where(
        (Photo.album == "summer") & (Photo.favorite == True)  # noqa: E712
    )
    assert ids(near_beach) == ["beach-2"]
