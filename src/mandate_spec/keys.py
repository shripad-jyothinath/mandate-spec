"""Ed25519 keys and mandate signatures.

The key id is `ed25519:` plus the first 16 hex characters of SHA-256 over the
raw public key. It is not a DID. It is a stable label that fits in one line and
does not require a resolver.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .codec import b64decode, b64encode, canonical_bytes
from .model import Mandate, MandateError

ALGORITHM = "Ed25519"


def key_id_for(public_raw: bytes) -> str:
    digest = hashlib.sha256(public_raw).hexdigest()[:16]
    return f"ed25519:{digest}"


@dataclass(frozen=True)
class PrivateKeyFile:
    key_id: str
    alg: str
    private_key: str
    public_key: str

    def to_dict(self) -> dict[str, str]:
        return {
            "keyId": self.key_id,
            "alg": self.alg,
            "privateKey": self.private_key,
            "publicKey": self.public_key,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "PrivateKeyFile":
        return cls(
            key_id=raw["keyId"],
            alg=raw["alg"],
            private_key=raw["privateKey"],
            public_key=raw["publicKey"],
        )


@dataclass(frozen=True)
class PublicKeyFile:
    key_id: str
    alg: str
    public_key: str

    def to_dict(self) -> dict[str, str]:
        return {"keyId": self.key_id, "alg": self.alg, "publicKey": self.public_key}

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "PublicKeyFile":
        return cls(
            key_id=raw["keyId"],
            alg=raw["alg"],
            public_key=raw["publicKey"],
        )


def generate_keypair() -> PrivateKeyFile:
    private = Ed25519PrivateKey.generate()
    private_raw = private.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_raw = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return PrivateKeyFile(
        key_id=key_id_for(public_raw),
        alg=ALGORITHM,
        private_key=b64encode(private_raw),
        public_key=b64encode(public_raw),
    )


def public_from_private(key: PrivateKeyFile) -> PublicKeyFile:
    return PublicKeyFile(key_id=key.key_id, alg=key.alg, public_key=key.public_key)


def _private_object(key: PrivateKeyFile) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(b64decode(key.private_key))


def _public_object(key: PublicKeyFile) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(b64decode(key.public_key))


@dataclass(frozen=True)
class SignedMandate:
    mandate: Mandate
    key_id: str
    alg: str
    signature: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "mandate": self.mandate.to_dict(),
            "signature": {
                "alg": self.alg,
                "keyId": self.key_id,
                "value": self.signature,
            },
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "SignedMandate":
        if not isinstance(raw, dict) or "mandate" not in raw or "signature" not in raw:
            raise MandateError("mandate.envelope", "expected {mandate, signature}")
        sig = raw["signature"]
        if not isinstance(sig, dict):
            raise MandateError("mandate.envelope", "signature must be an object")
        return cls(
            mandate=Mandate.from_dict(raw["mandate"]),
            key_id=sig.get("keyId", ""),
            alg=sig.get("alg", ""),
            signature=sig.get("value", ""),
        )

    def signing_input(self) -> bytes:
        return canonical_bytes(self.mandate.to_dict())


def sign_mandate(mandate: Mandate, key: PrivateKeyFile) -> SignedMandate:
    signature = _private_object(key).sign(canonical_bytes(mandate.to_dict()))
    return SignedMandate(
        mandate=mandate,
        key_id=key.key_id,
        alg=ALGORITHM,
        signature=b64encode(signature),
    )


def verify_mandate(signed: SignedMandate, key: PublicKeyFile) -> None:
    if signed.alg != ALGORITHM:
        raise MandateError("signature.alg", f"unsupported algorithm {signed.alg!r}")
    if signed.key_id != key.key_id:
        raise MandateError(
            "signature.key",
            f"mandate was signed by {signed.key_id}, key file is {key.key_id}",
        )
    try:
        _public_object(key).verify(b64decode(signed.signature), signed.signing_input())
    except InvalidSignature as exc:
        raise MandateError("signature.invalid", "signature does not verify") from exc
