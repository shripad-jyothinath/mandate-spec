"""Structural and semantic validation.

`check` returns every problem it can find so the CLI can show them all at once.
`validate` raises on the first error, which is what callers that just need a
yes/no should use.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .model import KNOWN_RAILS, MAX_DELEGATION_DEPTH, Mandate, MandateError

MAX_LIFETIME = timedelta(days=90)


@dataclass(frozen=True)
class Issue:
    code: str
    detail: str
    severity: str = "error"

    def __str__(self) -> str:
        return f"[{self.severity}] {self.code}: {self.detail}"


def check(mandate: Mandate) -> list[Issue]:
    issues: list[Issue] = []

    if mandate.valid_from >= mandate.expires_at:
        issues.append(
            Issue("mandate.window", "validFrom must be before expiresAt")
        )
    elif mandate.expires_at - mandate.valid_from > MAX_LIFETIME:
        issues.append(
            Issue(
                "mandate.window.long",
                f"mandate is valid for more than {MAX_LIFETIME.days} days",
                severity="warning",
            )
        )

    limits = mandate.limits
    if limits.per_tx <= 0 or limits.total <= 0:
        issues.append(Issue("mandate.limits", "limits must be positive"))
    if limits.max_uses <= 0:
        issues.append(Issue("mandate.limits", "maxUses must be at least 1"))
    if limits.per_tx > limits.total:
        issues.append(
            Issue("mandate.limits", "perTx cannot exceed the total budget")
        )

    if mandate.issuer == mandate.subject:
        issues.append(
            Issue("mandate.subject", "an agent cannot issue a mandate to itself")
        )

    if len(set(mandate.audience)) != len(mandate.audience):
        issues.append(
            Issue("mandate.audience.duplicate", "audience contains duplicates")
        )

    unknown = sorted(set(mandate.rails) - KNOWN_RAILS)
    if unknown:
        issues.append(
            Issue("mandate.rails.unknown", f"unknown rails: {', '.join(unknown)}")
        )

    if not 3 <= len(mandate.purpose) <= 200:
        issues.append(
            Issue("mandate.purpose", "purpose must be between 3 and 200 characters")
        )

    if len(mandate.nonce) < 16:
        issues.append(
            Issue("mandate.nonce", "nonce is shorter than 16 characters")
        )

    if mandate.approval is not None:
        approval = mandate.approval
        if approval.required_above <= 0:
            issues.append(
                Issue("mandate.approval.range", "requiredAbove must be positive")
            )
        if approval.required_above > limits.per_tx:
            issues.append(
                Issue(
                    "mandate.approval.range",
                    "requiredAbove is above perTx, so approval can never trigger",
                    severity="warning",
                )
            )
        if len(set(approval.approvers)) != len(approval.approvers):
            issues.append(
                Issue("mandate.approval.duplicate", "approvers contains duplicates")
            )

    if mandate.delegation is not None:
        delegation = mandate.delegation
        if not 1 <= delegation.depth <= MAX_DELEGATION_DEPTH:
            issues.append(
                Issue(
                    "mandate.depth",
                    f"depth must be between 1 and {MAX_DELEGATION_DEPTH}",
                )
            )
        if delegation.parent_id == mandate.mandate_id:
            issues.append(
                Issue("mandate.delegation", "mandate cannot be its own parent")
            )

    return issues


def validate(mandate: Mandate) -> None:
    for issue in check(mandate):
        if issue.severity == "error":
            raise MandateError(issue.code, issue.detail)


def check_sibling_budget(parent: Mandate, children: list[Mandate]) -> list[Issue]:
    """Catch the gap that per-child validation cannot see.

    Every child can be a valid subset of the parent while the children together
    exceed it. A stateless validator cannot catch this; something has to
    remember the siblings. This helper is the smallest version of that.
    """
    issues: list[Issue] = []
    total = sum(child.limits.total for child in children)
    if total > parent.limits.total:
        issues.append(
            Issue(
                "budget.siblings",
                f"children total {total} exceeds parent total {parent.limits.total}",
            )
        )
    uses = sum(child.limits.max_uses for child in children)
    if uses > parent.limits.max_uses:
        issues.append(
            Issue(
                "uses.siblings",
                f"children allow {uses} uses, parent allows {parent.limits.max_uses}",
            )
        )
    return issues


def is_active(mandate: Mandate, now: datetime | None = None) -> bool:
    moment = now or datetime.now(timezone.utc)
    return mandate.valid_from <= moment < mandate.expires_at
