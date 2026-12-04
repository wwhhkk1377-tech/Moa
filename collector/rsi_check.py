"""증권사 RSI와 맞추기 위한 비교: IREN 1분봉, 2026-12-03 14:15 ET 전후."""
import pandas as pd, yfinance as yf
df = yf.download('IREN', period='5d', interval='1m', auto_adjust=False, prepost=True, progress=False)
c = (df['Close'].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
c.index = c.index.tz_convert('America/New_York')
def wilder(c, n): d=c.diff(); g=d.clip(lower=0).ewm(alpha=1/n,adjust=False,min_periods=n).mean(); l=(-d.clip(upper=0)).ewm(alpha=1/n,adjust=False,min_periods=n).mean(); return 100-100/(1+g/l)
def sma(c, n): d=c.diff(); g=d.clip(lower=0).rolling(n).mean(); l=(-d.clip(upper=0)).rolling(n).mean(); return 100-100/(1+g/l)
reg = c.between_time('09:30', '15:59')
out = pd.DataFrame({'close': c, 'wilder14_ext': wilder(c,14), 'sma14_ext': sma(c,14)})
r2 = pd.DataFrame({'wilder14_reg': wilder(reg,14), 'sma14_reg': sma(reg,14), 'sma9_reg': sma(reg,9), 'wilder9_reg': wilder(reg,9)})
out = out.join(r2)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 20)
print(out.loc['2026-12-03 14:08':'2026-12-03 14:20'].round(2))
print(out.loc['2026-12-03 09:00':'2026-12-03 16:00'].min().round(2))
