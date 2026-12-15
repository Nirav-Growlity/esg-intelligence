# factors

Emission factors as published year sets, and the one lookup the platform reads them through (proposal `question-and-factor-data.md`, 5.2 and 5.3). Platform-wide reference data: tenancy kind `global`, no org, no row security.

## Owns

- `models.py`: `FactorDataset` (provenance only), `FactorYearSet` (one per method, question, year, revision), `ChoiceList`/`ChoiceItem`, `ResolverData`, `FactorUnit`, `Factor`, `DatedFactor` (CEA).
- `fields.py`: `OrderedJSONField`, a Postgres `json` column. `jsonb` re-sorts object keys; options and resolver data must keep today's order.
- `lookup.py`: `resolve(method, question_code, year, month=None, bulk=False) -> Resolved | None`. Returns today's requested-year bucket `{context: {unit: {label, source: {key: {name, factor, ...}}}}}` in today's order, plus the set's choice lists and resolver data for `ghg.legacy_config.join`.
- `importer.py` and `manage.py import_factor_export [folder] [--report file]`: loads the B1 export (default `factors.seed.export_dir()`) into published sets and prints a report. Refuses when any factor data exists. A successful import writes one audit row in the same transaction (module `emission_factors`, action `import`, no org), under `IMPORT_SCOPE`: platform scope with system as the actor, since a command has no request or user. The row holds the counts and the export's run time and old-app commit.
- `seed/`: the committed B1 archive. `export_dir()` unpacks and verifies it once per process into a fresh private folder (removed at exit), never a shared path.
- `migrations/0002_dated_factor_overlap.py`: the exclusion constraint refusing overlapping active CEA windows.

## Rules the lookup keeps

- DEFRA: latest published set at or before the year (2027 gets 2026); none before 2015. GHG Protocol: exact year only.
- CEA for Q4 and Q19 (both read the Q4 rows), only when the set is for the requested year itself: entry month or April, the form year, `cea` / `cea_N` grouping with `applicableMonths` in bulk mode. `covers()` is today's (year, month) test, including the NULL end-month rule; the database constraint uses the same window.
- Factors are `Decimal` with the imported digits; `float()` gives today's number. Nulls stay null.

- Who reads it: `ghg.api` (`GET /api/v1/ghg/forms/{method}/{code}` and its `validate`), which sends factors as decimal strings. Nothing else serves factors yet.

## Invariants

- A published set never changes; a correction is a new revision (ADR 0013).
- `resolve` builds its result per call, so CEA injection never touches shared data.

## Tests

`tests/test_factor_equivalence.py` (every B1 call against `resolve`, plus the form rebuild from stored choice lists and the import's audit row), `tests/test_factor_lookup.py` (CEA, fallback and overlap rules on made-up data) and `tests/test_factor_seed.py` (the private unpack). The made-up set builders `make_set`, `fy` and `cea` are in `tests/factories.py`.
