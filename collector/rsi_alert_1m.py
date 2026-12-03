"""프리장~애프터장 1분봉 RSI(14)가 기준 이하이면 ntfy로 알림. 한 번 켜지면 최대 70분 동안 1분마다 확인."""
import json, os, sys, time, datetime as dt
from zoneinfo import ZoneInfo
import pandas as pd, requests, yfinance as yf
TOPIC = 'moa-65ed1bab73'

def rsi(c, n=14):
    d = c.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + g / l)

NY = ZoneInfo('America/New_York')
def notify(title, msg, prio=4):
    requests.post('https://ntfy.sh/', json={'topic': TOPIC, 'title': title, 'message': msg, 'priority': prio,
                  'tags': ['zap'], 'click': 'https://wwhhkk1377-tech.github.io/Moa/'}, timeout=20).raise_for_status()

def is_open(now):
    n = now.astimezone(NY)
    return n.weekday() < 5 and dt.time(4, 0) <= n.time() < dt.time(20, 0)

def session(ts):
    n = ts.tz_convert('America/New_York'); m = n.hour * 60 + n.minute
    return '프리장' if m < 570 else '정규장' if m < 960 else '애프터장'

alerts = []
for line in open('alerts_1m.txt', encoding='utf-8'):
    line = line.strip()
    if line and not line.startswith('#'):
        p = line.split(); alerts.append((p[0].upper(), float(p[1]) if len(p) > 1 else 20.0))
state = json.load(open('state.json')) if os.path.exists('state.json') else {}
if os.environ.get('TEST') == 'true':
    notify('줍줍 1분봉 시험 알림', '1분봉 RSI 알림이 연결됐어요.', 3)
end = time.time() + float(os.environ.get('MINUTES', '70')) * 60
while time.time() < end:
    now = dt.datetime.now(dt.timezone.utc)
    if not is_open(now):
        if now.astimezone(NY).time() >= dt.time(20, 0) or now.astimezone(NY).weekday() >= 5: break
        time.sleep(30); continue
    t0 = time.time()
    for t, lim in alerts:
        try:
            df = yf.download(t, period='5d', interval='1m', auto_adjust=False, prepost=True, progress=False)
            c = (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
            if len(c) < 30: continue
            v, price, ts = float(rsi(c).iloc[-1]), float(c.iloc[-1]), c.index[-1]
            kst = ts.tz_convert('Asia/Seoul').strftime('%m.%d %H:%M')
            print(kst, t, round(v, 1), price, flush=True)
            was = state.get(t, False)
            if v <= lim and not was:
                notify(f'{t} 1분봉 RSI {v:.0f}', f'{t} 1분봉 RSI {v:.1f} · {session(ts)} (기준 {lim:g} 이하) · 현재가 ${price:.2f} · {kst}')
                state[t] = True
            elif v >= 30 and was:
                state[t] = False
        except Exception as e:
            print('fail', t, e, file=sys.stderr)
    json.dump(state, open('state.json', 'w'))
    time.sleep(max(5, 60 - (time.time() - t0)))
json.dump(state, open('state.json', 'w'))
