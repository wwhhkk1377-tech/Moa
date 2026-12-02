"""5분봉 RSI(14)가 기준 이하이면 ntfy로 알림."""
import json, os, sys, time, datetime as dt
import pandas as pd, requests, yfinance as yf

TOPIC = 'moa-65ed1bab73'
if os.environ.get('TEST') == 'true':
    requests.post(f'https://ntfy.sh/{TOPIC}', data='모아 RSI 알림이 연결됐어요.'.encode('utf-8'), headers={'Title': '모아 시험 알림'}, timeout=20)
state = json.load(open('state.json')) if os.path.exists('state.json') else {}

def rsi(c, n=14):
    d = c.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + g / l)

for line in open('alerts.txt', encoding='utf-8'):
    line = line.strip()
    if not line or line.startswith('#'): continue
    parts = line.split()
    t, lim = parts[0].upper(), float(parts[1]) if len(parts) > 1 else 20.0
    try:
        df = yf.download(t, period='5d', interval='5m', auto_adjust=False, prepost=False, progress=False)
        c = (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
        if len(c) < 30: continue
        r = rsi(c)
        v, price, ts = float(r.iloc[-1]), float(c.iloc[-1]), c.index[-1]
        kst = (ts.tz_convert('Asia/Seoul') if ts.tzinfo else ts).strftime('%m.%d %H:%M')
        print(t, round(v, 1), price, kst)
        was = state.get(t, False)
        if v <= lim and not was:
            requests.post(f'https://ntfy.sh/{TOPIC}', data=f'{t} 5분봉 RSI {v:.1f} (기준 {lim:g} 이하)\n현재가 ${price:.2f} · {kst}'.encode('utf-8'),
                          headers={'Title': f'{t} RSI {v:.0f} 과매도', 'Priority': 'high', 'Tags': 'chart_with_downwards_trend',
                                   'Click': 'https://wwhhkk1377-tech.github.io/Moa/'}, timeout=20)
            state[t] = True
        elif v >= 30 and was:
            state[t] = False
    except Exception as e:
        print('fail', t, e, file=sys.stderr)
json.dump(state, open('state.json', 'w'))
