"""CLI for issuing, inspecting, verifying, and delegating mandates."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .delegate import derive_child
from .keys import (
    PrivateKeyFile,
    PublicKeyFile,
    generate_keypair,
    public_from_private,
    sign_mandate,
    verify_mandate,
)
from .model import Approval, Limits, Mandate, MandateError
from .money import from_units, to_units
from .validate import check, validate


def _read_json(path: str) -> dict:
    return json.loads(Path(path).read_text())


def _write(payload: dict, path: str | None) -> None:
    text = json.dumps(payload, indent=2) + "\n"
    if path:
        Path(path).write_text(text)
        print(f"wrote {path}")
    else:
        print(text, end="")


def _time(value: str) -> datetime:
    text = value
    if len(text) == 10:
        text = f"{text}T23:59:59+00:00"
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SystemExit(f"not an ISO-8601 time: {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _load_mandate(path: str):
    raw = _read_json(path)
    if "mandate" in raw:
        from .keys import SignedMandate

        return SignedMandate.from_dict(raw)
    return Mandate.from_dict(raw)


def _common_issue_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--key", required=True, help="private key file")
    parser.add_argument("--subject", required=True, help="agent key id")
    parser.add_argument("--audience", action="append", required=True, help="allowed payee")
    parser.add_argument("--per-tx", required=True, help="per-transaction cap in USDC")
    parser.add_argument("--total", required=True, help="total budget in USDC")
    parser.add_argument("--uses", type=int, required=True, help="maximum settlements")
    parser.add_argument("--expires", required=True, help="ISO-8601 expiry")
    parser.add_argument("--from", dest="valid_from", default=None, help="ISO-8601 start")
    parser.add_argument("--purpose", required=True)
    parser.add_argument("--rails", default="x402,eip3009")
    parser.add_argument("--asset", default="USDC")
    parser.add_argument("--network", default="base-sepolia")
    parser.add_argument("--approval-above", type=int, default=None, help="USDC threshold")
    parser.add_argument("--approver", action="append", default=[])


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mandate", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    keygen = sub.add_parser("keygen", help="create an Ed25519 key pair")
    keygen.add_argument("--out", required=True)
    keygen.add_argument("--public-out", default=None)

    issue = sub.add_parser("issue", help="issue and sign a root mandate")
    _common_issue_args(issue)
    issue.add_argument("--out", default=None)

    verify = sub.add_parser("verify", help="verify a signed mandate")
    verify.add_argument("file")
    verify.add_argument("--public-key", required=True)

    inspect = sub.add_parser("inspect", help="print a mandate without verifying it")
    inspect.add_argument("file")

    validate_cmd = sub.add_parser("validate", help="run structural and semantic checks")
    validate_cmd.add_argument("file")

    delegate = sub.add_parser("delegate", help="derive a narrower child mandate")
    delegate.add_argument("parent")
    delegate.add_argument("--parent-public-key", required=True)
    _common_issue_args(delegate)
    delegate.add_argument("--out", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "keygen":
        key = generate_keypair()
        _write(key.to_dict(), args.out)
        public = public_from_private(key)
        if args.public_out:
            _write(public.to_dict(), args.public_out)
        else:
            print(f"key id: {public.key_id}")
        return 0

    if args.command == "inspect":
        loaded = _load_mandate(args.file)
        _write(loaded.to_dict(), None)
        return 0

    if args.command == "validate":
        loaded = _load_mandate(args.file)
        mandate = loaded.mandate if hasattr(loaded, "mandate") else loaded
        issues = check(mandate)
        if not issues:
            print("ok: no issues")
            return 0
        for issue in issues:
            print(issue)
        return 1 if any(i.severity == "error" for i in issues) else 0

    if args.command == "verify":
        from .keys import SignedMandate

        signed = SignedMandate.from_dict(_read_json(args.file))
        public = PublicKeyFile.from_dict(_read_json(args.public_key))
        try:
            verify_mandate(signed, public)
        except MandateError as exc:
            print(f"invalid: {exc.code}: {exc.detail}", file=sys.stderr)
            return 1
        print(f"valid: {signed.mandate.mandate_id}")
        print(f"subject: {signed.mandate.subject}")
        print(f"purpose: {signed.mandate.purpose}")
        return 0

    if args.command in {"issue", "delegate"}:
        key = PrivateKeyFile.from_dict(_read_json(args.key))
        approval = None
        if args.approval_above is not None:
            if not args.approver:
                raise SystemExit("--approval-above needs at least one --approver")
            approval = Approval(
                required_above=to_units(args.approval_above),
                approvers=tuple(args.approver),
            )

        if args.command == "issue":
            mandate = Mandate(
                mandate_id=f"urn:uuid:{uuid.uuid4()}",
                issuer=key.key_id,
                subject=args.subject,
                audience=tuple(args.audience),
                asset=args.asset,
                network=args.network,
                limits=Limits(
                    per_tx=to_units(args.per_tx),
                    total=to_units(args.total),
                    max_uses=args.uses,
                ),
                valid_from=_time(args.valid_from) if args.valid_from else datetime.now(timezone.utc),
                expires_at=_time(args.expires),
                nonce=secrets.token_hex(16),
                rails=tuple(r.strip() for r in args.rails.split(",") if r.strip()),
                purpose=args.purpose,
                approval=approval,
            )
            validate(mandate)
            signed = sign_mandate(mandate, key)
        else:
            parent_signed = _load_mandate(args.parent)
            if not hasattr(parent_signed, "mandate"):
                raise SystemExit("parent must be a signed mandate")
            verify_mandate(
                parent_signed, PublicKeyFile.from_dict(_read_json(args.parent_public_key))
            )
            signed = derive_child(
                parent_signed.mandate,
                key=key,
                subject=args.subject,
                audience=tuple(args.audience),
                per_tx=to_units(args.per_tx),
                total=to_units(args.total),
                max_uses=args.uses,
                expires_at=_time(args.expires),
                purpose=args.purpose,
                valid_from=_time(args.valid_from) if args.valid_from else None,
                rails=tuple(r.strip() for r in args.rails.split(",") if r.strip()),
                approval=approval,
            )

        _write(signed.to_dict(), args.out)
        print(
            f"{signed.mandate.mandate_id}  "
            f"{from_units(signed.mandate.limits.total)} USDC  "
            f"depth={signed.mandate.delegation.depth if signed.mandate.delegation else 0}",
            file=sys.stderr,
        )
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
