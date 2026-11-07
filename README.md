# mandate-spec

A typed, signed way to say what an AI agent is allowed to spend.

A policy engine checks a request after the agent has already decided what to
ask for. A mandate describes the authority before the agent starts: who issued
it, which agent holds it, which payees it covers, how much it can move, how
many times, on which rails, and when it dies. The agent can only present a
mandate that already covers the payment.

```json
{
  "schemaVersion": "0.1",
  "mandateId": "urn:uuid:5f0c...",
  "issuer": "ed25519:9a1c...",
  "subject": "ed25519:4be2...",
  "audience": ["0xmerchant-api"],
  "asset": "USDC",
  "network": "base-sepolia",
  "limits": { "perTx": 10000000, "total": 50000000, "maxUses": 5 },
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2027-01-01T00:00:00Z",
  "nonce": "7f3a9c1e5b2d8a4f6c0e9b7d3a1f5c8e",
  "rails": ["x402", "eip3009"],
  "purpose": "api credits for the research agent"
}
```

That object is signed with Ed25519 and shipped as
`{"mandate": {...}, "signature": {...}}`.

## Why

I built a wallet with an allow-list and a daily cap in
[agent-wallet-101](https://github.com/shripad-jyothinath/agent-wallet-101), then
a 402 replay lab in
[x402-replay-lab](https://github.com/shripad-jyothinath/x402-replay-lab). The
wallet could not express intent. The lab could not express scope. Both of them
were checking a request against rules that lived in code, not against an
authorization the principal actually signed.

This repo is the missing object. It is project 3 of a five-part ladder:

1. **agent-wallet-101**: a wallet with static limits.
2. **x402-replay-lab**: why a signed payment needs a nonce and an expiry.
3. **mandate-spec** (this repo): a language for what an agent may do.
4. **authority-closure**: enumerate what a payment object actually authorizes.
5. **mandate-firewall**: the pre-signature gate that ties it together.

## The part that matters: delegation narrows

An agent can hand a smaller mandate to a sub-agent. Every dimension has to
shrink or stay the same.

| Dimension | Rule |
|---|---|
| per-transaction cap | child ≤ parent |
| total budget | child ≤ parent |
| number of settlements | child ≤ parent |
| expiry | child ≤ parent |
| start time | child ≥ parent |
| audience | child ⊆ parent |
| rails | child ⊆ parent |
| depth | at most 3 |
| signer | must be the parent's subject key |

Anything else is privilege escalation with extra steps.

```bash
mandate delegate root.json \
  --parent-public-key human.pub.json \
  --key agent.json \
  --subject "$CHILD_ID" \
  --audience 0xmerchant-api \
  --per-tx 2 --total 10 --uses 2 \
  --expires 2026-12-20T00:00:00Z \
  --purpose "child api credits" \
  --out child.json
```

The CLI verifies the parent's signature before deriving anything. A child that
asks for more is rejected with a code, not silently clamped:

```
delegation.total: child total exceeds parent
delegation.expiry: child cannot outlive the parent
delegation.audience: child audience must be a subset of the parent audience
```

## Install

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

Python 3.10+. Runtime dependency is `cryptography` for Ed25519. The JSON Schema
is in [`schema/mandate.schema.json`](schema/mandate.schema.json) and does not
need Python to use.

## Use it

```bash
mandate keygen --out human.json --public-out human.pub.json
mandate keygen --out agent.json
AGENT_ID=$(python -c "import json;print(json.load(open('agent.json'))['keyId'])")

mandate issue \
  --key human.json \
  --subject "$AGENT_ID" \
  --audience 0xmerchant-api \
  --per-tx 10 --total 50 --uses 5 \
  --expires 2027-01-01T00:00:00Z \
  --purpose "api credits" \
  --out root.json

mandate verify root.json --public-key human.pub.json
mandate inspect root.json
mandate validate root.json
```

`issue` and `delegate` write the signed envelope. `verify` checks the signature.
`validate` checks structure and semantics without a key, which is what a
facilitator or a marketplace would run before accepting a mandate.

Amounts on the command line are USDC. Amounts in JSON are integer base units
(6 decimals). Mixing those two representations is a classic way to lose a
factor of a million, so the boundary is explicit and tested.

## Design decisions

**Ed25519, not ECDSA.** Mandates are long-lived relative to payments and are
verified off-chain by facilitators, marketplaces, and other agents. Ed25519
gives small keys, deterministic signatures, and no malleability. The envelope
has an `alg` field so a post-quantum suite can be added later without changing
the mandate body.

**Key ids, not DIDs.** `ed25519:<16 hex>` is enough to identify a signer in a
demo and in a test suite. It is not a resolution mechanism. A production
deployment should wrap the same body in a DID or an ERC-8004 identity and keep
the signature envelope.

**Canonical JSON.** Signing input is sorted-key, no-whitespace JSON. That is
RFC 8785-compatible for the types this schema allows, and floats are banned
everywhere. The test suite pins the exact bytes.

**Depth cap of 3.** Unlimited delegation chains are a liability: every hop is
another place for authority to leak, and every verifier has to walk further.
Three is enough for human → orchestrator → worker → tool.

**Integer amounts.** No floats in the signed object, ever.

## What it does not do

- **Sibling budget accounting.** Each child can be a valid subset of the parent
  while the children together exceed it. `check_sibling_budget` catches the
  arithmetic, but the spec has no registry. Project 5 adds one.
- **Revocation.** There is no revocation list. An expired mandate is dead; a
  compromised one is not.
- **Chain verification.** `verify` checks one signature. It does not walk
  `delegation.parentId` to the root. Project 4 does that.
- **Payment-object binding.** A mandate says how much and to whom. It does not
  say which calldata is acceptable. That is the authority-closure problem, and
  it is the next repo.

Those four gaps are deliberate. They are the reason the ladder continues.

## Status

`0.1`. The schema will change before `1.0`. Breaking changes get a `CHANGELOG`
entry and a schema version bump. See [docs/spec.md](docs/spec.md) for the field
table, validation codes, and security notes.

## Tests

```bash
pytest
```

Covers round-tripping, schema conformance, every validation rule, every
delegation invariant, depth exhaustion, signature tampering, and an end-to-end
CLI flow.

## License

Apache-2.0. See [LICENSE](LICENSE).
