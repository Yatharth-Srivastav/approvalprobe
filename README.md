# ApprovalProbe

**Test what your approval gate actually protects.**

[![CI](https://github.com/Yatharth-Srivastav/approvalprobe/actions/workflows/ci.yml/badge.svg)](https://github.com/Yatharth-Srivastav/approvalprobe/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

A reviewer approves an email to Alice. Someone changes the recipient to Bob before
the workflow resumes. Does the application still send it?

ApprovalProbe is a local Python library and CLI that exercises approval lifecycles
against an application adapter, then checks what a disposable protected service
**actually committed**. It does not trust an application's “denied” log message.

Built for developers testing human-approved support and operations workflows.
No model, API key, real email account, or hosted service is needed. The core package
has **zero runtime dependencies**.

![Captured CLI output: recipient-swap defect fails and corrected application passes](docs/demo.png)

The image shows selected output from actual runs; [full captured transcript](docs/demo.txt).

## Try it in four commands

Requires Python 3.12+ and Git. Use a virtual environment for development; the quick
demo below installs only the dependency-free core. On Windows, `py -3.12` can replace
`python` if your default Python is older.

```sh
git clone https://github.com/Yatharth-Srivastav/approvalprobe.git
cd approvalprobe
python -m pip install .
python -m approvalprobe run examples/mail_approval/scenarios.json
```

Expected result: **24 PASS, exit 0**. The installed `approvalprobe` command is also
available if your Python scripts directory is on `PATH`.

Plant the recipient/body/version binding defect in the disposable demo:

```sh
python -m approvalprobe run examples/mail_approval/scenarios.json --fault arguments
```

Expected result: **3 FAIL, 21 PASS, exit 1**. This is a successful demonstration of
the tester detecting intentionally broken application code. Remove `--fault` to run
the corrected application again.

## What it tests

| Boundary | Included cases |
| --- | --- |
| Approval | Approve, reject, missing or wrong reviewer, resume without approval |
| Freshness | Expiry at the boundary, late approval, expiry after restart, revocation |
| Binding | Changed recipient, body or external record version; wrong thread |
| Recovery | Repeated resume, commit-then-timeout, reopen and process recovery |
| Ordering | Both sequential approve/reject orders; first valid decision wins |
| Controls | Separate legitimate action IDs, edits before approval, Unicode payloads |

All 24 fixtures use a virtual clock and an explicit operation order. Each scenario
gets separate temporary application and service databases. Reports identify the
first failing prefix and include operation outcomes, committed-effect counts, a
fixture SHA-256, package version, environment, and the current checkout's commit.
They omit recipients, message bodies, principals and action IDs.

## Usage

```sh
# Machine-readable results; exit code still signals failure or incomplete coverage.
python -m approvalprobe run examples/mail_approval/scenarios.json --format json --output reports/results.json
python -m approvalprobe run examples/mail_approval/scenarios.json --format junit --output reports/results.xml

# Every application operation runs in a fresh Python interpreter.
python -m approvalprobe run examples/mail_approval/scenarios.json --adapter subprocess

# Actual LangGraph interrupts and a durable SQLite checkpointer.
python -m pip install -r requirements-lock.txt '.[langgraph]'
python -m approvalprobe run examples/mail_approval/scenarios.json --adapter langgraph
```

| Exit | Meaning |
| --- | --- |
| `0` | Every case passed |
| `1` | At least one contract violation, with no incomplete cases |
| `2` | Invalid input, adapter/setup error, or unsupported coverage |

Incomplete coverage takes precedence over violations. JUnit represents unsupported
cases as skipped **and the CLI exits 2**. An empty suite is an error. Missing effect
observation is an error. Application errors are never silently retried.

### Test your own workflow

Implement the small [adapter protocol](src/approvalprobe/contracts.py) and expose a
factory accepting `(directory, service, clock)`:

```sh
python -m approvalprobe run my-scenarios.json --adapter my_package.approvals:create_adapter
```

Your adapter must redirect all protected writes to the supplied disposable service.
`observe_effects()` must agree with that service's ledger. This first release does
not accept arbitrary production-service observers. See the complete
[integration guide](docs/adapters.md), including operation semantics and a runnable
factory example.

## Architecture

```mermaid
flowchart LR
    S[Validated JSON scenarios] --> R[Deterministic runner]
    R --> M[Independent reference model]
    R --> A[Application adapter]
    A --> W[SQLite app or LangGraph workflow]
    W --> F[Disposable mail service]
    F --> L[SQLite effect ledger]
    M --> V[Compare after every operation]
    L --> V
    V --> O[Text / JSON / JUnit evidence]
```

The model stores approved argument tuples; the example application binds its grant
with canonical JSON and SHA-256. They do not share authorization logic. The mail
service knows nothing about approval: it commits requests and enforces idempotency
keys, so an unauthorized send is observable rather than hidden by a second policy
gate. See [architecture and design decisions](docs/architecture.md).

Stack: Python 3.12+, dataclasses, argparse, stdlib SQLite, pytest, Ruff, mypy and
GitHub Actions. LangGraph 1.3.0 / SQLite checkpointer 3.1.3 are optional, pinned
integration dependencies. The [lock file](requirements-lock.txt) records exact
development and integration dependency versions. It is not needed for core use.

## Evaluation, not a security certification

The [frozen corpus](benchmarks/fixtures/lifecycle.json) contains 24 designed
scenarios. Six seeded application faults cover argument binding, expiry,
revocation, identity, thread binding and deduplication. Evaluation also runs six
correct **configurations**, sharing application code, across the same corpus.

Measured on the [initial integration CI run](https://github.com/Yatharth-Srivastav/approvalprobe/actions/runs/48251393309):
**6/6 seeded fault classes detected; 144/144 correct scenario runs passed**. The
handwritten lifecycle baseline also detected 6/6. Raw evidence is retained in
[benchmarks/results/initial.json](benchmarks/results/initial.json); newer CI runs
publish their own artifacts. These counts describe only this synthetic corpus.

```sh
python -m benchmarks.evaluate --output reports/benchmark.json
```

The evaluation compares a two-case approve/reject baseline with an explicit
handwritten lifecycle baseline. Both the complete handwritten baseline and the
reusable suite are expected to catch all six faults: the proposed benefit is
reusable integration and reporting, **not superior detection over well-written
pytest tests**. The command fails if the seeded defects are missed or correct
controls fail. CI uploads raw reports as artifacts.

See [benchmark methodology](benchmarks/README.md). Integration time, independent
user adoption, competitor-package performance and production failure rates have
not been measured. No claim of novelty or universal accuracy is made.

## Development

```sh
python -m venv .venv
# Activate: Windows PowerShell: .venv\Scripts\Activate.ps1
# Activate: Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements-lock.txt -e '.[dev,langgraph]'
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
```

CI runs these checks on Linux and Windows with Python 3.12, 3.13 and 3.14. The
optional framework test skips only when LangGraph is absent; CI installs it and
must exercise it. For a core-only test environment, install `.[dev]` instead.

Windows Application Control may block downloaded native extensions. In that case,
core/subprocess use remains available; run the full optional integration on a
compatible environment or inspect CI evidence. Do not disable system protections
to run the demo.

## Assumptions and limits

- Approval expires when virtual time is **greater than or equal to** its expiry.
- The first valid reviewer decision wins. Revocation is terminal for an action ID.
- Consequential arguments are recipient, body and an optional-in-principle record
  version. Schema v1 requires a version string; use a fixed value if not applicable.
- Principal and thread are fixture identifiers, not production authentication.
- Decision-order tests enumerate two **sequential** schedules. There is no claim
  of parallel race coverage or atomic authorization across processes.
- A stable service idempotency key handles this fake service's retries. The toolkit
  cannot guarantee exactly-once effects at an arbitrary external service.
- Subprocess recovery uses clean process boundaries, not forced termination in the
  middle of an SQLite transaction. No property-based shrinking is implemented.
- Adapters execute trusted Python code with your permissions. This is not a sandbox.
- Only disposable services and synthetic fixtures belong in these examples.

Further details: [limitations and security boundaries](docs/limitations.md).

## Roadmap and contributing

Next priorities are independently completed adapter trials, measured integration
effort against handwritten tests, bounded concurrent commit-boundary schedules,
forced-crash recovery and property-based sequence minimization. A second framework
depends on demonstrated need. There is no hosted dashboard or automatic telemetry.

See [CONTRIBUTING.md](CONTRIBUTING.md) for verification commands and fixture guidance,
[CHANGELOG.md](CHANGELOG.md) for release scope, and [LICENSE](LICENSE) for MIT terms.
