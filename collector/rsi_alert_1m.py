"""프리장~애프터장 1분봉 RSI(14)·가격가 기준 이하이면 ntfy로 알림. 한 번 켜지면 최대 70분 동안 1분마다 확인."""
import json, os, sys, time, datetime as dt
from zoneinfo import ZoneInfo
import pandas as pd, requests, yfinance as yf
sys.path.insert(0, os.path.dirname(__file__)); from chain import weekend
TOPIC = 'moa-65ed1bab73'

def rsi(c, n=14):
    # 삼성증권 차트와 같은 방식(최근 n봉 단순평균, Cutler RSI)
    d = c.diff()
    g = d.clip(lower=0).rolling(n).mean()
    l = (-d.clip(upper=0)).rolling(n).mean()
    return 100 - 100 / (1 + g / l)

NY = ZoneInfo('America/New_York')
def notify(title, msg, prio=4):
    import tg; tg.send(title, msg, kind='price' if prio >= 5 else 'rsi')
    requests.post('https://ntfy.sh/', json={'topic': TOPIC, 'title': title, 'message': msg, 'priority': prio,
                  'tags': ['zap'], 'click': 'https://wwhhkk1377-tech.github.io/Moa/'}, timeout=20).raise_for_status()

def is_open(now):
    n = now.astimezone(NY)
    return n.weekday() < 5 and dt.time(4, 0) <= n.time() < dt.time(20, 0)

import kis
from kis import session

alerts = []
for line in open('alerts_1m.txt', encoding='utf-8'):
    line = line.strip()
    if line and not line.startswith('#'):
        p = line.split(); alerts.append((p[0].upper(), float(p[1]) if len(p) > 1 else 20.0))
prices = []  # (티커, 가격)
if os.path.exists('price_alerts.txt'):
    for line in open('price_alerts.txt', encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#'):
            p = line.split(); prices.append((p[0].upper(), float(p[1].lstrip('$'))))
lims = dict(alerts)
tickers = list(dict.fromkeys([t for t, _ in alerts] + [t for t, _ in prices]))
state = json.load(open('state.json')) if os.path.exists('state.json') else {}
if os.environ.get('TEST') == 'true':
    notify('줍줍 1분봉 시험 알림', '1분봉 RSI 알림이 연결됐어요.', 3)
end = time.time() + float(os.environ.get('MINUTES', '70')) * 60
while time.time() < end:
    now = dt.datetime.now(dt.timezone.utc)
    day = kis.ready() and kis.is_day(now)
    if not (is_open(now) or day):
        if weekend(now): break
        time.sleep(30); continue
    t0 = time.time()
    for t in tickers:
        try:
            if day:  # 한국 낮 시간(주간거래)은 한국투자증권 시세
                c = kis.day_bars(t, 1)
                if not kis.fresh(c): continue
            else:
                df = yf.download(t, period='5d', interval='1m', auto_adjust=False, prepost=True, progress=False)
                c = (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
            if len(c) < 30: continue
            v, price, ts = float(rsi(c).iloc[-1]), float(c.iloc[-1]), c.index[-1]
            kst = ts.tz_convert('Asia/Seoul').strftime('%m.%d %H:%M')
            print(kst, t, round(v, 1), price, flush=True)
            if t in lims:
                lim, was = lims[t], state.get(t, False)
                if v <= lim and not was:
                    notify(f'{t} ${price:.2f} · 1분 RSI {v:.1f}', f'{session(ts)} · {kst} · 기준 {lim:g} 이하')
                    state[t] = True
                elif v >= 30 and was:
                    state[t] = False
            for pt, lv in prices:
                if pt != t: continue
                k = f'{t}@{lv:g}'; was = state.get(k, False)
                if price <= lv and not was:
                    notify(f'{t} ${price:.2f} · ${lv:g} 도달', f'{session(ts)} · {kst}', 5)
                    state[k] = True
                elif price >= lv * 1.03 and was:  # 3% 위로 올라가면 다시 대기
                    state[k] = False
        except Exception as e:
            print('fail', t, e, file=sys.stderr)
    json.dump(state, open('state.json', 'w'))
    time.sleep(max(5, 60 - (time.time() - t0)))
json.dump(state, open('state.json', 'w'))
