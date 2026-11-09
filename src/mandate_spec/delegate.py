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
    Approval,
    Delegation,
    Limits,
    Mandate,
    MandateError,
)
from .validate import check_narrowing, validate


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

    _ensure(
        parent.expires_at > moment,
        "delegation.parent_expired",
        "parent mandate has expired",
    )
    _ensure(
        key.key_id == parent.subject,
        "delegation.issuer_key",
        f"child must be signed by the parent subject ({parent.subject}), "
        f"key is {key.key_id}",
    )

    depth = 1 if parent.delegation is None else parent.delegation.depth + 1
    child_rails = tuple(rails) if rails is not None else parent.rails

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

    issues = check_narrowing(parent, child)
    if issues:
        raise MandateError(issues[0].code, issues[0].detail)

    validate(child)
    return sign_mandate(child, key)
