"""Connections: caucel.connect(), Engine, and the list of database adapters.

Connect once when the program starts and close when it ends. connect() creates the database's own
client, which keeps a pool of network connections (in-process Qdrant has none: there's no network).
Every save or search borrows a connection from that pool and gives it back right away. caucel only
keeps one client per connection name and closes it; pool size and timeouts are options of the
database's client, passed through connect().

Nothing in this file knows any particular database. connect() picks an adapter by name from
`_adapters`, or from another installed package that declares one (see register_adapter()).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from importlib import import_module
from importlib.metadata import entry_points
from typing import Any, cast

from caucel.adapters.base import Adapter
from caucel.errors import CaucelError, UnsupportedFeatureError

DEFAULT = "default"
ENTRY_POINT_GROUP = "caucel.adapters"

AdapterFactory = Callable[..., Adapter]

# Built-in adapters, written as "module:Class" so that a database's client library is only
# imported when someone connects to that database.
_adapters: dict[str, str | AdapterFactory] = {
    "qdrant": "caucel.adapters.qdrant:QdrantAdapter",
}
_BUILT_IN = frozenset(_adapters)

# Which backend a URL scheme means. URLs without a scheme (":memory:", a folder) and http(s)://
# mean Qdrant; other HTTP databases need backend=... .
_SCHEMES = {"postgresql": "pgvector", "postgres": "pgvector"}

# Open connections, by name. Classes look theirs up here each time they use the database.
_engines: dict[str, Engine] = {}
_lock = threading.Lock()


class Engine:
    """A connection to one database. Returned by caucel.connect()."""

    def __init__(self, adapter: Adapter, name: str) -> None:
        self.adapter = adapter
        self.name = name

    def __repr__(self) -> str:
        return f"Engine(name={self.name!r}, adapter={type(self.adapter).__name__})"

    def close(self) -> None:
        """Close the connection and forget its name."""
        with _lock:
            if _engines.get(self.name) is self:
                del _engines[self.name]
        self.adapter.close()

    def __enter__(self) -> Engine:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def connect(
    url: str,
    *,
    backend: str | None = None,
    name: str = DEFAULT,
    api_key: str | None = None,
    **options: Any,
) -> Engine:
    """Open a connection and store it under `name`. Classes use "default" unless they say otherwise.

    url is ":memory:" (in-process, nothing saved), a folder path (in-process, saved to disk) or the
    address of a database server. Other options, such as pool_size and timeout, go to the
    database's own client unchanged; a misspelled one raises TypeError. Connecting again with the
    same name replaces the previous connection and closes it.
    """
    adapter = _adapter_factory(backend or _guess_backend(url))(url, api_key=api_key, **options)
    engine = Engine(adapter, name)
    with _lock:
        previous = _engines.get(name)
        _engines[name] = engine
    if previous is not None:
        previous.close()
    return engine


def get_engine(name: str = DEFAULT) -> Engine:
    """The open connection with this name."""
    with _lock:
        engine = _engines.get(name)
    if engine is not None:
        return engine
    if name == DEFAULT:
        raise CaucelError("Not connected to a database. Call caucel.connect(url) first.")
    raise CaucelError(
        f"No connection named {name!r}. Call caucel.connect(url, name={name!r}) first."
    )


def register_adapter(backend: str, adapter: str | AdapterFactory) -> None:
    """Make an adapter available as connect(url, backend=backend).

    adapter is a class (or function) called as adapter(url, api_key=..., **options), or a
    "module:Class" string imported on first use. Packages can also declare adapters without code,
    in their pyproject.toml:

        [project.entry-points."caucel.adapters"]
        mydb = "caucel_mydb:MyDbAdapter"
    """
    _adapters[backend] = adapter


def _guess_backend(url: str) -> str:
    scheme = url.split("://")[0] if "://" in url else ""
    if scheme in ("", "http", "https"):
        return "qdrant"
    return _SCHEMES.get(scheme, scheme)


def _adapter_factory(backend: str) -> AdapterFactory:
    target = _adapters.get(backend) or _from_installed_packages(backend)
    if target is None:
        available = sorted({*_adapters, *(ep.name for ep in entry_points(group=ENTRY_POINT_GROUP))})
        raise UnsupportedFeatureError(
            f"No adapter for {backend!r}. Available: {', '.join(available)}"
        )
    if not isinstance(target, str):
        return target
    module, _, attribute = target.partition(":")
    try:
        return cast(AdapterFactory, getattr(import_module(module), attribute))
    except ImportError as error:
        hint = f" Install it with: pip install 'caucel[{backend}]'" if backend in _BUILT_IN else ""
        raise ImportError(f"The {backend!r} adapter can't be loaded: {error}.{hint}") from error


def _from_installed_packages(backend: str) -> str | None:
    for entry_point in entry_points(group=ENTRY_POINT_GROUP, name=backend):
        return entry_point.value
    return None
