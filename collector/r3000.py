"""러셀 3000 구성 종목 (iShares IWV 보유 종목 CSV). 반환: {티커: 이름}, {티커: 다른 표기 후보}"""
import csv, io, re, sys, requests
URL = 'https://www.ishares.com/us/products/239714/ishares-russell-3000-etf/1467271812596.ajax?fileType=csv&fileName=IWV_holdings&dataType=fund'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36'}

def fetch():
    r = requests.get(URL, headers=UA, timeout=60)
    txt = r.content.decode('utf-8-sig', 'replace')
    lines = [l.replace('\xa0', ' ') for l in txt.splitlines()]
    hit = [i for i, l in enumerate(lines) if l.replace('"', '').startswith('Ticker,')]
    if not hit:
        print('status', r.status_code, r.headers.get('content-type'), len(txt), repr(txt[:300]), file=sys.stderr); raise SystemExit('no header')
    start = hit[0]
    names, alt = {}, {}
    for row in csv.DictReader(io.StringIO('\n'.join(lines[start:]))):
        t = (row.get('Ticker') or '').strip().upper()
        if (row.get('Asset Class') or '').strip() != 'Equity': continue
        if (row.get('Location') or 'United States').strip() not in ('United States', ''): pass
        if not re.fullmatch(r'[A-Z][A-Z0-9.\-]{0,9}', t): continue
        t = t.replace('.', '-')
        n = ' '.join(w.capitalize() if len(w) > 3 else w for w in (row.get('Name') or t).split())
        names[t] = n
        m = re.search(r'CLASS ([A-Z])\b', (row.get('Name') or '').upper())
        if m and len(t) >= 3 and t.endswith(m[1]) and '-' not in t:
            alt[t] = t[:-1] + '-' + m[1]   # 예: BRKB -> BRK-B
    return names, alt

if __name__ == '__main__':
    n, a = fetch()
    print('r3000', len(n), 'alt', len(a))
    print(list(n.items())[:8]); print(list(a.items())[:20])
    if len(n) < 2000: sys.exit('too few')
