# Contributing

Changes must keep the fast path deterministic, privacy-aware and independently
reproducible.

1. Use generated records with the visible `syn-` identifier prefix.
2. Keep raw, staging and public schemas separate.
3. Add a quality or privacy test for every new field and transformation.
4. Run `make test`, `make demo` and `python scripts/content_guard.py`.
5. State whether a change belongs to the tested SQLite path or the optional
   container path.

Never include real health data, employer material, private schemas, credentials,
contact details, production endpoints or copied decision rules.
