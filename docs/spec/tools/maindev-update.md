Task: bring reviewed specs from an older branch up to date with main-dev.

The specs in D:/esgtech-rebuild/docs/spec were written and reviewed against branch fea/ghg-summary-pdf-from-docx, which is 266 commits behind main-dev. The source of truth is now D:/esgtech-maindev, an extracted snapshot of origin/main-dev at d4a35ffd2. First read tools/brief.md (rules and template) in the spec folder. All its rules apply.

For each assigned doc:
1. Read its drift list in D:/esgtech-rebuild/tmp/drift/<name>.md (platform docs are named `_platform-<name>.md`). It lists each cited file that is modified (M) or deleted (D) on main-dev, plus module route, page and action files added or removed.
2. To see what changed, run read-only git in the old checkout: `git -C D:/esgtech-main-dev diff 344299c81 origin/main-dev -- <path>`. Then read the file in D:/esgtech-maindev.
3. Re-verify every claim that cites a changed file against D:/esgtech-maindev, and fix its behaviour and `path:line`. A file that isn't in the drift list is unchanged, so its citations stay valid.
4. Remove behaviour that no longer exists, and document new behaviour from added files. Also look for new non-route files on main-dev in the module's directories (`git -C D:/esgtech-main-dev diff --name-status 344299c81 origin/main-dev -- <dir>` shows A rows).
5. Keep the template sections. Re-check Edge cases (KEEP/FIX/DECIDE) and Open questions: close any the new code answers, and add new ones.
6. Append a section "## main-dev update (d4a35ffd2)" to the doc's review log in reviews/ (platform docs are `platform-<name>.md`; create the log if it's missing). List the claims re-verified, what changed, what was removed or added, and any gaps.

Hard limits: D:/esgtech-main-dev and D:/esgtech-maindev are read-only: no edits, formatting, write git commands (diff, show and log are fine), dev or build runs, or database scripts. Never open .env*, *key*.json, credentials or tokens, and never copy a secret value. Edit only your assigned docs and their review logs; other agents are working on the rest at the same time. Don't start subagents. No live HTTP requests.

Return one line per doc, under 40 words each: claims re-verified, behaviour changed, removed and added, and remaining gaps.
