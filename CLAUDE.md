# CLAUDE.md: caucel project context

This file gives Claude Code (and any contributor) the context of the project: what it is, the decisions made and why, and the rules every change follows. Read `docs/project-overview.md` and `docs/api-reference.md` before making design changes.

## What this project is

A Python library that is an **ORM for vector databases**. Developers describe their data as Python classes (built on Pydantic v2), then save, search and evolve that data in any supported vector DB without learning each database's own API.

**Main use case: long-term memory for AI apps and agents.** For example, an assistant saves facts per user ("Is vegetarian since 2024", "Allergic to peanuts") and later searches them by meaning ("what should I cook tonight?").

**What makes it different** (competitors already cover pieces; see `docs/project-overview.md`, section 4):
1. **Your class is the single source of truth.** It defines the data, drives save/search on any supported backend, and **migrations are generated from class changes** (like Django `makemigrations`), including embedding-model changes with zero downtime (new collection + alias swap).
2. **Optional, enforced data isolation.** A field marked `IsolationKey()` makes every search, update and delete require `.within(value)` or an explicit `.across_all()`. A forgotten filter becomes an error instead of a data leak.

## Status

- **Design: done** (both docs). **Phases 0 and 1: done**, tested on in-process Qdrant and on a real Qdrant server (v1.20.3), and in CI on GitHub with Python 3.10–3.14. `main` is protected by a ruleset: every change goes through a pull request with CI passed ✅ (see `.github/CONTRIBUTING.md`).
- **Next: Phase 2.** See "What to do next" below.

## Key decisions (and why)

| Decision | Reason |
|---|---|
| **Python first** | Most job demand; the AI ecosystem (sentence-transformers, Pydantic, every vector DB client) lives there; language features (descriptors, metaclasses, operator overloading) suit ORMs. TypeScript maybe later; Go only for a possible CLI |
| **Pydantic v2 as the base of `VectorModel`** | Free validation; developers already know it |
| **Qdrant is the first adapter** (not a lock-in) | Free at every level (in-process `:memory:` mode, Docker, free cloud tier), loose payload, strong filtering, aliases for migrations, Apache 2.0 |
| **pgvector is the second adapter** (phase 5) | Strict schema, to stress-test the abstraction that Qdrant's loose payload won't |
| **Use case: AI agent memory** | Chosen after trying SRE runbooks, then product search. Product search was rejected because its data is mostly SQL data plus extras; memory is native vector data, needs isolation, and changes embedding models often |
| **`IsolationKey()` + `.within()` + `.across_all()`** | Names chosen deliberately: "isolation" signals a security boundary. Rejected: `TenantKey` (sounds like customer orgs only), `ScopeKey` (too soft, overloaded), `PartitionKey` (means performance in DBs like Cosmos DB and Milvus) |
| **Isolation is optional** | Single-user or shared-knowledge apps don't need it |
| **Regions/zones are NOT isolation** | They're about data placement; handled with separate connections/deployments or normal fields |
| **Vector field: `embedding: list[float] = Vector(384)`** | Standard typed-Python form (type on the left, options on the right, like `Field()`). The earlier `Vector[384]` ran fine but type checkers rejected it |
| **Optional `Attr[...]` for type-checked filters** (`price: Attr[float] = Field(index=True)`) | Keeps `Product.price.between(10, 50)` readable while passing mypy and Pylance (SQLAlchemy's `Mapped[...]` idea). Plain `price: float` stays allowed and works the same at runtime. Rejected: `col()` wrapper (easy to forget), filter functions like `between(Product.price, ...)` (less readable), `Col[...]` (sounds like SQL). Cost: defaults must be `Field(default=...)` |
| **Connection settings pass through `connect()`** | The database's own client owns the pool; caucel keeps one client per name and closes it. `connect(url, pool_size=..., timeout=...)` hands options to that client unchanged; server limits are set on the database. Adapters must reject unknown option names (in-process Qdrant silently ignores them). Open for phase 5: common option names every adapter translates |
| **Only values every database can store** | caucel rejects whole numbers beyond 64 bits, NaN/infinity (fields, vectors, filters, searches) and empty ids itself, so in-process and server behave the same. Found by fuzzing: a Qdrant server stores ints beyond 64 bits but can't read them back, and in-process Qdrant saves vectors with infinity. Not fixable: a server changes the last digit of ~1 in 10 full-precision decimals (documented: avoid `==` on computed decimals) |
| **Secrets never appear in error messages** | Error messages end up in logs. A password in a connection URL is shown as `***`; API keys are never included. Promised in `.github/SECURITY.md`, so keep it true |
| **Bulk `update()`/`delete()` need a condition; `drop_collection()` needs `confirm=True`; changes run only on `.run()`** | Safety by default |
| **Tests use LongMemEval** (ICLR 2025) | Real memory benchmark: 500 questions over long chat histories, with labels for which sessions hold the answer. Each question's history = one user, so isolation can be tested on real data |
| **Laptop-friendly** | Embedding model `all-MiniLM-L6-v2` (CPU, 384 dims); Qdrant in Docker with `mem_limit: 1g`, or Qdrant Cloud free tier; most tests need no Docker |

## Naming

**`caucel`** is the name of the package, the import (`import caucel`) and the GitHub repository (`ukfungr/caucel`). It's the Costa Rican name of the margay, a small wild cat that hunts at night and climbs any tree, like a library that finds memories by meaning and works with any vector database. Free on PyPI and npm when chosen (2026-12); a name is only reserved on PyPI once something is published, so check again before the first release.

Earlier names: `vorm` (vector + ORM), the working name, is taken on PyPI by an unrelated ORM; `vado` was considered and dropped.

## Terminology (keep these consistent in code, docs and messages)

- **Class / data class**: a user's `VectorModel` subclass (e.g. `Memory`). Never call it just "model".
- **Embedding model**: the AI model that turns text into vectors (e.g. `all-MiniLM-L6-v2`).
- **Collection**: the database's equivalent of a table; one per class.
- **Payload / fields**: the name→value data stored next to the vector.
- **Isolation key / boundary**: the field marked `IsolationKey()`.
- **Adapter**: the per-database backend (Qdrant, pgvector...).

## Architecture (layers)

1. **Models**: `VectorModel`, `Field()`, `Attr[...]`, `Vector(n)`, `Embedded()`, `IsolationKey()`, `ExpiresAt()`. Class attributes become field objects for filters; instance attributes are plain values.
2. **Query**: operator overloading builds an expression tree (`Memory.importance >= 3` → `Gte("importance", 3)`); `&`, `|`, `~` combine nodes; `__bool__` raises `TypeError` so `and`/`or` can't be misused. Builders: `search()`, `query()`, `update()`, `delete()`. Isolation check runs before anything is sent.
3. **Embedding providers**: `embed(texts) -> vectors`, `name`, `dimensions`. Built-ins: sentence-transformers, openai, fake.
4. **Engine**: `caucel.connect(url, name=...)` opens one long-lived connection per name (the client pools network connections); classes look theirs up by name on each use. `connect()` picks the adapter from a registry (`register_adapter()` or the `caucel.adapters` entry-point group), never by importing a database directly. Each database's client is an optional extra (`caucel[qdrant]`).
5. **Adapters**: one per database, each with a **compiler** from the expression tree to the DB's native query. Capability flags per adapter.
6. **Migrations** (phase 4): class diff → migration file → runner + CLI.

The tree must know nothing about any database. Adding a database = writing one adapter.

## Phases

| Phase | Scope |
|---|---|
| 0 | Learn: use Qdrant by hand with LongMemEval data, no library |
| **1 (done)** | `VectorModel`, plain fields, `Field()`, `Attr[...]`, `id`, `Vector(n)`; `create_collection`, `save`, `save_many`, `delete`; `search(vector=...)`, `query()`, `update()`, `delete()`; `.where/.limit/.offset/.order_by/.min_score`; `.all/.first/.get/.with_scores/.count/.run/.explain`; filter operators; Qdrant adapter only; embeddings passed in manually |
| **2 (current target)** | `Embedded()` auto-embedding, providers, model-mismatch detection |
| 3 | `IsolationKey()`, `.within()`, `.across_all()`, "forget me", `ExpiresAt()`, `purge_expired()` |
| 4 | Migrations: `makemigrations`, `migrate`, `downgrade`, `showmigrations`; zero-downtime alias swap; resumable |
| 5 | pgvector adapter, contract test suite across adapters, cross-DB migration |
| 6 | More adapters, hybrid search, async (`caucel.aio`), docs site, PyPI release |

The full API, with signatures and examples, is in `docs/api-reference.md`. Treat it as the spec, but it's a **proposal**: change it when implementation shows a better design, and update the doc in the same change.

## Testing strategy

- **Unit** (no DB, `FakeEmbedder`): class → schema mapping, expression tree, tree → Qdrant JSON compiler, validation, isolation checks. Milliseconds.
- **Integration**: real save/search/delete on Qdrant `:memory:`, and on a real Qdrant server in CI (a service container in `.github/workflows/ci.yml`).
- **Scenarios** (`tests/scenarios/`): the library is public, so besides AI memory it's tested as other apps would use it: a shop (`Product`: no users, price and stock filters), RAG documents (`DocChunk`: many chunks per file, reading order, replacing a file) and a photo library (`Photo`: 512 dimensions, `dot` distance). Each scenario must cover something the others don't. Docs and main examples stay on AI memory.
- **Fuzz** (`tests/test_fuzz.py`, Hypothesis): hostile and random inputs against the public API; every adapter must pass them (for pgvector: SQL injection). When a fuzz test finds a database quirk, fix it in caucel if possible, otherwise document it.
- **Regression tests: every fixed bug gets a test with its exact input**, so it can't come back unnoticed. For a bug found by fuzzing, pin the input with `@example(...)` on that fuzz test: the random inputs change every run, and the failures Hypothesis remembers stay in the local `.hypothesis/` folder, which CI never sees.
- **`tests/README.md`** lists every test in plain words; `tests/test_readme.py` fails if a test is missing from it.
- **CI** (`.github/workflows/ci.yml`, on every PR to `main`, which is the source of truth): ruff (incl. Bandit-style `S` rules), mypy + pyright, pytest on Python 3.10–3.14 with coverage ≥ 90%, tests on a real Qdrant server, pip-audit against OSV with CVE numbers (also the `embed` extra, resolved without installing), dependency review, gitleaks, SonarQube Cloud (off until `SONAR_TOKEN` is set); CodeQL in `codeql.yml`; the pull request title (Conventional Commits) in `pr-title.yml`; Dependabot weekly, with `chore(deps)`/`ci(deps)` titles. Actions are pinned to commit hashes. Details, vulnerability databases and the one-time GitHub settings: `.github/CONTRIBUTING.md`.
- **Type checking**: `mypy src tests` and pyright (`npx pyright --pythonpath .venv/bin/python src tests`) must both report no errors; tests that make a mistake on purpose carry a `# type: ignore[code]  # reason`.
- **End-to-end**: LongMemEval_S loaded through the library, one user per question. Metrics: Recall@10 and nDCG@10 against `answer_session_ids`. **Isolation check: no result may ever come from another user.** Use a ~50-question subset day to day; cache vectors on disk.
- LongMemEval license: MIT, confirmed in its repo. Still, don't commit dataset files; `caucel_bench.longmemeval` downloads them into `data/`.
- Baseline (phase 1, 50-question subset, `python -m caucel_bench.run`): **Recall@10 0.923, nDCG@10 0.827, 0 leaks**. Later phases must not lower it: `caucel_bench.run` fails below it (0.005 margin, for CPU differences), and `.github/workflows/bench.yml` runs it every Monday and on demand. Changing the baseline: update `BASELINE` in `run.py`, the numbers here and in `src/caucel_bench/README.md` (which explains how the scores are calculated).

## Coding conventions

- Python 3.10+ syntax (`X | None`), full type hints, `mypy --strict` clean.
- `ruff` for lint and format. `pytest` for tests.
- `src/` layout. Public API re-exported from `caucel/__init__.py`.
- Every public function/class gets a docstring that matches its entry in `docs/api-reference.md`.
- Never commit secrets; read API keys from environment variables.
- Commit messages and pull request titles follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) (`feat:`, `fix(qdrant):`, `docs:`...; types and examples in `.github/CONTRIBUTING.md`). Pull requests are squash-merged, so the title becomes the commit on `main`; `pr-title.yml` checks it, and a `pre-commit` hook checks commits locally.

## How to work on this project

- Ask before big direction changes (use case, naming, architecture).
- Use one example domain (AI memory) consistently in docs and examples; don't switch without asking.
- If a change corrects something a doc or an earlier answer said, say so plainly.

## Rules for every change

1. **Update the documentation in the same change.** Before finishing, search every doc for what you changed (names, signatures, behaviour, numbers) and update it:
   - `docs/api-reference.md` (the spec), `docs/project-overview.md`, `README.md`, `CLAUDE.md`
   - `tests/README.md` (the list of tests) and `.github/CONTRIBUTING.md` (how to contribute, and the CI pipeline), `.github/SECURITY.md` (security policy)
   - the **Documentation** list in `README.md`, which must link every document in the repository (`test_readme.py` checks it, and that every link between documents works)
   - docstrings, which must match `docs/api-reference.md`
   - `docs/how-it-works.html`
   - `src/caucel_bench/README.md` (the benchmark, its scores and baseline)

   If you correct something a doc said, say so plainly.
2. **Update the tests in the same change.** Add or adjust tests for new and changed behaviour, including the error cases. List every new test in `tests/README.md` (`test_readme.py` fails otherwise). Then run every check CI runs: `ruff check .`, `ruff format --check .`, `mypy src tests`, pyright, and `pytest --cov`. Report the results honestly, including anything skipped.
3. **Tests that need a Qdrant server** (`CAUCEL_TEST_URL`): start Docker with modest resources, never all of the machine (with Colima: `colima start --cpu 2 --memory 2 --disk 20`). Run `docker compose up -d qdrant` (capped at 1 CPU and 1 GB) and `CAUCEL_TEST_URL=http://localhost:6333 pytest`. **When finished, always shut it down:** `docker compose down`, then stop Docker (`colima stop`).

## What to do next

1. **Phase 2:** `Embedded()`, embedding providers and model-mismatch detection. Then switch `caucel_bench.run` to it and compare with the baseline.
