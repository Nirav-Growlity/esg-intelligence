# Legacy export format (B4)

The contract between the B4 bridge export (a script run in the old repository) and `import_legacy`, `reconcile_legacy` and `copy_legacy_objects` in `backend/legacy/` (ADR 0025). Format name `esgtech-legacy-export/1`.

An export holds client data. It is written outside every repository, to the folder named by `LEGACY_EXPORT_DIR` on the operator's machine, and deleted once the cut-over is signed off. B4 against production runs only with the owner's consent and a SELECT-only database account.

## Folder

```
<export>/
  manifest.json
  tables/<table>.jsonl        one per table below, one JSON object per line
  totals/<name>.json          today's report sums, golden format (optional for import, needed to reconcile)
  complete.json               written last; an export without it is unfinished and refused
```

## manifest.json

| Field | Meaning |
|---|---|
| `format` | `esgtech-legacy-export/1` |
| `environment` | `local`, `development`, `staging` or `production`: the prefix today's storage keys carry. Every imported logo key must start with it; another prefix refuses the org, none leaves the logo out (ADR 0025). |
| `oldAppCommit` | The old app's commit the export ran against |
| `runStarted`, `runFinished` | ISO times of the run |
| `timeZone` | The IANA zone today's `DATETIME` columns are written in (the old app's process zone) |
| `tables` | `{ "<table>": { "rows": <line count>, "sha256": "<hex of the file>" } }` for every table |

The importer checks the format, the environment, that every table is listed, and each file's line count and SHA-256 before it reads a row.

## tables/

Every table is read whole with `SELECT *`, through mysql2 with `dateStrings: true` and `decimalNumbers: false`: dates and times stay as today's text (`2025-05-01 09:00:00`, zero dates as stored), decimals stay strings, JSON columns come as stored (text or parsed, both are read). Nothing is converted, renamed or filtered, except:

- `account`: only `userId`, `providerId` and `password` of rows with `providerId = 'credential'`. No tokens, no other providers.
- `users.password`: as stored (bcrypt or 64-hex SHA-256), used only when the user has no credential `account` row.

Tables: `organizations`, `organization_feature_access`, `growlity_admin_role`, `growlity_admin_user_permission`, `users`, `account`, `sites`, `entries`, `ghg_protocol_entries`, `site_fuel_cv_overrides`, `site_operational_metrics`, `org_intensity_metrics`, `notifications`, `admin_change_requests`, `admin_org_access_requests`, `login_logs`, `audit_logs`, `audit_logs_archived`.

`audit_logs_archived` holds every line of today's archive files (the ones `audit_log_archives` lists), read from R2 and written as `audit_logs` rows. The import brings them back as history and lists the years to archive again with `archive_audit_log` (ADR 0026).

Before the freeze, every change request still `pending` or `applying` is decided in the old app: their payloads hold today's ids, so the import lists and skips them.

## totals/

Today's report sums at the moment of the export, in the golden totals format (`D:\esgtech-rebuild-golden` README), keyed by today's org and site ids. They cover live orgs only, since no report runs for a deleted one; `reconcile_legacy` checks a deleted org's rows but not its totals.

| File | One row per | Fields |
|---|---|---|
| `ghg-detail-by-scope-question-site-month.json` | org, site, scope, question, year, month, method, methodology | `entryCount`, `emission`, `financialYear` |
| `ghg-monthly-by-site.json` | org, site, year, month | `scope1`, `scope2`, `scope3Defra`, `avoided`, `scope3GhgProtocol` |
| `ghg-totals-by-org-financial-year.json` | org, financial year | `scope1`, `scope2`, `scope3Defra`, `totalDefra`, `avoided`, `scope3GhgProtocol`, `totalGhgProtocol`, `ghgProtocolByCategory{code: {total}}` |

Each file is `{"rows": [...]}`. Numbers may be JSON numbers or strings; both are read as decimals.

## complete.json

`{"finished": "<ISO time>"}`, written after every other file.

## Order at cut-over

1. Freeze writes in the old app; drain waiting change requests.
2. Run B1 (golden data) and B4 on the environment going live.
3. `import_legacy <export> --dry-run`, read the report, fix names with `--names` if an org is refused for a country or state.
4. `import_legacy <export> --report <file>` as the schema owner.
5. `copy_legacy_objects --dry-run` with `LEGACY_STORAGE_*` unset, to check every stored file is in today's bucket (ADR 0025 item 8), then `archive_audit_log` for each year the import report lists.
6. `reconcile_legacy <export> --report <file>`; the owner signs off remaining differences in an exceptions file and the run is repeated with `--exceptions`.
