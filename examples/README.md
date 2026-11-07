# Examples

Two signed mandates and the public keys needed to check them.

- `root.json` — a human grants an orchestrator 50 USDC over 5 uses, 10 per
  transaction, until 2027-01-01.
- `child.json` — the orchestrator grants a worker 10 USDC over 2 uses, 2 per
  transaction, until 2026-12-20, and only for one of the two payees.

The private keys were generated for this example and discarded. The signatures
are real, so these files can be used to test a verifier:

```bash
mandate verify examples/root.json --public-key examples/human.pub.json
mandate verify examples/child.json --public-key examples/agent.pub.json
mandate inspect examples/child.json
```

`child.json` should fail if you verify it with `human.pub.json`, because the
orchestrator signed it, not the human. That is the delegation chain working.
