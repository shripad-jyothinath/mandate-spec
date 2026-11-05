import json
from pathlib import Path

from jsonschema import Draft202012Validator

from mandate_spec import Approval, check, check_sibling_budget, validate

from factories import NOW, make_mandate

SCHEMA = json.loads(
    (Path(__file__).parents[1] / "schema" / "mandate.schema.json").read_text()
)


def codes(mandate):
    return {issue.code for issue in check(mandate)}


def test_a_clean_mandate_has_no_issues():
    mandate = make_mandate("ed25519:human", "ed25519:agent")
    assert check(mandate) == []
    validate(mandate)


def test_schema_accepts_the_model_output():
    mandate = make_mandate("ed25519:human", "ed25519:agent")
    Draft202012Validator(SCHEMA).validate(mandate.to_dict())


def test_per_tx_above_total_is_rejected():
    mandate = make_mandate("ed25519:human", "ed25519:agent", per_tx=60_000_000)
    assert "mandate.limits" in codes(mandate)


def test_self_issued_mandate_is_rejected():
    mandate = make_mandate("ed25519:agent", "ed25519:agent")
    assert "mandate.subject" in codes(mandate)


def test_unknown_rail_is_rejected():
    mandate = make_mandate(
        "ed25519:human", "ed25519:agent", rails=("x402", "carrier-pigeon")
    )
    assert "mandate.rails.unknown" in codes(mandate)


def test_long_lifetime_is_a_warning_not_an_error():
    from datetime import timedelta

    mandate = make_mandate(
        "ed25519:human", "ed25519:agent", expires_at=NOW + timedelta(days=365)
    )
    issues = check(mandate)
    assert any(i.code == "mandate.window.long" and i.severity == "warning" for i in issues)
    assert not any(i.severity == "error" for i in issues)


def test_approval_above_per_tx_warns():
    mandate = make_mandate(
        "ed25519:human",
        "ed25519:agent",
        approval=Approval(required_above=20_000_000, approvers=("ed25519:human",)),
    )
    issues = check(mandate)
    assert any(i.code == "mandate.approval.range" and i.severity == "warning" for i in issues)


def test_short_nonce_is_rejected():
    from dataclasses import replace

    mandate = replace(make_mandate("ed25519:human", "ed25519:agent"), nonce="short")
    assert "mandate.nonce" in codes(mandate)


def test_sibling_budget_overflow_is_caught():
    parent = make_mandate("ed25519:human", "ed25519:agent", total=50_000_000)
    child_a = make_mandate(
        "ed25519:agent", "ed25519:a", total=30_000_000, mandate_id="urn:uuid:a"
    )
    child_b = make_mandate(
        "ed25519:agent", "ed25519:b", total=30_000_000, mandate_id="urn:uuid:b"
    )
    issues = check_sibling_budget(parent, [child_a, child_b])
    assert any(i.code == "budget.siblings" for i in issues)


def test_sibling_budget_within_parent_is_fine():
    parent = make_mandate("ed25519:human", "ed25519:agent", total=50_000_000)
    children = [
        make_mandate("ed25519:agent", "ed25519:a", total=20_000_000, max_uses=2),
        make_mandate("ed25519:agent", "ed25519:b", total=20_000_000, max_uses=2),
    ]
    assert check_sibling_budget(parent, children) == []
