"""Shared ORM helper utilities for UUID primary keys and UTC timestamps."""

import uuid
from datetime import UTC, datetime


def new_uuid() -> str:
    """Generate a lowercase UUID4 string primary key."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)
