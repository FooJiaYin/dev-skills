import json
from pathlib import Path
from collections import Counter

root = Path.home()/'.claude/projects'
paths = list(root.rglob('*.jsonl'))
print('files',len(paths),'bytes',sum(p.stat().st_size for p in paths))
print('layouts',dict(Counter(len(p.relative_to(root).parts) for p in paths)))
found=set()
for p in sorted(paths, key=lambda p:p.stat().st_mtime, reverse=True):
    with p.open(errors='replace') as f:
        for line in f:
            try: x=json.loads(line)
            except (ValueError,TypeError): continue
            if not isinstance(x,dict): continue
            m=x.get('message') or {}
            for c in m.get('content',[]) if isinstance(m.get('content'),list) else []:
                if not isinstance(c,dict): continue
                kind=c.get('type')
                key=('dispatch' if kind=='tool_use' and c.get('name') in ['Agent','Task'] else 'result' if kind=='tool_result' and ('agentId' in str(c) or x.get('toolUseResult')) else '')
                if key and key not in found:
                    found.add(key)
                    print(key, 'path',str(p.relative_to(root)), 'record_keys',list(x),'block',str(c)[:1600], 'toolUseResult',str(x.get('toolUseResult'))[:1600])
            if len(found)==2: break
    if len(found)==2: break
