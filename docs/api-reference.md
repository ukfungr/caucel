# caucel API reference

*Last updated: December 8, 2026*

> **Status: phase 1 is implemented; later phases are a proposed design.** Until phases 2 and 3 arrive, use `Vector(n)` instead of `Embedded()`, and `.where(Memory.user_id == ...)` instead of `.within(...)`. Each entry says which **phase** (from the project overview, section 10) delivers it. `caucel` is a placeholder name.

---

## How to read this reference

Every entry follows the same layout, like a Unix man page:

| Heading | What it tells you |
|---|---|
| **NAME** | The name and a one-line summary |
| **PHASE** | When it's built (0–6, see the project overview) |
| **SYNOPSIS** | How to call it: the signature |
| **DESCRIPTION** | What it does, in plain words |
| **PARAMETERS** | Each argument, its type, default and meaning |
| **RETURNS** | What you get back |
| **RAISES** | Errors it can throw, and why |
| **EXAMPLES** | Working code you can copy |
| **NOTES** | Pitfalls and details worth knowing |
| **SEE ALSO** | Related entries |

Headings that don't apply to an entry are left out.

### The example class used throughout

Unless an entry says otherwise, examples use this class: an AI assistant's long-term memory, separated by user.

```python
from datetime import datetime
from caucel import VectorModel, Embedded, IsolationKey, ExpiresAt, Field

class Memory(VectorModel, collection="memories"):
    user_id: str = IsolationKey()                         # whose memory this is
    kind: str = Field(index=True)                         # "preference", "fact", "event"
    created_at: datetime = Field(index=True)              # indexed, so results can be sorted by it
    importance: int = 1
    expires_at: datetime | None = ExpiresAt(default=None)
    content: str = Embedded(model="all-MiniLM-L6-v2")     # the text that gets searched by meaning
```

### Quick start

```python
import caucel
from datetime import datetime

caucel.connect(":memory:")                       # in-process Qdrant, nothing to install or run
Memory.create_collection()

Memory(user_id="user-42", kind="preference",
       created_at=datetime(2026, 3, 14), content="Is vegetarian since 2024").save()
Memory(user_id="user-42", kind="fact",
       created_at=datetime(2026, 5, 2), content="Allergic to peanuts", importance=5).save()

for m in Memory.search("what should I cook tonight?").within("user-42").limit(5):
    print(m.content)
# Is vegetarian since 2024
# Allergic to peanuts
```

---

## Index

| Name | Summary | Phase |
|---|---|---|
| **1. Connecting** | | |
| `caucel.connect()` | Open a connection to a vector database | 1 |
| `Engine` | A database connection | 1 |
| `caucel.get_engine()` | Find an open connection by name | 1 |
| `caucel.register_adapter()` | Add support for another database | 1 |
| **2. Defining classes** | | |
| `VectorModel` | Base class for your data classes | 1 |
| Plain fields | Normal typed fields (`str`, `int`, `datetime`...) | 1 |
| `Field()` | Options for a plain field (default, index) | 1 |
| `id` | Built-in ID field every record has | 1 |
| `Attr[...]` | Optional: lets type checkers (mypy, VS Code) understand filters | 1 |
| `Vector()` | A vector you compute yourself | 1 |
| `Embedded()` | Text the library turns into a vector for you | 2 |
| `IsolationKey()` | Marks the boundary between users, agents or customers | 3 |
| `ExpiresAt()` | Marks the field that makes a record expire | 3 |
| **3. Managing collections** | | |
| `Model.create_collection()` | Create the database collection for a class | 1 |
| `Model.collection_exists()` | Check whether the collection exists | 1 |
| `Model.drop_collection()` | Permanently delete the collection and all its records | 1 |
| **4. Saving and deleting single records** | | |
| `obj.save()` | Insert or replace one record | 1 |
| `Model.save_many()` | Insert or replace many records in batches | 1 |
| `obj.delete()` | Delete one record | 1 |
| **5. Searching and querying** | | |
| `Model.search()` | Find records by meaning | 1 / 2 |
| `Model.query()` | Find records by field values only | 1 |
| `Model.update()` | Change fields on many records | 1 |
| `Model.delete()` | Delete many records | 1 |
| **6. Query builder methods** | | |
| `.where()` | Add filter conditions | 1 |
| `.within()` | Limit to one isolation boundary (one user) | 3 |
| `.across_all()` | Deliberately search across all boundaries | 3 |
| `.limit()` / `.offset()` | How many results, and how many to skip | 1 |
| `.order_by()` | Sort results by a field (`query()` only) | 1 |
| `.min_score()` | Drop weak matches (`search()` only) | 1 |
| `.include_expired()` | Include expired records | 3 |
| **7. Getting results** | | |
| `.all()` / iteration | Run and get a list of objects | 1 |
| `.first()` | Run and get the first object or `None` | 1 |
| `.get()` | Get one record by ID | 1 |
| `.with_scores()` | Run a search and get `(object, score)` pairs | 1 |
| `.count()` | Count matching records | 1 |
| `.run()` | Execute an update or delete | 1 |
| `.explain()` | Show the database query without running it | 1 |
| **8. Filter expressions** | | |
| Comparison operators | `==`, `!=`, `<`, `<=`, `>`, `>=` | 1 |
| Field methods | `.in_()`, `.not_in()`, `.between()`, `.contains()`, `.is_null()`, `.is_not_null()` | 1 |
| Combining conditions | `&` (and), `\|` (or), `~` (not) | 1 |
| **9. Memory lifecycle** | | |
| `Model.purge_expired()` | Permanently delete expired records | 3 |
| **10. Embedding providers** | | |
| Built-in providers | `sentence-transformers`, `openai`, `fake` | 2 |
| `EmbeddingProvider` | Interface for writing your own provider | 2 |
| `caucel.register_embedder()` | Make a custom provider available by name | 2 |
| **11. Migrations** | | |
| `caucel.toml` | Project configuration for the CLI | 4 |
| `caucel makemigrations` | Generate a migration from class changes | 4 |
| `caucel migrate` | Apply migrations | 4 |
| `caucel downgrade` | Roll back migrations | 4 |
| `caucel showmigrations` | List migrations and their status | 4 |
| Migration operations | `AddField`, `RemoveField`, `RenameField`, `AlterField`, `ChangeEmbedding`, `RunPython` | 4 |
| **12. Errors** | | |
| Error classes | Every error the library raises | 1–4 |
| **13. Escape hatches** | | |
| `Model.raw_client()` | The database's own client, for features caucel doesn't wrap | 1 |
| `engine.capabilities` | What the connected database supports | 5 |
| **14. Async** | | |
| `caucel.aio` | Async version of the API | 6 |

---

## 1. Connecting

### `caucel.connect()`

**NAME**
`caucel.connect` — open a connection to a vector database.

**PHASE** 1 (Qdrant). pgvector in phase 5, more databases in phase 6.

**SYNOPSIS**
```python
caucel.connect(url: str, *, backend: str | None = None, name: str = "default",
             api_key: str | None = None, **options) -> Engine
```

**DESCRIPTION**
Creates an `Engine` (a connection) and stores it under `name`. Every class uses the connection named `"default"` unless it names another (see `VectorModel`'s `engine` keyword).

**Call it once, when your program starts**, and close it when the program ends. You don't open and close a connection around each search: the engine holds the database's own client, and that client keeps a **pool** of network connections. Each `save()`, `.all()`, `.count()`... borrows one from the pool and gives it back as soon as the answer arrives. See "Connections and pooling" below.

The backend is guessed from the URL: `":memory:"`, a folder path and `http(s)://` mean Qdrant, `postgresql://` means pgvector (phase 5). Pass `backend` for anything else. Connecting again with a name that's already open replaces that connection and closes the old one.

**PARAMETERS**

| Name | Type | Default | Meaning |
|---|---|---|---|
| `url` | `str` | required | Where the database is. `":memory:"` = in-process Qdrant (no server). `"./data"` = in-process Qdrant saved to a folder. `"http://localhost:6333"` = a Qdrant server. `"postgresql://..."` = pgvector (phase 5) |
| `backend` | `str \| None` | `None` | Force a backend: `"qdrant"`, `"pgvector"`... Needed for cloud URLs like `https://xyz.cloud.qdrant.io` |
| `name` | `str` | `"default"` | Name to store the connection under. Use other names when you need several databases at once |
| `api_key` | `str \| None` | `None` | API key for cloud databases. Prefer reading it from an environment variable rather than writing it in code |
| `**options` | | | Passed unchanged to the database's own client: pool size, timeout, TLS settings... The names depend on the database; see "Connections and pooling" below |

**RETURNS** An `Engine`.

**RAISES** `ConnectionError` if the database can't be reached. Its message never contains secrets: a password in the URL is shown as `***`, and the API key is left out. `TypeError` for an option the database's client doesn't have, with a suggestion (`pool_sise` → "Did you mean 'pool_size'?"). `UnsupportedFeatureError` if no adapter has that backend name. `ImportError` if the database's client library isn't installed; the message says which extra to install (e.g. `pip install "caucel[qdrant]"`).

**EXAMPLES**
```python
import os, caucel

caucel.connect(":memory:")                                    # learning and tests
caucel.connect("http://localhost:6333")                       # Qdrant in Docker
caucel.connect("https://xyz.cloud.qdrant.io", backend="qdrant",
             api_key=os.environ["QDRANT_API_KEY"])          # Qdrant Cloud free tier
```

A typical app: classes in one file, the connection opened once at startup.
```python
# models.py: no connection here
class Memory(VectorModel): ...

# main.py
engine = caucel.connect("http://localhost:6333")
...                                  # the app runs; every request uses the same engine
engine.close()                       # when the app shuts down
```

Two databases at once (e.g. one per region):
```python
caucel.connect("https://us.example.qdrant.io", backend="qdrant")              # name "default"
caucel.connect("https://eu.example.qdrant.io", backend="qdrant", name="eu")

class Memory(VectorModel, engine="eu"):     # this class always uses the EU database
    ...
```

**NOTES** Don't call `connect()` and `close()` around each request. It's slow (a new client every time), and closing a connection while another request still uses it makes that request fail.

#### Connections and pooling

A **pool** is a set of open network connections that requests share. Opening a connection takes time, so the database client keeps a few open and lends them out: a search borrows one, and gives it back when the answer arrives. caucel doesn't build the pool itself; the database's own client does, when `connect()` creates it.

**Two places hold settings, and both matter:**

| Where | Controls | How to set it |
|---|---|---|
| **Your app** (the client) | How many connections *this program* opens, and how long it waits for an answer | Options of `caucel.connect()`, passed to the database's client |
| **The database server** | How many connections it accepts *from everyone*, memory, its own time limits | The database's own configuration, not Python. For Qdrant, its config file or environment variables |

Example: your app asks for `pool_size=20`, but the server accepts only 10 connections in total. You get 10. Ask your database's documentation for its limits.

**Qdrant**, by URL:

| URL | Pool |
|---|---|
| `":memory:"` or a folder | **None.** Qdrant runs inside your program; there's no network. Pool options are accepted and ignored, so test code and production code can be the same |
| A remote server, e.g. `"http://qdrant.internal:6333"` | Up to 100 connections at once by default, of which 20 stay open between requests for reuse |
| `"http://localhost:6333"` | Qdrant's client doesn't reuse connections on localhost (each request opens a new one, which is cheap on one machine), and **ignores `pool_size` there**. Use `limits` if you need a limit locally |

**Qdrant options** most apps need:

| Option | Default | Meaning |
|---|---|---|
| `pool_size` | 100 | Most connections open at once. Requests beyond that **wait for a free connection**; they don't fail |
| `timeout` | 5 seconds | How long to wait for the server to answer, in whole seconds |
| `limits` | | Finer control, e.g. `httpx.Limits(max_connections=20, max_keepalive_connections=5)`. Use it instead of `pool_size`, not with it |

Any other option of Qdrant's client is passed on too (`https`, `prefer_grpc`, `grpc_port`...). A misspelled option raises `TypeError`, including with `":memory:"`, where Qdrant itself would silently ignore it.

```python
caucel.connect(
    "http://qdrant.internal:6333",
    api_key=os.environ["QDRANT_API_KEY"],
    pool_size=20,      # at most 20 requests talk to Qdrant at the same time
    timeout=30,        # wait up to 30 seconds for an answer
)
```

**Other databases** (from phase 5): each has its own client, its own kind of pool, and **its own option names**. Postgres (pgvector) opens real database sessions, which are expensive, so its pool matters more and its server limit (`max_connections`) is usually low. Embedded databases, like in-process Qdrant, have no pool at all.

> **Open design question (phase 5).** Today the option names are the database's, so moving from Qdrant to pgvector means renaming them. A planned fix: a few **common options** with the same name for every database (`pool_size`, `timeout`), which each adapter translates to its client's names, while anything else still passes straight through. To be decided when the second adapter is written.

**SEE ALSO** `Engine`, `caucel.get_engine()`, `VectorModel`

---

### `Engine`

**NAME**
`Engine` — a connection to one database.

**PHASE** 1

**SYNOPSIS**
```python
engine.name -> str
engine.close() -> None
with caucel.connect(url) as engine: ...
engine.capabilities          # phase 5, see section 13
```

**DESCRIPTION**
Returned by `caucel.connect()`. You rarely use it directly; classes find their connection by name automatically. Close it when your program finishes, or use it as a context manager so it closes itself. Closing closes every connection in the client's pool, and removes the engine's name, so classes using that name get an error until you connect again.

**EXAMPLES**
```python
with caucel.connect("http://localhost:6333"):
    print(Memory.query().within("user-42").count())
# connection closed here
```

**SEE ALSO** `caucel.connect()`, `engine.capabilities`

---

### `caucel.get_engine()`

**NAME**
`get_engine` — find an open connection by name.

**PHASE** 1

**SYNOPSIS**
```python
caucel.get_engine(name: str = "default") -> Engine
```

**RAISES** `CaucelError` if no open connection has that name.

**EXAMPLES**
```python
caucel.get_engine("eu").close()
```

---

### `caucel.register_adapter()`

**NAME**
`register_adapter` — add support for another database.

**PHASE** 1 (used by every later adapter)

**SYNOPSIS**
```python
caucel.register_adapter(backend: str, adapter: type | Callable | str) -> None
```

**DESCRIPTION**
Makes `caucel.connect(url, backend=backend)` use `adapter`. caucel creates it as `adapter(url, api_key=..., **options)`, and it must provide the methods listed in `caucel.adapters.base.Adapter`. Pass a `"module:Class"` string to import it only when someone connects. The adapter passes `options` on to its database's client unchanged, raises `TypeError` for an option that client doesn't have, and closes the client's connection pool in `close()`.

A package can also make its adapter available without any code, by declaring it in its `pyproject.toml`. caucel finds it when someone connects with that backend name:

```toml
[project.entry-points."caucel.adapters"]
mydb = "caucel_mydb:MyDbAdapter"
```

Built-in adapters are loaded the same way, so each database's client library is only imported when you connect to it, and only needs to be installed if you use it (`pip install "caucel[qdrant]"`).

**EXAMPLES**
```python
caucel.register_adapter("mydb", "caucel_mydb:MyDbAdapter")
caucel.connect("mydb://localhost", backend="mydb")
```

---

## 2. Defining classes

### `VectorModel`

**NAME**
`VectorModel` — base class for every data class you store.

**PHASE** 1

**SYNOPSIS**
```python
class MyClass(VectorModel, collection: str | None = None,
              distance: str = "cosine", engine: str | Engine | None = None):
    field_name: type = ...
```

**DESCRIPTION**
Inherit from `VectorModel` to describe one kind of record. It's built on Pydantic v2, so objects are validated when created (wrong types raise `ValidationError`). Each class maps to one **collection** in the database (a collection is like a table).

Each class must have **exactly one** vector field: either `Vector(n)` (you compute the vector) or `Embedded(...)` (the library computes it).

On the **class**, attributes are field objects you build filters with: `Memory.kind == "fact"`. On an **object**, they're normal values: `memory.kind` is `"fact"`.

**PARAMETERS** (class keywords)

| Name | Type | Default | Meaning |
|---|---|---|---|
| `collection` | `str \| None` | class name in snake case (`Memory` → `"memory"`) | Name of the collection in the database |
| `distance` | `str` | `"cosine"` | How "closeness" between vectors is measured: `"cosine"`, `"dot"` or `"euclidean"`. Use what your embedding model recommends; `"cosine"` is right for most text models |
| `engine` | `str \| Engine \| None` | `"default"` | Which connection this class uses: a name given to `caucel.connect(name=...)`, or an `Engine`. A name is looked up each time the class uses the database, so classes can be defined before connecting |

**RAISES** `TypeError` at class definition if there's no vector field, or more than one.

**EXAMPLES**
```python
class Memory(VectorModel, collection="memories"):
    user_id: str = IsolationKey()
    content: str = Embedded(model="all-MiniLM-L6-v2")

m = Memory(user_id="user-42", content="Prefers Python")   # validated here
m.content            # "Prefers Python"
Memory.content       # a field object, used in filters
```

**NOTES**
Changing a class after its collection exists (adding a field, changing the embedding model) needs a migration from phase 4 on. Before phase 4, drop and recreate the collection.

**SEE ALSO** Plain fields, `Attr[...]`, `Vector()`, `Embedded()`, `caucel makemigrations`

---

### Plain fields

**NAME**
Plain fields — normal typed attributes stored next to the vector.

**PHASE** 1

**SYNOPSIS**
```python
name: type
name: type = default
```

**DESCRIPTION**
Any annotated attribute that isn't a vector becomes a field in the record's payload. You can filter, sort and display them. Supported types:

| Python type | Example | Filter with |
|---|---|---|
| `str` | `kind: str` | `==`, `!=`, `.in_()` |
| `int`, `float` | `importance: int = 1` | `==`, `<`, `>=`, `.between()` |
| `bool` | `pinned: bool = False` | `==` |
| `datetime` | `created_at: datetime` | `<`, `>=`, `.between()` |
| `list[str]` | `tags: list[str] = []` | `.contains()` |
| `X \| None` | `source: str \| None = None` | `.is_null()`, `.is_not_null()` |

Nested objects (a field that is itself a Pydantic model) depend on the database: Qdrant supports them, Pinecone doesn't. See `engine.capabilities`.

**Values every database can store.** caucel checks these when an object is created or changed, so a value that one database would reject (or store and then fail to read back) never reaches any of them. The same rules apply in-process and on a server:

| Values | Allowed | Rejected with `ValidationError` |
|---|---|---|
| Whole numbers (`int`) | -2⁶³ to 2⁶³ − 1 (about ±9.2 × 10¹⁸), the range of a 64-bit integer | Anything bigger. Qdrant stores it, then can't read it back |
| Decimal numbers (`float`) | Any real number | `NaN` and infinity |
| Text (`str`) | Any text, including quotes, emoji and control characters. It's sent as data, never as part of a query | — |

**Decimals on a Qdrant server can change in their last digit.** A server stores about 1 in 10 *full-precision* decimals (like `0.7364791839201847`) with the 16th–17th significant digit changed, a relative difference around 10⁻¹⁶. Numbers with few decimals, like prices (`19.99`), aren't affected, and in-process Qdrant stores every number exactly. So don't filter computed decimals with `==`: use a small range (`Memory.confidence.between(x - 1e-9, x + 1e-9)`) or round them before saving.

If you use a type checker (mypy, or VS Code's Pylance), write `kind: Attr[str]` instead of `kind: str` so that filter methods like `.in_()` aren't reported as errors. See `Attr[...]`.

**EXAMPLES**
```python
class Memory(VectorModel):
    user_id: str = IsolationKey()
    kind: str
    created_at: datetime
    importance: int = 1
    tags: list[str] = []
    content: str = Embedded(model="all-MiniLM-L6-v2")
```

**SEE ALSO** `Field()`, `Attr[...]`, Filter expressions

---

### `Field()`

**NAME**
`Field` — extra options for a plain field.

**PHASE** 1

**SYNOPSIS**
```python
name: type = Field(default=..., *, default_factory: Callable[[], Any] | None = None,
                   index: bool = False, description: str | None = None)
```

**DESCRIPTION**
Use `Field()` when a plain field needs more than a default value.

**PARAMETERS**

| Name | Type | Default | Meaning |
|---|---|---|---|
| `default` | any | no default (required) | Value used when none is given |
| `default_factory` | function or `None` | `None` | Called to make a fresh default for each object, e.g. `list` for an empty list. Use it instead of `default` for lists and dicts |
| `index` | `bool` | `False` | Ask the database to build an index on this field, so filtering on it is fast. Turn on for fields you filter on often, like `kind`. Required to sort by the field on Qdrant |
| `description` | `str \| None` | `None` | Human-readable note; shown in generated docs and migration files |

**EXAMPLES**
```python
kind: str = Field(index=True, description="preference, fact or event")
importance: int = Field(default=1)
tags: list[str] = Field(default_factory=list)
```

**NOTES** `IsolationKey()` fields are always indexed; you don't need `index=True` on them.

**SEE ALSO** Plain fields, `IsolationKey()`

---

### `Attr[...]` (type checking)

**NAME**
`Attr` — optional wrapper that lets type checkers understand filters.

**PHASE** 1

**SYNOPSIS**
```python
name: Attr[type]
name: Attr[type] = Field(...)
```

**DESCRIPTION**
Type checkers (mypy, and Pylance/pyright in VS Code) read your code without running it. When you write `price: float`, they believe `Product.price` is a `float`. It isn't: on the class, caucel turns it into a field object that builds filters. So filter methods that a `float` doesn't have get flagged as errors, **even though the code runs correctly**:

```python
class Product(VectorModel):
    price: float = Field(index=True)
    embedding: list[float] = Vector(384)

Product.price.between(10, 50)      # runs fine, but mypy and VS Code report an error
```

Wrapping the type in `Attr[...]` tells them the truth: on an **object** the field is a `float`, on the **class** it builds filters.

```python
from caucel import Attr, Field, Vector, VectorModel

class Product(VectorModel):
    name: Attr[str]
    price: Attr[float] = Field(index=True)
    in_stock: Attr[bool] = Field(default=True)
    tags: Attr[list[str]] = Field(default_factory=list)
    embedding: list[float] = Vector(384)

Product.price.between(10, 50)      # no error
product.price + 10                 # no error: on an object it's a float
```

**`Attr` is optional.** At runtime `Attr[float]` is exactly `float`: validation, saving and filters behave the same with or without it. Use it if you run a type checker; skip it if you don't. You can mix both in one class.

| | Plain: `price: float` | Typed: `price: Attr[float]` |
|---|---|---|
| Saving, loading, validation | ✅ | ✅ |
| Filters work when the program runs | ✅ | ✅ |
| Comparisons (`Product.price < 50`) pass the type checker | ✅ | ✅ |
| Field methods (`.between()`, `.in_()`, `.contains()`, `.is_null()`) pass the type checker | ❌ reported as errors | ✅ |
| `~(...)` around a comparison passes the type checker | ❌ | ✅ |
| Type checker catches wrong values: `Product.price.between("cheap", "expensive")` | ❌ | ✅ |
| Type checker catches typos: `Product.pirce` | ✅ | ✅ |

**NOTES**
- **Write defaults with `Field(default=...)`**, not `= value`. Type checkers reject `in_stock: Attr[bool] = True`. Write `Field(default=True)`, with the keyword: `Field(True)` isn't understood either. For lists, use `Field(default_factory=list)`.
- The vector field doesn't need `Attr`: it's always `embedding: list[float] = Vector(n)`.
- The built-in `id` field is already an `Attr[str]`, so `Model.id.in_([...])` always type-checks.

**EXAMPLES**
```python
# The example class, fully typed
class Memory(VectorModel, collection="memories"):
    user_id: Attr[str] = IsolationKey()
    kind: Attr[str] = Field(index=True)
    created_at: Attr[datetime] = Field(index=True)
    importance: Attr[int] = Field(default=1)
    tags: Attr[list[str]] = Field(default_factory=list)
    content: Attr[str] = Embedded(model="all-MiniLM-L6-v2")

Memory.search("dinner ideas").within("user-42").where(
    Memory.importance.between(3, 5) & Memory.tags.contains("food")
)
```

**SEE ALSO** Plain fields, `Field()`, Field methods

---

### `id`

**NAME**
`id` — the built-in identifier every record has.

**PHASE** 1

**SYNOPSIS**
```python
obj.id: str
```

**DESCRIPTION**
Every `VectorModel` object has an `id`. If you don't set one, a random UUID is created when the object is made. Any non-empty text works as an id; an empty id (`""`) raises `ValidationError`, because it's almost always a bug. Saving an object whose `id` already exists **replaces** that record.

**EXAMPLES**
```python
m = Memory(user_id="user-42", kind="fact", created_at=datetime.now(), content="Lives in Lisbon")
m.id                     # "3f9c0a1e-..." (generated)

m = Memory(id="mem_8f2c", user_id="user-42", ...)   # choose your own ID
```

**SEE ALSO** `obj.save()`, `.get()`

---

### `Vector()`

**NAME**
`Vector` — a vector field whose numbers you compute yourself.

**PHASE** 1

**SYNOPSIS**
```python
name: list[float] = Vector(dimensions: int, *, description: str | None = None)
```

**DESCRIPTION**
Use this when you already have vectors (from your own embedding code, or another system). `dimensions` is how many numbers each vector has; it must match your embedding model (e.g. 384 for `all-MiniLM-L6-v2`). From phase 2 on, most people use `Embedded()` instead.

The type is always `list[float]`: that's what a vector is to Python, and what type checkers check. `Vector(384)` adds what they can't check: the exact length, and that this field is the vector.

**RAISES** `ValidationError` if a vector has the wrong number of values, or contains `NaN` or infinity. `TypeError` at class definition if the field isn't declared as `list[float]`, or if `dimensions` isn't a whole number above 0.

**NOTES** With `distance="cosine"`, Qdrant scales vectors to length 1 when storing them, so a loaded vector can have different numbers from the one you saved. Search results aren't affected.

**EXAMPLES**
```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("all-MiniLM-L6-v2")

class Memory(VectorModel):
    user_id: str
    content: str
    embedding: list[float] = Vector(384)

text = "Is vegetarian since 2024"
Memory(user_id="user-42", content=text, embedding=model.encode(text).tolist()).save()

query = model.encode("what should I cook tonight?").tolist()
Memory.search(vector=query).where(Memory.user_id == "user-42").limit(5).all()
```

**SEE ALSO** `Embedded()`, `Model.search()`

---

### `Embedded()`

**NAME**
`Embedded` — a text field the library turns into a vector automatically.

**PHASE** 2

**SYNOPSIS**
```python
name: str = Embedded(model: str, *, provider: str = "sentence-transformers",
                     batch_size: int = 64)
```

**DESCRIPTION**
Marks a text field as **the** text to search by meaning. When you save, the library sends the text to the embedding model and stores both the text and the vector. When you search with text, the library embeds your search text with the **same** model, so they're always comparable.

The collection remembers which model built it. If the class later names a different model, the library refuses to mix them and asks for a migration.

**PARAMETERS**

| Name | Type | Default | Meaning |
|---|---|---|---|
| `model` | `str` | required | Embedding model name, e.g. `"all-MiniLM-L6-v2"` or `"text-embedding-3-small"` |
| `provider` | `str` | `"sentence-transformers"` | Where the model runs: `"sentence-transformers"` (locally, free), `"openai"` (API), `"fake"` (tests), or a name you registered |
| `batch_size` | `int` | `64` | How many texts to send to the model at once when saving many records |

**RAISES** `EmbeddingMismatchError` when the collection was built with a different model or vector size. `ValueError` if the text is empty.

**EXAMPLES**
```python
class Memory(VectorModel):
    user_id: str = IsolationKey()
    content: str = Embedded(model="all-MiniLM-L6-v2")

Memory(user_id="user-42", content="Allergic to peanuts").save()        # embedded on save
Memory.search("food restrictions").within("user-42").all()              # search text embedded too
```

With OpenAI (reads `OPENAI_API_KEY` from the environment):
```python
content: str = Embedded(model="text-embedding-3-small", provider="openai")
```

**NOTES**
- The text is also stored as a normal field, so results include it.
- Embedding models have a maximum input length; longer text is cut off by the model. Keep memories short (one fact per record).

**SEE ALSO** Embedding providers, `ChangeEmbedding`, `EmbeddingMismatchError`

---

### `IsolationKey()`

**NAME**
`IsolationKey` — marks the field that separates data that must never mix (users, agents, customers).

**PHASE** 3

**SYNOPSIS**
```python
name: str = IsolationKey()
```

**DESCRIPTION**
**Optional.** Use it when records belong to someone and must not leak to anyone else. Once a class has an isolation key, every `search()`, `query()`, `update()` and `delete()` must say whose data it touches:

- `.within(value)`: only records where this field equals `value`.
- `.across_all()`: deliberately all records (for admin tools, analytics, migrations).

Calling neither raises `IsolationRequiredError` **before** anything is sent to the database. This turns a forgotten filter, which would otherwise be a silent data leak, into an immediate error.

The field is always indexed, and adapters may use the database's own multi-tenancy features to make it faster.

Classes without an isolation key have none of these rules.

**RAISES** `TypeError` at class definition if a class has more than one isolation key.

**EXAMPLES**
```python
class Memory(VectorModel):
    user_id: str = IsolationKey()
    content: str = Embedded(model="all-MiniLM-L6-v2")

Memory.search("travel plans").within("user-42").all()      # OK
Memory.search("travel plans").all()                         # IsolationRequiredError
Memory.query().across_all().count()                         # OK: deliberate
```

The boundary doesn't have to be a user:
```python
class AgentNote(VectorModel):
    agent_id: str = IsolationKey()        # each agent keeps its own notes
    content: str = Embedded(model="all-MiniLM-L6-v2")
```

**NOTES**
- An isolation key is for **privacy**. Regions and zones (where data physically lives) are a different problem: use a normal field, or a separate connection per region (see `caucel.connect()`).
- `obj.save()` and `obj.delete()` don't need `.within()`: the object already carries its own `user_id`.

**SEE ALSO** `.within()`, `.across_all()`, `IsolationRequiredError`

---

### `ExpiresAt()`

**NAME**
`ExpiresAt` — marks the date after which a record is considered gone.

**PHASE** 3

**SYNOPSIS**
```python
name: datetime | None = ExpiresAt(default=None)
```

**DESCRIPTION**
Records whose expiry date is in the past are **left out of all searches and queries automatically**. They stay in the database until you run `Model.purge_expired()`. `None` means "never expires". A class can have at most one `ExpiresAt()` field.

Useful for short-lived memories ("is traveling this week") that shouldn't influence the assistant forever.

**EXAMPLES**
```python
from datetime import datetime, timedelta

class Memory(VectorModel):
    user_id: str = IsolationKey()
    expires_at: datetime | None = ExpiresAt(default=None)
    content: str = Embedded(model="all-MiniLM-L6-v2")

Memory(user_id="user-42", content="Is in Tokyo this week",
       expires_at=datetime.now() + timedelta(days=7)).save()
# After 7 days, searches for user-42 no longer return it.
```

**SEE ALSO** `.include_expired()`, `Model.purge_expired()`

---

## 3. Managing collections

### `Model.create_collection()`

**NAME**
`create_collection` — create the database collection for a class.

**PHASE** 1

**SYNOPSIS**
```python
Model.create_collection(*, if_not_exists: bool = True) -> None
```

**DESCRIPTION**
Creates the collection with the right vector size and distance, plus indexes for fields marked `index=True` and for the isolation key. Records the class version and embedding model so later changes can be detected.

**PARAMETERS**

| Name | Type | Default | Meaning |
|---|---|---|---|
| `if_not_exists` | `bool` | `True` | Do nothing if it already exists. With `False`, an existing collection raises an error |

**RAISES** `CollectionExistsError` when it exists and `if_not_exists=False`.

**EXAMPLES**
```python
Memory.create_collection()
```

**NOTES** From phase 4 on, `caucel migrate` creates collections for you; this method is mostly for scripts, tests and notebooks.

**SEE ALSO** `Model.drop_collection()`, `caucel migrate`

---

### `Model.collection_exists()`

**NAME**
`collection_exists` — check whether the class's collection exists.

**PHASE** 1

**SYNOPSIS**
```python
Model.collection_exists() -> bool
```

**EXAMPLES**
```python
if not Memory.collection_exists():
    Memory.create_collection()
```

---

### `Model.drop_collection()`

**NAME**
`drop_collection` — permanently delete the collection and every record in it.

**PHASE** 1

**SYNOPSIS**
```python
Model.drop_collection(*, confirm: bool = False) -> None
```

**DESCRIPTION**
Deletes everything. **This can't be undone.** To prevent accidents, it does nothing unless `confirm=True`.

**RAISES** `ConfirmationRequiredError` without `confirm=True`. `CollectionNotFoundError` if it doesn't exist.

**EXAMPLES**
```python
Memory.drop_collection(confirm=True)      # tests and local experiments
```

**SEE ALSO** `Model.delete()` (delete some records instead of all)

---

## 4. Saving and deleting single records

### `obj.save()`

**NAME**
`save` — insert one record, or replace it if its `id` already exists.

**PHASE** 1 (embedding on save from phase 2)

**SYNOPSIS**
```python
obj.save() -> Self
```

**DESCRIPTION**
Validates the object, embeds its `Embedded()` field if needed, and writes it. Returns the same object, so calls can be chained.

**RAISES** `ValidationError` (wrong types), `EmbeddingMismatchError`, `CollectionNotFoundError`.

**EXAMPLES**
```python
m = Memory(user_id="user-42", kind="fact", created_at=datetime.now(),
           content="Has two cats").save()

m.importance = 4
m.save()               # same id → replaces the record
```

**NOTES** If only plain fields changed (not the `Embedded()` text), the library reuses the existing vector and makes no embedding call.

**SEE ALSO** `Model.save_many()`, `id`

---

### `Model.save_many()`

**NAME**
`save_many` — insert or replace many records efficiently.

**PHASE** 1

**SYNOPSIS**
```python
Model.save_many(objects: Iterable[Model], *, batch_size: int = 100) -> int
```

**DESCRIPTION**
Same as calling `save()` on each object, but much faster: texts are embedded in batches and records are written in batches. Use it for imports and backfills.

**RETURNS** The number of records saved.

**PARAMETERS**

| Name | Type | Default | Meaning |
|---|---|---|---|
| `objects` | iterable of objects | required | The records to save. Can be a generator, so huge imports don't need to fit in memory |
| `batch_size` | `int` | `100` | Records written per database call |

**EXAMPLES**
```python
facts = ["Prefers Python", "Works night shifts", "Learning Spanish"]
Memory.save_many(
    Memory(user_id="user-42", kind="fact", created_at=datetime.now(), content=f)
    for f in facts
)
```

**SEE ALSO** `obj.save()`

---

### `obj.delete()`

**NAME**
`delete` (on an object) — delete this one record.

**PHASE** 1

**SYNOPSIS**
```python
obj.delete() -> None
```

**EXAMPLES**
```python
m = Memory.query().within("user-42").get("mem_8f2c")
m.delete()
```

**SEE ALSO** `Model.delete()` (delete many records)

---

## 5. Searching and querying

These methods start a **query builder**. Nothing is sent to the database until you call a **terminal** method (`.all()`, `.first()`, `.count()`, `.run()`...) or loop over the builder. See sections 6 and 7.

### `Model.search()`

**NAME**
`search` — find the records closest in meaning to a text or vector.

**PHASE** 1 (`vector=`), 2 (text)

**SYNOPSIS**
```python
Model.search(text: str | None = None, *, vector: list[float] | None = None) -> SearchQuery
```

**DESCRIPTION**
Starts a similarity search. Give **either** `text` (the library embeds it with the class's embedding model) **or** `vector` (you computed it). Results come back closest first. Default limit: 10.

**PARAMETERS**

| Name | Type | Default | Meaning |
|---|---|---|---|
| `text` | `str \| None` | `None` | What to search for, in plain words |
| `vector` | `list[float] \| None` | `None` | A ready-made vector instead of text |

**RAISES** `ValueError` if both or neither are given, if the vector has the wrong number of values, or if it contains `NaN` or infinity. `IsolationRequiredError` (when run) if the class has an isolation key and neither `.within()` nor `.across_all()` was called.

**EXAMPLES**
```python
Memory.search("what should I cook tonight?").within("user-42").limit(5).all()

Memory.search("upcoming trips") \
    .within("user-42") \
    .where(Memory.kind == "event", Memory.created_at >= datetime(2026, 1, 1)) \
    .all()
```

**SEE ALSO** `.where()`, `.within()`, `.with_scores()`, `.min_score()`

---

### `Model.query()`

**NAME**
`query` — find records by field values only, without similarity.

**PHASE** 1

**SYNOPSIS**
```python
Model.query() -> Query
```

**DESCRIPTION**
For "list", "count" and "get by ID" needs, where meaning doesn't matter: all of a user's memories, the newest ones, how many there are. Supports `.order_by()`, which `search()` doesn't (search results are always ordered by closeness).

**EXAMPLES**
```python
# The user's 20 most recent memories, for a "what do you remember about me?" screen
Memory.query().within("user-42").order_by(Memory.created_at, descending=True).limit(20).all()

# How many memories one user has
Memory.query().within("user-42").count()
```

**SEE ALSO** `Model.search()`, `.order_by()`, `.get()`

---

### `Model.update()`

**NAME**
`update` — change plain fields on every record that matches.

**PHASE** 1

**SYNOPSIS**
```python
Model.update(**values) -> UpdateQuery      # finish with .run()
```

**DESCRIPTION**
Sets the given fields on all matching records, in the database, without loading them. Requires at least one condition (`.where()` or `.within()`), so you can't change every record by accident.

**RETURNS** After `.run()`: the number of records that matched, counted just before the change.

**RAISES** `ConditionRequiredError` with no condition. `AttributeError` for an unknown field and `ValidationError` for a value of the wrong type. `ValueError` if you try to change `id`, a `Vector()` field or an `Embedded()` field (that needs new vectors; load the objects and `save()` them instead).

**EXAMPLES**
```python
# Mark all of a user's preferences as important
Memory.update(importance=5).within("user-42").where(Memory.kind == "preference").run()
```

**SEE ALSO** `obj.save()`, `.run()`

---

### `Model.delete()`

**NAME**
`delete` (on the class) — delete every record that matches.

**PHASE** 1

**SYNOPSIS**
```python
Model.delete() -> DeleteQuery              # finish with .run()
```

**DESCRIPTION**
Deletes matching records. Requires at least one condition (`.where()` or `.within()`); to delete everything, use `drop_collection(confirm=True)`. With an isolation key, `.within(...)` makes "forget everything about this user" a single call.

**RETURNS** After `.run()`: the number of records that matched, counted just before deleting.

**RAISES** `ConditionRequiredError` with no condition. `IsolationRequiredError` with an isolation key and no `.within()` / `.across_all()`.

**EXAMPLES**
```python
Memory.delete().within("user-42").run()                                   # "forget me"
Memory.delete().within("user-42").where(Memory.kind == "event").run()     # forget events only
Memory.delete().across_all().where(Memory.importance == 0).run()          # cleanup job
```

**SEE ALSO** `obj.delete()`, `Model.purge_expired()`

---

## 6. Query builder methods

All of these return a **new** builder, so they can be chained in any order, and a shared base query is never changed by accident.

### `.where()`

**NAME**
`where` — add filter conditions.

**PHASE** 1

**SYNOPSIS**
```python
.where(*conditions: Condition) -> builder
```

**DESCRIPTION**
Keeps only records that match. Several conditions in one call, or several `.where()` calls, are combined with AND. Conditions are written with the class's fields (section 8).

**EXAMPLES**
```python
.where(Memory.kind == "fact")
.where(Memory.kind == "fact", Memory.importance >= 3)               # both must match
.where(Memory.kind == "fact").where(Memory.importance >= 3)         # same thing
.where((Memory.kind == "fact") | (Memory.importance >= 3))          # either one
```

**SEE ALSO** Filter expressions

---

### `.within()`

**NAME**
`within` — limit the operation to one isolation boundary.

**PHASE** 3

**SYNOPSIS**
```python
.within(value: str) -> builder
```

**DESCRIPTION**
Only touches records whose `IsolationKey()` field equals `value`. Required on classes with an isolation key (or use `.across_all()`). Calling it on a class **without** an isolation key raises `TypeError`, since there's no boundary to stay within.

**EXAMPLES**
```python
Memory.search("hobbies").within("user-42").all()
Memory.delete().within("user-42").run()
```

**SEE ALSO** `IsolationKey()`, `.across_all()`

---

### `.across_all()`

**NAME**
`across_all` — deliberately ignore the isolation boundary.

**PHASE** 3

**SYNOPSIS**
```python
.across_all() -> builder
```

**DESCRIPTION**
States on purpose that this operation covers every user (or agent, or customer). Meant for admin tools, analytics, cleanup jobs and migrations. Its long, explicit name makes it easy to spot in code review and to search for.

**EXAMPLES**
```python
Memory.query().across_all().count()                                       # total memories stored
Memory.delete().across_all().where(Memory.importance == 0).run()
```

**NOTES** Can't be combined with `.within()` in the same query.

**SEE ALSO** `.within()`

---

### `.limit()` and `.offset()`

**NAME**
`limit`, `offset` — how many results to return, and how many to skip.

**PHASE** 1

**SYNOPSIS**
```python
.limit(n: int) -> builder
.offset(n: int) -> builder
```

**DESCRIPTION**
`limit` defaults to 10 for `search()` and to "no limit" for `query()`. `offset` skips results, for paging.

**EXAMPLES**
```python
Memory.query().within("user-42").order_by(Memory.created_at).limit(20).offset(40)   # page 3
```

---

### `.order_by()`

**NAME**
`order_by` — sort results by a field.

**PHASE** 1

**SYNOPSIS**
```python
.order_by(field: FieldRef, *, descending: bool = False) -> Query
```

**DESCRIPTION**
Only on `query()`. Search results are always ordered by closeness in meaning; to prefer recent memories in a search, filter by date instead (`.where(Memory.created_at >= ...)`).

**RAISES** `UnsupportedFeatureError` if the database can't sort by this field. Qdrant can only sort by `int`, `float` and `datetime` fields declared with `Field(index=True)`. `search()` has no `order_by`.

**NOTES** Records where the field is empty (`None`) are left out of sorted results.

**EXAMPLES**
```python
Memory.query().within("user-42").order_by(Memory.created_at, descending=True).first()   # newest
```

---

### `.min_score()`

**NAME**
`min_score` — drop results that aren't similar enough.

**PHASE** 1

**SYNOPSIS**
```python
.min_score(score: float) -> SearchQuery
```

**DESCRIPTION**
Only on `search()`. Removes results whose similarity score is below `score`. Useful so the assistant gets **no** memories rather than unrelated ones. Good values depend on the embedding model and distance; check real scores with `.with_scores()` first.

**EXAMPLES**
```python
Memory.search("favorite sports team").within("user-42").min_score(0.5).all()
```

**SEE ALSO** `.with_scores()`

---

### `.include_expired()`

**NAME**
`include_expired` — also return records past their `ExpiresAt()` date.

**PHASE** 3

**SYNOPSIS**
```python
.include_expired() -> builder
```

**EXAMPLES**
```python
Memory.query().within("user-42").include_expired().count()    # including expired ones
```

**SEE ALSO** `ExpiresAt()`, `Model.purge_expired()`

---

## 7. Getting results

### `.all()` and iteration

**NAME**
`all` — run the query and return a list of objects.

**PHASE** 1

**SYNOPSIS**
```python
.all() -> list[Model]
for obj in builder: ...
```

**DESCRIPTION**
Runs the query. Looping over a builder runs it too, and for large `query()` results it fetches records page by page, so memory use stays low.

**EXAMPLES**
```python
memories = Memory.search("pets").within("user-42").all()

for m in Memory.query().across_all():         # streams through everything
    print(m.id)
```

---

### `.first()`

**NAME**
`first` — run the query and return the first object, or `None`.

**PHASE** 1

**SYNOPSIS**
```python
.first() -> Model | None
```

**EXAMPLES**
```python
best = Memory.search("where does the user live?").within("user-42").first()
```

---

### `.get()`

**NAME**
`get` — fetch one record by its `id`.

**PHASE** 1

**SYNOPSIS**
```python
Model.query().get(id: str) -> Model
```

**DESCRIPTION**
On classes with an isolation key, the record must also belong to the `.within()` value; a record from another user is treated as not found.

**RAISES** `NotFoundError` if there's no such record (or it belongs to someone else).

**EXAMPLES**
```python
m = Memory.query().within("user-42").get("mem_8f2c")
```

---

### `.with_scores()`

**NAME**
`with_scores` — run a search and return each object with its similarity score.

**PHASE** 1

**SYNOPSIS**
```python
.with_scores() -> list[tuple[Model, float]]
```

**DESCRIPTION**
Only on `search()`. Higher scores mean closer meaning (the exact range depends on the distance; with `"euclidean"` scores are negative, and 0 is a perfect match). Useful for debugging and for choosing a `.min_score()`.

**EXAMPLES**
```python
for memory, score in Memory.search("pets").within("user-42").with_scores():
    print(f"{score:.2f}  {memory.content}")
# 0.71  Has two cats
# 0.22  Works night shifts
```

---

### `.count()`

**NAME**
`count` — count matching records without loading them.

**PHASE** 1

**SYNOPSIS**
```python
.count() -> int
```

**DESCRIPTION** Only on `query()`.

**EXAMPLES**
```python
Memory.query().within("user-42").where(Memory.kind == "fact").count()
```

---

### `.run()`

**NAME**
`run` — execute an `update()` or `delete()`.

**PHASE** 1

**SYNOPSIS**
```python
.run() -> int
```

**RETURNS** Number of records changed or deleted.

**EXAMPLES**
```python
deleted = Memory.delete().within("user-42").run()
print(f"Forgot {deleted} memories")
```

---

### `.explain()`

**NAME**
`explain` — show the exact query that would be sent to the database, without running it.

**PHASE** 1

**SYNOPSIS**
```python
.explain() -> dict
```

**DESCRIPTION**
Returns the backend's own query format. Good for debugging, learning how a database's API works, and reporting bugs.

**EXAMPLES**
```python
Memory.search(vector=[0.1] * 384).within("user-42").where(Memory.kind == "fact").explain()
# {'collection_name': 'memories',
#  'query': [0.1, 0.1, ...],
#  'query_filter': {'must': [{'key': 'user_id', 'match': {'value': 'user-42'}},
#                            {'key': 'kind', 'match': {'value': 'fact'}}]},
#  'limit': 10,
#  'offset': 0,
#  'with_vectors': True}
```

---

## 8. Filter expressions

Conditions are built from the class's fields. They don't compare anything in Python; they build a description of the filter that each database adapter translates.

### Comparison operators

**NAME**
`==`, `!=`, `<`, `<=`, `>`, `>=` — compare a field with a value.

**PHASE** 1

**SYNOPSIS**
```python
Model.field == value      Model.field != value
Model.field <  value      Model.field <= value
Model.field >  value      Model.field >= value
```

**EXAMPLES**
```python
Memory.kind == "preference"
Memory.importance >= 3
Memory.created_at < datetime(2026, 6, 1)
```

**RAISES** `ValidationError` if the value doesn't fit the field's type, e.g. `Memory.importance == "high"`, instead of silently matching nothing.

**NOTES**
- Use `.is_null()` instead of `== None`.
- `!=` also matches records where the field is empty.
- Dates without a timezone are treated as UTC.
- A value no database can store (a whole number beyond 64 bits, `NaN`, infinity) raises `ValueError`. See "Values every database can store" under Plain fields.
- Avoid `==` on full-precision decimals with a Qdrant server; use `.between()` with a small margin (see Plain fields).

---

### Field methods

**NAME**
Field methods — conditions that aren't simple comparisons.

**PHASE** 1

**SYNOPSIS**

| Method | Matches records where... | Example |
|---|---|---|
| `.in_(values)` | the field equals any of the values | `Memory.kind.in_(["fact", "event"])` |
| `.not_in(values)` | the field equals none of the values | `Memory.kind.not_in(["event"])` |
| `.between(low, high)` | `low <= field <= high` | `Memory.importance.between(2, 4)` |
| `.contains(value)` | a `list` field includes the value | `Memory.tags.contains("travel")` |
| `.is_null()` | the field is empty (`None`) | `Memory.expires_at.is_null()` |
| `.is_not_null()` | the field has a value | `Memory.expires_at.is_not_null()` |

**NOTES**
- `in_` has a trailing underscore because `in` is a reserved word in Python.
- These methods work on every field when the program runs. Type checkers (mypy, VS Code) only accept them on fields declared with `Attr[...]`; see `Attr[...]`.
- The `.contains()` examples assume the class also has a `tags: list[str] = []` field.

---

### Combining conditions

**NAME**
`&`, `|`, `~` — AND, OR and NOT.

**PHASE** 1

**SYNOPSIS**
```python
(condition_a) & (condition_b)     # both
(condition_a) | (condition_b)     # either
~(condition)                      # not
```

**EXAMPLES**
```python
.where((Memory.kind == "fact") & (Memory.importance >= 3))
.where((Memory.kind == "preference") | Memory.tags.contains("food"))    # needs a tags field
.where(~(Memory.kind == "event"))
```

**NOTES**
- **Always use parentheses.** In Python, `&` and `|` bind tighter than `==`, so `Memory.kind == "fact" & Memory.importance >= 3` doesn't mean what it looks like.
- **Python's `and`, `or` and `not` keywords don't work** with conditions. Using them raises a `TypeError` with a hint to use `&`, `|` and `~`.
- Type checkers accept `~(Model.field == value)` only on `Attr[...]` fields. On plain fields it runs fine but is reported as an error.

---

## 9. Memory lifecycle

### `Model.purge_expired()`

**NAME**
`purge_expired` — permanently delete records past their `ExpiresAt()` date.

**PHASE** 3

**SYNOPSIS**
```python
Model.purge_expired() -> int
```

**DESCRIPTION**
Expired records are already hidden from searches; this frees the space. Run it from a scheduled job (e.g. daily). It covers all users, since it's a maintenance task, so it doesn't need `.across_all()`.

**RETURNS** Number of records deleted.

**EXAMPLES**
```python
removed = Memory.purge_expired()
```

**SEE ALSO** `ExpiresAt()`

---

## 10. Embedding providers

### Built-in providers

**NAME**
Built-in embedding providers.

**PHASE** 2

**DESCRIPTION**
Chosen with `Embedded(provider=...)`.

| Provider name | Runs | Cost | Notes |
|---|---|---|---|
| `"sentence-transformers"` | On your machine (CPU or GPU) | Free | Downloads the model on first use. `all-MiniLM-L6-v2` is small and good for learning (384 dimensions) |
| `"openai"` | OpenAI's API | Paid per use | Needs `OPENAI_API_KEY`. Models like `text-embedding-3-small` |
| `"fake"` | In memory, instantly | Free | For tests: makes repeatable vectors from a hash of the text. Not meaningful for real search |

**EXAMPLES**
```python
content: str = Embedded(model="all-MiniLM-L6-v2")                              # local
content: str = Embedded(model="text-embedding-3-small", provider="openai")     # API
content: str = Embedded(model="fake-384", provider="fake")                     # unit tests
```

---

### `EmbeddingProvider`

**NAME**
`EmbeddingProvider` — the interface for writing your own provider.

**PHASE** 2

**SYNOPSIS**
```python
class EmbeddingProvider(Protocol):
    name: str
    dimensions: int
    def embed(self, texts: list[str]) -> list[list[float]]: ...
```

**DESCRIPTION**
Any object with these three members works: a `name` (stored in the collection to detect model changes), the number of `dimensions` per vector, and an `embed` method that turns a list of texts into a list of vectors **in the same order**.

**EXAMPLES**
```python
import requests

class MyCompanyEmbedder:
    name = "acme-embed-v2"
    dimensions = 768

    def embed(self, texts):
        r = requests.post("https://embed.internal.acme.com/v2", json={"texts": texts})
        return r.json()["vectors"]
```

**SEE ALSO** `caucel.register_embedder()`

---

### `caucel.register_embedder()`

**NAME**
`register_embedder` — make a custom provider available by name.

**PHASE** 2

**SYNOPSIS**
```python
caucel.register_embedder(provider_name: str, factory: Callable[[str], EmbeddingProvider]) -> None
```

**DESCRIPTION**
`factory` receives the `model` string from `Embedded(...)` and returns a provider.

**EXAMPLES**
```python
caucel.register_embedder("acme", lambda model: MyCompanyEmbedder())

class Memory(VectorModel):
    user_id: str = IsolationKey()
    content: str = Embedded(model="acme-embed-v2", provider="acme")
```

---

## 11. Migrations

From phase 4, changing a class doesn't mean deleting and reloading data. You change the class, generate a migration file, review it, and apply it. Migrations that need new vectors are applied **without downtime**: the library builds a new collection next to the old one, fills it, checks it, and switches over in one step (using the database's alias feature). The old collection is kept so you can roll back.

### `caucel.toml`

**NAME**
`caucel.toml` — project settings for the command-line tool.

**PHASE** 4

**SYNOPSIS**
```toml
[caucel]
models = "myapp.models"          # Python module where your VectorModel classes live
url = "http://localhost:6333"    # or set CAUCEL_URL in the environment
migrations = "migrations"        # folder for migration files
```

**NOTES** Secrets like API keys go in environment variables (`CAUCEL_API_KEY`), not in this file.

---

### `caucel makemigrations`

**NAME**
`caucel makemigrations` — compare your classes with the last migration and generate a new one.

**PHASE** 4

**SYNOPSIS**
```
caucel makemigrations [--name NAME] [--dry-run]
```

**DESCRIPTION**
Detects added, removed, renamed and changed fields, and embedding model changes, then writes a Python file into the migrations folder. Review it before applying; it's normal code you can edit. When a rename could also be "remove + add", it asks you which one you meant.

**OPTIONS**

| Option | Meaning |
|---|---|
| `--name NAME` | Name for the file (default: a description generated from the changes) |
| `--dry-run` | Print what would be generated, without writing a file |

**EXAMPLES**
```
$ caucel makemigrations --name add_expiry_and_bge
Created migrations/0002_add_expiry_and_bge.py:
  - AddField("expires_at", default=None)
  - ChangeEmbedding(field="content", model="bge-base-en-v1.5")   # requires re-embedding
```

**SEE ALSO** `caucel migrate`, Migration operations

---

### `caucel migrate`

**NAME**
`caucel migrate` — apply migrations that haven't run yet.

**PHASE** 4

**SYNOPSIS**
```
caucel migrate [TARGET] [--batch-size N] [--yes]
```

**DESCRIPTION**
Applies pending migrations in order, up to `TARGET` (a migration number like `0003`) or all of them. Progress is saved as it goes: if it's interrupted (laptop sleeps, network drops), running it again continues where it stopped. Searches keep working throughout.

**OPTIONS**

| Option | Meaning |
|---|---|
| `TARGET` | Stop after this migration (default: apply all) |
| `--batch-size N` | Records re-embedded per batch (default 100) |
| `--yes` | Don't ask for confirmation (for CI) |

**EXAMPLES**
```
$ caucel migrate
Applying 0002_add_expiry_and_bge
  Creating memories_v2 ............................ done
  Re-embedding 48,210 records ..................... 100%  (6m 12s)
  Verifying counts and sample searches ............ ok
  Switching alias memories → memories_v2 .......... done
  Keeping memories_v1 for rollback
```

**SEE ALSO** `caucel downgrade`, `caucel showmigrations`

---

### `caucel downgrade`

**NAME**
`caucel downgrade` — roll back to an earlier migration.

**PHASE** 4

**SYNOPSIS**
```
caucel downgrade TARGET [--yes]
```

**DESCRIPTION**
Undoes migrations after `TARGET`. When the old collection was kept, rolling back is instant: the alias simply points back to it. Records saved **after** the migration exist only in the new collection; the command warns about them and asks before continuing.

**EXAMPLES**
```
$ caucel downgrade 0001
Switching alias memories → memories_v1 .......... done
Warning: 312 records were saved after 0002 was applied and won't be visible. Continue? [y/N]
```

---

### `caucel showmigrations`

**NAME**
`caucel showmigrations` — list migrations and whether each has been applied.

**PHASE** 4

**SYNOPSIS**
```
caucel showmigrations
```

**EXAMPLES**
```
$ caucel showmigrations
[x] 0001_initial
[x] 0002_add_expiry_and_bge
[ ] 0003_add_tags
```

---

### Migration operations

**NAME**
Migration operations — the steps a migration file is made of.

**PHASE** 4

**SYNOPSIS**

| Operation | What it does | Needs re-embedding? |
|---|---|---|
| `AddField(name, default)` | Adds a field; existing records get `default` | No |
| `RemoveField(name)` | Removes a field from all records | No |
| `RenameField(old, new)` | Renames a field, keeping values | No |
| `AlterField(name, type=..., index=...)` | Changes a field's type or index; values are converted | No |
| `ChangeEmbedding(field, model, provider=...)` | Switches embedding model; builds a new collection and switches over | **Yes** |
| `RunPython(forward, backward=None)` | Your own code, for anything else (e.g. fill a new field from old data) | Depends |

**EXAMPLES**
A generated migration file:
```python
# migrations/0003_add_tags.py
from caucel.migrations import Migration, AddField, RunPython

def guess_tags(memory):
    if "travel" in memory.content.lower():
        memory.tags = ["travel"]
    return memory

class M(Migration):
    depends_on = "0002_add_expiry_and_bge"
    operations = [
        AddField("tags", default=[]),
        RunPython(forward=guess_tags),
    ]
```

---

## 12. Errors

All errors inherit from `caucel.CaucelError`, so `except caucel.CaucelError` catches any of them.

| Error | Raised when | How to fix |
|---|---|---|
| `IsolationRequiredError` | A class has an `IsolationKey()` and a search, query, update or delete didn't call `.within()` or `.across_all()` | Add `.within(user_id)`, or `.across_all()` if crossing users is intended |
| `ConditionRequiredError` | `update()` or `delete()` has no condition at all | Add `.where()` or `.within()`. To delete everything, use `drop_collection(confirm=True)` |
| `ConfirmationRequiredError` | `drop_collection()` without `confirm=True` | Pass `confirm=True` if you really mean it |
| `EmbeddingMismatchError` | The class's embedding model or vector size differs from what built the collection | Run `caucel makemigrations` and `caucel migrate` |
| `MigrationRequiredError` | The class has changed since the last applied migration | Run `caucel makemigrations` and `caucel migrate` |
| `CollectionNotFoundError` | The collection doesn't exist | `Model.create_collection()` or `caucel migrate` |
| `CollectionExistsError` | `create_collection(if_not_exists=False)` on an existing collection | Use the default `if_not_exists=True` |
| `NotFoundError` | `.get(id)` found nothing (or the record belongs to another user) | Check the ID and the `.within()` value |
| `UnsupportedFeatureError` | The connected database can't do what was asked (e.g. nested fields on Pinecone) | Check `engine.capabilities`; change the design or the database |
| `ValidationError` | An object's values have the wrong type (from Pydantic) | Fix the values |
| `AttributeError` | A field name doesn't exist, e.g. `Memory.usr_id` (standard Python error, raised immediately) | Fix the typo; your editor underlines it too |

**EXAMPLES**
```python
import caucel

try:
    Memory.search("hobbies").all()
except caucel.IsolationRequiredError as e:
    print(e)
# Memory has an isolation key (user_id). Call .within(<user_id>) to search one user's
# data, or .across_all() to search everyone's on purpose.
```

---

## 13. Escape hatches

### `Model.raw_client()`

**NAME**
`raw_client` — the database's own client, for features caucel doesn't cover.

**PHASE** 1

**SYNOPSIS**
```python
Model.raw_client() -> Any            # e.g. a qdrant_client.QdrantClient
Model.collection_name -> str         # the real collection name (follows aliases)
```

**DESCRIPTION**
Returns the underlying client so you're never stuck waiting for caucel to support something. Anything done this way skips caucel's checks, including isolation, so use it carefully.

**EXAMPLES**
```python
client = Memory.raw_client()
client.create_snapshot(collection_name=Memory.collection_name)    # Qdrant backup
```

---

### `engine.capabilities`

**NAME**
`capabilities` — what the connected database supports.

**PHASE** 5

**SYNOPSIS**
```python
engine.capabilities -> Capabilities
```

**DESCRIPTION**
Each adapter declares what it can do, so you can check before relying on a feature, and so caucel can raise `UnsupportedFeatureError` with a clear message instead of failing in a confusing way.

| Flag | Meaning |
|---|---|
| `nested_fields` | Fields can hold nested objects |
| `aliases` | Zero-downtime migrations by switching an alias |
| `native_multitenancy` | The database has its own per-tenant optimization that the isolation key can use |
| `hybrid_search` | Combines meaning search with keyword search |
| `max_payload_bytes` | Size limit per record (e.g. 40 KB of metadata on Pinecone), or `None` |

**EXAMPLES**
```python
engine = caucel.connect("postgresql://localhost/app")
if not engine.capabilities.aliases:
    print("Migrations on this database will need a short pause in writes")
```

---

## 14. Async

### `caucel.aio`

**NAME**
`caucel.aio` — the same API for async code (FastAPI, async agent frameworks).

**PHASE** 6 (planned)

**SYNOPSIS**
```python
from caucel import aio
await aio.connect(url, **same_options)
```

**DESCRIPTION**
With an async engine, everything that talks to the database must be awaited: `save()`, `save_many()`, `delete()`, `.all()`, `.first()`, `.get()`, `.count()`, `.run()`. Builder methods (`.where()`, `.within()`, `.limit()`...) are unchanged. `async for` streams results.

**EXAMPLES**
```python
from caucel import aio

await aio.connect("http://localhost:6333")

memories = await Memory.search("weekend plans").within("user-42").limit(5).all()
await Memory(user_id="user-42", kind="event", created_at=datetime.now(),
             content="Hiking on Saturday").save()

async for m in Memory.query().within("user-42"):
    print(m.content)
```
