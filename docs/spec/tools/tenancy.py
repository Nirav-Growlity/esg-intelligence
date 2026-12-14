"""Create the source-location supplement to the tenancy notes. No application execution."""
from pathlib import Path
import re
root=Path("D:/esgtech-maindev")
out=Path(__file__).resolve().parents[1]/"_platform"/"tenant-scope-index.md"
patterns={
"Organization conditions":r"""(?:\.where(?:Ref)?\(\s*["'`](?:\w+\.)?(?:org_id|organization_id|orgId|organizationId)["'`]|(?:\b(?:where|and|or|on)\s+)?(?:\w+\.)?(?:org_id|organization_id)\s*(?:=|<>|!=|\bin\b|\bis\b)|\.where\(\s*["'](?:\w+\.)?id["'],\s*["']=["'],\s*(?:Number\(|String\()?(?:[\w?.]+\.)?(?:orgId|organizationId|org_id)\b)""",
"Site and corporate authorization calls":r"\b(?:getAllowedSiteIds|userHasSiteAccess|userHasAnySiteAssigned|canUserAccessCorporateDisclosures|applySiteFilter|getOwnedMetric|getOwnedSite)\(",
"Feature and staff authorization calls":r"\b(?:isFeatureEnabled|getFeatureStates|authorizeAdminPermission|requireAdminPermission|hasAdminPermission|getAdminAccessContextForUser)\(",
"Principal and invitation resolution calls":r"\b(?:getAuthUser|getAuthSession|getSupplierUser|getOrgAuditViewer|findInvitation|getImpersonationContext|isReadOnlyImpersonation)\(",
"Organization comparisons":r"(?:\b(?:org_id|organization_id|orgId|organizationId)\b\)?\s*(?:!==|===|!=|==)|(?:!==|===|!=|==)\s*(?:Number\(|String\()?(?:[\w?.]+\.)?(?:orgId|organizationId|org_id)\b)",
}
patterns={k:re.compile(v,re.I) for k,v in patterns.items()}
hits={k:[] for k in patterns}
for f in sorted((root/'src').rglob('*')):
 p=f.relative_to(root).as_posix()
 if not re.search(r'\.[jt]sx?$',p) or re.search(r'(?i)/(?:__tests__|tests?|backups?|scratch|scripts|node_modules|fixtures|mocks?|generated)/|(?:\.test|\.spec|\.bak|\.stories)\.|(?:credentials?|secrets?|tokens?)\.[tj]sx?$|/\.env',p):continue
 for no,line in enumerate(f.read_text(encoding='utf-8-sig',errors='replace').splitlines(),1):
  if line.lstrip().startswith(('//','*','/*','import ')):continue
  for k,pat in patterns.items():
   if pat.search(line):hits[k].append((p,no))
text=['# Organization and site scope evidence','', 'Companion to [multi-tenancy](multi-tenancy.md). This is a concordance of source locations, not an access matrix. Each row identifies one line with a matching expression or call, including declarations. A condition can refer to a supplied organization rather than a trusted one. A call can govern visibility alone. Neither proves isolation. Shared checks, indirect checks, dynamic conditions, multiline expressions and other spellings can be absent. The same source line can appear under multiple headings. No live permissions were exercised.','', 'Recreate with `python tools/tenancy.py` from the spec folder. The scan covers application source and excludes scripts, tests, fixtures, generated trees and sensitive filenames.']
for k,items in hits.items():
 text+=['','## '+k,'',f'{len(items)} matches in {len(set(p for p,n in items))} files.','']
 text+=['- `'+p+':'+str(n)+'`' for p,n in items]
 print(k,len(items))
out.write_text('\n'.join(text)+'\n',encoding='utf-8')
