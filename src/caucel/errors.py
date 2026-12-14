"""Every error caucel raises on purpose. They all inherit from CaucelError."""


class CaucelError(Exception):
    """Base class for all caucel errors."""


class ConditionRequiredError(CaucelError):
    """An update() or delete() has no condition, so it would touch every record."""


class ConfirmationRequiredError(CaucelError):
    """drop_collection() was called without confirm=True."""


class CollectionNotFoundError(CaucelError):
    """The collection doesn't exist in the database."""


class CollectionExistsError(CaucelError):
    """The collection already exists."""


class NotFoundError(CaucelError):
    """No record has the requested id."""


class UnsupportedFeatureError(CaucelError):
    """The connected database can't do what was asked."""
