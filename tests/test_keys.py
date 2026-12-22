import pytest

from mandate_spec import MandateError, sign_mandate, verify_mandate
from mandate_spec.keys import (
    SignedMandate,
    generate_keypair,
    public_from_private,
)

from factories import make_mandate


def test_sign_and_verify():
    human = generate_keypair()
    agent = generate_keypair()
    mandate = make_mandate(human.key_id, agent.key_id)

    signed = sign_mandate(mandate, human)
    verify_mandate(signed, public_from_private(human))
    assert signed.key_id == human.key_id


def test_key_id_is_stable():
    key = generate_keypair()
    assert key.key_id.startswith("ed25519:")
    assert key.key_id == public_from_private(key).key_id


def test_bad_algorithm_is_rejected():
    from dataclasses import replace

    human = generate_keypair()
    agent = generate_keypair()
    signed = sign_mandate(make_mandate(human.key_id, agent.key_id), human)
    signed = replace(signed, alg="RS256")
    with pytest.raises(MandateError) as exc:
        verify_mandate(signed, public_from_private(human))
    assert exc.value.code == "signature.alg"


def test_envelope_round_trip():
    human = generate_keypair()
    agent = generate_keypair()
    signed = sign_mandate(make_mandate(human.key_id, agent.key_id), human)

    again = SignedMandate.from_dict(signed.to_dict())
    verify_mandate(again, public_from_private(human))
    assert again.signature == signed.signature
