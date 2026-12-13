"""Generate an approved-only knowledge file for Copilot Studio."""
import engine
lines=['# Approved copy • fictional products']
for product in engine.library().values():
    lines.append('## '+product['name'])
    for f in product['facts']:
        if f['status']=='approved':
            lines.append(f"{f['id']} / {f['title']} v{f['version']} — {f['text']} {f.get('limit','')}")
lines+=['## Policies']+[p['id']+' — '+p['rule'] for p in engine.POLICIES]
(engine.HOME/'microsoft/Approved-copy.txt').write_text('\n\n'.join(lines),encoding='utf8')
