from pathlib import Path
from collections import defaultdict,Counter
import re,os
root=Path("D:/esgtech-maindev")
out=Path(__file__).resolve().parents[1]/"_platform"/"data-model.md"
schema="src/db/db-types.ts"
s=(root/schema).read_text(encoding='utf-8-sig')
def line(text,pos):return text.count('\n',0,pos)+1
types={m[1]:m for m in re.finditer(r'^export interface (\w+) \{\n(.*?)^\}',s,re.M|re.S)}
tables=dict(re.findall(r'^  (\w+): (\w+);',types['DB'][2],re.M))
purposes="""Sign-in provider account linked to a user
Proposed administrative change with prior state, payload, requester and decision
Request for administrator access to a particular organization
Activated AI model and its fine-tuning lineage
Conversation turn belonging to an assistant session
User conversation and its title
Correction attached to a session or message, with retrieval metadata
History of approvals for sharing categories of AI data
Evaluation outcomes for an AI model or training run
Fine-tuning run, provider identifiers and lifecycle
Searchable segment of an assistant knowledge document
Knowledge source document and indexing metadata
Learned payload mapping associated with an organization
Chosen and rejected assistant responses for the same preference example
Audit history archive manifest and range of archived identifiers
Activity evidence with actor, target and changed fields
Saved source payload for generating a BRSR output
Organization BRSR disclosures and review data
XBRL generation request, output references and execution state
Support inquiry
Corporate disclosure values grouped into a question packet
Individual corporate disclosure field values
Corporate disclosure submission header for a pillar
Country reference data
Organization-defined KPI and originating site
AI action revision with owner, reviewer and preceding revision
Edits and translations for an action plan item
Generated or selected action plan item and contribution metadata
Version of a generated action plan and its planning snapshot
Content attached to an AI action revision
Action scenario with project and source snapshots
Organization-authored action for a target
Project assessment with inputs, validation and calculation evidence
Per-user readiness selections for a target version
Change history for a decarbonisation entity
Actual and required evidence for one target assessment check
Science-based target assessment and captured evidence
Scope 3 evidence history for a target
Action selection, ownership and prior selection
Submission context history for a target
Baseline associated with a target
Scope membership of a target group
Grouping under a target
Organization target with baseline and goal settings
Developer mapping for an ESG field
Emission factors keyed by question and context
Site and period GHG activity, calculated emissions and approval state
ESG aggregation job and processing status
Legacy ESG assessment record for a site
ESG category belonging to a pillar
Top-level ESG data management pillar
Site ESG values grouped into a question packet
Section belonging to an ESG category
Individual site ESG field values
Site ESG submission header for a pillar
ESG assessment answer and organization observations
ESG choice with translated recommendation and observation text
ESG assessment question catalog
ESG assessment report record
One reported value belonging to an ESG aggregation
ESG reporting aggregation header
Site-level ESG snapshot and source submission references
Special factor with an effective period
Form identity and metadata
Versioned form schema
GHG protocol activity with its own emission and approval record
Administrative role and permissions
Per-user administrative permission settings
KPI selection baseline
Historical KPI observation with source and supersession information
Organization monitoring configuration
Planning horizon belonging to a monitoring configuration
KPI chosen for monitoring
Target for a KPI selection
Login activity and IP check result
General activity log
Materiality exercise, selected questions, weights and outputs
Framework catalog for materiality
Stakeholder invitation and survey answers
Industry classification catalog
Industry classification assigned to a materiality question
Materiality question with topic, options and framework references
Stakeholder grouping for materiality
Stakeholder associated with a group
Materiality topic and shared framework references
Earlier materiality framework catalog
Earlier materiality question to framework association
Earlier materiality question to sector association
Earlier materiality question catalog
Earlier stakeholder directory
Individual answer belonging to a survey response
Question selected for an earlier survey with optional overrides
Earlier survey response header
Earlier survey definition
Earlier materiality topic
Notification recipient, content and read state
Organization intensity metric
Framework association for an organization-specific materiality question
Organization-specific materiality question
Organization-level operational measurements
Organization feature entitlements
Organization reporting framework assignments
Organization identity, limits, subscription and assessment settings
PolicyCraft cover asset
PolicyCraft cover template and composition
PolicyCraft document and imported policy data
PolicyCraft invitation covering one or more organizations
PolicyCraft manager assignment
PolicyCraft manager progress by document
PolicyCraft manual and imported context
PolicyCraft organization migration state
PolicyCraft profile payload
PolicyCraft organization with ESG organization reference
PolicyCraft task event
PolicyCraft task and assignee
PolicyCraft access grant
PolicyCraft document signature
Localized GHG question and scope catalog
Dated copy of the GHG question catalog
Report job lifecycle
Resource category under a resource
Help question and answer in a resource category
Resource type
Supplier corrective action linked to an assessment and question
Supplier response with selected options or grid answers
Supplier assessment and scores for a campaign and questionnaire
Supplier invitation campaign for a questionnaire
Supplier evidence associated with an answer or action
Organization to supplier relationship
Supplier questionnaire pillar
Answer option for a supplier question
Question membership in a questionnaire
Supplier questionnaire
Supplier question, evidence and conditional display settings
User membership of a supplier
Supplier master record
Theme under a supplier pillar
Translation task for a supplier entity
Authenticated session
Site assessment metadata
Site-specific fuel calorific value override
Operational measurements associated with a site
Organization facility and its assessment settings
Subdivision of a country
UI translation record
Second UI translation record format
Platform identity, role and organization membership
Verification record with expiry""".splitlines()
assert len(purposes)==len(tables)
usage=defaultdict(dict); ddl=defaultdict(list); alters=defaultdict(list); drops=defaultdict(list)
ops=defaultdict(lambda:defaultdict(list)); refs=defaultdict(dict)
objects=[]
skip=r'(?i)(/scratch/|/backups?/|\.test\.|\.spec\.|/tests?/|/__tests__/|/\.env|/mocks/|/fixtures/|org[0-9]|token|credential|secret|\.bak\.|test-ghg|db-types\.ts)'
def files(d,exts=('.ts','.tsx','.js','.mjs','.sql')):
 for f in sorted((root/d).rglob('*')):
  if f.is_file() and f.suffix in exts and not re.search(skip,f.as_posix()):
   yield f.relative_to(root).as_posix(),f.read_text('utf-8-sig',errors='replace')
bt=chr(96)
def strip_comments(t):
 t=re.sub(r'(?m)^\s*(?:--|//).*$',lambda m:'\n'*m[0].count('\n'),t)
 return t
for d in ['migrations','scripts/migrations','src/scripts/migrations']:
 for p,t in files(d):
  t=t.replace('\\'+bt,'').replace(bt,'')
  t=strip_comments(t)
  for m in re.finditer(r'(?i)\b(create|drop|alter)\s+table\s+(?:if\s+(?:not\s+)?exists\s+)?(\w+)\s*',t):
   table=m[2].lower(); r=p+':'+str(line(t,m.start()))
   if table in('if','not'):continue
   k=m[1].lower()
   if k=='alter':alters[table].append(r);continue
   if k=='drop':drops[table].append(r);continue
   if t[m.end():m.end()+1]!='(':continue
   block=t[m.end()+1:]
   end=re.search(r'(?m)^[ \t]*\)',block)
   if end:ddl[table].append((r,block[:end.start()]))
  for m in re.finditer(r'(?i)\bcreate\s+(?:definer\s*=\s*\S+\s+)?(trigger|procedure|view|function)\s+(?:if\s+not\s+exists\s+)?(\w+)',t):
   tail=t[m.end():m.end()+700]
   on=re.search(r'(?i)\b(before|after)\s+(insert|update|delete)\s+on\s+(\w+)',tail)
   msg=re.findall(r"(?i)MESSAGE_TEXT\s*=\s*'([^']*)'",t[m.end():m.end()+900])
   temp=bool(re.search(r'(?i)drop\s+procedure\s+(?:if\s+exists\s+)?'+m[2]+r'\s*[;$]',t[m.end():]))
   objects.append((m[1].lower(),m[2],p+':'+str(line(t,m.start())),on and on.groups(),msg[:2],temp))
srcdirs=[p for p in ['src','lib','scripts'] if (root/p).exists()]
opre=re.compile(r"""\b(selectFrom|insertInto|updateTable|deleteFrom|innerJoin|leftJoin|rightJoin|fullJoin)\(\s*['"]([a-z0-9_]+)""")
for d in srcdirs:
 for p,t in files(d,('.ts','.tsx','.js','.mjs')):
  if p.startswith(('src/scripts/','scripts/migrations')) or '/scripts/' in p:continue
  for m in opre.finditer(t):
   n=m[2].lower()
   if n in tables:
    ops[n][m[1]].append(p+':'+str(line(t,m.start())))
  for n in tables:
   if n in t:
    for m in re.finditer(r"""(?i)(?:["'`]|\b(?:from|join|into|update|table)\s+`?)"""+n+r"""\b""",t):
     refs[n].setdefault(p,p+':'+str(line(t,m.start())));break
scriptrefs=defaultdict(dict)
for d in ['src/scripts','scripts']:
 for p,t in files(d,('.ts','.tsx','.js','.mjs')):
  if p.startswith(('scripts/migrations','src/scripts/migrations')):continue
  for n in tables:
   if n in t:
    m=re.search(r"""(?i)(?:["'`]|\b(?:from|join|into|update|table)\s+`?)"""+n+r"""\b""",t)
    if m:scriptrefs[n][p]=p+':'+str(line(t,m.start()))
def ref(p):return bt+p+bt
def join(items):return ', '.join(map(ref,items))
def clean(x):return ' '.join(str(x).replace('|','\\|').replace('\n',' ').split())
ifaces={}
for tname,iname in tables.items():
 m=types[iname]
 body=m[2]; base=line(s,m.start(2))
 cols=[]
 for c in re.finditer(r'(?:^  /\*\*\n((?:   \*.*\n)+?)   \*/\n)?^  (\w+): (.*?);\n(?=  \w|  /\*\*|\Z)',body,re.M|re.S):
  cm=' '.join(re.sub(r'^\s*\*\s?','',l) for l in (c[1] or '').splitlines()).strip()
  cols.append((c[2],' '.join(c[3].split()),cm,base+line(body,c.start(2))-1))
 ifaces[tname]=(iname,line(s,m.start()),cols)
def parse(ty):
 gen=ty.startswith('Generated<')
 inner=ty[10:-1] if gen else ty
 nullable=bool(re.search(r'\|\s*null\b',inner))
 inner=re.sub(r'\s*\|\s*null\b','',inner)
 if inner=='null':inner='?'
 inner=inner.replace('Json','JSON').replace('Decimal','decimal (string)').replace('Date','datetime').replace('number','number').replace('string','string')
 return inner,nullable,gen
def ddlcols(body):
 out={}
 for ln in body.splitlines():
  w=re.match(r'\s*(\w+)\s+(.+)',ln)
  if not w or w[1].upper() in('KEY','INDEX','PRIMARY','UNIQUE','FOREIGN','CONSTRAINT','CHECK','FULLTEXT'):continue
  rest=re.sub(r'--.*','',w[2]).rstrip(', ')
  comment=re.search(r"(?i)\bCOMMENT\s+'((?:[^']|'')*)'",rest)
  df=re.search(r"""(?i)\bDEFAULT\s+('(?:[^']|'')*'|\((?:[^()]|\([^()]*\))*\)|[\w.]+(?:\(\))?)""",rest)
  typ=re.match(r"(?i)((?:ENUM|SET)\s*\([^)]*\)|\w+(?:\s*\([^)]*\))?(?:\s+UNSIGNED)?)",rest)
  out[w[1]]={'type':typ and typ[1],'default':df and df[1],'comment':comment and comment[1],'ai':'AUTO_INCREMENT' in rest.upper(),
   'onupd':'ON UPDATE' in rest.upper(),'null':'NOT NULL' not in rest.upper()}
 return out
def constraints(body):
 body=re.sub(r'--[^\n]*','',body)
 res=[]
 for m in re.finditer(r'(?is)(?:CONSTRAINT\s+\w+\s+)?FOREIGN\s+KEY\s*\(([^)]+)\)\s*REFERENCES\s*(\w+)\s*\(([^)]+)\)((?:\s+ON\s+(?:DELETE|UPDATE)\s+(?:RESTRICT|CASCADE|SET NULL|NO ACTION))*)',body):
  res.append(('FK',clean(m[1])+' -> '+m[2]+'('+clean(m[3])+')'+(' '+clean(m[4]) if m[4].strip() else '')))
 for m in re.finditer(r'(?im)^\s*(?:CONSTRAINT\s+\w+\s+)?(PRIMARY\s+KEY\s*\([^)]+\))',body):res.append(('PK',clean(m[1])))
 for m in re.finditer(r'(?im)^\s*(?:CONSTRAINT\s+\w+\s+)?(UNIQUE(?:\s+(?:KEY|INDEX))?(?:\s+\w+)?\s*\([^)]+\))',body):res.append(('UQ',clean(m[1])))
 for m in re.finditer(r'(?im)^\s*(\w+)\s+[^,\n]*?\b(PRIMARY KEY|UNIQUE)\b',body):
  if m[1].upper() not in('KEY','CONSTRAINT','UNIQUE','PRIMARY','FOREIGN'):res.append(('PK' if m[2].upper()=='PRIMARY KEY' else 'UQ',m[2].lower()+' ('+m[1]+')'))
 for m in re.finditer(r'(?im)^\s*(?:CONSTRAINT\s+\w+\s+)?(CHECK\s*\(.+\))\s*,?\s*$',body):res.append(('CK',clean(m[1])))
 return res
domains=[('Platform, accounts and administration',('account','session','verification','users','organizations','organization_','sites','site_','countries','states','admin_','growlity_','audit_','login_logs','logs','notifications','contact_us','report_jobs','ui_translations','resource_','custom_kpi','formdefinitions','formversions','developer_esg')),
('GHG assessment and emission factors',('entries','ghg_protocol','emission_factor','exceptional_emission','questions','org_operational','org_intensity')),
('ESG data management and reporting',('esg_','corporate_disclosures','brsr_')),
('KPI monitoring',('kpi_',)),
('Materiality assessment',('ma_','materiality_','org_materiality')),
('Decarbonisation',('decarbonisation_',)),
('Supplier assessment',('sa_',)),
('AI assistant',('ai_',)),
('PolicyCraft',('policycraft_',))]
def domain(t):
 for name,pre in domains:
  if any(t==x or t.startswith(x) for x in pre):return name
 return 'Other'
def orgcols(t):
 return [c[0] for c in ifaces[t][2] if c[0] in('org_id','organization_id','orgId','org_code','organizationId')]
def parents(t):
 res=[]
 for c in ifaces[t][2]:
  n=c[0]
  if not n.endswith('_id') or n in('org_id',) :continue
  b=n[:-3].replace('parent_','')
  names={b,b+'s',b+'es',b[:-1]+'ies' if b.endswith('y') else b}
  hit=[x for x in tables if x!=t and (x in names or any(x.endswith('_'+k) for k in names))]
  if hit:res.append((n,max(hit,key=lambda x:len(os.path.commonprefix([x,t])))))
 return res
def fkinfo(t):
 out=[]
 for r,body in ddl.get(t,[]):
  for k,v in constraints(body):
   if k=='FK':out.append((r,v))
 return out
objtables=defaultdict(list)
for kind,name,r,on,msg,temp in objects:
 if on:objtables[on[2].lower()].append((kind,name,r,on,msg))
purpose=dict(zip(tables,purposes))
unusedset={t for t in tables if not any(ops[t].values()) and not refs[t]}
def unused(t):return t in unusedset
bydomain=defaultdict(list)
for t in tables:bydomain[domain(t)].append(t)
softnames=('is_deleted','is_delete','deleted_at','deleted_by','is_active','active','archived_at','revoked_at','is_archived')
def deletion(t):
 cols=[c[0] for c in ifaces[t][2]]
 res=[]
 sc=[c for c in cols if c in softnames]
 if sc:res.append('soft-delete/lifecycle columns: '+', '.join(sc))
 for c in ifaces[t][2]:
  if c[0]=='status' and re.search(r'deleted|cancelled|archived|revoked|retired',c[1]):res.append('status value marks end of life ('+clean(re.sub(r'Generated<|>','',c[1]))+')')
 dl=ops[t].get('deleteFrom')
 if dl:res.append('hard DELETE in code: '+join(dl[:3]))
 cas=list(dict.fromkeys(v for r,v in fkinfo(t) if 'ON DELETE CASCADE' in v.upper()))
 if cas:res.append('DB cascade from parent: '+'; '.join(cas))
 for k,n,r,on,msg in objtables.get(t,[]):
  if on[1].lower()=='delete':res.append('trigger '+n+' guards DELETE ('+(msg[0] if msg else '')+') '+ref(r))
 return res or ['none observed (no soft-delete column, no hard DELETE in application code)']
def scope(t):
 oc=orgcols(t)
 if oc:
  fk=list(dict.fromkeys(v for r,v in fkinfo(t) if any(o in v.split('->')[0] for o in oc)))
  return 'direct column '+', '.join(oc)+(' (FK: '+'; '.join(fk)+')' if fk else ' (no FK declared in migrations)')
 ps=parents(t)
 if not ps:ps=[]
 if ps:return 'no org column; reaches an organization through '+', '.join(a+' -> '+b for a,b in ps)+' (inferred from column names)'
 return 'no org column and no recognised parent: global/shared data or scoped by another key (see columns)'
out.parent.mkdir(parents=True,exist_ok=True)
W=[]
w=W.append
total_cols=sum(len(v[2]) for v in ifaces.values())
w('# Data model\n')
w('Observed schema of the MySQL database behind ESGtech.ai, rebuilt from `src/db/db-types.ts` (generated column typing, %d tables, %d columns), the SQL and TypeScript migrations in `migrations/`, `scripts/migrations/` and `src/scripts/migrations/`, and the table names found in application code. Table purposes are descriptive notes derived from names, columns and code use; nothing here is a design proposal. Paths are relative to the product repository and are cited as `path:line`.\n'%(len(tables),total_cols))
w('## Reading this document\n')
w('- **Type**: shown as the Kysely type with `Json` meaning a MySQL JSON column and `decimal` returned as a string. Column order is alphabetical because that is how the generated file lists them, not the table order.')
w('- **Null**: `yes` when the generated type allows null. **Default**: the default found in a migration; `DB default` means the generated type marks the column optional on insert but no migration in the three folders states the value (the table was created outside the folders or by an earlier tool).')
w('- **Keys**: primary, unique and foreign keys appear only when a migration declares them. Relationships marked *inferred* come from column names such as `site_id` and are not enforced by the database as far as the migrations show.')
w('- **Org scope** follows the project rule that tenant data carries `org_id`. See `tenant-scope-index.md` for how code applies it.')
w('- **Code access** lists the first places application code (outside migration and one-off scripts) names the table. It is evidence of use, not a complete call graph.\n')
w('## Summary\n')
nd=sum(1 for t in tables if t in ddl)
w('| Measure | Count |\n|---|---|')
w('| Tables in `db-types.ts` | %d |'%len(tables))
w('| Of those with a `CREATE TABLE` in the three migration folders | %d |'%nd)
w('| Of those with no `CREATE TABLE` in any migration folder | %d |'%(len(tables)-nd))
w('| Tables with a direct org column | %d |'%sum(1 for t in tables if orgcols(t)))
w('| Tables with no application-code reference | %d |'%sum(1 for t in tables if unused(t)))
w('| Tables with a DDL block but absent from `db-types.ts` | %d |'%len(set(ddl)-set(tables)))
w('| Triggers created by migrations | %d |'%sum(1 for o in objects if o[0]=='trigger'))
w('| Stored procedures created by migrations (permanent / temporary helpers) | %d / %d |'%(sum(1 for o in objects if o[0]=='procedure' and not o[5]),sum(1 for o in objects if o[0]=='procedure' and o[5])))
w('| Views and functions created by migrations | %d |\n'%sum(1 for o in objects if o[0] in('view','function')))
w('## Table index\n')
w('| Table | Domain | Purpose | Org scope | Used in code |\n|---|---|---|---|---|')
for t in tables:
 oc=orgcols(t)
 w('| `%s` | %s | %s | %s | %s |'%(t,domain(t),purpose[t],', '.join(oc) if oc else ('via parent' if parents(t) else 'global/other'),'no' if unused(t) else 'yes'))
w('')
w('## Triggers, procedures and views\n')
trg=[o for o in objects if o[0]=='trigger']
w('### Triggers\n')
w('Each trigger is created by a migration; the MySQL server enforces them, so any client of the database inherits the behaviour.\n')
w('| Trigger | Fires | Table | Message | Created at |\n|---|---|---|---|---|')
grouped={}
for k,n,r,on,msg,temp in trg:
 grouped.setdefault((n,' '.join(on[:2]).upper() if on else '?',on[2] if on else '?',clean(msg[0]) if msg else 'conditional (see file)'),[]).append(r)
for (n,fires,tb,m),rs in grouped.items():
 w('| `%s` | %s | `%s` | %s | %s |'%(n,fires,tb,m,join(rs)))
w('')
w('A trigger listed with several citations is defined more than once: the audit-log pair is written twice in one file (plain statements and a DELIMITER-wrapped copy for the mysql client), and the decarbonisation pair is created both by the fresh-install migration and the upgrade migration. The reset migration `migrations/2026_11_decarbonisation_drop_all_18.sql:171-172` drops two earlier triggers, `decarbonisation_ai_revision_no_update` and `decarbonisation_revision_content_immutable`, and `:169-170` drops two earlier procedures; these are not created by any migration in the folders, so they belong to a prior generation.\n')
w('### Stored procedures\n')
w('Every procedure below is created and dropped inside the same migration file (temporary helpers used for preflight checks, one-time data moves or verification). None is meant to remain in the database after a migration finishes.\n')
w('| Procedure | Purpose from file | Created at | Dropped in same file |\n|---|---|---|---|')
for k,n,r,on,msg,temp in objects:
 if k=='procedure':w('| `%s` | %s | %s | %s |'%(n,'verification' if 'verify' in n or 'preflight' in n or 'assert' in n else ('data backfill' if 'backfill' in n or 'migrate' in n or 'approve_rows' in n else 'schema step'),ref(r),'yes' if temp else 'no'))
w('')
w('### Views and functions\n')
vs=[o for o in objects if o[0] in('view','function')]
w('None created by any migration.\n' if not vs else '\n'.join('- `%s` %s %s'%(o[1],o[0],ref(o[2])) for o in vs)+'\n')
w('## Tables\n')
for dname in [d[0] for d in domains]+['Other']:
 ts=bydomain.get(dname)
 if not ts:continue
 w('### %s\n'%dname)
 for t in ts:
  iname,iline,cols=ifaces[t]
  dd=ddl.get(t,[])
  w('#### `%s`\n'%t)
  w('%s.\n'%purpose[t])
  w('- **Schema source**: `src/db/db-types.ts:%d`%s'%(iline,(' and DDL '+join(r for r,_ in dd)) if dd else '; no `CREATE TABLE` in the migration folders'))
  if alters.get(t):w('- **Later alterations**: '+join(alters[t]))
  if drops.get(t):w('- **Dropped in**: '+join(drops[t]))
  w('- **Org scope**: '+scope(t))
  w('- **Deletion**: '+'; '.join(deletion(t)))
  acc=[]
  for kind in('selectFrom','insertInto','updateTable','deleteFrom'):
   if ops[t].get(kind):acc.append(kind+' '+join(ops[t][kind][:2])+(' (+%d more)'%(len(ops[t][kind])-2) if len(ops[t][kind])>2 else ''))
  if not acc and refs.get(t):acc.append('named at '+join(list(refs[t].values())[:3]))
  if acc:w('- **Code access**: '+'; '.join(acc))
  elif scriptrefs.get(t):w('- **Code access**: no application code; one-off scripts only: '+join(list(scriptrefs[t].values())[:3]))
  else:w('- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)')
  dcols={}
  for r,b in dd:dcols.update({k:v for k,v in ddlcols(b).items()})
  w('\n| Column | Type | Null | Default | Notes | Line |\n|---|---|---|---|---|---|')
  js=[]
  for name,ty,cm,ln in cols:
   inner,nullable,gen=parse(ty)
   dc=dcols.get(name,{})
   dflt=dc.get('default') or ('DB default' if gen else '')
   if dc.get('onupd'):dflt+=' ON UPDATE CURRENT_TIMESTAMP'
   notes=[x for x in(cm,dc.get('comment') and dc['comment'].replace("''","'")) if x]
   if dc.get('type') and dc['type'].lower().startswith(('varchar','char','decimal','int','bigint','tinyint','text','enum')) and 'enum' not in dc['type'].lower():notes.append('SQL '+dc['type'])
   if dc.get('ai'):notes.append('auto-increment')
   if inner=='JSON':js.append((name,' / '.join(notes)))
   w('| `%s` | %s | %s | %s | %s | %d |'%(name,clean(inner),'yes' if nullable else 'no',clean(dflt) or '',clean('; '.join(dict.fromkeys(notes))),ln))
  w('')
  cons=[]
  for r,b in dd:
   for k,v in constraints(b):cons.append((k,v,r))
  if cons:
   w('**Keys and constraints** (from migrations):\n')
   merged={}
   for k,v,r in cons:merged.setdefault((k,v),[]).append(r)
   for (k,v),rs in merged.items():w('- %s %s (%s)'%(k,bt+v+bt,join(rs)))
   w('')
  else:
   ps=parents(t)
   w('**Keys and constraints**: none declared in migrations.'+(' Inferred links: '+', '.join(a+' -> '+b for a,b in ps)+'.' if ps else '')+('' if any(c[0]=='id' for c in cols) else ' No `id` column.')+'\n')
  if cons and parents(t):
   fkcols=' '.join(v for k,v,r in cons if k=='FK')
   inf=[(a,b) for a,b in parents(t) if a not in fkcols]
   if inf:w('Inferred links without a declared FK: '+', '.join(a+' -> '+b for a,b in inf)+'.\n')
  if js:
   w('**JSON columns**: '+'; '.join('`%s`%s'%(n,(' ('+c+')') if c else ' (shape not documented in schema)') for n,c in js)+'\n')
w('## DDL-only tables\n')
w('Tables with a `CREATE TABLE` in a migration but no entry in `db-types.ts`; treat them as removed, renamed or never applied to the database that generated the types.\n')
for t in sorted(set(ddl)-set(tables)):
 w('- `%s`: created at %s%s'%(t,join(r for r,_ in ddl[t]),'; dropped at '+join(drops[t]) if drops.get(t) else ''))
w('')
w('## Apparent unused tables\n')
w('No application-code reference (kysely call or quoted/SQL name) outside `db-types.ts`, migrations and one-off scripts. Presence in the generated types means the table exists in the database that produced them.\n')
for dname in [d[0] for d in domains]+['Other']:
 us=[t for t in bydomain.get(dname,[]) if unused(t)]
 if us:w('- **%s**: %s'%(dname,', '.join('`%s`%s'%(t,' (scripts only)' if scriptrefs.get(t) else '') for t in us)))
w('')
w('Exceptions to read with care: `site_assessment_metadata` is named, but never queried, in the site-lock plugin map (`src/lib/site-lock/plugin.ts:41`) and the assistant scoping map (`src/services/assistant/securityScoping.ts:124`, which scopes it by `org_id` and site). `org_operational_metrics` and `esg_aggregation_jobs` have no reference at all outside the generated types and migrations.\n')
w('## Tables without any migration DDL\n')
w('These tables appear in `db-types.ts` but no migration in the three folders creates them, so column defaults, keys and indexes are unknown beyond what the generated types show: '+', '.join('`%s`'%t for t in tables if t not in ddl)+'.\n')
w('## Open questions\n')
for q in [
 'JSON column shapes are documented only where a schema comment exists. For every other JSON column the shape must be taken from the module spec that owns the table.',
 'Tables listed under apparent unused may still be read through raw SQL assembled from variables, by the assistant service, or by external tools; confirm with the owning team before treating any as removable.',
 'Foreign keys exist only where a migration declares them. Many relationships are inferred from column names, so referential integrity in the live database is unverified.',
 'Whether the decarbonisation tables created by `migrations/2026_11_decarbonisation_create_final_schema.sql` and the older retired ones removed by `migrations/2026_11_decarbonisation_drop_all_18.sql` are both present in production is not decidable from the repository.',
 'The two `ui_translations` tables (`ui_translations`, `ui_translations_v2`) and the two materiality families (`materiality_*`, `ma_*`) look like old and new generations; which family is live per feature is stated in the module specs, not in the schema.',
 'Quoted names such as `logs` also occur as ordinary words; the code-access evidence for such short names should be read from the cited line.']:w('- '+q)
w('\n## Sources\n')
w('- `src/db/db-types.ts` (generated schema types)')
w('- `migrations/`, `migrations/supplier-assessment/`, `migrations/materiltity asseement/`, `scripts/migrations/`, `src/scripts/migrations/`')
w('- application code under `src/` searched for table names (counts and first citations per table above)')
out.write_text('\n'.join(W)+'\n',encoding='utf-8')
print('wrote',out,len(W),'chunks')
