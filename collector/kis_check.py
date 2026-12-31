import time, pandas as pd, kis
print('keys', kis.ready()); kis.token(); print('token ok')
print('now', pd.Timestamp.now(tz='America/New_York').strftime('%m-%d %H:%M:%S ET'))
for ex in ('NAS', 'BAQ'):
    for n in (1, 5):
        time.sleep(1)
        try:
            c = kis.minutes('IREN', ex, n)
            print(ex, n, 'n=', len(c), '' if c.empty else f'{c.index[0]} ~ {c.index[-1]} last {c.iloc[-1]}')
            if n == 1 and len(c): print(c.tail(4).to_string()); print('max gap(min)', c.index.to_series().diff().max())
        except Exception as e: print(ex, n, 'ERR', e)
try:
    import yfinance as yf
    d = yf.download('IREN', period='1d', interval='1m', auto_adjust=False, prepost=True, progress=False)['Close'].iloc[:, 0].dropna()
    d.index = d.index.tz_convert('America/New_York'); a = kis.minutes('IREN', 'NAS', 1)
    print(pd.DataFrame({'kis': a, 'yahoo': d}).dropna().tail(8).to_string())
except Exception as e: print('yahoo cmp', e)
