"""caucel: an ORM for vector databases. See docs/api-reference.md."""

from pydantic import ValidationError

from caucel.engine import Engine, connect, get_engine, register_adapter
from caucel.errors import (
    CaucelError,
    CollectionExistsError,
    CollectionNotFoundError,
    ConditionRequiredError,
    ConfirmationRequiredError,
    NotFoundError,
    UnsupportedFeatureError,
)
from caucel.fields import Attr, Field, Vector
from caucel.model import VectorModel

__version__ = "0.0.1"

__all__ = [
    "Attr",
    "CollectionExistsError",
    "CollectionNotFoundError",
    "ConditionRequiredError",
    "ConfirmationRequiredError",
    "Engine",
    "Field",
    "NotFoundError",
    "UnsupportedFeatureError",
    "ValidationError",
    "Vector",
    "VectorModel",
    "CaucelError",
    "__version__",
    "connect",
    "get_engine",
    "register_adapter",
]
