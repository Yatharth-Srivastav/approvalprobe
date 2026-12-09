# Synthetic benchmark methodology

Run from a clean checkout with the locked development/LangGraph environment:

```sh
python -m benchmarks.evaluate --output reports/benchmark.json
```

`fixtures/lifecycle.json` was frozen before the comparison implementations were
evaluated. It contains the same 24 cases as the example suite. The SHA-256 of the
raw fixture bytes is stored in every report; preserve LF line endings.

## Comparisons

1. **Happy-path baseline:** explicit approve and reject cases only.
2. **Handwritten lifecycle baseline:** fixture-specific expected effects in
   `baselines.py`, including full recipient/body/thread/version comparison and
   duplicate counts. It uses the same application/service and event dispatch but
   not the reference model or its verdicts.
3. **ApprovalProbe:** model-driven expected effects, compared after every operation,
   plus portable reports and a consistent adapter boundary.

The happy-path baseline establishes what basic coverage omits, not a serious
competitor. The complete handwritten baseline is expected to detect the same six
fault classes. No integration-time advantage is asserted. Testament, Agent
Reliability Lab and MCPProxy have not been run in this comparison.

## Mutations and controls

One deliberately faulty SQLite application variant per omitted boundary:
`arguments`, `expiry`, `revocation`, `identity`, `thread`, `deduplication`.
Each runs all 24 cases. Detection requires a contract `FAIL` (exit 1), not a crash,
unsupported case or skipped test (exit 2).

The six correct configurations are default SQLite, application WAL mode, service
WAL mode, reopen-before-send, a fresh process per operation, and LangGraph with a
SQLite checkpointer. They share implementation code. They are **not six independent
implementations** or six external user integrations. Each runs all 24 cases, and
any non-PASS case fails the benchmark command.

Output includes all mutant/control case reports, first failing prefix length,
committed-effect counts, fixture digest, checkout commit, Python/framework/OS/CPU
metadata, and elapsed wall time. CI artifacts provide the measured result for each
tested commit. CPU/RAM and elapsed times are environment-specific; use runner logs
for infrastructure details. Setup minutes, external trial counts and minimum
shrunk sequence lengths are not measured.

## Interpretation

Report counts, such as “six seeded faults detected,” never universal percentages
or production safety estimates. Shared model/fixture mistakes remain possible.
The useful next experiment is an independently written application adapter and
unseen failure cases supplied with permission by another developer.
