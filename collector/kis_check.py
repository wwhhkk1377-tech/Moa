import time, pandas as pd, kis
kis.token(); print('token ok')
for n in (1, 5):
    c = kis.day_bars('IREN', n); d = c.diff()
    r = 100 - 100 / (1 + d.clip(lower=0).rolling(14).mean() / (-d.clip(upper=0)).rolling(14).mean())
    b = r[[kis.session(t) == '주간거래' for t in r.index]]
    print(n, 'bars', len(c), 'day', len(b), 'min RSI', round(b.min(), 1), 'n<=20:', int((b <= 20).sum()), 'crossings:', int(((b <= 20) & (b.shift() > 20)).sum()))
bad = []
for t in [l.strip() for l in open('day_tickers.txt') if l.strip() and l[0] != '#']:
    try: e = kis.exchange(t); m = len(kis.minutes(t, kis.DAY[e], 1, 5)); (m or bad.append(t + ':no-day'))
    except Exception as x: bad.append(f'{t}:{x}')
    time.sleep(0.15)
print('bad', bad)
