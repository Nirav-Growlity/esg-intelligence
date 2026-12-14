from pathlib import Path
import re,collections,json,sys
root=Path('D:/esgtech-maindev')
out=Path(__file__).resolve().parents[1]
rules=r"""remove sentry-example|/test(?:-schema)?/|/experimental/|action-ai-demo
approvals /approvals?/|change-requests|approval-models
audit admin-logs|audit-logs|log-models|login-activity
permissions role-management|org-users|feature-access|feature-unavailable|access-requests|access-denied|get-org-user|organization-members|/users?/page|\(admin\)/user/(insert|update|delete)
accounts \(auth\)|/auth/|impersonation|change-password|change-name|/user/setting|/no-assign|^src/app/page|user-models
materiality materiality|survey/fill
suppliers supplier
decarbonisation /decarbonisation
brsr brsr
assistant assistant|/ai-|detached-chat|/knowledge|/server/ai/
kpi kpi
factors emission-factor|exceptional-factor
intensity intensity
operations operational-metrics
notifications notifications
translations /locale|translation
resources resource|/help
sync growlity|/developer/
question-builder question-builder|question-structure|form-versions
score esg-score|esg-framework|/esg/|esg-assessment|esg-report|esg-summary|esg-question|esg-entries|getesgsites
reports /reports?[-/]|report-models|export-|/pdf/generate|cleanup-|/pptx|/docx|/pdf/(?!extract-text)
esg esg[-_]data|corporate-disclosures|esg-dashboard|es_data_management
files attachment|/document/|/file/|extract-text
dashboard ghg-dashboard|ghg-emission/dashboard|\(user\)/dashboard
calculation summary/|summary-models|duckdb|snapshot|/analytics|/energy/|energy-models
entries /assessment/|/ghg-emission/|download-template|ghg-protocol|questions/by-scope|/form/|entries-models|question-models|database-form-engine
sites /sites?[/_-]|lock-sites
organizations organization|/setting/|countries|states
navigation /admin/(page|dashboard)|\(pages\)"""
rules=[r.split(' ',1) for r in rules.splitlines()]
def owner(p):return next((a for a,b in rules if re.search(b,p.lower())),None)
rows=[]; mods={k:collections.defaultdict(list) for k,_ in rules}
for f in sorted((root/'src').rglob('*')):
 if f.suffix not in ['.ts','.tsx','.js','.jsx','.mjs','.mts'] or re.search(r'(?i)/(?:backups?|scratch|node_modules)/|(?:\.test|\.spec|\.bak)\.|(?:credentials?|secrets?|tokens?)\.[tj]sx?$',f.as_posix()):continue
 p=f.relative_to(root).as_posix()
 s=f.read_text('utf-8-sig',errors='replace')
 a=owner(p)
 action=re.search(r"""^\s*['"]use server['"]""",s,re.M)
 kind=('page' if '/page.' in p else 'api') if re.match(r'src/app/(?:.*/)?(?:page|route)\.[jt]sx?$',p) else 'action' if action else None
 if kind:
  url=re.sub(r'/\([^/]+\)','',p[7:p.rfind('/')]) or '/'
  verbs=','.join(sorted(set(re.findall(r'\b(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\b',s)))) if kind=='api' else ''
  m=re.search(r'export (?:default|async|const|function|\{)' if kind!='action' else 'use server',s)
  ref=p+':'+str(s.count('\n',0,m.start())+1 if m else 1)
  rows.append([a,kind,p,ref,verbs,url if kind!='action' else ''])
  if a:mods[a][kind].append(p)
 if not a:continue
 if p.startswith(('src/models/','src/server/','src/services/','src/lib/')):mods[a]['models'].append(p)
 for m in re.finditer(r"""(?:selectFrom|insertInto|updateTable|deleteFrom|(?:left|right|inner|full|cross)Join)\(\s*["'](\w+)""",s):
  mods[a]['tables'].append((m[1],p+':'+str(s.count('\n',0,m.start())+1)))
print(collections.Counter(r[1] for r in rows),[r[2] for r in rows if not r[0]])
if any(not r[0] for r in rows):sys.exit(1)
manifest=out/'tools/owners.json'
if '--check' not in sys.argv:manifest.write_text(json.dumps(rows,indent=1))
saved=json.loads(manifest.read_text(encoding='utf-8-sig'))
counts=collections.Counter(r[2] for r in saved if r[0] in mods)
assert all(counts[r[2]]==1 for r in rows) and len(counts)==len(rows) and saved==rows
if '--check' in sys.argv:
 doc=(out/'inventory.md').read_text(encoding='utf-8')
 assert all(doc.count('| \x60'+r[3]+'\x60 |')==1 and '| \x60'+r[3]+'\x60 |' in doc.split('\n## '+r[0]+'\n',1)[1].split('\n## ',1)[0] for r in rows)
 print('Verified',len(rows));sys.exit()
d=['# Product inventory','',f'{len(rows)} files. '+', '.join(f'{k} {v}' for k,v in collections.Counter(r[1] for r in rows).items())+'. **0 unassigned, 0 duplicates.** Unassigned files — none. Includes route.tsx.','',
'Run \x60python tools/inventory.py --check\x60 from this directory. Each file has one primary owner. Shared dependencies may also be used elsewhere. The table lists source families and directly named tables found within those families. Indirect access and dynamic queries require the detailed specs.','',
'|Module|Pages|APIs|Actions|Models and services|Tables|Jobs|External services|','|---|---:|---:|---:|---|---|---|---|']
labels=dict(zip(mods,["Remove","Approvals","Audit","Users & roles & permissions & feature access","Accounts & auth","Materiality","Supplier","Decarbonisation","BRSR","AI assistant","KPI monitoring","Emission factors","Intensity","Operations","Notifications & emails","Translation","Resources & help","Growlity","Question builder","ESG framework pillars & ESG score","Reports","ESG data","Storage","GHG dashboard","GHG calculation","GHG assessment","Sites","Organizations & org settings","Navigation"]))
def links(a,register):
 lines=(out/'tools'/(register+'.md')).read_text('utf-8-sig').splitlines()
 hits=[i for i,l in enumerate(lines,1) if l.split('|')[1].strip()==labels[a]]
 return ', '.join(f'[{register[0].upper()}{i}](#{register}-{i})' for i in hits) or '—'
for a,v in mods.items():
 t=dict(v['tables'])
 dirs=sorted(set('/'.join(p.split('/')[1:3]) for p in v['models']))
 d.append(f"|[{a}](#{a})|{len(v['page'])}|{len(v['api'])}|{len(v['action'])}|{', '.join(dirs) or 'See entry points'}|{', '.join(sorted(t)) or '—'}|{links(a,'jobs')}|{links(a,'services')}|")
for a,v in mods.items():
 d+=['',f'## {a}','']
 if a=='remove':d+=['Removal candidates only. Experimental previews and fictional demo routes are separated from the live product. Test and Sentry sample routes exercise development behavior. Confirm dependencies before retiring them.','']
 d+=['|Kind|Method or screen|Source|','|---|---|---|']
 for b,k,p,r,h,u in rows:
  if a==b:d.append(f'|{k}|{h} \x60{u or "server action"}\x60| \x60{r}\x60 |')
 if v['tables']:d+=['','Table references — '+', '.join(f'{k} (\x60{r}\x60)' for k,r in sorted(dict(v['tables']).items()))]
for name in ['jobs','services']:
 f=out/'tools'/(name+'.md')
 if f.exists():d+=['','## '+name.title(),'','|Area|Operation or service|Evidence|','|---|---|---|','\n'.join(f'|<a id="{name}-{i}"></a>{name[0].upper()}{i} '+line[1:] for i,line in enumerate(f.read_text('utf-8-sig').splitlines(),1))]
(out/'inventory.md').write_text('\n'.join(d)+'\n',encoding='utf-8')
platform='data-model auth-and-permissions multi-tenancy integrations jobs-and-schedules files-and-storage notifications ai-features glossary'.split()
order='factors entries calculation sites approvals'.split()
ll=['_platform/'+x for x in platform]+order+[x for x in mods if x not in order]
if not (out/'progress.md').exists():(out/'progress.md').write_text('# Progress\n\nCheck only after independent review and corrections.\n\n'+'\n'.join('- [ ] '+x+'.md' for x in ['inventory']+ll+['README','open-questions','security-findings'])+'\n- [ ] Golden data\n')

