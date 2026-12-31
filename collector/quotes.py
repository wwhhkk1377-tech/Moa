"""장중 10~15분마다 전체 종목의 최신 가격만 받아 quotes.json 으로 저장."""
import json, sys, time, datetime as dt
import pandas as pd, requests, yfinance as yf
import kis

idx = requests.get('https://wwhhkk1377-tech.github.io/Moa/data/index.json', timeout=30).json()['tickers']
tickers = [x['t'] for x in idx]
DAY = kis.ready() and kis.is_day()
if DAY: tickers = []  # 주간거래 시간에는 야후에 새 값이 없어요
q = {}
for i in range(0, len(tickers), 100):
    batch = tickers[i:i + 100]
    try:
        df = yf.download(batch, period='2d', interval='15m', auto_adjust=False, actions=False, prepost=False,
                         group_by='ticker', threads=True, progress=False)
    except Exception as e:
        print('batch failed', e, file=sys.stderr); continue
    for t in batch:
        try:
            s = (df[t]['Close'] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
            if len(s):
                ts = s.index[-1]
                ts = ts.tz_convert('UTC') if ts.tzinfo else ts.tz_localize('UTC')
                q[t] = [round(float(s.iloc[-1]), 4), int(ts.timestamp())]
        except Exception:
            pass
    time.sleep(1)
# 자주 보는 종목은 한국투자증권에서 프리장·애프터장·주간거래 가격까지 받아요
if kis.ready():
    n = 0
    for t in [l.strip() for l in open('day_tickers.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]:
        try:
            e = kis.exchange(t); c = kis.minutes(t, kis.DAY[e] if DAY else e, 1, 5)
            if len(c):
                ts = int(c.index[-1].timestamp())
                if t not in q or ts > q[t][1]: q[t] = [round(float(c.iloc[-1]), 4), ts]; n += 1
        except Exception as ex: print('kis', t, ex, file=sys.stderr)
        time.sleep(0.15)
    print('kis quotes', n)
# 지난번 값이 더 최근이면 유지 (예: 주간거래 가격이 전날 정규장 종가로 되돌아가지 않게)
try:
    old = requests.get('https://raw.githubusercontent.com/wwhhkk1377-tech/Moa/quotes/quotes.json', params={'v': int(time.time())}, timeout=30).json()['q']
    for t, v in old.items():
        if t not in q or v[1] > q[t][1]: q[t] = v
except Exception as ex: print('old quotes', ex, file=sys.stderr)
print('quotes', len(q))
json.dump({'at': int(time.time()), 'q': q}, open('quotes.json', 'w'), separators=(',', ':'))
if len(q) < 10: sys.exit('too few quotes')
