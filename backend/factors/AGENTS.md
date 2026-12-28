# factors

Emission factors as published year sets, the one lookup the platform reads them through, and the staff workflow that publishes them (proposal `question-and-factor-data.md`, 5.2 to 5.4; ADR 0013, 0014, 0015). Platform-wide reference data: tenancy kind `global`, no org, no row security.

## Owns

- `models.py`: `FactorDataset` (provenance only), `FactorYearSet` (one per method, question, year, revision; a draft records `base_set`, `contributors` and its `edit_dataset`), `ChoiceList`/`ChoiceItem`, `ResolverData`, `FactorUnit`, `Factor`, `DatedFactor` (CEA), `WorkbookUpload` (one uploaded DESNZ file: hash, version, unmapped rows), `FactorImport` (what one upload did to one draft, with that draft's own dataset).
- `fields.py`: `OrderedJSONField`, a Postgres `json` column. `jsonb` re-sorts object keys; options and resolver data must keep today's order.
- `lookup.py`: `resolve(method, question_code, year, month=None, bulk=False) -> Resolved | None`. Returns today's requested-year bucket `{context: {unit: {label, source: {key: {name, factor, ...}}}}}` in today's order, plus the set's choice lists and resolver data for `ghg.legacy_config.join`.
- `importer.py` and `manage.py import_factor_export [folder] [--report file]`: loads the B1 export (default `factors.seed.export_dir()`) into published sets and prints a report. Refuses when any factor data exists. A successful import writes one audit row in the same transaction (module `emission_factors`, action `import`, no org), under `IMPORT_SCOPE`: platform scope with system as the actor, since a command has no request or user. The row holds the counts and the export's run time and old-app commit.
- `seed/`: the committed B1 archive. `export_dir()` unpacks and verifies it once per process into a fresh private folder (removed at exit), never a shared path.
- `migrations/0002_dated_factor_overlap.py`: the exclusion constraint refusing overlapping active CEA windows.
- `publication.py`: copying a set into a draft (SQL `INSERT … SELECT`, stored order kept), the multiplier (`multiply`: today's `round(f × m × 1e8) / 1e8` with JavaScript's `Math.round`, in `Decimal`; a multiplier of 1 copies unchanged), `variance` (today's one-decimal % and the 10% warning), `published_set`, and `diff` with `choice_coverage` (context keys the form's choices can produce against the set's factor contexts; `None` for forms with no `getAvailableUnits` field, Q12 to Q18).
- `desnz.py`: `read_flat_file` for the DESNZ flat file (size, entry and inflated-size caps checked in Python before python-calamine reads it; factors as `Decimal(format(f, ".15g"))`, the digits DESNZ shows), and `load_profile` for `mappings/desnz-flat.json`. `manage.py build_desnz_profile <2025.xlsx> <2026.xlsx> [--report]` regenerates the profile from the B1 export and writes a review report.
- Operations (`operations/`, module `emission_factors` in audit, no org): `factors.start_draft`, `factors.edit_draft`, `factors.import_workbook` (multipart, `upload = True`; after commit the workbook goes to storage at `factors/desnz/<year>/<sha256>.xlsx`, the key in each dataset's `source_file_key`), `factors.approve`, `factors.publish`, `factors.discard` (`drafts.py`, `workbook.py`); `factors.cea_create`, `factors.cea_update`, `factors.cea_deactivate` (`cea.py`). Grants: `emission_factors.manage` for drafts, imports and CEA; `emission_factors.approve` for approve and publish.
- Reads (`api.py`, under `/api/v1/factors/`, `emission_factors.view`): `catalog` (question titles are today's `questions.title` in the request's locale, `ghg.labels.question_text`), `sets` (the set in effect by the lookup's own rule, revisions, the open draft), `sets/{id}/rows` (today's column labels), `sets/{id}/diff`, `cea`, `overview` (every open draft of any method and year with `change_counts`, and each question's set in effect for one method and year).

## Rules the lookup keeps

- DEFRA: latest published set at or before the year (2027 gets 2026); none before 2015. GHG Protocol: exact year only.
- CEA for Q4 and Q19 (both read the Q4 rows), only when the set is for the requested year itself: entry month or April, the form year, `cea` / `cea_N` grouping with `applicableMonths` in bulk mode. `covers()` is today's (year, month) test, including the NULL end-month rule; the database constraint uses the same window.
- Factors are `Decimal` with the imported digits; `float()` gives today's number. Nulls stay null.

- Who reads it: `ghg.api` (`GET /api/v1/ghg/forms/{method}/{code}` and its `validate`), which sends factors as decimal strings. Nothing else serves factors yet.

## Invariants

- A published set never changes; a correction is a new revision (ADR 0013). One open draft per (method, question, year); one published set per (method, question, year).
- Nobody in a draft's `contributors` (who started, edited or imported into it, Super Admin included) may approve or publish it. Any edit or import clears an approval. Every draft operation locks the draft row first.
- Publishing refuses a draft whose year gained a published set other than its `base_set` (409 `stale_draft`), supersedes the previous revision and publishes the draft's own datasets, in one transaction. Saved entries keep their snapshot factor.
- Each draft has its own datasets, so discarding one never deletes a dataset another set uses.
- An import adds a missing DEFRA source after the unit's other sources, so the default (first) source never changes.
- CEA writes take effect at once and are validated (edge cases 12 to 15): value ≥ 0, months 1 to 12, end month and year together, end not before start, no duplicate active period, no overlapping window.
- `resolve` builds its result per call, so CEA injection never touches shared data.

## Tests

`tests/test_factor_equivalence.py` (every B1 call against `resolve`, plus the form rebuild from stored choice lists and the import's audit row), `tests/test_factor_lookup.py` (CEA, fallback and overlap rules on made-up data), `tests/test_factor_seed.py` (the private unpack), `tests/test_factors_publication.py` (the two-person workflow, multiplier and variance with Hypothesis, workbook import and diff), `tests/test_factors_cea.py`, `tests/test_factors_matrix.py` (the permission matrix) and `tests/test_desnz.py` (the reader on made-up workbooks; the real flat files when `FLAT_DIR` is set). The made-up set builders `make_set`, `fy` and `cea` are in `tests/factories.py`.
