# Contributing

Start with the README development setup. Before proposing a change, run:

```sh
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m pytest
python -m benchmarks.evaluate
```

Keep the core standard-library-only. Add tests for a changed invariant, and include
both a correct control and a seeded failure when extending coverage. Keep fixtures
synthetic, deterministic and free of credentials. Explain why an edit improves the
boundary rather than adding a second authorization engine to the fake service.

Do not silently change the frozen benchmark corpus; introduce a versioned corpus
and explain its difference. Unsupported boundaries must remain visible. Use small
conventional commits such as `fix: reject an expired approval`.

Useful contributions include a sanitized fixture, a documentation correction, or
a tested framework-version update. Include the exact command, Python/framework
versions and redacted error category in bug reports. Never post real customer
messages, private recipient lists, API keys or production credentials.
