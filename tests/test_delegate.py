from datetime import timedelta

import pytest

from mandate_spec import MandateError, derive_child, verify_mandate
from mandate_spec.keys import SignedMandate, public_from_private

from factories import NOW, keypair, make_mandate


@pytest.fixture()
def setup():
    human = keypair()
    agent = keypair()
    root = make_mandate(human.key_id, agent.key_id)
    return human, agent, root


def child_args(**overrides):
    base = dict(
        subject="ed25519:child",
        audience=["0xmerchant"],
        per_tx=5_000_000,
        total=20_000_000,
        max_uses=2,
        expires_at=NOW + timedelta(days=7),
        purpose="child api credits",
        now=NOW,
    )
    base.update(overrides)
    return base


def test_child_is_narrower_and_verifies(setup):
    _, agent, root = setup
    signed = derive_child(root, key=agent, **child_args())

    assert signed.mandate.issuer == root.subject
    assert signed.mandate.delegation.parent_id == root.mandate_id
    assert signed.mandate.delegation.depth == 1
    verify_mandate(signed, public_from_private(agent))


def test_child_cannot_ask_for_more_money(setup):
    _, agent, root = setup
    with pytest.raises(MandateError) as exc:
        derive_child(root, key=agent, **child_args(total=60_000_000))
    assert exc.value.code == "delegation.total"


def test_child_cannot_outlive_parent(setup):
    _, agent, root = setup
    with pytest.raises(MandateError) as exc:
        derive_child(
            root,
            key=agent,
            **child_args(expires_at=NOW + timedelta(days=60)),
        )
    assert exc.value.code == "delegation.expiry"


def test_child_cannot_widen_audience(setup):
    _, agent, root = setup
    with pytest.raises(MandateError) as exc:
        derive_child(root, key=agent, **child_args(audience=["0xmerchant", "0xother"]))
    assert exc.value.code == "delegation.audience"


def test_child_must_be_signed_by_the_parent_subject(setup):
    _, _, root = setup
    stranger = keypair()
    with pytest.raises(MandateError) as exc:
        derive_child(root, key=stranger, **child_args())
    assert exc.value.code == "delegation.issuer_key"


def test_self_delegation_is_rejected(setup):
    _, agent, root = setup
    with pytest.raises(MandateError) as exc:
        derive_child(root, key=agent, **child_args(subject=agent.key_id))
    assert exc.value.code == "delegation.self"


def test_depth_is_capped(setup):
    _, agent, root = setup

    a1 = keypair()
    level1 = derive_child(root, key=agent, **child_args(subject=a1.key_id))

    a2 = keypair()
    level2 = derive_child(
        level1.mandate,
        key=a1,
        **child_args(subject=a2.key_id, expires_at=NOW + timedelta(days=6)),
    )

    a3 = keypair()
    level3 = derive_child(
        level2.mandate,
        key=a2,
        **child_args(subject=a3.key_id, expires_at=NOW + timedelta(days=5)),
    )

    a4 = keypair()
    with pytest.raises(MandateError) as exc:
        derive_child(
            level3.mandate,
            key=a3,
            **child_args(subject=a4.key_id, expires_at=NOW + timedelta(days=4)),
        )
    assert exc.value.code == "delegation.depth"


def test_tampering_breaks_the_signature(setup):
    _, agent, root = setup
    signed = derive_child(root, key=agent, **child_args())

    raw = signed.to_dict()
    raw["mandate"]["limits"]["total"] = 1
    tampered = SignedMandate.from_dict(raw)

    with pytest.raises(MandateError) as exc:
        verify_mandate(tampered, public_from_private(agent))
    assert exc.value.code == "signature.invalid"


def test_wrong_public_key_is_rejected(setup):
    _, agent, root = setup
    signed = derive_child(root, key=agent, **child_args())
    other = keypair()
    with pytest.raises(MandateError) as exc:
        verify_mandate(signed, public_from_private(other))
    assert exc.value.code == "signature.key"
