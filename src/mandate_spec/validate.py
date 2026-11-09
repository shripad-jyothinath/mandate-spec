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


def check_narrowing(parent: Mandate, child: Mandate) -> list[Issue]:
    """Check that a child mandate is a strict narrowing of its parent.

    This is the verifier's version of the rule that `derive_child` enforces at
    issuance time. A firewall has to run it again, because the parent may have
    been issued by someone else.
    """
    issues: list[Issue] = []

    if child.issuer != parent.subject:
        issues.append(
            Issue(
                "delegation.issuer",
                f"child issuer {child.issuer} is not the parent subject {parent.subject}",
            )
        )

    if child.delegation is None:
        issues.append(Issue("delegation.missing", "child has no delegation block"))
        return issues

    if child.delegation.parent_id != parent.mandate_id:
        issues.append(
            Issue(
                "delegation.parent",
                f"child names parent {child.delegation.parent_id}, "
                f"expected {parent.mandate_id}",
            )
        )

    expected_depth = 1 if parent.delegation is None else parent.delegation.depth + 1
    if child.delegation.depth != expected_depth:
        issues.append(
            Issue(
                "delegation.depth",
                f"child depth is {child.delegation.depth}, expected {expected_depth}",
            )
        )
    if expected_depth > MAX_DELEGATION_DEPTH:
        issues.append(
            Issue(
                "delegation.depth",
                f"depth {expected_depth} exceeds {MAX_DELEGATION_DEPTH}",
            )
        )

    if child.subject == parent.subject:
        issues.append(
            Issue("delegation.self", "child subject is the parent subject")
        )

    if not set(child.audience) <= set(parent.audience):
        issues.append(
            Issue(
                "delegation.audience",
                "child audience is not a subset of the parent audience",
            )
        )

    if not set(child.rails) <= set(parent.rails):
        issues.append(
            Issue("delegation.rails", "child rails are not a subset of the parent rails")
        )

    if child.limits.per_tx > parent.limits.per_tx:
        issues.append(Issue("delegation.per_tx", "child perTx exceeds parent"))
    if child.limits.total > parent.limits.total:
        issues.append(Issue("delegation.total", "child total exceeds parent"))
    if child.limits.max_uses > parent.limits.max_uses:
        issues.append(Issue("delegation.uses", "child maxUses exceeds parent"))

    if child.valid_from < parent.valid_from:
        issues.append(
            Issue("delegation.window", "child starts before the parent")
        )
    if child.expires_at > parent.expires_at:
        issues.append(Issue("delegation.expiry", "child outlives the parent"))

    if child.asset != parent.asset:
        issues.append(Issue("delegation.asset", "child changes the asset"))
    if child.network != parent.network:
        issues.append(Issue("delegation.network", "child changes the network"))

    return issues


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
