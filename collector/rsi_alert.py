"""5분봉 RSI(14)가 기준 이하이면 ntfy로 알림."""
import json, os, sys, time, datetime as dt
TOPIC = 'moa-65ed1bab73'
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(__file__))
import pandas as pd, requests, yfinance as yf

def notify(title, msg, prio=4):
    import tg; tg.send(title, msg)
    requests.post('https://ntfy.sh/', json={'topic': TOPIC, 'title': title, 'message': msg, 'priority': prio,
                  'tags': ['chart_with_downwards_trend'], 'click': 'https://wwhhkk1377-tech.github.io/Moa/'}, timeout=20).raise_for_status()

if os.environ.get('TEST') == 'true':
    notify('줍줍 시험 알림', '줍줍 RSI 알림이 연결됐어요.', 3)
state = json.load(open('state.json')) if os.path.exists('state.json') else {}

def session(ts):
    n = ts.tz_convert('America/New_York'); m = n.hour * 60 + n.minute
    return '프리장' if m < 570 else '정규장' if m < 960 else '애프터장'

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
        df = yf.download(t, period='5d', interval='5m', auto_adjust=False, prepost=True, progress=False)
        c = (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
        if len(c) < 30: continue
        r = rsi(c)
        v, price, ts = float(r.iloc[-1]), float(c.iloc[-1]), c.index[-1]
        kst = (ts.tz_convert('Asia/Seoul') if ts.tzinfo else ts).strftime('%m.%d %H:%M')
        print(t, round(v, 1), price, kst)
        was = state.get(t, False)
        if v <= lim and not was:
            notify(f'{t} RSI {v:.0f} 과매도', f'{t} 5분봉 RSI {v:.1f} · {session(ts)} (기준 {lim:g} 이하) · 현재가 ${price:.2f} · {kst}')
            state[t] = True
        elif v >= 30 and was:
            state[t] = False
    except Exception as e:
        print('fail', t, e, file=sys.stderr)
json.dump(state, open('state.json', 'w'))
