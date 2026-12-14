"""Connections: picking an adapter, named connections, opening and closing."""

import subprocess
import sys
from collections.abc import Iterator
from typing import Any

import pytest
from conftest import Memory, make

import caucel
from caucel import Vector, VectorModel
from caucel import engine as engine_module
from caucel.adapters.qdrant import QdrantAdapter


class FakeAdapter:
    """Stands in for a database adapter. Only remembers how it was created and closed."""

    def __init__(self, url: str, api_key: str | None = None, **options: Any) -> None:
        self.url, self.api_key, self.options = url, api_key, options
        self.closed = False

    def close(self) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def separate_registries(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Each test gets its own list of adapters and connections."""
    monkeypatch.setattr(engine_module, "_adapters", dict(engine_module._adapters))
    monkeypatch.setattr(engine_module, "_engines", {})
    yield


def test_importing_caucel_does_not_load_any_database_client() -> None:
    code = "import sys, caucel; print('qdrant_client' in sys.modules)"
    output = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert output.stdout.strip() == "False"


@pytest.mark.parametrize("url", [":memory:", "./data/qdrant", "http://localhost:6333"])
def test_the_backend_is_guessed_from_the_url(url: str) -> None:
    assert engine_module._guess_backend(url) == "qdrant"
    assert engine_module._guess_backend("postgresql://localhost/app") == "pgvector"


def test_connect_picks_the_adapter_by_name() -> None:
    with caucel.connect(":memory:") as engine:
        assert isinstance(engine.adapter, QdrantAdapter)

    caucel.register_adapter("fake", FakeAdapter)  # type: ignore[arg-type]  # a partial adapter
    with caucel.connect("fake://somewhere", api_key="secret", timeout=5) as engine:
        assert isinstance(engine.adapter, FakeAdapter)
        assert (engine.adapter.api_key, engine.adapter.options) == ("secret", {"timeout": 5})
        assert caucel.get_engine() is engine


def test_unknown_and_broken_adapters() -> None:
    with pytest.raises(caucel.UnsupportedFeatureError, match="No adapter for 'pgvector'"):
        caucel.connect("postgresql://localhost/app")
    caucel.register_adapter("broken", "caucel_not_installed:Adapter")
    with pytest.raises(ImportError, match="'broken' adapter can't be loaded"):
        caucel.connect("x", backend="broken")


def test_classes_find_their_connection_by_name_when_used() -> None:
    class Note(VectorModel, engine="eu"):  # defined before that connection exists
        embedding: list[float] = Vector(3)

    with pytest.raises(caucel.CaucelError, match="No connection named 'eu'"):
        Note.query().count()

    with caucel.connect(":memory:"), caucel.connect(":memory:", name="eu"):
        Note.create_collection()
        Memory.create_collection()
        Note(embedding=[1, 0, 0]).save()
        make("a").save()
        assert caucel.get_engine("eu").adapter.collection_exists("note")
        assert not caucel.get_engine().adapter.collection_exists("note")


def test_reconnecting_with_the_same_name_replaces_and_closes_the_old_connection() -> None:
    caucel.register_adapter("fake", FakeAdapter)  # type: ignore[arg-type]  # a partial adapter
    old = caucel.connect("fake://a")
    new = caucel.connect("fake://b")
    assert old.adapter.closed and not new.adapter.closed  # type: ignore[attr-defined]
    assert caucel.get_engine() is new
    old.close()  # closing the old one again must not remove the new one
    assert caucel.get_engine() is new
    new.close()
    with pytest.raises(caucel.CaucelError, match="Call caucel.connect"):
        caucel.get_engine()


def test_a_server_that_cannot_be_reached() -> None:
    with pytest.raises(ConnectionError):
        caucel.connect("http://localhost:1", check_compatibility=False)


class RecordingQdrantClient:
    """Stands in for Qdrant's client: remembers what it was created with, needs no server."""

    created_with: dict[str, Any] = {}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        RecordingQdrantClient.created_with = kwargs

    def get_collections(self) -> None:
        pass

    def close(self) -> None:
        pass


def test_pool_and_timeout_options_reach_the_database_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """caucel doesn't read pool_size or timeout: it hands them to Qdrant's client unchanged."""
    monkeypatch.setattr("caucel.adapters.qdrant.QdrantClient", RecordingQdrantClient)
    with caucel.connect("http://db.example:6333", api_key="key", pool_size=20, timeout=30):
        assert RecordingQdrantClient.created_with == {
            "url": "http://db.example:6333",
            "api_key": "key",
            "pool_size": 20,
            "timeout": 30,
        }


def test_in_process_qdrant_accepts_and_ignores_pool_options() -> None:
    """The same connect() call works in tests, where there's no network and so no pool."""
    with caucel.connect(":memory:", pool_size=20, timeout=30):
        Memory.create_collection()
        make("a").save()
        assert Memory.query().count() == 1


@pytest.mark.parametrize("url", [":memory:", "http://db.example:6333"])
def test_a_misspelled_option_is_an_error_everywhere(url: str) -> None:
    """In-process Qdrant would silently ignore it: tests would pass and production would not."""
    with pytest.raises(
        TypeError, match="Unknown Qdrant option 'pool_sise'. Did you mean 'pool_size'?"
    ):
        caucel.connect(url, pool_sise=20)


@pytest.mark.filterwarnings("ignore:Api key is used with an insecure connection")
@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("http://admin:s3cr3t-pass@localhost:1", "http://admin:***@localhost:1"),
        ("http://localhost:1", "http://localhost:1"),
    ],
)
def test_error_messages_never_show_a_password_from_the_url(url: str, shown: str) -> None:
    """Error messages end up in logs, so a password in the URL is replaced with ***."""
    with pytest.raises(ConnectionError) as error:
        caucel.connect(url, api_key="my-api-key", check_compatibility=False)
    message = str(error.value)
    assert shown in message
    assert "s3cr3t-pass" not in message and "my-api-key" not in message
