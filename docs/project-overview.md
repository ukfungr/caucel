# Vector DB ORM Library: Project Overview

*Last updated: December 3, 2026*

A Python library that lets developers describe their data as Python classes, then save, search and evolve that data in any vector database, without learning each database's own API. The main use case it's designed around is **long-term memory for AI apps and agents**.

Every class, method and command mentioned here is described in detail, with examples, in the companion document **caucel API reference** (`claude/caucel-api-reference.md`).

**Contents**

1. Vector databases, explained simply
2. How data modeling works in a vector DB
3. The current vector databases and what they use
4. Competitors and where they stand
5. What we're building and why it's different
6. How the library is composed
7. Why Qdrant first
8. Why Python first
9. Extensibility and scalability
10. Phases
11. Testing strategy
12. Next steps
13. Sources

---

## 1. Vector databases, explained simply

### The problem they solve

A normal (SQL) database finds things by **matching words**: `WHERE content LIKE '%dinner%'`. If a user asks their AI assistant *"what should I cook tonight?"*, it won't find the memory **"Is vegetarian since 2024"**, because none of the words match, even though that's exactly what the assistant needs to know.

A vector database solves this:

1. Each piece of text goes through an **embedding model**, an AI model that turns text into a list of numbers (for example 384 of them): `[0.12, -0.83, 0.45, ...]`. That list is a **vector**.
2. The embedding model is trained so that **texts with similar meaning get similar numbers**. "What should I cook tonight?" and "is vegetarian" end up close together; "renewing my passport" ends up far away.
3. The vector DB stores the vectors and quickly answers: **"give me the 10 vectors closest to this one."**

### The example used in this document: memory for AI assistants and agents

Chat assistants and AI agents forget everything once a conversation ends. To feel personal, they need **long-term memory**: while talking with each user, the app saves short facts, and in later conversations it searches them by meaning and gives the relevant ones to the AI model.

```
Conversation 1 (March):   "I went vegetarian last year."         → saves: "Is vegetarian since 2024"
Conversation 2 (May):     "I'm allergic to peanuts, by the way."  → saves: "Allergic to peanuts"
Conversation 3 (today):   "What should I cook tonight?"
                          → searches memories by meaning → finds both facts
                          → suggests a vegetarian, peanut-free recipe
```

This is one of the main things developers build with vector databases today, and every app has its own idea of what a memory should hold (type, importance, expiry date, which agent saved it...). That's why a library where developers **define their own memory class** is useful.

### Two meanings of "model" (keep these apart)

| Term we use | What it is | Who provides it |
|---|---|---|
| **Class** (data class) | A Python class describing what one record looks like, e.g. `Memory` with `user_id`, `kind`, `content` | Written by the **user of our library**, based on their app. Our library provides the base class (`VectorModel`) |
| **Embedding model** | The AI that turns text into vectors, e.g. `all-MiniLM-L6-v2` | Downloaded (Hugging Face, via `sentence-transformers`) or called as an API (OpenAI, Cohere, etc.) |

### What the user does with our library

1. **Define a class once**, describing their data.
2. **Save data**: create objects and call `.save()`. The library validates the data, sends the text to the embedding model, and stores text + vector + fields in the database.
3. **Search data**: call `.search("some text").where(...)`. The library embeds the search text, builds the database query, runs it, and returns objects of the user's class.

In one line: **the user describes their data once, then saves and searches with plain Python, and the library handles the embedding and the database.**

### Before and after

User `user-42` asks the assistant *"what should I cook tonight?"*. The app must find this user's memories that are closest in meaning, and **only this user's**.

**Today, with the database's own client (Qdrant):**

```python
hits = client.query_points(
    collection_name="memories",
    query=embed("what should I cook tonight?"),       # embed by hand
    query_filter=models.Filter(must=[
        models.FieldCondition(key="usr_id", match=models.MatchValue(value="user-42")),
    ]),
    limit=5,
).points

for hit in hits:
    print(hit.payload["content"])                      # plain dict
```

Two things can go wrong, and nothing warns you:

- **A typo** (`"usr_id"`) returns zero memories. The assistant forgets the user is allergic to peanuts and might suggest a peanut dish.
- **A forgotten filter** (someone removes the `query_filter` line while refactoring) searches **everyone's** memories. User 42's assistant now uses another person's private facts. That's a privacy incident.

**With our library:**

```python
class Memory(VectorModel):
    user_id: str = IsolationKey()       # optional: marks the boundary between users
    kind: str                           # "preference", "fact", "event"
    created_at: datetime
    importance: int = 1
    content: str = Embedded(model="all-MiniLM-L6-v2")

results = (
    Memory.search("what should I cook tonight?")
    .within("user-42")
    .limit(5)
)

for m in results:
    print(m.content)
```

- A typo like `Memory.usr_id` fails immediately, and the editor underlines it before running.
- **Searching without `.within(...)` raises an error.** Because `user_id` is marked as an `IsolationKey`, the library refuses to search across users unless the developer explicitly asks for it with `.across_all()`. The privacy mistake above becomes impossible.
- Results are real `Memory` objects with autocomplete.

Behind the scenes the library translates the query into the database's filter format, runs it, and converts the results back into objects. **That translation layer is the core of the library.**

---

## 2. How data modeling works in a vector DB

### Anatomy of a record

Every vector DB stores records with three parts (Qdrant calls them "points"):

```
id:       "mem_8f2c"
vector:   [0.12, -0.83, 0.45, ...]          ← the meaning of the memory text
payload:  { "user_id": "user-42",           ← normal named fields, like SQL columns
            "kind": "preference",
            "content": "Is vegetarian since 2024",
            "created_at": "2026-03-14T18:22:00Z",
            "importance": 3,
            "source_session": "sess_1093" }
```

The extra fields are **always name → value pairs** in every vector DB. What changes between databases is how strict they are (see section 3). The payload:

- can be empty, or have one field, or many;
- can't be bare text with no field name: free text goes inside a field such as `"content"`;
- in loose databases, can differ from record to record.

Two practical rules:

1. **Anything you want to filter on must be its own field.** You can't keep users apart if the user ID only appears inside the text.
2. **If you want to read the text back, store it in a field.** A vector can't be turned back into the original words, so the memory text must be stored to give it to the AI model.

### What to turn into a vector, and what not to

Only text that **describes something** is worth turning into a vector, because "similar meaning" only makes sense for descriptions. IDs, categories, dates and numbers are **labels**: you want an exact match or a range, not a "similar" one.

| Value | Turn into a vector? | Why |
|---|---|---|
| "Is vegetarian since 2024" (memory text) | **Yes** | It describes something about the user; related questions should find it |
| `user-42` (user ID) | No, keep as a field | A "similar" ID like `user-43` is a different person. This one must match exactly |
| `preference` (kind) | No, keep as a field | A category to filter on ("only preferences") |
| `2026-03-14` (created at) | No, keep as a field | Filtered by range ("last 30 days") or used to prefer newer facts |
| `3` (importance) | No, keep as a field | A number to filter or sort on |
| `sess_1093` (source conversation) | No, keep as a field | Links back to the conversation the fact came from |

### Where the data lives

In a memory system, the vector DB is often **the main home** of the memories: they're created by the app while chatting, not copied from another database. The full chat transcripts usually live elsewhere (a normal app database), and each memory keeps a `source_session` field pointing back to the conversation it came from.

**Could it all be SQL?** Yes: **pgvector** adds a vector column to Postgres, so memories, user IDs and vectors can sit in one table. Many teams start that way. Dedicated vector DBs like Qdrant mostly win at large scale or when filtered search must be very fast. A goal of this library is that the developer's code is the same either way, and moving between them is a migration, not a rewrite.

### How it differs from SQL modeling

| Topic | SQL | Vector DB |
|---|---|---|
| One record is... | One real-life object (one user, one conversation) | One **searchable piece of meaning**: usually one short fact. Storing whole conversations as single records works badly, because a long conversation mixes many topics into one blurry vector. Splitting content into smaller pieces is called **chunking** |
| Which fields matter | All of them, equally | You choose which text gets **embedded** (has meaning) and which fields stay as plain values for **filtering** |
| Relations | Foreign keys and joins (`memories.user_id → users.id`) | **No joins.** Each memory carries its own `user_id` and any other value it needs to be filtered on |
| Schema | Strict, enforced | Usually loose for fields, but **strict for the vector**: every vector in a collection has the same size and comes from the same embedding model |

### Memories, modeled

| Real-life thing | How it's stored |
|---|---|
| One remembered fact | One record |
| The fact's text | Turned into the vector; also kept as a field to give to the AI model |
| User (or agent, or team) it belongs to | `user_id` field, marked as the isolation key; every search must say whose memories it's looking at |
| Kind, importance, created date, expiry date | Plain fields, to filter, sort and clean up old memories |
| Source conversation | Field linking back to the full transcript |

---

## 3. The current vector databases and what they use

All of them share the core idea (id + vector + name→value fields). The differences are in strictness, where text goes, and what extras they offer.

| Database | Type / license | Name for extra fields | Schema strictness | Built-in embedding | Free way to use it |
|---|---|---|---|---|---|
| **Qdrant** | Open source (Apache 2.0), Rust | payload | Loose: any fields, nested objects allowed | Yes on Qdrant Cloud (Cloud Inference, free models on the free tier) | Local mode (no server), Docker, or free cloud cluster (1 GB RAM, 0.5 vCPU, 4 GB disk, no card) |
| **Pinecone** | Managed service (closed source) | metadata | Loose but limited: flat JSON only, values must be string, number, boolean or list of strings, no nulls, 40 KB per record | Yes (integrated embedding with hosted models) | Free starter tier |
| **Weaviate** | Open source, also managed | properties | Middle: has a typed schema, but auto-schema can infer it from data (recommended off in production) | Yes (vectorizer modules) | Docker, or a permanent free cloud tier |
| **Milvus / Zilliz Cloud** | Open source (Milvus), managed (Zilliz) | fields | Strict like SQL: declare fields and types up front. Optional "dynamic field" stores undeclared fields in a hidden JSON field called `$meta` | Zilliz offers an embedding pipeline | Docker, or Zilliz free tier |
| **Chroma** | Open source, embedded or server | `documents` + `metadatas` | Text has its own unnamed slot (`documents`); other fields go in `metadatas` | Yes: defaults to `all-MiniLM-L6-v2` if you give only text | `pip install`, runs in-process |
| **pgvector** | Postgres extension | regular columns | Fully strict: it's a SQL table with a vector column | No | Docker Postgres, or free tiers on Supabase / Neon |
| **LanceDB** | Open source, embedded | columns | Strict typed schema (via Pydantic `LanceModel`) | Yes: fields marked as source/vector are embedded automatically on insert and query | `pip install`, runs in-process |

**Aliases** (a stable name that points to a collection and can be switched instantly) exist in Qdrant, Weaviate and Milvus/Zilliz. They're the key tool for zero-downtime migrations (section 10, phase 4).

**Why this matters for us:** the developer writes one `Memory` class, and each adapter translates it to what its database expects. For example, `content` goes in Chroma's `documents` slot but in Qdrant's payload; Milvus and pgvector need a real schema created first; Pinecone needs a warning if a memory is too long. Developers never learn these differences.

---

## 4. Competitors and where they stand

The space is more crowded than it first looked. Nobody combines everything, but several projects cover pieces. They fall into three groups.

### ORM-style libraries (models, querying)

These are the closest to what we're building.

| Project | Backends | Typed classes | Typed filters | Auto-embedding | Migrations | Status |
|---|---|---|---|---|---|---|
| **LanceDB (built in)** | LanceDB only | Yes (`LanceModel`, Pydantic) | No: filters are SQL text strings | Yes | Not checked | Active, part of the DB itself |
| **qdrant-odmx** | Qdrant only | Yes (Pydantic) | Yes (Python filter DSL) | Not mentioned | Schema sync (diff → plan → sync), no versioned migrations | Active: v0.3.10, July 2026. Has a "multitenant collection mode" |
| **Vectorm** | Qdrant only (pluggable design) | Yes (`Document` class) | Yes | Not mentioned | "Declarative migrations" claimed | Early: v0.1.2, October 2025 |
| **CrossVector** | AstraDB, Chroma, Milvus, pgvector | Generic `VectorDocument` (Pydantic) | Yes (`Q` objects with `&`, `\|`, `~`) | Yes (OpenAI, Gemini) | On roadmap only | v1.0.1, December 2025; PyPI says Beta |
| **Embex** | LanceDB, Qdrant, Pinecone, Milvus (+ Chroma) | No schema classes | No: plain dict filters | No | Copies data between providers | v0.1.21, March 2026 |
| **vectordb-orm** | Milvus, Pinecone | Yes | Yes | — | No | Inactive: v0.2.1, April 2023, "work in progress" |
| **Affine** | Qdrant, Weaviate, Pinecone, local | Dataclass-like | High-level query syntax | — | — | Not verified |
| **s3vectorm** | AWS S3 Vectors only | Yes (Pydantic) | — | — | — | Niche |
| **LangChain / LlamaIndex vector stores** | Dozens | No: built around generic "documents" | Dict filters | Yes | No | Very popular, but not an ORM |

### Migration tools

| Project | What it does | Limits |
|---|---|---|
| **revector** | "Alembic for vector collections": versioned YAML migrations (create/delete collections and vectors, payload indexes, alias switch), up/down commands, and a shell-command escape hatch for re-embedding | Rust binary, Qdrant only, doesn't know about your Python classes. Active: v0.6.1, November 2026 |
| **vectormigrate** | Python tooling for changing embedding models safely: migration plans, dual-write, backfill, alias swap, rollback, quality metrics (Recall@k, nDCG@k), and math adapters to query old vectors with a new model | Embedding-model changes only; no ORM or query layer. Backends: OpenSearch, Weaviate, Qdrant, pgvector. v1.0.1, March 2026 |
| **Qdrant Migration Tool** | Copies data from Pinecone, Weaviate, Milvus, Chroma, pgvector, Elasticsearch and others **into Qdrant**, resumable | One direction only (into Qdrant); data copy, not schema evolution |

### Memory frameworks (one level above us)

These are complete memory products. They aren't direct competitors, but developers will compare against them, so the difference must be clear.

| Project | What it does | How it relates to us |
|---|---|---|
| **Mem0** (open source, Apache 2.0, also a hosted platform) | Uses an LLM to pull facts out of conversations, then decides whether to add, merge or delete memories. Stores them in a vector DB with fields like `user_id`, `agent_id`, `run_id` and timestamps. Supports many vector DBs (Qdrant, Chroma, pgvector and others) | It decides **what** to remember, with **its own fixed memory format**. Our library is for developers who want **their own memory class** (their own fields and rules), or who build tools like Mem0 and need a solid storage layer underneath |
| **Letta** | Agent framework with built-in memory; stores it in Postgres with pgvector | Same: a full framework, with its own memory design |
| **Zep** | Memory service that also builds a knowledge graph (Neo4j) | Different storage approach (graph + vectors) |

### What this tells us

- **Typed models on one database:** already done (qdrant-odmx, Vectorm, LanceDB).
- **Typed models on several databases:** partly done (CrossVector), but without migrations.
- **Migrations:** done as standalone tools (revector, vectormigrate), but separated from the code that defines the data.
- **Memory:** solved as complete products with fixed formats (Mem0, Letta, Zep), not as a building block for custom designs.
- **Nobody joins typed classes, enforced data isolation, multiple databases and class-driven migrations together.**

---

## 5. What we're building and why it's different

**One Python library where your class is the single source of truth: it defines the data, keeps each user's data separate, drives saving and searching on any supported vector DB, and generates migrations when the class changes.**

Two features make it stand out:

**1. Data isolation built into the class (optional).** Marking a field as `IsolationKey()` makes every search, update and delete say whose data it touches, with `.within("user-42")`. Forgetting it is an error, not a data leak. Searching across everyone is still possible, but only on purpose, with `.across_all()`. Deleting everything about one user (a common privacy request: "forget me") is one line: `Memory.delete().within("user-42").run()`.

**It's optional.** A class without an `IsolationKey()` behaves like any normal class, with no extra rules. That fits apps where nothing is private between users: a single-user personal assistant, an internal tool everyone in a company may see, or shared public documentation. The isolation key can be any boundary, not only users: an agent, a team, a project or a customer organization. (Databases often call this "multi-tenancy"; the docs will use that word too, so people searching for it find the feature.)

**Isolation boundary vs. region or zone.** These are easy to confuse, but they solve different problems:

| | Isolation boundary (user, agent, customer org) | Region / zone |
|---|---|---|
| Purpose | Privacy: who is allowed to see the data | Placement: where the data physically lives (latency, data-residency rules like "EU data stays in the EU", surviving outages) |
| Usually handled by | A field in each record, filtered on every query | Separate database clusters or deployments per region; the app in `eu-central` connects to the EU database |
| Crossing it by mistake | Data leak | Usually harmless (maybe slower, or against residency rules) |
| In this library | `IsolationKey()`, enforced | A normal field you filter on, or a different connection per region |

**2. Migrations generated from the class.** Like Django's `makemigrations`, the library compares the current class with the last saved version and writes the migration. This happens constantly in AI apps: teams switch embedding models when better or cheaper ones come out, and add fields as the app grows. Example: the app adds automatic expiry for old memories and switches to a better embedding model.

```python
# Before
class Memory(VectorModel):
    user_id: str = IsolationKey()
    kind: str
    created_at: datetime
    content: str = Embedded(model="all-MiniLM-L6-v2")       # 384 dimensions

# After
class Memory(VectorModel):
    user_id: str = IsolationKey()
    kind: str
    created_at: datetime
    expires_at: datetime | None = ExpiresAt(default=None)
    content: str = Embedded(model="bge-base-en-v1.5")        # 768 dimensions
```

```
$ caucel makemigrations
Created migrations/0002_auto.py:
  - AddField("expires_at", default=None)
  - ChangeEmbedding(field="content", model="bge-base-en-v1.5")   # requires re-embedding

$ caucel migrate
```

Users keep chatting the whole time: the library builds the new version next to the old one and switches over only when it's ready.

revector and vectormigrate make you describe migrations by hand, separately from your code. Here they come from the class itself, and they work across backends.

**Name:** `caucel` is a placeholder used in this document.

---

## 6. How the library is composed

```
 User code:     class Memory(VectorModel) ... .save() ... .search().within().where()
                                        │
 ┌──────────────────────────────────────┼─────────────────────────────────────┐
 │ 1. Models       VectorModel base class, fields, Vector type, Embedded(...), │
 │                 IsolationKey()                                               │
 │ 2. Query        expression tree (AST) + query builder                        │
 │                 (.search/.where/.within/.limit) + isolation check            │
 │ 3. Embedding    provider interface: sentence-transformers, OpenAI, fake      │
 │ 4. Engine       connection config, picks the backend, batching, sync/async   │
 │ 5. Adapters     one per DB: create collection, upsert, search, delete,       │
 │                 scroll, aliases + a compiler from the AST to that DB's format │
 │ 6. Migrations   (later) class diff → migration files → runner + CLI          │
 └──────────────────────────────────────┼─────────────────────────────────────┘
                                        │
                     Qdrant / pgvector / Chroma / Pinecone / ...
```

**How each layer works:**

- **Models** build on Pydantic v2, so validation comes for free (`importance` must be a number, `created_at` must be a date). A metaclass or `__init_subclass__` hook turns each attribute into a field object, so `Memory.kind` (on the class) is something you can build filters with, while `memory.kind` (on an object) is a normal value like `"preference"`.
- **Query** uses operator overloading: `Memory.importance >= 3` doesn't return `True`/`False`, it returns a node like `Gte("importance", 3)`. `&` and `|` combine nodes into a tree. Before running, the query builder checks the isolation rule: if the class has an `IsolationKey` and neither `.within(...)` nor `.across_all()` was called, it raises an error. The tree knows nothing about any database.
- **Adapters** each include a small "compiler" that turns the tree into the database's own format (Qdrant `Filter`, a SQL `WHERE` for pgvector, a dict for Chroma). Adding a database means writing one adapter; nothing else changes. Adapters can also use each database's own multi-tenant features when they exist, for better speed.
- **Embedding providers** share one tiny interface: `embed(texts) -> vectors`, plus `name` and `dimensions`. The library records which embedding model built each collection, so it can refuse to mix models and can detect when a migration is needed.

Useful code to study: **SQLModel** (Pydantic + ORM together), **SQLAlchemy's expression system** (operator overloading into query trees), **Django migrations** (autogenerating migrations from model diffs), and the competitors above.

---

## 7. Why Qdrant first

Qdrant is only the **first adapter**, the database we develop and test against. Users of the library are never tied to it. We need one real database to design a good abstraction, and Qdrant is a good fit:

- **Free and easy at every level:** in-process local mode (`QdrantClient(":memory:")`, no server), Docker, and a free cloud cluster with no credit card.
- **Loosest payload:** any fields, nested objects, so the first mapping is simple.
- **Strong filtering:** combining vector search with filters (user, kind, date ranges) is the core of our query layer.
- **Aliases:** needed later for zero-downtime migrations.
- **Common for memory:** Mem0 lists it among its supported vector DBs, so developers building memory already know it.
- **Good Python client:** already uses Pydantic for its own request types.
- **Open source (Apache 2.0)**, with the same API whether local or in the cloud.

**Trade-off to remember:** because Qdrant is so loose, it won't stress-test the abstraction. The second adapter should be a **strict** one (pgvector) to prove the design handles declared schemas. pgvector is also what Letta uses for memory, so it's a natural second choice.

---

## 8. Why Python first

- **Job market:** Python shows up most in the postings reviewed, then JavaScript/TypeScript, then Go.
- **The AI ecosystem lives there:** embedding models (`sentence-transformers`), Pydantic, every vector DB's main client, agent frameworks, LangChain and LlamaIndex.
- **The language makes ORMs pleasant:** type hints, descriptors, metaclasses and operator overloading are exactly the tools this kind of library needs.
- **Competitors are in Python:** it's easy to compare, and to explain why ours is different.

**Later:** TypeScript is the most underserved language for this, and many AI chat apps are built in TypeScript (Next.js, Node.js). A port, or a TypeScript client generated from the same design, is a possible late phase. Go is better suited to a standalone migration CLI than to an ORM.

---

## 9. Extensibility and scalability

### Extensibility (adding things without touching the core)

- **Adapters as plugins:** each database is a separate package discovered through Python entry points (e.g. `pip install caucel[qdrant]`, `caucel[pgvector]`). Third parties can publish their own.
- **Capability flags:** each adapter declares what it supports (`nested_fields`, `aliases`, `hybrid_search`, `native_multitenancy`, `max_payload_bytes`...). When a user asks for something the backend can't do, the library raises a clear error instead of failing silently.
- **Embedding providers as plugins:** same pattern; includes a `FakeEmbedder` for tests.
- **Escape hatch:** users can always get the raw client for features the library doesn't wrap yet.

### Scalability (handling large data)

The library itself is a thin layer; real scale comes from the database. An assistant with a million users can easily hold hundreds of millions of memories, so the library's job is to not get in the way:

- **Batching** for saves and embeddings (embedding one memory at a time is the most common slowdown).
- **Connection pooling:** connect once at startup; the database's own client keeps a pool of connections that requests borrow and return. Pool size and timeouts are set in `connect()` and passed to that client, while the server's own limits (how many connections it accepts in total) are set on the database. Each database names these options differently; common names that every adapter translates (`pool_size`, `timeout`) are planned for phase 5. See `caucel.connect()` in the API reference.
- **Async API** next to the sync one, since chat backends are usually async (FastAPI and similar).
- **Isolation-aware storage:** filtering by user is the most common query in a memory app, so adapters should make it fast (payload indexes on the isolation field, or the database's own multi-tenant features).
- **Streaming** (scroll through records page by page) so migrations never load all memories into memory.
- **Resumable migrations:** save progress checkpoints so an interrupted re-embedding of millions of memories continues where it stopped.
- **Zero downtime:** migrations build a new collection and switch an alias, so assistants keep working during the migration.

---

## 10. Phases

| Phase | Goal | Done when... |
|---|---|---|
| **0. Learn** | Use a vector DB by hand, no library | You've loaded the chat histories of a few users from the test dataset (section 11) into Qdrant with the raw client and searched one user's memories |
| **1. Models + query (current)** | Define a class, create its collection, save objects, search with typed filters, get typed objects back. Qdrant adapter only. Embeddings passed in manually | The "with our library" example in section 1 works, minus auto-embedding and the isolation check |
| **2. Auto-embedding** | `Embedded(model=...)` fields embed on save and search; the collection records which embedding model it uses | Developers never call an embedding model themselves; mixing models raises an error |
| **3. Data isolation + memory lifecycle** | `IsolationKey()`: every search, update and delete must say `.within(...)` or `.across_all()`. Delete everything for one user ("forget me"). Expiry: memories past their `ExpiresAt()` date are excluded from searches and can be purged | A search without `.within()` raises an error; searching user A never returns user B's data; "forget me" leaves zero records for that user |
| **4. Migrations** | Version the class, generate migrations from class changes (`makemigrations`), apply with zero downtime via new collection + alias swap, support rollback | Changing the embedding model migrates all memories while searches keep working, and `downgrade` restores the old version |
| **5. Second backend** | pgvector adapter (strict schema), then cross-database migration (Qdrant → pgvector and back) | The same test suite passes on both backends |
| **6. Grow** | More adapters (Chroma, Pinecone, Weaviate), hybrid search (meaning + keywords, useful for names and codes), docs site, PyPI release, examples showing how to plug the library into agent frameworks; consider TypeScript | Public release |

### How phase 1 works, step by step

1. **Developer defines a class** inheriting from `VectorModel`, with normal fields and one `Vector` field.
2. **`Memory.create_collection()`** asks the adapter to create a collection named after the class, with the vector size and distance metric from the class.
3. **`Memory(user_id="user-42", kind="preference", content="Is vegetarian since 2024", vector=[...]).save()`**: Pydantic validates the object, the adapter turns it into the DB's record format (id + vector + payload), and stores it.
4. **`Memory.search(vector=[...]).where(Memory.user_id == "user-42").limit(5)`**: the query builder collects everything into a tree, the adapter's compiler translates the tree into a Qdrant query, Qdrant returns matching records, and the adapter converts each one back into a `Memory` object.

---

## 11. Testing strategy

### The test dataset: LongMemEval (real memory benchmark)

Instead of inventing memories, the tests use **LongMemEval**, a public benchmark for long-term memory in chat assistants, published at ICLR 2025 (UCLA and Tencent AI Lab):

- **500 questions**, each asked after a long history of past chat sessions between a user and an assistant.
- **The answers are hidden somewhere in that history**, and each question lists **which sessions contain the evidence** (`answer_session_ids`). That's exactly what's needed to check whether a memory search finds the right things.
- It tests five memory skills: pulling out facts, combining facts from several sessions, reasoning about time, handling updated facts (the user changed their mind), and knowing when there's no answer.
- **Versions:** the small one (LongMemEval_S) has about 40 sessions (~115,000 tokens) per question; a medium one has about 500 sessions per question. We use the small one.
- **License:** the authors state the release uses an MIT license (built from Apache-2.0 and MIT source data). Confirm in the repository before shipping any data in this project's repo.

**Why it fits this library especially well:** each question's chat history can be treated as **a different user**. Loading all 500 histories into one collection, each with its own `user_id`, gives a realistic multi-user memory store, and lets us test data isolation on real data.

**Second dataset (optional):** LoCoMo (Snap Research, ACL 2024) has 10 very long conversations with 1,986 questions. Check its license before using it, since parts of it may be non-commercial.

### Fuzz and scenario tests

Besides the benchmark, the test suite includes **scenarios** (a shop, documents for RAG, a photo library) so the library is tested the way other kinds of apps use it, and **fuzz tests** (Hypothesis) that throw thousands of random and hostile inputs at the public API: any unicode text, SQL and JSON fragments, huge numbers, NaN and infinity. They check that values are stored and matched exactly, that nothing a user writes is ever treated as part of a query, and that every database behaves the same. They found that a Qdrant server accepts whole numbers it can't read back and vectors with infinity, which caucel now rejects. Each future adapter runs the same fuzz tests; for pgvector they guard against SQL injection. Every test is listed in [`tests/README.md`](../tests/README.md), and the CI pipeline that runs them on every pull request is described in [`.github/CONTRIBUTING.md`](../.github/CONTRIBUTING.md).

### Laptop-friendly setup

- **Embedding model:** `all-MiniLM-L6-v2`. It's small, runs on CPU, and produces 384-number vectors. It's also Chroma's default, so it's well tested.
- **Two dataset sizes:** a quick subset (about 50 questions, i.e. 50 "users") for everyday runs, and the full 500 for occasional full runs. Embedding all the histories on a laptop CPU takes a while, so the vectors are computed once, saved to disk, and reused.
- **Database:** Qdrant in Docker with resource limits, or the free Qdrant Cloud cluster to keep the laptop free entirely.
- **Many tests need no Docker at all:** Qdrant's in-process `:memory:` mode and a fake embedder cover most of the logic.

The project's `docker-compose.yml` for local development:

```yaml
services:
  qdrant:
    image: qdrant/qdrant:v1.20.3    # same version as CI
    ports: ["6333:6333", "6334:6334"]
    volumes: ["./data/qdrant:/qdrant/storage"]
    mem_limit: 1g
    cpus: 1.0

  ollama:                    # optional: a small local LLM, only for the chat demo
    image: ollama/ollama:latest
    mem_limit: 3g
    profiles: ["chat"]
```

### Three levels of tests

| Level | What it checks | Needs | Speed |
|---|---|---|---|
| **Unit** | Class → schema mapping, filter expressions → tree, tree → Qdrant JSON, validation errors, isolation check (search without `.within()` raises an error) | Nothing (pure Python, `FakeEmbedder`) | Milliseconds |
| **Integration** | Real save/search/delete against a real database; filters return only matching records | Qdrant `:memory:` first; a real Qdrant server in CI (a service container in the CI workflow) | Seconds |
| **End-to-end (the benchmark)** | The whole flow on real LongMemEval data, including search quality and data isolation | The dataset and an embedding model; no Docker (in-process Qdrant) | Seconds (minutes the first time) |

### The benchmark (end-to-end test)

`python -m caucel_bench.run` is a small memory store built **with our library**, used as a quality check:

1. **Load** each LongMemEval chat history through the library, as one user per question. Each message the user wrote becomes a `Memory` record with `user_id`, `session_id`, `created_at` (the session date) and `content`.
2. **Search:** for each question, run `Memory.search(vector=...).where(Memory.user_id == user).limit(10)`. From phase 3, `.within(user)` replaces the `.where()` filter.
3. **Score** against the labels:
   - **Recall@10:** how often the results include text from the sessions that hold the answer.
   - **nDCG@10:** a score from 0 to 1 that rewards putting the right memories highest.
4. **Isolation check:** across all queries, **no result may ever come from another user**. One leak fails the run.
5. **Later, optional chat step:** pass the found memories to a small local LLM (the `ollama` service in `docker-compose.yml`, behind the `chat` profile) to actually answer the question. This isn't needed to test the library, which only affects what gets found.

These numbers become the baseline. Every later phase must keep them stable, or improve them. `python -m caucel_bench.run` fails if a score drops below it, and a GitHub workflow runs it every Monday. How the scores are calculated and how the baseline was set: [`src/caucel_bench/README.md`](../src/caucel_bench/README.md).

### How each later phase is tested

| Phase | Key tests |
|---|---|
| **2. Auto-embedding** | Fake embedder in unit tests (deterministic vectors from a hash of the text). Saving and searching use the same embedding model. A dimension mismatch raises a clear error. Batching: saving 1,000 memories makes a handful of embedding calls, not 1,000. Quality scores match phase 1 (where vectors were passed in by hand) |
| **3. Data isolation + lifecycle** | Search, update and delete without `.within()` all raise errors. Cross-user search (`.across_all()`) works only when explicitly requested. "Forget me" for one user leaves zero records for them and doesn't touch anyone else. Expired memories never appear in results. LongMemEval "knowledge update" questions: with newest-first ordering, the updated fact ranks above the old one |
| **4. Migrations** | Generate a migration from a class change and compare with the expected file. Apply it: record counts match, alias points to the new collection, old collection kept. **Search during migration:** a background loop runs queries continuously and must never get an error or an empty result. **Interrupted migration:** stop halfway, rerun, it resumes. **Rollback:** `downgrade` restores the old collection. **Quality:** run the LongMemEval questions before and after; scores must not drop (and should rise with a better embedding model). Data isolation must still hold after migrating |
| **5. Second backend** | A **contract test suite**: the same tests run against every adapter (pytest parametrized by backend). Capability flags skip tests a backend can't support, explicitly. Cross-database migration: memories in Qdrant and pgvector must match after copying (counts, fields, search results, data isolation) |
| **All phases** | GitHub Actions runs unit tests on every push and integration tests with Qdrant (and later Postgres) as service containers |

---

## 12. Next steps

1. **Phase 0, hands-on (one evening):** download LongMemEval_S, load the chat histories of about 5 questions into Qdrant (`QdrantClient(":memory:")`) with `sentence-transformers`, each with its own `user_id`, and search one user's memories with and without the user filter. Seeing other users' data show up without the filter makes the isolation feature obvious.
2. **Write the dataset loader:** turn LongMemEval histories into memory records (one user per question), and save a quick subset and the full set. Every later test reuses it.
3. **Set up the repository:** package layout, Pydantic v2, pytest, ruff, mypy, Docker Compose with Qdrant, GitHub Actions.
4. **Phase 1 first milestone:** `VectorModel` base class, field objects, filter expression tree, Qdrant compiler, and unit tests for the compiler.
5. **Study briefly before coding phase 1:** SQLModel's source, qdrant-odmx's API (including its multitenant mode), and how Mem0 stores memories, to borrow good ideas and avoid duplicating them.

---

## 13. Sources

**Vector databases**
- Qdrant Cloud free tier: https://qdrant.tech/documentation/cloud/create-cluster/
- Qdrant use cases, including memory for AI agents: https://qdrant.tech/lp/general-vector-database/
- Qdrant zero-downtime embedding model migration (aliases): https://qdrant.tech/documentation/tutorials-operations/embedding-model-migration/
- Pinecone metadata format and limits: https://docs.pinecone.io/guides/data/filter-with-metadata
- Milvus dynamic field: https://milvus.io/docs/v2.6.x/enable-dynamic-field.md
- Chroma adding data and default embedding function: https://docs.trychroma.com/docs/collections/add-data , https://docs.trychroma.com/docs/embeddings/embedding-functions
- Weaviate collection schema and auto-schema: https://weaviate.io/developers/weaviate/config-refs/schema
- LanceDB embedding functions: https://lancedb.com/docs/guides/embedding

**Test datasets**
- LongMemEval (ICLR 2025): https://github.com/xiaowu0162/LongMemEval , paper: https://arxiv.org/abs/2410.10813
- LoCoMo (ACL 2024): https://snap-research.github.io/locomo , paper: https://arxiv.org/abs/2402.17753

**Competitors: ORM-style libraries**
- qdrant-odmx: https://pypi.org/project/qdrant-odmx/
- Vectorm: https://pypi.org/project/vectorm/
- CrossVector: https://pypi.org/project/crossvector/
- Embex: https://pypi.org/project/embex/
- vectordb-orm: https://pypi.org/project/vectordb-orm
- Affine: https://pypi.org/project/affine-vectordb
- s3vectorm: https://pypi.org/pypi/s3vectorm

**Competitors: migration tools**
- revector: https://docs.rs/crate/revector/0.3.0
- vectormigrate: https://pypi.org/project/vectormigrate/
- Qdrant Migration Tool: https://qdrant.tech/documentation/migrate-to-qdrant/

**Memory frameworks**
- Mem0: https://github.com/mem0ai/mem0 , paper: https://arxiv.org/abs/2504.19413
- Survey of agent memory systems (Mem0, Letta, Zep storage choices): https://arxiv.org/pdf/2606.24775
