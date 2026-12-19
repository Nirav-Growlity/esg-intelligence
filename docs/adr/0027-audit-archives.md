# 0027 Audit archives: archived rows in their own table

- Status: accepted
- Date: 2026-12-18
- Decided by: the owner, in M11
- Settles: where archived audit rows live (ADR 0024 moved archives to M11). Amends ADR 0011 (an `archive` scope in which the schema owner may delete audit rows of a registered year).

## Context

- Today's archive script (`audit.md` O10) writes each org's financial year to a gzip JSON-lines file in R2, registers it, and deletes the rows with a root connection. The screens read those files at request time and filter them in memory with a second copy of the visibility rules and filters.
- Here the visibility rules (`audit/visibility.py`) and filters (`audit/filters.py`) are database queries, and the audit trigger refuses DELETE for every role (ADR 0011).

## Options

| Option | Trade-off |
|---|---|
| **Archived rows in `audit_log_archived`, a table with `audit_log`'s columns; the raw file still written to storage for the download** | The screens and the export reuse one set of rules and filters; archived rows stay in the database |
| gzip files only, read at request time, as today | `audit_log` shrinks the same way; the rules and filters need a second, in-memory implementation |

## Decision

1. `archive_audit_log --fy <start year> [--org <id>|platform] [--dry-run]`, run by hand as the schema owner, archives one org's year, oldest first, outside the last three years, as today. It writes the gzip file (`audit-archive/<org id|platform>/<FY label>.jsonl.gz`), reads it back and compares SHA-256 and line count, then registers the year in `audit_log_archive` and copies the year's rows into `audit_log_archived` in one transaction, then deletes them from `audit_log` in batches of 5,000. A rerun after a stop finds the register row and finishes the delete. Like today, a failed org is reported and the others go on, and the command exits 0.
2. Only in the `archive` scope, and only for the table's owner, may a row leave `audit_log`, and only once its copy is in `audit_log_archived` under a register row of the same org whose year contains it. RLS gives that scope, for the owner only, read and delete on `audit_log` and insert on the two archive tables. Nobody updates or deletes archived rows or the register.
3. The screens follow today's rules (`audit.md`, "Archive cutoff and paging"): the viewed org's archived years are listed; live rows before the end of its newest archived year are skipped; archived rows are read for a range that starts before that and spans at most 366 days, under the same visibility and filters, after the live rows. Filter options stay live only. The export appends archived rows up to its 100,000-row cap. Growlity Audit Logs downloads a year's raw file through a 15-minute link (a POST, since it writes an audit row); Admin Logs and the org screen have no download.
4. Today's archived years come from the B4 export as `audit_logs_archived` (every line of today's files), are imported as history, and are archived again with the command; the import report lists the years. An import never adds rows to a year already archived here.

## Consequences

- `audit_log_archived` and `audit_log_archive` are org-isolated tables written only by the owner, so their isolation is tested as the owner (`tests/test_audit_archiving.py`), not by the app-role cross-org tests.
- The note "It may take a few seconds to load" is gone: archived rows are read from the database.
