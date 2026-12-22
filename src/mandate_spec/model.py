"""The mandate data model.

A mandate is a signed, scoped grant of spending authority from a principal to
an agent. The field names in JSON are camelCase because the spec is meant to be
read by people building on other runtimes; Python stays snake_case.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any

SCHEMA_VERSION = "0.1"
MAX_DELEGATION_DEPTH = 3
KNOWN_RAILS = frozenset({"x402", "eip3009", "permit2", "erc20-transfer"})


class MandateError(ValueError):
    """A structural or semantic problem with a mandate."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _parse_time(value: str, field: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise MandateError("mandate.time", f"{field} is not ISO-8601: {value!r}") from exc
    if parsed.tzinfo is None:
        raise MandateError("mandate.time", f"{field} needs an explicit timezone")
    return parsed.astimezone(timezone.utc)


def _format_time(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _require_str(raw: dict, key: str, code: str = "mandate.field") -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise MandateError(code, f"{key} must be a non-empty string")
    return value


def _require_int(raw: dict, key: str, code: str) -> int:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise MandateError(code, f"{key} must be an integer")
    return value


@dataclass(frozen=True)
class Limits:
    per_tx: int
    total: int
    max_uses: int

    def to_dict(self) -> dict[str, int]:
        return {"perTx": self.per_tx, "total": self.total, "maxUses": self.max_uses}

    @classmethod
    def from_dict(cls, raw: Any) -> "Limits":
        if not isinstance(raw, dict):
            raise MandateError("mandate.limits", "limits must be an object")
        return cls(
            per_tx=_require_int(raw, "perTx", "mandate.limits"),
            total=_require_int(raw, "total", "mandate.limits"),
            max_uses=_require_int(raw, "maxUses", "mandate.limits"),
        )


@dataclass(frozen=True)
class Delegation:
    parent_id: str
    depth: int

    def to_dict(self) -> dict[str, Any]:
        return {"parentId": self.parent_id, "depth": self.depth}

    @classmethod
    def from_dict(cls, raw: Any) -> "Delegation":
        if not isinstance(raw, dict):
            raise MandateError("mandate.delegation", "delegation must be an object")
        return cls(
            parent_id=_require_str(raw, "parentId", "mandate.delegation"),
            depth=_require_int(raw, "depth", "mandate.delegation"),
        )


@dataclass(frozen=True)
class Approval:
    required_above: int
    approvers: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "requiredAbove": self.required_above,
            "approvers": list(self.approvers),
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "Approval":
        if not isinstance(raw, dict):
            raise MandateError("mandate.approval", "approval must be an object")
        approvers = raw.get("approvers")
        if (
            not isinstance(approvers, list)
            or not approvers
            or not all(isinstance(a, str) and a.strip() for a in approvers)
        ):
            raise MandateError("mandate.approval", "approvers must be a non-empty list")
        return cls(
            required_above=_require_int(raw, "requiredAbove", "mandate.approval"),
            approvers=tuple(approvers),
        )


@dataclass(frozen=True)
class Mandate:
    mandate_id: str
    issuer: str
    subject: str
    audience: tuple[str, ...]
    asset: str
    network: str
    limits: Limits
    valid_from: datetime
    expires_at: datetime
    nonce: str
    rails: tuple[str, ...]
    purpose: str
    delegation: Delegation | None = None
    approval: Approval | None = None

    # -- serialisation ----------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "schemaVersion": SCHEMA_VERSION,
            "mandateId": self.mandate_id,
            "issuer": self.issuer,
            "subject": self.subject,
            "audience": list(self.audience),
            "asset": self.asset,
            "network": self.network,
            "limits": self.limits.to_dict(),
            "validFrom": _format_time(self.valid_from),
            "expiresAt": _format_time(self.expires_at),
            "nonce": self.nonce,
            "rails": list(self.rails),
            "purpose": self.purpose,
        }
        if self.delegation is not None:
            body["delegation"] = self.delegation.to_dict()
        if self.approval is not None:
            body["approval"] = self.approval.to_dict()
        return body

    @classmethod
    def from_dict(cls, raw: Any) -> "Mandate":
        if not isinstance(raw, dict):
            raise MandateError("mandate.shape", "mandate must be an object")

        version = raw.get("schemaVersion")
        if version != SCHEMA_VERSION:
            raise MandateError(
                "mandate.version",
                f"expected schemaVersion {SCHEMA_VERSION}, got {version!r}",
            )

        audience = raw.get("audience")
        if not isinstance(audience, list) or not audience:
            raise MandateError("mandate.audience", "audience must be a non-empty list")
        if not all(isinstance(item, str) and item.strip() for item in audience):
            raise MandateError("mandate.audience", "audience entries must be strings")

        rails = raw.get("rails")
        if not isinstance(rails, list) or not rails:
            raise MandateError("mandate.rails", "rails must be a non-empty list")
        if not all(isinstance(item, str) for item in rails):
            raise MandateError("mandate.rails", "rails entries must be strings")

        delegation = raw.get("delegation")
        approval = raw.get("approval")

        return cls(
            mandate_id=_require_str(raw, "mandateId"),
            issuer=_require_str(raw, "issuer"),
            subject=_require_str(raw, "subject"),
            audience=tuple(audience),
            asset=_require_str(raw, "asset"),
            network=_require_str(raw, "network"),
            limits=Limits.from_dict(raw.get("limits")),
            valid_from=_parse_time(_require_str(raw, "validFrom"), "validFrom"),
            expires_at=_parse_time(_require_str(raw, "expiresAt"), "expiresAt"),
            nonce=_require_str(raw, "nonce"),
            rails=tuple(rails),
            purpose=_require_str(raw, "purpose"),
            delegation=Delegation.from_dict(delegation) if delegation is not None else None,
            approval=Approval.from_dict(approval) if approval is not None else None,
        )

    def with_signature_fields(self, **changes: Any) -> "Mandate":
        return replace(self, **changes)
