"""Test doubles for code built on the Virtax API."""

from .fake import Control, control
from .scenarios import StatefulGuest, migration_scenario

__all__ = ["Control", "StatefulGuest", "control", "migration_scenario"]
