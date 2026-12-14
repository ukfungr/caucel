"""Measure memory search quality on LongMemEval, using caucel.

Run:  python -m caucel_bench.run [number of questions, default 50]

Every question is a different user, all in one collection. Reports Recall@10 (how many of the
sessions holding the answer were found) and nDCG@10 (whether they were near the top). Fails if any
result belongs to another user, or (with the default 50 questions) if a score drops below the
baseline. CI runs it every Monday (.github/workflows/bench.yml).
"""

import sys
from datetime import datetime
from math import log2

import numpy as np
from sentence_transformers import SentenceTransformer  # pyright: ignore[reportMissingImports]

import caucel
from caucel import Attr, Field, Vector, VectorModel
from caucel_bench.longmemeval import DATA_FILE, Question, load_questions

TOP = 10
MODEL = "all-MiniLM-L6-v2"

# Scores measured in phase 1 with the default 50 questions. Later changes must not lower them.
BASELINE = {"recall": 0.923, "ndcg": 0.827}
# The embedding model can give very slightly different vectors on another CPU.
TOLERANCE = 0.005


class Memory(VectorModel, collection="longmemeval"):
    user_id: Attr[str] = Field(index=True)
    session_id: Attr[str]
    created_at: Attr[datetime]
    content: Attr[str]
    embedding: list[float] = Vector(384)


def embed_memories(question: Question, embedder: SentenceTransformer) -> np.ndarray:
    """Embed a user's memories once, then reuse the vectors saved on disk."""
    cache = DATA_FILE.parent / "vectors" / MODEL / f"{question.user_id}.npy"
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.save(cache, embedder.encode([memory.content for memory in question.memories]))
    vectors: np.ndarray = np.load(cache)
    return vectors


def score(results: list[Memory], answers: frozenset[str]) -> tuple[float, float]:
    """Recall and nDCG. Each session with the answer counts once, at its best position."""
    sessions = [memory.session_id for memory in results]
    ranks = [sessions.index(answer) for answer in answers if answer in sessions]
    best = sum(1 / log2(rank + 2) for rank in range(min(len(answers), TOP)))
    return len(ranks) / len(answers), sum(1 / log2(rank + 2) for rank in ranks) / best


def main(count: int) -> None:
    # Questions ending in _abs have no answer in the history, so there's nothing to find.
    questions = [q for q in load_questions(count) if not q.user_id.endswith("_abs")]
    embedder = SentenceTransformer(MODEL)
    with caucel.connect(":memory:"):
        Memory.create_collection()
        for question in questions:
            vectors = embed_memories(question, embedder)
            Memory.save_many(
                Memory(
                    user_id=memory.user_id,
                    session_id=memory.session_id,
                    created_at=memory.created_at,
                    content=memory.content,
                    embedding=vector.tolist(),
                )
                for memory, vector in zip(question.memories, vectors, strict=True)
            )
        print(f"Saved {Memory.query().count()} memories from {len(questions)} users")

        scores = []
        leaks = 0
        for question in questions:
            search = Memory.search(vector=embedder.encode(question.text).tolist())
            results = search.where(Memory.user_id == question.user_id).limit(TOP).all()
            leaks += sum(memory.user_id != question.user_id for memory in results)
            scores.append(score(results, question.answer_session_ids))

    recall, ndcg = np.mean(scores, axis=0)
    print(f"Recall@{TOP}: {recall:.3f}   nDCG@{TOP}: {ndcg:.3f}   Leaks: {leaks}")
    if leaks:
        sys.exit("FAILED: results from another user")
    if count == 50:
        for name, value in (("recall", recall), ("ndcg", ndcg)):
            if value < BASELINE[name] - TOLERANCE:
                sys.exit(f"FAILED: {name} {value:.3f} is below the baseline {BASELINE[name]:.3f}")
        print("Scores are at or above the baseline")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 50)
