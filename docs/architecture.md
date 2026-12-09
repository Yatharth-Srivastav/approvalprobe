# Architecture and decisions

## Separate decisions from effects

`scenarios.validate` rejects unknown fields and operations, invalid types, reused
action IDs, duplicate scenario names and empty/non-executing suites. `runner`
executes the validated operation order with a fresh virtual clock per scenario.
There is no randomized scheduler or model-generated verdict.

`ReferenceModel` receives only the scenario events. Its authorization predicate
uses an approved `(recipient, body, version)` tuple, reviewer/thread matching,
expiry and revocation. It never reads an adapter's decision or checkpoint.

The disposable application independently persists a canonical approval digest
binding action ID, recipient, body, reviewer, thread, expiry and record version.
Six explicit fault switches each omit one enforcement boundary. They are negative
controls, not claims of vulnerabilities in LangGraph or another framework.

The runner checks effects after **every** operation, including edits and approvals,
so a write outside `resume` can also fail. It stops at the first mismatching prefix;
this is not a mathematically minimized counterexample. Replay the original fixture
at its recorded digest to reproduce the prefix.

## Persistence and ambiguous outcomes

Each case has `application.sqlite` and `effects.sqlite`. LangGraph additionally
uses `graph.sqlite`; its graph state contains action/thread identifiers, while
the application store owns the approval grant.

The fake service uses `BEGIN IMMEDIATE` and a unique request key. The transaction
inserts the effect and consumes the one-shot timeout fault atomically. Only after
commit does it raise `CommitTimeout`. The application records `unknown`, while
the independent observer sees one committed effect. Retrying the same action ID
returns the existing effect; changing arguments under the same key is an error.

Identical payloads under distinct action IDs legitimately commit twice. Deduping
by payload hash would incorrectly suppress those operations. The deduplication
mutant supplies a fresh request key each time and is caught on repeated resumes.

The service ledger has schema version 1 and rejects unknown versions. Application
and graph stores are disposable per experiment; no upgrade/migration path is
promised for their private schemas.

## Adapter choices

- **SQLite:** small, inspectable reference application. Each operation opens and
  closes its connections; `restart` reconstructs the adapter against the same files.
- **Subprocess:** a fresh interpreter handles every operation. State cannot survive
  in Python globals. The parent independently observes the same durable service.
- **LangGraph:** `StateGraph`, `interrupt`, `Command(resume=...)`, `get_state`, and
  `SqliteSaver` exercise public APIs. A resume value wakes the graph; the send node
  revalidates the durable grant. A timed-out send node is resumed with `None`.
  Tracing is explicitly disabled for the built-in integration.

See [LangGraph's interrupt reference](https://reference.langchain.com/python/langgraph/types/interrupt)
for node re-execution and checkpointer semantics. No private strict-mode API is used.

## Scope and tradeoffs

The protocol intentionally targets one supplied fake mail service. Requiring its
ledger to match adapter observations catches broken observers and avoids circular
“the app says it denied” checks. Arbitrary service-observer plugins are deferred.

The example's read/check/write operations do not implement a distributed atomic
approval boundary. Two sequential decision orders are tested, not parallel writers.
This limitation belongs in every public interpretation of the benchmark.

The core uses only Python's standard library. Optional integrations and development
tools are isolated in extras. A dependency lock supports reproducible evaluation;
pin updates require running the complete matrix again.
