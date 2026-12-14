"""Check file and line existence only. Independent source review is still required."""
import re,collections
from pathlib import Path
source=Path('D:/esgtech-maindev')
spec=Path(__file__).resolve().parents[1]
cache={}; counts=collections.Counter(); errors=set()
pattern=r'(?<![\w/])((?:(?:src|scripts|migrations|emission_factor_update|public)/[^ \n\x60|,<>:]+|(?:package|vercel)\.json|sentry\.\w+\.config\.ts)):(\d+)'
for f in sorted(spec.rglob('*.md')):
 if 'tools' in f.parts:continue
 for match in re.finditer(pattern,f.read_text('utf-8-sig')):
  path,n=match.groups()
  if re.search(r'(?i)(?:^|/)\.env|key[^/]*\.json$|credential|(?:^|/)(?:tokens?|secrets?)\.',path):continue
  target=(source/path).resolve()
  if not target.is_relative_to(source) or not target.is_file():
   errors.add((f.name,path,'missing'));continue
  if path not in cache:cache[path]=len(target.read_bytes().splitlines())
  if not 0<int(n)<=cache[path]:errors.add((f.name,path,n))
  counts[f.name]+=1
print(sum(counts.values()),'references in',len(counts),'documents,',len(errors),'unresolved')
for e in sorted(errors)[:30]:print(*e)

