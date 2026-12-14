from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from astra.tools.base import PermissionTier


@dataclass
class PermissionDecision:
    allowed: bool
    reason: str | None = None
    requires_confirmation: bool = False
    confirmation_id: str | None = None


class PermissionManager:
    """Tiered permission policy.

    - READ_ONLY: auto-allowed
    - REVERSIBLE: auto-allowed (logged by executor/audit)
    - DESTRUCTIVE/EXTERNAL: requires explicit confirmation
    """

    def __init__(self, require_confirmation_for_destructive: bool = True) -> None:
        self.require_confirmation_for_destructive = require_confirmation_for_destructive

    def check(self, tier: PermissionTier, *, confirmed: bool = False) -> PermissionDecision:
        if tier in (PermissionTier.READ_ONLY, PermissionTier.REVERSIBLE):
            return PermissionDecision(allowed=True)

        if tier in (PermissionTier.DESTRUCTIVE, PermissionTier.EXTERNAL):
            if confirmed or not self.require_confirmation_for_destructive:
                return PermissionDecision(allowed=True)
            return PermissionDecision(
                allowed=False,
                reason=(
                    "This action requires confirmation because it may be destructive or external. "
                    "Re-run with confirmation after the user approves."
                ),
                requires_confirmation=True,
                confirmation_id=str(uuid4()),
            )

        return PermissionDecision(allowed=False, reason=f"Unknown permission tier: {tier}")
