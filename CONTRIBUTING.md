# Contributing

Small project, short rules.

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Changes that need a schema version bump

- Adding, removing, or renaming a field
- Changing the meaning of a limit
- Changing the canonical signing input
- Changing a delegation invariant

Open an issue first. A schema change is a coordination problem, not a pull
request.

## Changes that do not

- New validation codes for existing rules
- CLI ergonomics
- Documentation and examples
- Tests

## Before you open a pull request

- `pytest` passes
- New behaviour has a test
- `CHANGELOG.md` has an entry under `Unreleased` for anything user-visible
- The README still describes what the code does

## Style

- Python 3.10+, type hints on public functions
- No new runtime dependency without a reason in the pull request
- Error codes are `area.thing`, lowercase, dot-separated
- Comments explain why, not what

## Security

See [SECURITY.md](SECURITY.md). Do not report vulnerabilities in a public issue.
