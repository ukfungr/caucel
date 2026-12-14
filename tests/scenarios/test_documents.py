"""Scenario: documents for RAG ("chat with your files").

A company splits its files into small pieces ("chunks"), saves them, and when someone asks a
question it finds the most relevant chunks and gives them to an LLM to write the answer. Unlike
chat memory, this means many chunks from the same file, kept in reading order, and replacing a
whole file when it changes.

Vector meaning, one number per idea: [holidays, salary, notice period]
"""

import random
from collections.abc import Callable

import pytest

from caucel import Attr, Field, Vector, VectorModel


class DocChunk(VectorModel, collection="caucel_test_doc_chunks"):
    file: Attr[str] = Field(index=True)
    page: Attr[int]
    chunk: Attr[int] = Field(index=True)  # position in the file: 0, 1, 2...
    text: Attr[str]
    embedding: list[float] = Vector(3)


def piece(file: str, chunk: int, text: str, embedding: list[float], page: int = 1) -> DocChunk:
    # The id is "file#chunk", so saving the same file again replaces its chunks instead of
    # adding copies.
    return DocChunk(
        id=f"{file}#{chunk}", file=file, page=page, chunk=chunk, text=text, embedding=embedding
    )


HOW_MANY_HOLIDAYS = [1.0, 0.0, 0.0]


@pytest.fixture
def documents(fresh: Callable[[type[VectorModel]], None]) -> None:
    fresh(DocChunk)
    DocChunk.save_many(
        [
            piece("contract.pdf", 0, "This contract starts on 1 March.", [0.1, 0.1, 0.1]),
            piece("contract.pdf", 1, "You get 25 days of paid holiday a year.", [0.95, 0.1, 0.0]),
            piece("contract.pdf", 2, "Your salary is paid monthly.", [0.0, 1.0, 0.0], page=2),
            piece("contract.pdf", 3, "Either side can end it with 1 month notice.",
                  [0.0, 0.0, 1.0], page=2),
            piece("handbook.pdf", 0, "Book holidays two weeks in advance.", [0.9, 0.0, 0.2]),
            piece("handbook.pdf", 1, "Expenses are paid with your salary.", [0.0, 0.8, 0.0]),
        ]
    )  # fmt: skip


def ids(chunks: object) -> list[str]:
    return [chunk.id for chunk in chunks]  # type: ignore[attr-defined]


@pytest.mark.usefixtures("documents")
class TestAskingQuestions:
    def test_finds_the_relevant_chunks_in_every_file(self) -> None:
        top = DocChunk.search(vector=HOW_MANY_HOLIDAYS).limit(2)
        assert ids(top) == ["contract.pdf#1", "handbook.pdf#0"]

    def test_asks_one_file_only(self) -> None:
        """'What does my contract say about holidays?'"""
        top = DocChunk.search(vector=HOW_MANY_HOLIDAYS).where(DocChunk.file == "contract.pdf")
        assert ids(top.limit(1)) == ["contract.pdf#1"]

    def test_fetches_the_chunks_around_a_match(self) -> None:
        """A common RAG trick: give the LLM the chunk before and after, for context."""
        match = DocChunk.search(vector=HOW_MANY_HOLIDAYS).first()
        assert match is not None
        around = (
            DocChunk.query()
            .where((DocChunk.file == match.file) & DocChunk.chunk.between(match.chunk - 1,
                                                                          match.chunk + 1))
            .order_by(DocChunk.chunk)
        )  # fmt: skip
        assert [c.text for c in around] == [
            "This contract starts on 1 March.",
            "You get 25 days of paid holiday a year.",
            "Your salary is paid monthly.",
        ]


@pytest.mark.usefixtures("documents")
class TestKeepingFilesUpToDate:
    def test_saving_a_file_again_does_not_duplicate_it(self) -> None:
        piece("handbook.pdf", 0, "Book holidays one week in advance.", [0.9, 0, 0.2]).save()
        assert DocChunk.query().count() == 6
        assert DocChunk.query().get("handbook.pdf#0").text == "Book holidays one week in advance."

    def test_replacing_a_file_that_got_shorter(self) -> None:
        """The new contract has 2 chunks instead of 4: delete the old ones, then save."""
        assert DocChunk.delete().where(DocChunk.file == "contract.pdf").run() == 4
        DocChunk.save_many(
            [
                piece("contract.pdf", 0, "This contract starts on 1 April.", [0.1, 0.1, 0.1]),
                piece("contract.pdf", 1, "You get 28 days of paid holiday.", [0.95, 0.1, 0.0]),
            ]
        )
        assert DocChunk.query().where(DocChunk.file == "contract.pdf").count() == 2
        assert DocChunk.query().where(DocChunk.file == "handbook.pdf").count() == 2


def test_a_long_file_reads_back_in_order(fresh: Callable[[type[VectorModel]], None]) -> None:
    """300 chunks saved in random order come back in reading order, across several pages."""
    fresh(DocChunk)
    chunks = [
        piece("manual.pdf", n, f"Part {n}", [1.0, n / 300, 0.0], page=n // 10 + 1)
        for n in range(300)
    ]
    random.Random(1).shuffle(chunks)
    assert DocChunk.save_many(chunks) == 300

    in_order = DocChunk.query().where(DocChunk.file == "manual.pdf").order_by(DocChunk.chunk)
    assert [c.chunk for c in in_order] == list(range(300))
    page_3 = in_order.offset(20).limit(10)
    assert {c.page for c in page_3} == {3}
