# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.2] - 2026-12-22

### Added

- `public_from_private` is exported, so callers can derive the verification
  key from a signing key without reaching into `mandate_spec.keys`.

## [0.1.1] - 2026-12-22

### Added

- `check_narrowing(parent, child)` for verifiers. It applies the same
  invariants as `derive_child` to a mandate that was issued elsewhere, which is
  what a firewall needs when it walks a delegation chain.

### Changed

- `derive_child` now builds the child and runs `check_narrowing`, so issuance
  and verification share one rule set.

## [0.1.0] - 2026-12-22

### Added

- `Mandate` object with audience, per-transaction cap, total budget, use count,
  validity window, rails, purpose, optional approval, and optional delegation.
- JSON Schema (draft 2020-12) for the mandate body.
- Ed25519 signing and verification over canonical JSON.
- Semantic validator with stable error codes.
- Delegation with narrowing invariants and a depth cap of 3.
- `check_sibling_budget` helper for the aggregate case the spec cannot see.
- CLI: `keygen`, `issue`, `verify`, `inspect`, `validate`, `delegate`.
- Tests for the model, schema, validator, delegation, signatures, and CLI.

### Known gaps

- No revocation list.
- No chain walking in `verify`.
- No payment-object binding.
- No state for sibling budgets.
