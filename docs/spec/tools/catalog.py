from pathlib import Path
import json,re,collections
out=Path(__file__).resolve().parents[1]
root=Path('D:/esgtech-maindev')
p='src/app/(user)/sites/[siteId]/assessment/_form'
folder=root/p/'config/questions'
detail=out/'catalog'
detail.mkdir(exist_ok=True)
doc=[f"""# GHG question catalog

## How to use this reference

These are the shipped fallback definitions for the 19 Q codes. They establish the choices and numeric reference factors present in the checkout. They cannot establish the effective production catalog. Each linked year lists the complete declared fields in order, condition and reset rules, fixed and dependent choices, then factors by selection combination. The source column cites the start of the corresponding definition. Empty objects and absent properties carry no additional declared constraint.

1. Short C codes follow a separate protocol path. A Q code uses the stored form with the latest start year at or before the requested year. If absent, try that year's file, then the undated file. No readable definition means no form. ({p}/server/get.ts:27, src/services/database-form-engine/getFormSchemaForYear.ts:10, {p}/server/get.ts:40, {p}/server/get.ts:53)
2. Stored factor contexts replace same-key file contexts. A missing year inherits the nearest numeric earlier year within that context, if one exists. Translation follows the merge. See [factor rules](factors.md) for exceptions. ({p}/server/get.ts:73, {p}/server/get.ts:80, {p}/server/get.ts:87, {p}/server/get.ts:121)
3. Fixed choices take precedence. For unit choices, evaluate dependencies in order, omit empty values and join with dots. Try exact then case-insensitive context for the requested year. Return no choices on a miss. A missing label falls back to the unit code. Source lookup removes the unit field from the key and uses the unit separately. Multiple sources means more than one source code for that unit. ({p}/lib/form-engine/resolvers.ts:38, {p}/lib/form-engine/resolvers.ts:133, {p}/lib/form-engine/resolvers.ts:145, {p}/lib/form-engine/resolvers.ts:157, {p}/lib/form-engine/resolvers.ts:202, {p}/lib/form-engine/resolvers.ts:224)
4. Hidden fields and fields excluded from spreadsheets in bulk mode skip validation. Visible numbers use “<label> must be a number”. Required fields use their declared message or “<label> is required”. Maximum and text pattern checks apply when configured. The minimum check is commented out in this validator even when the catalog lists a minimum. ({p}/lib/form-engine/validators.ts:22, {p}/lib/form-engine/validators.ts:34, {p}/lib/form-engine/validators.ts:52, {p}/lib/form-engine/validators.ts:61, {p}/lib/form-engine/validators.ts:78)
5. A select value may equal either code or label. Empty input and empty choice lists bypass membership checking. Required checks still apply separately. Month aliases also match the numeric month or short month name. Otherwise the message is “<label> is invalid: "<value>"”. ({p}/lib/form-engine/validators.ts:101, {p}/lib/form-engine/validators.ts:112, {p}/lib/form-engine/validators.ts:116, {p}/lib/form-engine/validators.ts:132)

## Coverage

Each year link opens a complete reference for that question. The embedded identifier can differ from the directory year. Scope and activity names below are those of the file when supplied. Compare [navigation names]( _platform/glossary.md) separately.
""".replace(']( ','](')]
def fmt(x):
 if not isinstance(x,str):x=json.dumps(x,ensure_ascii=False,separators=(', ',': '))
 return x.replace('|','&#124;').replace('\n',' ').replace('<','&lt;').replace('>','&gt;')
tot=collections.Counter()
for i in range(1,20):
 q='Q'+str(i); links=[]
 for f in sorted(folder.glob('*/'+q+'.json')):
  year=f.parent.name
  if not year.isdigit():continue
  src=f.relative_to(root).as_posix()
  raw=f.read_text('utf-8-sig')
  data=json.loads(raw)
  def line(key,start=0):
   m=re.search(re.escape(json.dumps(key,ensure_ascii=False))+r'\s*:',raw[start:])
   return raw.count('\n',0,start+(m.start() if m else 0))+1
  def ref(n):return f'\x60{src}:{n}\x60'
  title=data.get('title',q)
  r=[f'# {q} · {year} · {title}','',f'[Reading guide](../question-catalog.md) · Definition {ref(1)}','',fmt({k:v for k,v in data.items() if k in ('id','scope','category','title','description','version')}),'','## Fields','','|ID|Type|Label|Validation and conditional behavior|Source|','|---|---|---|---|---|']
  fields=data['fields'];n=0;static=[]
  for x in fields:
   m=re.search(r'"id"\s*:\s*'+re.escape(json.dumps(x['id'])),raw[n:]);n+=m.start() if m else 0
   loc=ref(raw.count('\n',0,n)+1);n+=1
   meta={k:v for k,v in x.items() if k not in ('id','label','type','options')}
   o=x.get('options',{})
   if 'static' in o:static.append((x['id'],o['static'],loc))
   elif o:meta['options']=o
   r.append('|'+ '|'.join(map(fmt,[x['id'],x['type'],x['label'],meta or '—',loc]))+'|')
   tot['fields']+=1
  for key,options,loc in static:
   r+=['',f'## Fixed choices for {key}','',loc,'','|Code|Label|Other attributes|','|---|---|---|']
   for x in options:
    r.append('|'+ '|'.join(map(fmt,[x.get('value'),x.get('label'),{k:v for k,v in x.items() if k not in ('label','value')} or '—']))+'|')
    tot['choices']+=1
  for k,values in (data.get('resolver') or {}).items():
   r+=['','## Dependent choices · '+k,'',ref(line(k)),'','|Selection|Available options in source order|','|---|---|']
   for key,value in (values.items() if isinstance(values,dict) else [('All',values)]):r.append('|'+fmt(key)+'|'+fmt(value)+'|')
  r+=['','## Reference factors','','|Context|Year|Unit|Unit label|Source code and factor data|Source|','|---|---|---|---|---|---|']
  pos=raw.find('"emissionFactors"')
  for key,years in data['emissionFactors'].items():
   loc=ref(line(key,pos))
   for y,units in years.items():
    for u,meta in units.items():
     r.append('|'+ '|'.join(map(fmt,[key,y,u,meta.get('label',u),{k:v for k,v in meta.items() if k!='label'},loc]))+'|')
     tot['units']+=1
  (detail/f'{q}-{year}.md').write_text('\n'.join(r)+'\n',encoding='utf-8')
  links.append(f'[{year}](catalog/{q}-{year}.md)')
  tot['files']+=1
 doc+=['',f'## {q}','',f'{title} · '+', '.join(x['id'] for x in fields)+' ('+ref(line('fields'))+')','',' · '.join(links)]
doc+=['','## Open questions','','DECIDE which deployed form versions and reference factors supersede these files. The form selection and factor merge paths permit differences (src/services/database-form-engine/getFormSchemaForYear.ts:14, '+p+'/server/get.ts:80).','',f'DECIDE how to reconcile the question routes with the fallback forms. For example Q17 is labeled end-of-life treatment in navigation but the shipped 2026 definition describes electricity transmission and distribution loss (src/utils/ghg-slug-resolver.ts:32, {p}/config/questions/2026/Q17.json:1).']
(out/'question-catalog.md').write_text('\n'.join(doc)+'\n',encoding='utf-8')
print(tot)

