"""러셀 3000에 해당하는 종목: 미국 상장 보통주를 시가총액 순으로 상위 3,000개 (나스닥 종목 검색 자료).
러셀 3000 공식 명단은 무료로 받기 어려워서, 같은 기준(시가총액 상위 3,000개)으로 만들어요."""
import re, sys, requests
URL = 'https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=10000&download=true'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36',
      'Accept': 'application/json, text/plain, */*', 'Origin': 'https://www.nasdaq.com', 'Referer': 'https://www.nasdaq.com/'}
SKIP = re.compile(r'\b(warrant|right|unit|units|preferred|depositary|notes?|debentures?|trust preferred|acquisition corp)\b', re.I)

def fetch(top=3000):
    rows = requests.get(URL, headers=UA, timeout=(30, 400)).json()['data']['rows']
    out = []
    for r in rows:
        t = (r.get('symbol') or '').strip().upper()
        n = (r.get('name') or '').strip()
        if not re.fullmatch(r'[A-Z]{1,5}([/.][A-Z])?', t): continue
        if SKIP.search(n): continue
        try: cap = float(str(r.get('marketCap') or '0').replace(',', '') or 0)
        except ValueError: cap = 0
        if cap <= 0 or (r.get('country') or 'United States') not in ('United States', ''): continue
        out.append((cap, t.replace('/', '-').replace('.', '-'), re.sub(r'\s+(Common Stock|Class [A-Z] Common Stock|Ordinary Shares).*$', '', n)))
    out.sort(reverse=True)
    return {t: n for _, t, n in out[:top]}

if __name__ == '__main__':
    n = fetch()
    print('r3000', len(n)); print(list(n.items())[:6]); print(list(n.items())[-4:])
    print([t for t in n if '-' in t][:15])
    if len(n) < 2000: sys.exit('too few')
