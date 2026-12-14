from pathlib import Path
import re
b=Path(__file__).resolve().parents[1]
p=b/'progress.md'
s=p.read_text('utf-8-sig')
def update(m):
 name=m[1]
 if not (b/name).exists():return m[0]
 return '- [ ] '+name+' — drafted, review pending'
p.write_text(re.sub(r'^- \[ \] ([^\s]+\.md)$',update,s,flags=re.M),encoding='utf-8')

