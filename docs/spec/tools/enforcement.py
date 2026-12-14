"""Static trace of actor guard and organization boundary for every inventoried API route and server action.
Reads D:/esgtech-maindev/src only. No application execution. Writes only the generated appendix of
_platform/tenant-enforcement.md between the APPENDIX markers.  Usage: python tools/enforcement.py [--dump]"""
from pathlib import Path
import re, json, sys, collections

SRC = Path("D:/esgtech-maindev")
SPEC = Path(__file__).resolve().parents[1]
DOC = SPEC / "_platform" / "tenant-enforcement.md"
rows = json.loads((SPEC / "tools/owners.json").read_text(encoding="utf-8-sig"))

HTTP = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")

ACTOR = {
    "session": r"\bgetAuthUser\(|\bgetAuthSession\(|auth\.api\.getSession\(|\brequireReportSession\(",
    "org_admin_guard": r"\brequireOrgAdmin\(|\bgetOrgAdmin\(",
    "supplier_guard": r"\brequireSupplier\(|\bgetSupplierUser\(",
    "growlity_admin_guard": r"\brequireGrowlityAdmin\(|\brequireAdmin\(",
    "staff_perm": r"\brequireAdminPermission\(|\bauthorizeAdminPermission\(|\bgetAdminAccessContext(?:ForUser)?\(|\bhasAdminPermission\(",
    "audit_viewer": r"\bgetOrgAuditViewer\(",
    "secret": r"\bhasValid(?:Bearer|Worker|Cron)Secret\(|CRON_SECRET",
    "developer": r"developer_session",
    "invite_token": r"\bfindInvitation\(|\bhashToken\(",
}
ORG = {
    "org_where": r"""(?:\.where(?:Ref)?\(\s*["'`](?:\w+\.)?(?:org_id|organization_id|orgId|organizationId)["'`]|(?:\b(?:where|and|or|on)\s+)?(?:\w+\.)?(?:org_id|organization_id)\s*(?:=|<>|!=|\bin\b|\bis\b)|\.where\(\s*["'](?:\w+\.)?id["'],\s*["']=["'],\s*(?:Number\(|String\()?(?:[\w?.]+\.)?(?:orgId|organizationId|org_id)\b)""",
    "org_value": r"\b(?:org_id|organization_id)\s*:\s*[\w(]",
    "org_session": r"\b(?:user|authUser|sessionUser|currentUser|principal|viewer|actor|me|session\??\.user)\??\.(?:org_id|orgId)\b",
    "org_compare": r"(?:\b(?:org_id|organization_id|orgId|organizationId)\b\)?\s*(?:!==|===|!=|==)|(?:!==|===|!=|==)\s*(?:Number\(|String\()?(?:[\w?.]+\.)?(?:orgId|organizationId|org_id)\b)",
    "owned": r"\b(?:getOwnedSite|getOwnedMetric|authorizeTarget|getOrgSupplier|userHasSiteAccess|getAllowedSiteIds|userHasAnySiteAssigned|canUserAccessCorporateDisclosures)\(",
    "site_filter": r"\bapplySiteFilter\(",
}
SUPPLIED = re.compile(
    r"""(?:\.get\(\s*["'](?:org_id|orgId|organization_id|organizationId)["']|\b(?:body|data|payload|params|query|input|json|parsed|args)\??\.(?:org_id|orgId|organization_id|organizationId)\b|\{[^}\n]*\b(?:org_id|orgId|organization_id|organizationId)\b[^}\n]*\}\s*=\s*(?:await\s+)?(?:body|params|data|payload|input|request\.json|req\.json))""")
STMT = re.compile(r"\b(?:selectFrom|insertInto|updateTable|deleteFrom)\(")
RAWSQL = re.compile(r"\bsql\s*(?:<[^>]*>)?\s*`")
ACTOR = {k: re.compile(v) for k, v in ACTOR.items()}
ORG = {k: re.compile(v, re.I) for k, v in ORG.items()}
IMPORT = re.compile(r"""(?:from\s+|import\(\s*|require\(\s*)["']([^"']+)["']""")
HANDLER = re.compile(r"^export\s+(?:async\s+)?function\s+(\w+)|^export\s+const\s+(\w+)\s*=", re.M)

cache = {}


def read(p):
    if p not in cache:
        try:
            cache[p] = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            cache[p] = ""
    return cache[p]


def resolve(spec, base):
    if spec.startswith("@/"):
        q = SRC / "src" / spec[2:]
    elif spec.startswith("."):
        q = (base.parent / spec).resolve()
    else:
        return None
    for c in (q, q.with_suffix(".ts"), q.with_suffix(".tsx"), Path(str(q) + ".ts"), Path(str(q) + ".tsx"),
              q / "index.ts", q / "index.tsx"):
        if c.is_file():
            return c
    return None


def signals(text, patterns):
    """first line number per signal, skipping comments and imports"""
    out = {}
    for no, line in enumerate(text.splitlines(), 1):
        s = line.lstrip()
        if s.startswith(("//", "*", "/*", "import ")):
            continue
        for k, pat in patterns.items():
            if k not in out and pat.search(line):
                out[k] = no
    return out


def count(rx, text):
    return sum(1 for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/*", "import ")) and rx.search(line))


def rel(p):
    return Path(p).resolve().relative_to(SRC.resolve()).as_posix()


def helpers(path, depth=2):
    """imported application files, depth-limited, UI components excluded"""
    seen, out, frontier = {path.resolve()}, [], [path]
    for _ in range(depth):
        nxt = []
        for f in frontier:
            for m in IMPORT.finditer(read(f)):
                t = resolve(m.group(1), f)
                if not t or t.resolve() in seen:
                    continue
                r = rel(t)
                if "/components/" in r or "/_components/" in r or r.startswith(("src/db/", "src/lib/auth.ts", "src/models/user-models/",
                                                                              "src/lib/admin-access/", "src/utils/response-format")):
                    continue
                seen.add(t.resolve())
                out.append(t)
                nxt.append(t)
        frontier = nxt
    return out


def split_handlers(text, kind):
    ms = list(HANDLER.finditer(text))
    hs = []
    for i, m in enumerate(ms):
        name = m.group(1) or m.group(2)
        if kind == "api" and name not in HTTP:
            continue
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        hs.append((name, m.start(), end))
    return hs


def admin_permission(path, method):
    """port of src/lib/admin-access/routes.ts adminPermissionForPath"""
    if path == "/api/admin/exit-impersonation":
        return None
    if path.startswith("/api/admin/role-management"):
        return "role_management.view" if method == "GET" else "role_management.manage"
    if path.startswith("/api/admin/notifications"):
        return "super_admin"
    if path.startswith("/api/admin/dashboard"):
        return "dashboard.view"
    if path.startswith("/api/admin/get-org-user"):
        return "organizations.context_switch"
    if path.startswith("/api/admin/org-access-requests"):
        return "super_admin" if path.endswith("/decision") else "organizations.context_switch"
    if path.startswith("/api/admin/audit-logs"):
        return "audit_logs.view"
    if path.startswith("/api/admin/admin-logs"):
        return "admin_logs.view"
    if path.startswith("/api/admin/emission-factor"):
        return "emission_factors.view"
    if path.startswith("/api/exceptional-factors"):
        return "emission_factors.view"
    if path.startswith("/api/admin/form-versions"):
        return "question_builder.view"
    if path.startswith("/api/admin/materiality-assessment"):
        return "materiality_assessment.view" if method == "GET" else "materiality_assessment.manage"
    if path.startswith("/api/admin/materiality-"):
        return "materiality_assessment.view"
    if path.startswith("/api/admin/supplier-assessment"):
        return "supplier_assessment.view" if method == "GET" else "supplier_assessment.manage"
    if (path.startswith("/api/admin/knowledge") or path.startswith("/api/admin/growlity-sync")
            or re.match(r"^/api/assistant/(corrections|fine-tune|eval|status-check)(?:/|$)", path)):
        return "ai_settings.view"
    if path.startswith("/api/admin/duckdb-visual"):
        return "duckdb_analytics.view"
    if path.startswith("/api/admin/"):
        return "super_admin"
    if re.match(r"^/api/organization/(insert|update|delete|image)(?:/|$)", path):
        return "organizations.create" if "/insert" in path else "organizations.delete" if "/delete" in path else "organizations.update"
    if re.match(r"^/api/site/(insert|update|delete|lock|unlock)(?:/|$)", path):
        return "organizations.create" if "/insert" in path else "organizations.delete" if "/delete" in path else "organizations.update"
    if re.match(r"^/api/user/(insert|update|delete)(?:/|$)", path):
        return "users.create" if "/insert" in path else "users.delete" if "/delete" in path else "users.update"
    return None


def merge(dst, src_signals, f):
    for k, n in src_signals.items():
        dst.setdefault(k, f"{rel(f)}:{n}")


def analyse(r):
    mod, kind, p, ref, verbs, url = r
    f = SRC / p
    text = read(f)
    hs = split_handlers(text, kind)
    spans = [(a, b) for _, a, b in hs]
    shared = "".join(text[x:y] for x, y in zip([0] + [b for _, b in spans], [a for a, _ in spans] + [len(text)]))
    imported = helpers(f)
    h_actor, h_org = {}, {}
    for g in imported:
        t = read(g)
        merge(h_actor, signals(t, ACTOR), g)
        merge(h_org, signals(t, ORG), g)
    out = []
    handlers = hs or [("(module)", 0, len(text))]
    for name, a, b in handlers:
        body = text[a:b] + "\n" + shared
        line0 = text.count("\n", 0, a) + 1
        act = {k: f"{p}:{n + line0 - 1}" for k, n in signals(text[a:b], ACTOR).items()}
        for k, n in signals(shared, ACTOR).items():
            act.setdefault(k, f"{p}:(file helper)")
        org = {k: f"{p}:{n + line0 - 1}" for k, n in signals(text[a:b], ORG).items()}
        for k, n in signals(shared, ORG).items():
            org.setdefault(k, f"{p}:(file helper)")
        sup = bool(SUPPLIED.search(body)) or "[orgId]" in url or "[org_id]" in url
        stmts = count(STMT, body) + count(RAWSQL, body)
        orgc = count(ORG["org_where"], body) + count(ORG["org_value"], body) + count(ORG["owned"], body)
        out.append(dict(handler=name, actor=act, org=org, supplied_org=sup, stmts=stmts, orgc=orgc,
                        h_actor=dict(h_actor), h_org=dict(h_org),
                        perm=admin_permission(url, name) if kind == "api" else None))
    return out


def classify(h, url, kind):
    a, o = h["actor"], h["org"]
    ha, ho = h["h_actor"], h["h_org"]
    if "secret" in a:
        return "WORKER", "shared secret, cross-tenant by design"
    if "developer" in a:
        return "DEVELOPER", "developer cookie"
    if h["perm"] and h["perm"] != "super_admin":
        return "STAFF", f"proxy: {h['perm']}"
    if h["perm"] == "super_admin":
        if "staff_perm" in a or "growlity_admin_guard" in a:
            return "STAFF", "proxy: super_admin marker plus route check"
        return "STAFF-PROXY-ONLY", "proxy super_admin marker accepts any staff context; no route check seen"
    if "supplier_guard" in a:
        return "SUPPLIER", "supplier portal identity"
    if "growlity_admin_guard" in a or "staff_perm" in a:
        return "STAFF", "route staff check"
    if "invite_token" in a or "[token]" in url:
        return "TOKEN", "path token"
    actor = [k for k in ("org_admin_guard", "audit_viewer", "session") if k in a]
    if not actor:
        actor = [k for k in ("org_admin_guard", "audit_viewer", "session") if k in ha]
        via = bool(actor)
    else:
        via = False
    if not actor:
        if h["stmts"] == 0 and not ho and not o:
            return "NONE-NO-DATA", "no identity and no direct data access in file"
        return "NO-ACTOR", "no identity resolution found"
    if "org_admin_guard" in actor:
        return "ORG-ADMIN", "guard returns org"
    direct = [k for k in ("org_where", "org_value", "org_compare", "org_session", "owned") if k in o]
    if direct:
        if h["stmts"] > h["orgc"]:
            return "ORG-PARTIAL", "fewer org conditions than queries" + (" (helpers also scoped)" if ho else "")
        return "ORG", "session org in query"
    if ho:
        return "ORG-VIA-HELPER", "org condition only in imported code"
    if h["stmts"] == 0:
        return "SESSION-NO-DATA", "session read, no org-scoped query seen"
    return "SESSION-UNSCOPED", "session read, no org evidence"


def run():
    result = []
    for r in rows:
        mod, kind, p, ref, verbs, url = r
        if kind == "page":
            continue
        for h in analyse(r):
            cls, why = classify(h, url, kind)
            result.append(dict(module=mod, kind=kind, path=p, url=url, handler=h["handler"], cls=cls, why=why,
                               actor=h["actor"], org=h["org"], supplied=h["supplied_org"], stmts=h["stmts"],
                               orgc=h["orgc"], perm=h["perm"], h_actor=h["h_actor"], h_org=h["h_org"]))
    return result


# Manual review results. Each override replaces the heuristic class for the whole file after the code was read.
REVIEWED = {
    "src/app/api/developer/mappings/route.ts": ("OPEN", "No identity check. Proxy gates only paths starting /developer, not /api/developer", "src/proxy.tsx:179"),
    "src/app/api/developer/mappings/sync/route.ts": ("OPEN", "No identity check. Writes JSON files under paths read from a table the open sibling route fills", "src/app/api/developer/mappings/sync/route.ts:142"),
    "src/app/api/(user)/help/insert/route.tsx": ("OPEN", "Caller supplies user_id, org_id and name", "src/app/api/(user)/help/insert/route.tsx:18"),
    "src/app/api/(utils)/countries/route.tsx": ("REFERENCE", "Shared lookup table, no org column", None),
    "src/app/api/(utils)/states/route.tsx": ("REFERENCE", "Shared lookup table, no org column", None),
    "src/app/api/test/route.ts": ("OPEN", "No data access", None),
    "src/app/api/test-schema/route.ts": ("OPEN", "Static schema, no tenant data", None),
    "src/app/api/sentry-example-api/route.ts": ("OPEN", "Throws a sample error", None),
    "src/app/api/(user)/assessment/download/route.tsx": ("OPEN", "Static sample workbook", None),
    "src/app/api/(user)/download-template/route.ts": ("OPEN", "Static template, no tenant data", None),
    "src/app/api/admin/cron/cleanup-reports/route.ts": ("STAFF", "Cron secret branch is unreachable through the proxy, so only Super Admin gets in; both handlers share POST logic", "src/app/api/admin/cron/cleanup-reports/route.ts:20"),
    "src/app/api/cleanup-pdfs/route.ts": ("WORKER-FAIL-OPEN", "Secret checked only when CRON_SECRET is set", "src/app/api/cleanup-pdfs/route.ts:11"),
    "src/app/api/cron/report-jobs-cleanup/route.ts": ("WORKER-FAIL-OPEN", "Secret checked only when CRON_SECRET is set", "src/app/api/cron/report-jobs-cleanup/route.ts:12"),
    "src/app/api/growlity-sync/route.ts": ("WORKER-FAIL-OPEN", "Compares to the string Bearer plus the variable, so an unset variable accepts the literal Bearer undefined", "src/app/api/growlity-sync/route.ts:9"),
    "src/app/api/(user)/org-users/list/route.tsx": ("ORG-RAW-SQL", "Org id from session but search text is concatenated into raw SQL with quote doubling only", "src/app/api/(user)/org-users/list/route.tsx:23"),
    "src/app/api/(admin)/user/insert/route.tsx": ("ORG-ROLE-GAP", "Non-staff callers are denied only for four named roles, so any other client role passes, and role is any string", "src/app/api/(admin)/user/insert/route.tsx:23"),
    "src/app/api/(admin)/user/delete/route.tsx": ("ORG-ROLE-GAP", "Same four-role deny list for non-staff callers", "src/app/api/(admin)/user/delete/route.tsx:20"),
    "src/app/api/(admin)/user/update/route.tsx": ("ORG-ROLE-GAP", "Same four-role deny list. Role change blocked for non-staff, activation is not", "src/app/api/(admin)/user/update/route.tsx:20"),
    "src/app/(user)/ESG_Data_Management/actions/getmethod.ts": ("ACTION-CALLER-ORG", "orgId is a parameter, no session read", "src/app/(user)/ESG_Data_Management/actions/getmethod.ts:117"),
    "src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts": ("ACTION-CALLER-ORG", "orgId is a parameter, no session read. Entries fallback filters by site only", "src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:460"),
    "src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts": ("ACTION-CALLER-ORG", "orgId is a parameter, passed to getESGDefaultValues", "src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:82"),
    "src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts": ("ACTION-CALLER-ORG", "orgId is a parameter, returns site names and site tokens", "src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts:40"),
    "src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx": ("ACTION-CALLER-ORG", "Org id is a parameter, no session read", "src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx:15"),
    "src/models/organization-models/GetESGsites.tsx": ("ACTION-CALLER-ORG", "Org id is a parameter, no session read", "src/models/organization-models/GetESGsites.tsx:10"),
    "src/models/organization-models/GetCountries.tsx": ("REFERENCE", "Shared lookup table", None),
    "src/models/resource-models/GetResourcesCategory.tsx": ("REFERENCE", "Shared help content", None),
    "src/app/api/(user)/esg/assessment/fetch/route.tsx": ("REFERENCE", "Option rows selected by id, no org column in query", "src/app/api/(user)/esg/assessment/fetch/route.tsx:36"),
    "src/app/api/(user)/pdf/generate/route.tsx": ("STAFF-RAW-ROLE", "Raw role admin only, no AdminAccess check", "src/app/api/(user)/pdf/generate/route.tsx:9"),
    "src/app/api/(user)/report-pdf/route.tsx": ("STAFF-RAW-ROLE", "Raw role admin only, no AdminAccess check", "src/app/api/(user)/report-pdf/route.tsx:9"),
    "src/app/api/assessment/v2/revisions/[entryId]/route.ts": ("ORG", "Entry loaded with org, audit rows read by that verified id", "src/app/api/assessment/v2/revisions/[entryId]/route.ts:48"),
    "src/app/api/assessment/v2/revisions/question/route.ts": ("ORG", "Entries loaded with org, audit rows read by those ids. Site assignment not checked", "src/app/api/assessment/v2/revisions/question/route.ts:63"),
    "src/app/api/ESG_Data_Management/v1/revisions/question/route.ts": ("ORG", "Submissions loaded with org, audit rows by those ids", "src/app/api/ESG_Data_Management/v1/revisions/question/route.ts:102"),
    "src/app/api/ESG_Data_Management/v1/submissions/detail/route.ts": ("ORG", "Submission verified against session org before detail read", "src/app/api/ESG_Data_Management/v1/submissions/detail/route.ts:39"),
    "src/app/api/approvals/esg-data-management/route.ts": ("ORG", "Org admin only, org passed to packet query", "src/app/api/approvals/esg-data-management/route.ts:25"),
    "src/app/api/questions/by-scope/route.ts": ("ORG", "Site loaded with org first, joins carry org", "src/app/api/questions/by-scope/route.ts:45"),
    "src/app/api/org-intensity-metrics/update/route.ts": ("ORG", "Ownership read first, update model then runs by id only", "src/app/api/org-intensity-metrics/update/route.ts:31"),
    "src/app/api/(user)/report/export-excel/route.tsx": ("ORG", "GET delegates to POST, which reads the session and passes the org to every loader", "src/app/api/(user)/report/export-excel/route.tsx:165"),
    "src/app/api/assessment/v2/delete/route.ts": ("ORG", "Org-scoped read, then UPDATE by id alone", "src/app/api/assessment/v2/delete/route.ts:85"),
    "src/app/api/assessment/v2/bulk-delete/route.ts": ("ORG", "Org-scoped read, then UPDATE by id list alone", "src/app/api/assessment/v2/bulk-delete/route.ts:117"),
    "src/app/api/assessment/v2/update/route.ts": ("ORG", "Org-scoped read, then UPDATE by id alone", "src/app/api/assessment/v2/update/route.ts:381"),
    "src/app/api/assistant/status-check/route.ts": ("STAFF", "No guard in the route; proxy requires ai_settings.view only (E14)", None),
    "src/app/api/admin/organization-feature-access/route.ts": ("STAFF", "Needs organizations.create or organizations.update", "src/app/api/admin/organization-feature-access/route.ts:8"),
    "src/app/api/admin/question-structure/route.tsx": ("STAFF", "Needs question_builder.view", "src/app/api/admin/question-structure/route.tsx:8"),
    "src/app/api/auth/session-status/route.ts": ("ORG", "Reads its own session; answers active when the session read fails", "src/app/api/auth/session-status/route.ts:7"),
    "src/app/(user)/kpi-monitoring/actions.ts": ("ORG", "Actions read the session org; raw admin role accepted", "src/app/(user)/kpi-monitoring/actions.ts:195"),
    "src/app/api/export-kpi-report-docx/route.ts": ("ORG-VIA-HELPER", "KPI report request guard resolves the session org", "src/server/reports/kpi-roadmap/response.ts:65"),
    "src/app/api/kpi-report-preview/route.ts": ("ORG-VIA-HELPER", "KPI report request guard resolves the session org", "src/server/reports/kpi-roadmap/response.ts:188"),
    "src/app/api/kpi-report-preview/file/route.ts": ("ORG-VIA-HELPER", "Stored report read by session org", "src/server/reports/kpi-roadmap/storedReport.ts:35"),
    "src/app/api/(user)/esg/assessment/update_status/route.tsx": ("ORG/STAFF (client submit pinned to org and site, publish needs staff)", "Client path filters by org and site, staff path publishes", "src/app/api/(user)/esg/assessment/update_status/route.tsx:13"),
    "src/app/api/(user)/esg/entries/insert/route.tsx": ("ORG/STAFF (client pinned to org and site, reviewer skips both)", "Client path filters by org and site, reviewer path does not", "src/app/api/(user)/esg/entries/insert/route.tsx:27"),
}
PARTIAL_REVIEWED_NOTE = "heuristic only, queries not individually read"


def apply_review(x):
    v = REVIEWED.get(x["path"])
    if v:
        return v[0], v[1], v[2]
    cls = x["cls"]
    if cls == "ORG-PARTIAL":
        cls = "ORG-UNREVIEWED"
    return cls, x["why"], None


def cite(d, key):
    v = d.get(key)
    return v if v and "(file helper)" not in v else (v.split(":")[0] + " (helper)" if v else "")


def render(res):
    out = []
    by = collections.defaultdict(lambda: collections.OrderedDict())
    for x in res:
        by[x["module"]].setdefault(x["path"], []).append(x)
    counts = collections.Counter()
    for mod in sorted(by):
        out += ["", "### " + mod, "", "|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|", "|---|---|---|---|---|---|"]
        for path, hs in by[mod].items():
            classes = sorted({apply_review(h)[0] for h in hs})
            for c in classes:
                counts[c.split(" (")[0]] += sum(1 for h in hs if apply_review(h)[0] == c)
            h0 = hs[0]
            cls, why, ev = apply_review(h0)
            actors = sorted({k for h in hs for k in h["actor"]})
            orgs = sorted({k for h in hs for k in h["org"]})
            perm = sorted({h["perm"] for h in hs if h["perm"]})
            ev = ev or next((cite(h["actor"], k) for h in hs for k in h["actor"] if cite(h["actor"], k)), "") or path
            name = ("`" + h0["url"] + "`") if h0["kind"] == "api" else "`" + path[4:] + "`"
            out.append("|" + " |".join([name, ",".join(h["handler"] for h in hs if h["kind"] == "api") or ", ".join(h["handler"] for h in hs),
                                         (", ".join(actors) or "none seen") + (" (proxy " + ", ".join(perm) + ")" if perm else ""),
                                         ", ".join(orgs) or "none seen", "/".join(classes) if len(classes) > 1 else cls, "`" + ev + "`"]) + "|")
    return out, counts


def write_doc(res):
    lines, counts = render(res)
    text = DOC.read_text(encoding="utf-8")
    a, b = "<!-- APPENDIX START -->", "<!-- APPENDIX END -->"
    # Hand-reviewed rows carry actor and org notes the scanner can't produce, so keep them as written
    existing = {l.split("|")[1].strip(): l for l in text.split(a)[1].split(b)[0].splitlines() if l.startswith("|`")}
    reviewed = {("`" + x["url"] + "`") if x["kind"] == "api" else "`" + x["path"][4:] + "`" for x in res if x["path"] in REVIEWED}
    lines = [existing.get(l.split("|")[1].strip(), l) if l.startswith("|`") and l.split("|")[1].strip() in reviewed else l for l in lines]
    summary = ["", "Class counts (handlers): " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])), ""]
    new = text.split(a)[0] + a + "\n" + "\n".join(summary + lines) + "\n" + b + text.split(b)[1]
    DOC.write_text(new, encoding="utf-8")
    return counts


if __name__ == "__main__":
    res = run()
    print(len(res), collections.Counter(apply_review(x)[0] for x in res))
    if "--write" in sys.argv:
        write_doc(res)
    if "--dump" in sys.argv:
        Path(sys.argv[sys.argv.index("--dump") + 1]).write_text(json.dumps(res, indent=1), encoding="utf-8")
