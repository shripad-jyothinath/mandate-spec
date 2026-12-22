from datetime import datetime, timezone

import pytest

from mandate_spec import Mandate, MandateError
from mandate_spec.model import Limits

from factories import NOW, make_mandate


def test_round_trip():
    mandate = make_mandate("ed25519:human", "ed25519:agent")
    again = Mandate.from_dict(mandate.to_dict())
    assert again == mandate
    assert again.to_dict()["limits"]["perTx"] == 10_000_000


def test_times_are_normalised_to_utc():
    mandate = make_mandate(
        "ed25519:human",
        "ed25519:agent",
        expires_at=datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc),
    )
    assert mandate.to_dict()["expiresAt"] == "2027-01-01T12:00:00Z"


def test_unknown_schema_version_is_rejected():
    raw = make_mandate("ed25519:human", "ed25519:agent").to_dict()
    raw["schemaVersion"] = "9.9"
    with pytest.raises(MandateError) as exc:
        Mandate.from_dict(raw)
    assert exc.value.code == "mandate.version"


def test_naive_time_is_rejected():
    raw = make_mandate("ed25519:human", "ed25519:agent").to_dict()
    raw["validFrom"] = "2026-12-01T12:00:00"
    with pytest.raises(MandateError) as exc:
        Mandate.from_dict(raw)
    assert exc.value.code == "mandate.time"


def test_missing_audience_is_rejected():
    raw = make_mandate("ed25519:human", "ed25519:agent").to_dict()
    raw["audience"] = []
    with pytest.raises(MandateError) as exc:
        Mandate.from_dict(raw)
    assert exc.value.code == "mandate.audience"


def test_limits_reject_booleans():
    with pytest.raises(MandateError):
        Limits.from_dict({"perTx": True, "total": 10, "maxUses": 1})
