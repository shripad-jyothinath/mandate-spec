from datetime import datetime, timedelta, timezone

from mandate_spec import Approval, Limits, Mandate, generate_keypair

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def make_mandate(
    issuer: str,
    subject: str,
    *,
    audience=("0xmerchant",),
    per_tx=10_000_000,
    total=50_000_000,
    max_uses=5,
    valid_from=NOW,
    expires_at=NOW + timedelta(days=30),
    rails=("x402", "eip3009"),
    purpose="api credits",
    approval=None,
    delegation=None,
    mandate_id="urn:uuid:11111111-1111-4111-8111-111111111111",
) -> Mandate:
    return Mandate(
        mandate_id=mandate_id,
        issuer=issuer,
        subject=subject,
        audience=tuple(audience),
        asset="USDC",
        network="base-sepolia",
        limits=Limits(per_tx=per_tx, total=total, max_uses=max_uses),
        valid_from=valid_from,
        expires_at=expires_at,
        nonce="a" * 32,
        rails=tuple(rails),
        purpose=purpose,
        approval=approval,
        delegation=delegation,
    )


def keypair():
    return generate_keypair()


__all__ = ["NOW", "Approval", "make_mandate", "keypair"]
