# Security policy

## Supported versions

`0.1.x` is the current draft. Security fixes go to the latest `0.1.x` release.

## Reporting a vulnerability

Do not open a public issue. Use GitHub's private vulnerability reporting on this
repository (Security → Report a vulnerability), or email the address on the
maintainer's GitHub profile.

Include the mandate JSON, the key ids involved, and the smallest sequence of
commands that reproduces the problem. A proof of concept is welcome; a working
exploit against a live deployment is not.

You should get an acknowledgement within 72 hours. If the report is valid, the
fix and an advisory will be published together, and the reporter will be
credited unless they ask not to be.

## In scope

- Signature verification bypasses in `mandate_spec.keys`
- Delegation invariants that can be violated through the public API
- Canonicalization differences between the signer and the verifier
- Schema and validator disagreements that let an invalid mandate through
- Amount or time parsing that changes the meaning of a limit

## Out of scope

- The gaps listed in the README: revocation, sibling budgets, chain walking,
  and payment-object binding. Those are known and tracked.
- Attacks that require the issuer's private key.
- Denial of service through very large JSON documents. There is no size limit
  in `0.1`; a deployment should impose one.
- Social engineering.

## Design assumptions

- The verifier knows which key id belongs to the principal it trusts. Key ids
  are labels, not a trust anchor.
- The verifier checks the signer of a delegated mandate, not just the issuer
  field.
- A mandate is verified before it is used. Parsing is not verification.
