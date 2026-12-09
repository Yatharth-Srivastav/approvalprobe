# Limitations and security boundaries

ApprovalProbe tests a contract; it does not enforce production permissions or
authenticate reviewers. A fixture identity is not a signed human identity. A
passing suite is neither a compliance audit nor security certification.

## Supported versions

| Component | Target |
| --- | --- |
| Python | 3.12, 3.13, 3.14 in Linux/Windows CI |
| LangGraph | 1.3.0 only |
| LangGraph SQLite checkpointer | 3.1.3 only |
| Fixture/report/service schema | 1 |

The live CI matrix is the source of truth for verification status. macOS and other
framework versions are not part of the verified matrix. A framework upgrade must
rerun the actual integration, not only the SQLite demo.

## Coverage boundaries

- Two sequential reviewer orders, not true concurrent transactions, scheduler
  exploration, linearizability testing or a TOCTOU proof.
- Clean interpreter restart between operations; not power loss, SIGKILL during a
  write, or filesystem corruption.
- One deterministic commit-then-timeout fault; no arbitrary network partitions,
  failed-before-commit matrix, clock skew or distributed consistency model.
- One protected mail-service contract, not a generic HTTP/MCP interception layer.
- Fixed fixtures, first failing prefix, no Hypothesis generation or shrinking.
- Six seeded fault classes and six correct configurations share example code;
  neither is a random sample of real applications.
- Strong handwritten lifecycle tests can detect the same seeded defects. No
  competitor integration-effort advantage has been measured.

## Data and execution

There are no automatic uploads, model calls, production credentials or telemetry
in the core. The built-in LangGraph adapter disables tracing explicitly. Custom
adapters are arbitrary trusted Python and may contact services or exfiltrate data;
the runner is not a sandbox and cannot stop malicious adapters tampering with files.

Only run adapters against disposable services you are authorized to test. Never
use real email, refund, payment or administrative APIs in these demos. `.env.example`
contains no secrets because none are needed. Python installation and GitHub CI
naturally require network access to retrieve packages/code.

Reports omit payloads and suppress arbitrary exception text. They still contain
scenario names, adapter specifications, environment versions and checkout hashes.
Keep names non-sensitive. Temporary databases contain synthetic payloads in clear
text; cleanup is not cryptographic erasure. The lock file pins versions, not
download hashes, and is not a software supply-chain guarantee.

Reports identify the working directory's Git HEAD when available; dirty work and
external installed adapters may differ from that commit. For reproducible evidence,
run from a clean checkout, install the lock file, and retain the exact fixture bytes.
