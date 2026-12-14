from pathlib import Path
import re,collections
root=Path('D:/esgtech-maindev')
base=Path(__file__).resolve().parents[1]
out=base/'_platform'
def save(name,body):(out/(name+'.md')).write_text(body.strip()+'\n',encoding='utf-8')
def register(name):return (base/'tools'/(name+'.md')).read_text('utf-8-sig').strip().splitlines()
table='|Area|Effect|Evidence|\n|---|---|---|\n'
jobs=register('jobs')
save('jobs-and-schedules',"""# Jobs and schedules

## Scheduled work

Expressions are the configured schedules. Execution history and deployment timezone are outside this evidence.

"""+table+'\n'.join(jobs[:6])+"""

* PDF cleanup lists reports/temp/ and reports/jobs/ once each. Objects without a last-modified time survive. Only ages strictly over 24 hours qualify. A single batch delete returns the number deleted and any errors. No continuation loop is visible. DECIDE whether objects beyond the first result page should be covered. (src/app/api/cleanup-pdfs/route.ts:21, src/app/api/cleanup-pdfs/route.ts:25, src/app/api/cleanup-pdfs/route.ts:44, src/app/api/cleanup-pdfs/route.ts:53, src/app/api/cleanup-pdfs/route.ts:65)
* Job cleanup removes report job rows created over one day ago, regardless of status. It separately checks local BRSR upload modification times, skips failed file removals and returns both counts. (src/app/api/cron/report-jobs-cleanup/route.ts:19, src/app/api/cron/report-jobs-cleanup/route.ts:31, src/app/api/cron/report-jobs-cleanup/route.ts:38, src/app/api/cron/report-jobs-cleanup/route.ts:53)
* Weekly evaluation skips deleted organizations and those without corrections. Nonempty samples contribute accuracy, completeness, relevance and sample size. (src/app/api/assistant/eval-weekly/route.ts:16, src/app/api/assistant/eval-weekly/route.ts:23, src/app/api/assistant/eval-weekly/route.ts:32)
* Materiality closure targets active, undeleted assessments past deadline, counts successful closures and tolerates domain errors during closure. Other errors interrupt the run. (src/models/materiality-assessment/assessments.ts:524, src/models/materiality-assessment/assessments.ts:535)
* Supplier retry examines the oldest 50 jobs older than two minutes with fewer than five attempts. Jobs for organizations that disabled translation are dropped. Remaining work is grouped by entity and the result counts retries and drops. (src/lib/supplier-assessment/translation.ts:262, src/lib/supplier-assessment/translation.ts:385, src/lib/supplier-assessment/translation.ts:396, src/lib/supplier-assessment/translation.ts:403)
* The content sync imports website material into assistant knowledge. (src/services/growlity/syncService.ts:71, src/services/growlity/scraper.ts:84)

## On demand and background work

The separate report purge accepts a numeric maximum age in hours, default 24. A dry run omits deletion and the cleanup audit. Real runs record the age and statistics. (src/app/api/admin/cron/cleanup-reports/route.ts:33, src/app/api/admin/cron/cleanup-reports/route.ts:42)

"""+table+'\n'.join(jobs[6:22])+'\n\n## Maintenance commands and candidates\n\nA listed command establishes configuration only. Missing targets and unconfirmed utilities are excluded from assumed production work.\n\n'+table+'\n'.join(jobs[22:])+'\n\n## Open questions\n\nWhich unconfirmed factor utilities still supply live catalogs? Which missing command targets have replacements? Is the first-page cleanup limit intentional?')
refs=collections.defaultdict(list)
for f in sorted((root/'src').rglob('*.ts*')):
 p=f.relative_to(root).as_posix()
 if re.search(r'(?i)test\.|spec\.|/scripts/|credential|secret|token[^/]*$|backup|scratch',p) or f.suffix not in ('.tsx','.ts'):continue
 for i,l in enumerate(f.read_text('utf-8-sig',errors='ignore').splitlines(),1):
  for x in re.findall(r'process\.env\.(\w+)',l):refs[x].append(f'{p}:{i}')
groups={'DATABASE HOST DB_USER_NAME USER_NAME PASSWORD PORT':'Database connection','MAIL ZEPTO ADMIN_EMAIL':'Mail routing, transport or message template','R2 USE_R2 UPLOAD':'Object storage and upload addressing','BRSR':'BRSR worker, upload or template control','GOOGLE':'Google translation credentials, project or glossary','ACTION_GENERATION AI_ ANTHROPIC CLAUDE OPENAI':'AI model, provider, credentials or generation limits','DECARBONISATION':'Decarbonisation feature or diagnostic control','REDIS':'Shared cache connection','BETTER_AUTH MASTER_PASSWORD RESET_PASSWORD NEXTAUTH':'Sign-in, session or recovery configuration','CRON':'Scheduled request authorization','MA_SURVEY SUPPLIER_REF SITE_HASH KPI_URL GROWLITY':'Signed or protected references and authentication','ENABLE_':'Feature switch','CHROMIUM':'PDF browser package source','NEXT_PUBLIC APP_ENV VERCEL NODE_ENV':'Deployment mode or application address'}
d=['# Integrations','',table+'\n'.join(register('services')),'','## Configuration names','','Direct runtime references under src. The first cited consumer identifies the setting. No deployment values are included.','','|Name|Use|Consumer|','|---|---|---|']
for x,loc in sorted(refs.items()):
 purpose=next((v for k,v in groups.items() if x.startswith(tuple(k.split()))),'Application setting')
 d.append(f'|{x}|{purpose} — {x.lower().replace("_"," ")}|{loc[0]}|')
save('integrations','\n'.join(d)+'\n\n## Open questions\n\nWhich optional providers and switches are enabled in each deployment? Source references alone cannot establish the active configuration.')
d=['# Glossary','','## GHG assessment codes','','The first series is the question route vocabulary. The C series is a separate Scope 3 category vocabulary. A matching suffix does not imply the same activity (src/utils/ghg-slug-resolver.ts:15, src/utils/ghg-slug-resolver.ts:38).','','|Code|Scope|Activity|Evidence|','|---|---|---|---|']
for p in ['src/utils/ghg-slug-resolver.ts','src/data/brsr-metrics.ts']:
 for n,l in enumerate((root/p).read_text('utf-8').splitlines(),1):
  m=re.search(r'^\s+([QC]\d+): \{ .*?name: "([^"]+)"',l)
  if m and n<54:
   scope=re.search(r'scopeNum: (\d)',l)
   d.append(f'|{m[1]}|{scope[1] if scope else 3}|{m[2]}|{p}:{n}|')
  if n==945 and 'brsr' in p:d+=['','## BRSR principles','']
  if 'brsr' in p and 945<=n<=953:d.append(f'* {l.split(chr(34))[1]} ({p}:{n})')
save('glossary','\n'.join(d)+"""

## Measurement language

* Context key identifies a selection combination. A factor record can carry a question code and a map of units. Each unit has a label and named sources with numeric factors. The schema comment calls the key dot-joined but illustrates underscores. DECIDE which historical encodings remain valid. (src/db/db-types.ts:1130, src/db/db-types.ts:1138)
* CEA is a preferred electricity source handled specially for country_india. Validity has separate start and end months and years. (src/utils/questions-response/emission-factor-utils.tsx:38, src/models/exceptional-emission-factors/create.ts:70)
* Financial year label pairs a start year with the following year's short suffix, for example 2031-32. The label alone does not establish the first month. (src/utils/format-year.ts:49)
* Scope 2 includes Q19 in navigation. Q19 is tracked separately from Q4 and Q5 in the annual breakdown. Do not infer the treatment of avoided emissions from the route label. (src/utils/ghg-slug-resolver.ts:34, src/models/entries-models/get.ts:614)

## Open questions

Which historical context key encodings must remain readable?
""")

