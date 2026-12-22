# Mandate specification, 0.1

Status: draft. This document describes the object, the invariants, and the
signature envelope. It is not a standards-track submission.

## 1. Scope

A mandate answers one question: what may this agent do with this principal's
money, before it does anything? It does not describe a specific payment. It
describes the envelope a payment has to fit inside.

Out of scope: revocation, sibling budget accounting, payment calldata binding,
identity resolution, and settlement. Those are separate layers.

## 2. Object

| Field | Type | Required | Meaning |
|---|---|---|---|
| `schemaVersion` | string | yes | `"0.1"` |
| `mandateId` | string | yes | unique id, `urn:uuid:...` recommended |
| `issuer` | string | yes | key id of the principal granting authority |
| `subject` | string | yes | key id of the only agent allowed to use it |
| `audience` | string[] | yes | payees this mandate covers, non-empty, unique |
| `asset` | string | yes | asset symbol, `USDC` in this version |
| `network` | string | yes | settlement network, `base-sepolia` in examples |
| `limits.perTx` | integer | yes | maximum single settlement, base units |
| `limits.total` | integer | yes | maximum cumulative settlement, base units |
| `limits.maxUses` | integer | yes | maximum number of settlements |
| `validFrom` | date-time | yes | inclusive start, must carry a timezone |
| `expiresAt` | date-time | yes | exclusive end, must carry a timezone |
| `nonce` | string | yes | at least 16 chars, unique per mandate |
| `rails` | string[] | yes | subset of `x402`, `eip3009`, `permit2`, `erc20-transfer` |
| `purpose` | string | yes | 3–200 chars, human-readable |
| `delegation.parentId` | string | no | `mandateId` of the parent |
| `delegation.depth` | integer | no | 1–3 |
| `approval.requiredAbove` | integer | no | base units that trigger approval |
| `approval.approvers` | string[] | no | key ids, non-empty |

All amounts are integer base units of `asset`. For USDC that is 6 decimals, so
`10 USDC` is `10000000`. Floats are invalid.

## 3. Validation rules

Structural validation is the JSON Schema. Semantic validation is normative and
runs after parsing.

| Code | Severity | Rule |
|---|---|---|
| `mandate.window` | error | `validFrom < expiresAt` |
| `mandate.window.long` | warning | lifetime > 90 days |
| `mandate.limits` | error | limits positive, `perTx <= total` |
| `mandate.subject` | error | `issuer != subject` |
| `mandate.audience.duplicate` | error | no duplicate payees |
| `mandate.rails.unknown` | error | rails from the known set |
| `mandate.purpose` | error | 3–200 characters |
| `mandate.nonce` | error | at least 16 characters |
| `mandate.approval.range` | error/warning | `requiredAbove > 0`; warning if above `perTx` |
| `mandate.approval.duplicate` | error | unique approvers |
| `mandate.depth` | error | `1 <= depth <= 3` |
| `mandate.delegation` | error | `parentId != mandateId` |

A validator MUST reject on errors and MAY surface warnings.

## 4. Delegation invariants

A child mandate `C` derived from parent `P` is valid only if all of the
following hold:

```
C.issuer            == P.subject
C.delegation.parentId == P.mandateId
C.delegation.depth  == (P.delegation.depth or 0) + 1
C.delegation.depth  <= 3
C.subject           != P.subject
C.audience          ⊆ P.audience
C.rails             ⊆ P.rails
C.limits.perTx      <= P.limits.perTx
C.limits.total      <= P.limits.total
C.limits.maxUses    <= P.limits.maxUses
C.validFrom         >= P.validFrom
C.expiresAt         <= P.expiresAt
P.expiresAt         >  now
```

The signer of `C` MUST hold `P.subject`. A verifier that does not check the
signer can be handed a child signed by an unrelated key with a forged issuer
field.

`C.asset` and `C.network` are inherited from `P`. A child cannot change the
asset or the settlement network, because that would change the meaning of every
limit above it.

## 5. Signature envelope

```json
{
  "mandate": { "...": "the object from section 2" },
  "signature": {
    "alg": "Ed25519",
    "keyId": "ed25519:9a1c...",
    "value": "base64(raw 64-byte signature)"
  }
}
```

Signing input is `UTF-8(canonical_json(mandate))` where canonical JSON is:

- object keys sorted lexicographically
- no insignificant whitespace
- UTF-8, no ASCII escaping
- no floats, no NaN, no Infinity

This matches RFC 8785 for the value types the schema allows. A verifier MUST
reject unknown `alg` values. A verifier MUST check that `signature.keyId`
matches the key it was given; otherwise a signature from one key can be
presented as another.

The `mandateId` is inside the signed body. An attacker cannot swap it without
invalidating the signature.

## 6. Security considerations

**Delegation is not transitive by default.** Verifying a child signature only
proves the parent subject signed it. A verifier that cares about the root has
to walk the chain and check every hop. Skipping the walk means a compromised
intermediate can mint authority the root never granted.

**Sibling budgets need state.** Per-child checks are local. Five children each
taking 20% of a parent budget are individually valid and collectively a
problem. A registry that records issued children is required to enforce the
aggregate.

**Revocation needs a list.** Expiry is not revocation. A short lifetime limits
the damage; it does not undo a leaked key.

**Key ids are labels.** `ed25519:<hash>` is not a trust anchor. The verifier
has to know which key id belongs to the principal it trusts. In a deployment,
that mapping comes from the same place the principal's identity comes from.

**Approval thresholds are hints without an approval proof.** This version has
no field carrying the approver signatures. A gate can require them out of band,
but the mandate alone does not prove approval happened.

## 7. References

- Agents on blockchains: a survey, arXiv:2601.04583
- SoK: agent-to-agent payments, arXiv:2604.03733
- x402 free-riding, arXiv:2605.30998
- RFC 8785, JSON Canonicalization Scheme
- RFC 8032, EdDSA
