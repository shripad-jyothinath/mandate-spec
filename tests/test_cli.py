import json
from pathlib import Path

from mandate_spec.cli import main


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def test_keygen_issue_verify_delegate(tmp_path):
    human_key = tmp_path / "human.json"
    human_pub = tmp_path / "human.pub.json"
    agent_key = tmp_path / "agent.json"
    child_key = tmp_path / "child.json"

    assert main(["keygen", "--out", str(human_key), "--public-out", str(human_pub)]) == 0
    assert main(["keygen", "--out", str(agent_key)]) == 0
    assert main(["keygen", "--out", str(child_key)]) == 0

    human_id = read(human_pub)["keyId"]
    agent_id = read(agent_key)["keyId"]
    child_id = read(child_key)["keyId"]

    root = tmp_path / "root.json"
    assert (
        main(
            [
                "issue",
                "--key",
                str(human_key),
                "--subject",
                agent_id,
                "--audience",
                "0xmerchant",
                "--per-tx",
                "10",
                "--total",
                "50",
                "--uses",
                "5",
                "--from",
                "2026-12-01T00:00:00Z",
                "--expires",
                "2027-01-01T00:00:00Z",
                "--purpose",
                "api credits",
                "--out",
                str(root),
            ]
        )
        == 0
    )

    issued = read(root)
    assert issued["mandate"]["issuer"] == human_id
    assert issued["mandate"]["limits"]["total"] == 50_000_000

    assert (
        main(
            [
                "verify",
                str(root),
                "--public-key",
                str(human_pub),
            ]
        )
        == 0
    )

    child = tmp_path / "child.json"
    assert (
        main(
            [
                "delegate",
                str(root),
                "--parent-public-key",
                str(human_pub),
                "--key",
                str(agent_key),
                "--subject",
                child_id,
                "--audience",
                "0xmerchant",
                "--per-tx",
                "2",
                "--total",
                "10",
                "--uses",
                "2",
                "--from",
                "2026-12-02T00:00:00Z",
                "--expires",
                "2026-12-20T00:00:00Z",
                "--purpose",
                "child api credits",
                "--out",
                str(child),
            ]
        )
        == 0
    )

    derived = read(child)
    assert derived["mandate"]["delegation"]["depth"] == 1
    assert derived["mandate"]["issuer"] == agent_id
    assert derived["mandate"]["limits"]["total"] == 10_000_000


def test_validate_reports_bad_mandate(tmp_path):
    human = tmp_path / "human.json"
    main(["keygen", "--out", str(human), "--public-out", str(tmp_path / "pub.json")])
    agent = tmp_path / "agent.json"
    main(["keygen", "--out", str(agent)])
    agent_id = read(agent)["keyId"]

    root = tmp_path / "root.json"
    main(
        [
            "issue",
            "--key",
            str(human),
            "--subject",
            agent_id,
            "--audience",
            "0xmerchant",
            "--per-tx",
            "10",
            "--total",
            "50",
            "--uses",
            "5",
            "--expires",
            "2027-01-01",
            "--purpose",
            "api credits",
            "--out",
            str(root),
        ]
    )

    data = read(root)
    data["mandate"]["limits"]["perTx"] = 90_000_000
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(data))

    assert main(["validate", str(broken)]) == 1
