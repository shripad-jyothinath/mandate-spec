# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
