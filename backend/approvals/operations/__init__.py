"""Approvals operations, registered on import (config/api.py autodiscovers `operations`)."""

from approvals.operations import access, changes, ghg

__all__ = ["access", "changes", "ghg"]
