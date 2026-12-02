"""장중 10~15분마다 전체 종목의 최신 가격만 받아 quotes.json 으로 저장."""
import json, sys, time, datetime as dt
import pandas as pd, requests, yfinance as yf

idx = requests.get('https://wwhhkk1377-tech.github.io/Moa/data/index.json', timeout=30).json()['tickers']
tickers = [x['t'] for x in idx]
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
print('quotes', len(q))
json.dump({'at': int(time.time()), 'q': q}, open('quotes.json', 'w'), separators=(',', ':'))
if len(q) < 10: sys.exit('too few quotes')
