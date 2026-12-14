from __future__ import annotations

from astra.core.permissions import PermissionManager
from astra.tools.base import PermissionTier


def test_read_only_allowed() -> None:
    pm = PermissionManager()
    d = pm.check(PermissionTier.READ_ONLY)
    assert d.allowed
    assert not d.requires_confirmation


def test_destructive_requires_confirmation() -> None:
    pm = PermissionManager(require_confirmation_for_destructive=True)
    d = pm.check(PermissionTier.DESTRUCTIVE, confirmed=False)
    assert not d.allowed
    assert d.requires_confirmation
    assert d.confirmation_id


def test_destructive_allowed_when_confirmed() -> None:
    pm = PermissionManager(require_confirmation_for_destructive=True)
    d = pm.check(PermissionTier.DESTRUCTIVE, confirmed=True)
    assert d.allowed
