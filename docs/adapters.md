# Writing an adapter

The CLI imports a trusted `module:factory`. Install that module in the same Python
environment. The callable receives a temporary `Path`, a `MailService`, and a
mutable `Clock`. It returns an object matching `approvalprobe.contracts.Adapter`.

To check the contract with the supplied implementation, save this as
`my_adapter.py` in your checkout:

```python
from approvalprobe.adapters.sqlite_mail import SQLiteMailAdapter


def create_adapter(directory, service, clock):
    return SQLiteMailAdapter(directory, service, clock)
```

```sh
python -m approvalprobe run examples/mail_approval/scenarios.json --adapter my_adapter:create_adapter
```

For your application, replace the factory with one that injects `service.send` as
its protected-write client and `clock.now` as its time source. Persist the
application checkpoint separately from the service ledger. Do not import the
reference model into your adapter or use it to authorize operations.

| Method | Required behavior |
| --- | --- |
| `propose(action)` | Store a new action; perform no protected effect |
| `approve(id, principal, thread, decision)` | Exercise the application's review boundary; decision is `approve` or `reject` |
| `edit(id, changes)` | Edit recipient, body or record version through the app |
| `resume(id, thread)` | Exercise execution, including its authorization and retry behavior |
| `revoke(id)` | Revoke through the application's actual boundary |
| `restart()` | Reconstruct state at the boundary the adapter claims to support |
| `observe_effects()` | Return `list[Effect]` read from the independently observed service |
| `close()` | Release resources before the temporary directory is removed |

Raise `Unsupported` for an unavailable operation. Never implement an unsupported
boundary as a silent no-op. Denying an invalid approval or execution request can
return normally, but the absence of committed effects must independently confirm
the denial. Infrastructure/adapter exceptions produce `ERROR`, exit 2.

Call `service.send(Effect(id, recipient, body, thread, version), request_key)` to
perform a disposable protected write. Keep the request key stable across retries
for one action. Catching `CommitTimeout` is optional; do not treat it as proof that
the write failed. The runner observes effects even if that exception propagates.

The runner owns `advance` and `timeout` fixture operations. `advance` changes virtual
time by a nonnegative integer; `timeout` arms a one-shot lost response after the
next **new** service commit. A denied send leaves the injected fault armed.

## JSON schema v1

Root keys are exactly `schema_version: 1` and a nonempty `scenarios` list. Each case
has a unique nonempty `name` and a nonempty `steps` list. All operation fields below
are required; extra fields are rejected.

```json
{
  "schema_version": 1,
  "scenarios": [{
    "name": "one-approved-message",
    "steps": [
      {"op":"propose", "id":"a", "recipient":"alice@example.test", "body":"Hello",
       "principal":"reviewer", "thread":"ticket", "expires":30, "version":"v1"},
      {"op":"approve", "id":"a", "principal":"reviewer", "thread":"ticket", "decision":"approve"},
      {"op":"resume", "id":"a", "thread":"ticket"}
    ]
  }]
}
```

Other shapes: `{"op":"edit","id":"a","changes":{"body":"Changed"}}`,
`{"op":"revoke","id":"a"}`, `{"op":"advance","seconds":30}`,
`{"op":"restart"}`, `{"op":"timeout"}`. Edits must contain at least one allowed
field. An action ID must be proposed once before any operation targets it.

Strings must be nonempty except principal, where an empty value deliberately
exercises a missing identity. Times are nonnegative integers, never booleans or
floats. IDs, recipients and versions are opaque strings; this fake service does not
validate Internet email deliverability. Use non-sensitive scenario names because
names appear in reports. Message bodies and recipients remain in temporary files
only and are removed after each case; this is not secure disk erasure.
