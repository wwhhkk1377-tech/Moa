"""IREN 5분봉 RSI 기준별 신호 횟수와 이후 수익률 (최근 60일)."""
import sys
import pandas as pd, yfinance as yf
t = sys.argv[1] if len(sys.argv) > 1 else 'IREN'
df = yf.download(t, period='60d', interval='5m', auto_adjust=False, prepost=False, progress=False)
c = (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
c.index = c.index.tz_convert('America/New_York')
d = c.diff(); n = 14
r = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1/n, adjust=False, min_periods=n).mean() / (-d.clip(upper=0)).ewm(alpha=1/n, adjust=False, min_periods=n).mean())
days = c.index.normalize()
close_of = c.groupby(days).last()
dlist = list(close_of.index)
print(f'{t} 5분봉 {c.index[0]:%Y-%m-%d} ~ {c.index[-1]:%Y-%m-%d} ({len(dlist)}거래일)')
print('기준 | 신호 수 | 신호 난 날 | 1시간 뒤 평균 | 1시간 뒤 오른 비율 | 당일 종가 평균 | 다음날 종가 평균 | 신호 뒤 당일 추가 하락 평균')
for th in (20, 25, 30):
    armed, rows = True, []
    for i in range(len(c)):
        v = r.iloc[i]
        if pd.isna(v): continue
        if armed and v <= th:
            armed = False
            p = c.iloc[i]; day = days[i]
            h1 = c.iloc[i + 12] / p - 1 if i + 12 < len(c) and days[i + 12] == day else None
            dc = close_of[day] / p - 1
            k = dlist.index(day)
            nc = close_of.iloc[k + 1] / p - 1 if k + 1 < len(dlist) else None
            rest = c[(c.index > c.index[i]) & (days == day)]
            low = rest.min() / p - 1 if len(rest) else 0
            rows.append((day, h1, dc, nc, low))
        elif not armed and v >= 30:
            armed = True
    if not rows:
        print(f'{th} | 0'); continue
    s = pd.DataFrame(rows, columns=['day', 'h1', 'dc', 'nc', 'low'])
    f = lambda x: f'{x.dropna().mean()*100:+.2f}%' if x.notna().any() else '-'
    up = (s.h1.dropna() > 0).mean() * 100 if s.h1.notna().any() else 0
    print(f'{th} | {len(s)} | {s.day.nunique()} | {f(s.h1)} | {up:.0f}% | {f(s.dc)} | {f(s.nc)} | {f(s.low)}')
