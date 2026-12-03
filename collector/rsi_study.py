"""RSI 기준별 신호 횟수와 이후 수익률. 사용: rsi_study.py IREN [5m|1m]"""
import sys
import pandas as pd, yfinance as yf
t = sys.argv[1] if len(sys.argv) > 1 else 'IREN'
iv = sys.argv[2] if len(sys.argv) > 2 else '5m'
PP = len(sys.argv) > 3 and sys.argv[3] == 'ext'
def cl(df): return (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
if iv == '1m':  # 1분봉은 최근 30일, 한 번에 7일까지만
    now = pd.Timestamp.utcnow().normalize() + pd.Timedelta(days=1); parts = []
    for k in range(4, -1, -1):
        a, b = now - pd.Timedelta(days=7 * (k + 1) - 1 if k == 4 else 7 * (k + 1)), now - pd.Timedelta(days=7 * k)
        try: parts.append(cl(yf.download(t, start=a.strftime('%Y-%m-%d'), end=b.strftime('%Y-%m-%d'), interval='1m', auto_adjust=False, prepost=PP, progress=False)))
        except Exception as e: print('skip', a, e)
    c = pd.concat([p for p in parts if len(p)]); c = c[~c.index.duplicated()].sort_index()
else:
    c = cl(yf.download(t, period='60d', interval='5m', auto_adjust=False, prepost=False, progress=False))
H = 60 if iv == '1m' else 12
c.index = c.index.tz_convert('America/New_York')
d = c.diff(); n = 14
r = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1/n, adjust=False, min_periods=n).mean() / (-d.clip(upper=0)).ewm(alpha=1/n, adjust=False, min_periods=n).mean())
days = c.index.normalize()
close_of = c.groupby(days).last()
dlist = list(close_of.index)
print(('[프리·애프터 포함] ' if PP else '') + f'{t} {iv}봉 {c.index[0]:%Y-%m-%d} ~ {c.index[-1]:%Y-%m-%d} ({len(dlist)}거래일)')
print('기준 | 신호 수 | 신호 난 날 | 1시간 뒤 평균 | 1시간 뒤 오른 비율 | 당일 종가 평균 | 다음날 종가 평균 | 신호 뒤 당일 추가 하락 평균')
for th in ((10, 15, 20, 25) if iv == '1m' else (20, 25, 30)):
    armed, rows = True, []
    for i in range(len(c)):
        v = r.iloc[i]
        if pd.isna(v): continue
        if armed and v <= th:
            armed = False
            p = c.iloc[i]; day = days[i]
            h1 = c.iloc[i + H] / p - 1 if i + H < len(c) and days[i + H] == day else None
            dc = close_of[day] / p - 1
            k = dlist.index(day)
            nc = close_of.iloc[k + 1] / p - 1 if k + 1 < len(dlist) else None
            rest = c[(c.index > c.index[i]) & (days == day)]
            low = rest.min() / p - 1 if len(rest) else 0
            hm = c.index[i].hour * 60 + c.index[i].minute
            rows.append((day, h1, dc, nc, low, '프리' if hm < 570 else '정규' if hm < 960 else '애프터'))
        elif not armed and v >= 30:
            armed = True
    if not rows:
        print(f'{th} | 0'); continue
    s = pd.DataFrame(rows, columns=['day', 'h1', 'dc', 'nc', 'low', 'ses'])
    f = lambda x: f'{x.dropna().mean()*100:+.2f}%' if x.notna().any() else '-'
    up = (s.h1.dropna() > 0).mean() * 100 if s.h1.notna().any() else 0
    if PP: print('   세션별', s.ses.value_counts().to_dict(), {k: f'{g.h1.dropna().mean()*100:+.2f}%' for k, g in s.groupby('ses')})
    print(f'{th} | {len(s)} | {s.day.nunique()} | {f(s.h1)} | {up:.0f}% | {f(s.dc)} | {f(s.nc)} | {f(s.low)}')
