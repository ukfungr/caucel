"""Phase 0: use a vector database by hand, without caucel, to see what the library should fix.

Run:  python scripts/phase0_explore.py

It loads 5 users' past messages into one Qdrant collection and searches it three ways:
  1. with the user filter       -> only that user's memories
  2. with the filter forgotten  -> other people's memories leak in
  3. with a typo in the filter  -> nothing found, and no error
"""

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from caucel_bench.longmemeval import load_questions

COLLECTION = "memories"
LIMIT = 5

questions = load_questions(5)
memories = [memory for question in questions for memory in question.memories]

# 1. Turn every text into a vector: 384 numbers that capture its meaning.
print(f"Embedding {len(memories)} memories from {len(questions)} users...")
embedder = SentenceTransformer("all-MiniLM-L6-v2")
vectors = embedder.encode([m.content for m in memories], show_progress_bar=True)

# 2. Create a collection (like a table). The vector size must match the embedding model.
client = QdrantClient(":memory:")
client.create_collection(
    COLLECTION,
    vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
)

# 3. Store each memory as a point: id + vector + payload (the normal fields).
client.upsert(
    COLLECTION,
    points=[
        models.PointStruct(
            id=i,
            vector=vector.tolist(),
            payload={
                "user_id": memory.user_id,
                "session_id": memory.session_id,
                "created_at": memory.created_at.isoformat(),
                "content": memory.content,
            },
        )
        for i, (memory, vector) in enumerate(zip(memories, vectors, strict=True))
    ],
)


def search(text: str, query_filter: models.Filter | None) -> list[models.ScoredPoint]:
    vector = embedder.encode(text).tolist()
    return client.query_points(
        COLLECTION, query=vector, query_filter=query_filter, limit=LIMIT
    ).points


def equals(key: str, value: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key=key, match=models.MatchValue(value=value))]
    )


def show(title: str, hits: list[models.ScoredPoint], user_id: str) -> None:
    print(f"\n  {title}")
    if not hits:
        print("    (no results, and no error)")
    for hit in hits:
        payload = hit.payload or {}
        owner = "own  " if payload["user_id"] == user_id else "LEAK!"
        print(f"    {owner} {hit.score:.2f}  {' '.join(payload['content'].split())[:90]}")


# 4. Search as each user.
leaked = 0
for question in questions:
    user_id = question.user_id
    print(f"\n=== {user_id} asks: {question.text}  (answer: {question.answer})")
    unfiltered = search(question.text, None)
    leaked += sum((hit.payload or {})["user_id"] != user_id for hit in unfiltered)
    show("1. With the user filter:", search(question.text, equals("user_id", user_id)), user_id)
    show("2. Filter forgotten:", unfiltered, user_id)
    show(
        "3. Typo in the filter (usr_id):", search(question.text, equals("usr_id", user_id)), user_id
    )

print(
    f"\nWithout the filter, {leaked} of {LIMIT * len(questions)} results belonged to someone else."
)
