# Review log: security-findings.md

## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev`. Diffs against `344299c81`. Secrets: `git -C D:/esgtech-main-dev ls-tree -r --name-only origin/main-dev`, filtered by name, nothing opened.

- Re-verified S1 to S32 against main-dev. All hold. Line moves: S1 and S2 (proxy), S5 (getmethod 120, getpreviousunit 239), S9 (proxy 180-181), S12 (proxy 162), S17 (securityScoping 215), S22 (export-dashboard-pdf 22, 166, 169), S27 (chat 212), S28 (114, 254).
- S12 widened: raw `admin` passes the KPI report routes and KPI Monitoring actions and skips their feature checks.
- S33 added (Low): session-status answers `active: true` when the uncached session read throws. Severity counts are now 1 Critical, 9 High, 12 Medium and 11 Low, 33 in total.
- Added a main-dev status table. The tracked secret-like names are the same three files.
- New handlers read: KPI report docx, preview, preview file, decarbonisation baseline and tab action. Removed handlers carried no finding.
- Gaps: the deployment-dependent items are unchanged and still unverifiable from source.
