"""briefings/ 폴더의 PDF를 사이트로 복사하고 날짜 목록(index.json)을 만들어요.
파일 이름 어디에든 YYYY-MM-DD(또는 YYYYMMDD) 날짜가 있으면 그 날짜의 브리핑으로 봐요."""
import json, os, re, shutil
src, dst = 'briefings', 'site/briefings'
os.makedirs(dst, exist_ok=True)
items, used = [], set()
for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
    if not f.lower().endswith('.pdf'): continue
    m = re.search(r'(20\d\d)[-_.]?(\d\d)[-_.]?(\d\d)', f)
    if not m: continue
    d = f'{m[1]}-{m[2]}-{m[3]}'; name = f'{d}.pdf'; k = 2
    while name in used: name = f'{d}-{k}.pdf'; k += 1
    used.add(name); shutil.copy(os.path.join(src, f), os.path.join(dst, name))
    items.append({'date': d, 'file': f'briefings/{name}', 'kb': round(os.path.getsize(os.path.join(src, f)) / 1024)})
items.sort(key=lambda x: x['file'], reverse=True)
json.dump({'items': items}, open(os.path.join(dst, 'index.json'), 'w'), ensure_ascii=False)
print('briefings', len(items))
