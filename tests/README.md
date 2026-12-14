# Tests

Every test in this folder and what it checks. How CI runs them: [`.github/CONTRIBUTING.md`](../.github/CONTRIBUTING.md).

```bash
pytest                                              # all tests, in-process Qdrant (about 1 second)
pytest --cov                                        # the same, with a coverage report
CAUCEL_TEST_URL=http://localhost:6333 pytest          # against a real Qdrant server (docker compose up -d)
pytest tests/scenarios                              # only the scenarios
pytest --collect-only -q                            # list every test by name
```

No test needs an embedding model or a download: vectors are short lists written by hand, where each
number stands for one idea (for example `[warm, waterproof, sporty]`).

Search quality on real data (an embedding model and the LongMemEval dataset) is measured separately by
[`src/caucel_bench/`](../src/caucel_bench/README.md), every Monday in CI and with `python -m caucel_bench.run`.

**Keep this file up to date.** `test_readme.py` fails if a test function isn't listed here.

## Contents

| File | What it covers | Needs a database |
|---|---|---|
| [`test_smoke.py`](#test_smokepy) | The package imports | No |
| [`test_model.py`](#test_modelpy) | Defining classes: fields, vector, `Attr`, validation | No |
| [`test_expressions.py`](#test_expressionspy) | Filters become a tree of conditions | No |
| [`test_qdrant_compiler.py`](#test_qdrant_compilerpy) | The tree becomes Qdrant's filter format | Only the last test |
| [`test_engine.py`](#test_enginepy) | Connecting, adapters, named connections | Mostly no |
| [`test_database.py`](#test_databasepy) | Saving, searching, filtering, updating, deleting | Yes |
| [`scenarios/`](#scenarios) | The library used as different kinds of apps | Yes |
| [`test_fuzz.py`](#test_fuzzpy) | Thousands of random and hostile inputs | Yes |
| [`test_readme.py`](#test_readmepy) | This file lists every test; the main README links every document; no broken links | No |

The shared test class `Memory` and the fixtures `db`, `memories` and `fresh` live in
[`conftest.py`](conftest.py).

---

## `test_smoke.py`

| Test | Checks that... |
|---|---|
| `test_package_imports` | `import caucel` works and reports its version |

## `test_model.py`

Defining a class, without touching a database.

| Test | Checks that... |
|---|---|
| `test_class_attributes_are_fields_and_object_attributes_are_values` | `Memory.kind` builds filters, while `memory.kind` is a plain value like `"fact"` |
| `test_unknown_field_is_an_error` | A typo like `Memory.usr_id` raises an error that lists the real fields |
| `test_objects_are_validated_on_creation_and_assignment` | A vector of the wrong length, or `importance = "high"`, is rejected |
| `test_schema_comes_from_the_class` | Collection name, vector size, distance and indexes are read from the class |
| `test_subclasses_keep_parent_fields` | A subclass inherits fields and gets its own collection |
| `test_exactly_one_vector_is_required` | A class with no vector, or two, is rejected when it's defined |
| `test_names_used_by_caucel_are_rejected` | A field can't be called `query`, `search`... (names caucel uses) |
| `test_plain_fields_and_attr_fields_behave_the_same` | `price: float` and `price: Attr[float]` validate, store and filter the same way |
| `test_vectors_must_be_declared_clearly` | A vector must be `list[float] = Vector(n)` with `n` above 0 |
| `test_default_factory_gives_each_object_its_own_value` | `Field(default_factory=list)` gives each object its own empty list |

## `test_expressions.py`

Filters are built in Python, before any database is involved.

| Test | Checks that... |
|---|---|
| `test_comparisons_build_a_tree` | `Memory.importance >= 3` becomes `Gte("importance", 3)`; `&`, `\|`, `~`, `between`, `in_` combine correctly |
| `test_python_and_or_not_are_rejected` | `a and b` and `1 < x < 5` raise an error (they would silently drop a condition) |
| `test_wrong_values_are_rejected` | `importance == "high"`, `== None` and `in_("fact")` raise clear errors |
| `test_where_rejects_a_comparison_made_on_an_object` | `.where(True)` (comparing an object's value, not the class's field) is caught |

## `test_qdrant_compiler.py`

The filter tree translated to Qdrant's JSON format.

| Test | Checks that... |
|---|---|
| `test_no_conditions_means_no_filter` | No conditions sends no filter at all |
| `test_equality_and_ranges` | `==` becomes a match and `>=` becomes a range |
| `test_and_or_not` | `\|` becomes `should`, `~` becomes `must_not`, nesting is kept |
| `test_dates_without_timezone_are_utc` | A date without a timezone is sent as UTC |
| `test_sorting_needs_an_indexed_number_or_date` | Sorting by a text or unindexed field gives a clear error |

## `test_engine.py`

Connections. Most tests use a fake adapter instead of a database.

| Test | Checks that... |
|---|---|
| `test_importing_caucel_does_not_load_any_database_client` | `import caucel` doesn't load Qdrant's client (only connecting does) |
| `test_the_backend_is_guessed_from_the_url` | `:memory:`, a folder and `http://` mean Qdrant; `postgresql://` means pgvector |
| `test_connect_picks_the_adapter_by_name` | `connect()` builds the right adapter and passes the URL, key and options on |
| `test_unknown_and_broken_adapters` | A missing or broken adapter gives an error that says what to install |
| `test_classes_find_their_connection_by_name_when_used` | `engine="eu"` works even if the class is defined before connecting |
| `test_reconnecting_with_the_same_name_replaces_and_closes_the_old_connection` | Connecting twice with one name closes the first connection |
| `test_a_server_that_cannot_be_reached` | An unreachable server raises `ConnectionError` |
| `test_pool_and_timeout_options_reach_the_database_client` | `connect(url, pool_size=20, timeout=30)` hands those options to Qdrant's client unchanged |
| `test_in_process_qdrant_accepts_and_ignores_pool_options` | The same options work with `":memory:"` (no network, so no pool), so test and production code can match |
| `test_error_messages_never_show_a_password_from_the_url` | A password in the connection URL appears as `***` in error messages (they end up in logs); the API key never appears |
| `test_a_misspelled_option_is_an_error_everywhere` | `pool_sise=20` fails with "Did you mean 'pool_size'?", both in-process and for a server. In-process Qdrant would otherwise ignore it silently |

## `test_database.py`

Real saves and searches, using the `Memory` class: three memories for `user-42`, one for `user-7`.

| Test | Checks that... |
|---|---|
| `test_save_and_load_gives_back_the_same_object` | What you save is exactly what you load |
| `test_saving_the_same_id_replaces_the_record` | Saving an existing `id` replaces it instead of adding a copy |
| `test_search_returns_closest_first` | Search results come closest first, with scores |
| `test_search_filters_and_min_score` | Search respects filters and `.min_score()` |
| `test_filters` | Each filter operator returns the right records (14 cases: text, numbers, dates, lists, empty values, ids, or) |
| `test_sorting_and_paging` | `.order_by()`, `.limit()` and `.offset()` |
| `test_paging_without_sorting_covers_everything_once` | Pages without sorting never repeat or skip a record |
| `test_first_and_get` | `.first()` gives `None` when nothing matches; `.get()` raises `NotFoundError` |
| `test_builders_are_not_changed_by_chaining` | Adding `.where()` makes a new query; the original stays the same |
| `test_bulk_update` | `Memory.update(...).where(...).run()` changes only matching records and returns how many |
| `test_bulk_update_checks_fields_and_values` | Unknown fields, wrong types and changing the vector are rejected |
| `test_bulk_delete` | `Memory.delete().where(...).run()` deletes only matching records |
| `test_delete_one_object` | `memory.delete()` deletes one record |
| `test_bulk_changes_need_a_condition` | `update()` or `delete()` without `.where()` is refused, so nothing is changed by accident |
| `test_large_reads_go_through_every_page` | 600 records come back complete and in order |
| `test_collection_management` | Creating twice, dropping without `confirm=True`, and using a dropped collection give clear errors |
| `test_euclidean_scores_are_higher_when_closer` | With `euclidean` distance, closer still means a higher score |
| `test_more_requests_than_connections_wait_their_turn` | **Server only.** 8 searches at once on a pool of 2 connections: they wait for a free connection, none fail |

## Scenarios

caucel is a public library, so besides AI memory it's tested the way other kinds of apps would use
it. Each scenario covers something the others don't.

### `scenarios/test_products.py`: a shop

Everyone searches one catalogue (no users), with price and stock filters.
Vector: `[warm, waterproof, sporty]`.

| Test | Checks that... |
|---|---|
| `test_everyone_searches_the_same_catalogue` | "Warm waterproof jacket" finds the rain jacket, without any user filter |
| `test_search_with_a_budget` | Meaning + price between 10 and 50 + in stock: the sold-out wool hat is left out |
| `test_shop_filters` | Shop filters (10 cases: in stock, price ranges, category, colors, missing rating, and, not) |
| `test_sort_by_price` | Cheapest first, and the most expensive one |
| `test_a_sale_changes_one_product` | Changing one product's price and saving it |
| `test_a_category_sells_out` | One bulk update marks a whole category out of stock |

### `scenarios/test_documents.py`: documents for RAG

Files split into chunks, searched by meaning and passed to an LLM.
Vector: `[holidays, salary, notice period]`.

| Test | Checks that... |
|---|---|
| `test_finds_the_relevant_chunks_in_every_file` | "How many holidays?" finds the right chunk in each file |
| `test_asks_one_file_only` | The same question, limited to one file |
| `test_fetches_the_chunks_around_a_match` | The chunk before and after a match can be fetched, in order, for context |
| `test_saving_a_file_again_does_not_duplicate_it` | Re-saving a file replaces its chunks instead of adding copies |
| `test_replacing_a_file_that_got_shorter` | Old chunks of a changed file are deleted; other files aren't touched |
| `test_a_long_file_reads_back_in_order` | 300 chunks saved in random order come back in reading order |

### `scenarios/test_photos.py`: "find photos like this one"

512-number vectors (like image models produce), and `dot` distance instead of `cosine`.
Vector: number 0 = beach, 1 = mountains, 2 = cat.

| Test | Checks that... |
|---|---|
| `test_more_like_this_photo` | Starting from a saved photo, the most similar other photos come first |
| `test_dot_scores_grow_with_vector_length` | With `dot`, scores can go above 1 |
| `test_vectors_must_have_512_numbers` | A vector of the wrong size is rejected, in search and when creating a photo |
| `test_photos_from_a_trip_newest_first` | Photos between two dates, newest first |
| `test_similar_photos_within_an_album` | Similar photos, limited to one album's favorites |

## `test_fuzz.py`

**Fuzz tests**: [Hypothesis](https://hypothesis.readthedocs.io) generates random and hostile inputs (any unicode text, quotes, control characters, SQL and JSON fragments, huge numbers, NaN, infinity) and each test checks a rule that must hold for all of them. 100 inputs per test in-process, 30 against a server. When a rule breaks, Hypothesis shrinks the input to the smallest one that fails and prints it.

| Test | Checks that, for any input... |
|---|---|
| `test_any_text_is_stored_and_matched_exactly` | Text comes back unchanged and `==` finds exactly that record: nothing is escaped wrongly or treated as part of a query |
| `test_any_id_round_trips` | Any non-empty text works as an id, and `.get()` finds exactly that record |
| `test_an_empty_id_is_rejected` | `id=""` is rejected (almost always a bug) |
| `test_whole_numbers_are_stored_exactly_or_rejected` | Whole numbers inside the 64-bit range come back exactly; bigger ones are rejected, also in filters |
| `test_decimal_numbers_are_stored_exactly_or_rejected` | Decimals come back equal (a server may change the 17th digit); NaN and infinity are rejected, also in filters |
| `test_vectors_with_nan_or_infinity_never_reach_the_database` | Vectors with NaN or infinity are rejected when saving and when searching |
| `test_in_finds_exactly_the_matching_records` | `.in_()` with any list of texts finds exactly the matching records |
| `test_any_unknown_field_name_is_an_error` | Only real fields can be used in filters |
| `test_any_unknown_connect_option_is_an_error` | Any option Qdrant's client doesn't have is rejected |

Besides the random inputs, each test also runs **fixed inputs** every time, pinned with `@example(...)`: the exact values that caused bugs (regression tests), plus the edges around them. Numbers: `2**63` and `-(2**63) - 1` (rejected), `INT_MAX` and `INT_MIN` (still work). Decimals: infinity, minus infinity and NaN. Vectors: infinity, minus infinity or NaN in any position. Random inputs change every run, so without them CI might never retry a bug that was fixed.

What they found when first run, all fixed or documented:
- A Qdrant server **stores whole numbers beyond 64 bits but can't read them back**: every search returning that record failed. caucel now rejects them.
- In-process Qdrant **saved vectors containing infinity**, which a server rejects. caucel now rejects NaN and infinity everywhere.
- A Qdrant server changes the **last digit of about 1 in 10 full-precision decimals**. Not fixable in caucel; documented under "Plain fields" in `docs/api-reference.md`.

## `test_readme.py`

| Test | Checks that... |
|---|---|
| `test_every_test_is_listed_in_the_readme` | Every test function in this folder appears in this file |
| `test_the_main_readme_links_every_document` | Every document in the repository (Markdown files, and the HTML pages in `docs/`) is linked from the main README |
| `test_links_between_documents_work` | Every link from a document to another file points to a file that exists, so moving a file can't silently break links |

---

## CI

Every pull request to `main` runs these tests (on Python 3.10 to 3.14, in-process and on a real
Qdrant server), plus linting, type checking, coverage and security scans. See
[`.github/CONTRIBUTING.md`](../.github/CONTRIBUTING.md).
