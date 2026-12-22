"""Derive a child mandate from a parent.

The rule is simple: a child may ask for less, never more. Less money, fewer
uses, a shorter window, a narrower audience, fewer rails. Anything else turns
delegation into privilege escalation.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from .keys import PrivateKeyFile, SignedMandate, sign_mandate
from .model import (
    MAX_DELEGATION_DEPTH,
    Approval,
    Delegation,
    Limits,
    Mandate,
    MandateError,
)


def _ensure(condition: bool, code: str, detail: str) -> None:
    if not condition:
        raise MandateError(code, detail)


def derive_child(
    parent: Mandate,
    *,
    key: PrivateKeyFile,
    subject: str,
    audience: list[str] | tuple[str, ...],
    per_tx: int,
    total: int,
    max_uses: int,
    expires_at: datetime,
    purpose: str,
    valid_from: datetime | None = None,
    rails: tuple[str, ...] | None = None,
    approval: Approval | None = None,
    now: datetime | None = None,
) -> SignedMandate:
    moment = now or datetime.now(timezone.utc)
    start = valid_from or moment

    _ensure(parent.expires_at > moment, "delegation.parent_expired", "parent mandate has expired")
    _ensure(
        key.key_id == parent.subject,
        "delegation.issuer_key",
        f"child must be signed by the parent subject ({parent.subject}), "
        f"key is {key.key_id}",
    )
    _ensure(subject != parent.subject, "delegation.self", "subject must differ from parent subject")

    depth = 1 if parent.delegation is None else parent.delegation.depth + 1
    _ensure(
        depth <= MAX_DELEGATION_DEPTH,
        "delegation.depth",
        f"delegation depth {depth} exceeds {MAX_DELEGATION_DEPTH}",
    )

    parent_audience = set(parent.audience)
    _ensure(
        set(audience) <= parent_audience,
        "delegation.audience",
        "child audience must be a subset of the parent audience",
    )
    _ensure(
        len(set(audience)) == len(audience),
        "delegation.audience.duplicate",
        "audience contains duplicates",
    )

    _ensure(per_tx <= parent.limits.per_tx, "delegation.per_tx", "child perTx exceeds parent")
    _ensure(total <= parent.limits.total, "delegation.total", "child total exceeds parent")
    _ensure(
        max_uses <= parent.limits.max_uses,
        "delegation.uses",
        "child maxUses exceeds parent",
    )
    _ensure(per_tx <= total, "delegation.limits", "child perTx exceeds child total")
    _ensure(
        start >= parent.valid_from,
        "delegation.window",
        "child cannot start before the parent",
    )
    _ensure(
        expires_at <= parent.expires_at,
        "delegation.expiry",
        "child cannot outlive the parent",
    )
    _ensure(start < expires_at, "delegation.window", "child window is empty")

    child_rails = tuple(rails) if rails is not None else parent.rails
    _ensure(
        set(child_rails) <= set(parent.rails),
        "delegation.rails",
        "child rails must be a subset of the parent rails",
    )

    child = Mandate(
        mandate_id=f"urn:uuid:{uuid.uuid4()}",
        issuer=parent.subject,
        subject=subject,
        audience=tuple(audience),
        asset=parent.asset,
        network=parent.network,
        limits=Limits(per_tx=per_tx, total=total, max_uses=max_uses),
        valid_from=start,
        expires_at=expires_at,
        nonce=secrets.token_hex(16),
        rails=child_rails,
        purpose=purpose,
        delegation=Delegation(parent_id=parent.mandate_id, depth=depth),
        approval=approval,
    )

    from .validate import validate

    validate(child)
    return sign_mandate(child, key)
