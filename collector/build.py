"""매일 일봉 종가(분할 반영, 배당 미반영)와 지표를 받아 site/data 에 JSON으로 저장."""
import io, json, os, re, sys, time, datetime as dt
import pandas as pd, requests, yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'data')
os.makedirs(os.path.join(OUT, 'px'), exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36'}

def fname(t):
    return re.sub(r'[^A-Za-z0-9._-]', '_', t.replace('^', 'IDX_'))

def universe():
    names = {}
    for path in (os.path.join(ROOT, 'collector', 'etfs.txt'), os.path.join(ROOT, 'tickers.txt')):
        if not os.path.exists(path): continue
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line or line.startswith('#'): continue
            t, _, n = line.partition('|')
            t = t.strip().upper()
            if re.fullmatch(r'\^?[A-Z0-9][A-Z0-9.\-]{0,14}', t): names.setdefault(t, n.strip() or t)
    for url, tcol, ncol in (('https://en.wikipedia.org/wiki/List_of_S%26P_500_companies', 'Symbol', 'Security'),
                            ('https://en.wikipedia.org/wiki/Nasdaq-100', 'Ticker', 'Company')):
        try:
            html = requests.get(url, headers=UA, timeout=30).text
            for tb in pd.read_html(io.StringIO(html)):
                if tcol in tb.columns and ncol in tb.columns:
                    for t, n in zip(tb[tcol], tb[ncol]):
                        t = str(t).strip().upper().replace('.', '-')
                        if t and t != 'NAN': names.setdefault(t, str(n))
                    break
        except Exception as e:
            print('universe source failed', url, e, file=sys.stderr)
    try:  # 러셀 3000 (시가총액 상위 3,000개)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import r3000
        r = r3000.fetch()
        print('r3000', len(r))
        if len(r) < 2000: raise RuntimeError('too few')
        for t, n in r.items():
            if names.get(t, t) == t: names[t] = n
    except Exception as e:  # 실패하면 지난번 목록을 그대로 써요
        print('r3000 failed', e, file=sys.stderr)
        try:
            for x in requests.get('https://wwhhkk1377-tech.github.io/Moa/data/index.json', timeout=60).json()['tickers']:
                names.setdefault(x['t'], x.get('n') or x['t'])
        except Exception as e2:
            print('previous index failed', e2, file=sys.stderr)
    return names

def ymd(idx):
    return [int(d.strftime('%Y%m%d')) for d in idx]

def fetch_prices(tickers, period='max', size=40):
    got = {}
    for i in range(0, len(tickers), size):
        batch = tickers[i:i + size]
        for attempt in range(3):
            try:
                df = yf.download(batch, period=period, interval='1d', auto_adjust=False, actions=False,
                                 group_by='ticker', threads=True, progress=False)
                break
            except Exception as e:
                print('retry', batch[0], e, file=sys.stderr); time.sleep(10 * (attempt + 1)); df = None
        if df is None or df.empty: continue
        for t in batch:
            try:
                s = (df[t]['Close'] if isinstance(df.columns, pd.MultiIndex) else df['Close']).dropna()
                s = s[s > 0]
                if len(s) >= (2 if period == 'max' else 1): got[t] = s
            except Exception:
                pass
        time.sleep(1.5)
    return got

def main():
    names = universe()
    print('universe', len(names))
    # 지난번 받아 둔 데이터(캐시)가 있으면 최근 한 달만 받아 이어 붙여요. 분할 등으로 과거 값이 바뀌면 전체를 다시 받아요.
    old = {}
    for t in names:
        f = os.path.join(OUT, 'px', fname(t) + '.json')
        if os.path.exists(f):
            try:
                o = json.load(open(f))
                if o.get('d') and len(o['d']) == len(o['c']): old[t] = o
            except Exception:
                pass
    cutoff = int((dt.date.today() - dt.timedelta(days=25)).strftime('%Y%m%d'))
    recent = sorted(t for t in names if t in old and old[t]['d'][-1] >= cutoff)
    full = sorted(t for t in names if t not in recent)
    print('cached', len(old), 'recent', len(recent), 'full', len(full))
    data = {}
    for t, s in fetch_prices(recent, '1mo', 150).items():
        o, nd, nc = old[t], ymd(s.index), [round(float(v), 4) for v in s.values]
        last = o['d'][-1]
        if last in nd:
            a_, b_ = o['c'][-1], nc[nd.index(last)]
            if a_ > 0 and abs(b_ / a_ - 1) > 0.003:  # 분할·조정으로 과거 값이 달라짐
                full.append(t); continue
        k = next((i for i, x in enumerate(nd) if x > last), len(nd))
        data[t] = (o['d'] + nd[k:], o['c'] + nc[k:])
    for t in recent:  # 이번에 못 받았으면 지난 값이라도 유지
        if t not in data and t not in full: data[t] = (old[t]['d'], old[t]['c'])
    print('full download', len(full))
    got = fetch_prices(sorted(set(full)))
    miss = [t for t in full if t not in got]
    if miss and len(miss) < 400:  # 한 번 더
        time.sleep(20); got.update(fetch_prices(miss, 'max', 20))
    for t, s in got.items():
        data[t] = (ymd(s.index), [round(float(v), 4) for v in s.values])
    for t in full:
        if t not in data and t in old: data[t] = (old[t]['d'], old[t]['c'])
    px = data
    print('downloaded', len(px))
    index = []
    keep = set()
    for t, (d, c) in px.items():
        if len(d) < 2: continue
        keep.add(fname(t) + '.json')
        json.dump({'t': t, 'd': d, 'c': c}, open(os.path.join(OUT, 'px', fname(t) + '.json'), 'w'), separators=(',', ':'))
        index.append({'t': t, 'n': names.get(t, t), 'f': d[0], 'l': d[-1], 'lc': c[-1], 'pc': c[-2], 'p': 'data/px/' + fname(t) + '.json',
                      'cur': 'KRW' if t.endswith(('.KS', '.KQ')) or t in ('^KS11', '^KQ11') else 'USD'})
    for f in os.listdir(os.path.join(OUT, 'px')):  # 목록에서 빠진 종목 파일 정리
        if f not in keep: os.remove(os.path.join(OUT, 'px', f))
    index.sort(key=lambda x: x['t'])
    # macro: FRED + CNN fear & greed
    series = {}
    # 야후에서 받는 지표 (FRED가 GitHub 서버를 막는 경우가 많아서 야후가 기본)
    ymap = {'NASDAQ100': '^NDX', 'SP500': '^GSPC', 'VIXCLS': '^VIX', 'DGS10': '^TNX', 'DGS30': '^TYX', 'DCOILWTICO': 'CL=F', 'DEXKOUS': 'KRW=X', 'BTC': 'BTC-USD'}
    try:
        ydf = yf.download(list(ymap.values()), start='2000-01-01', interval='1d', auto_adjust=False, actions=False, group_by='ticker', threads=True, progress=False)
        for sid, yt in ymap.items():
            try:
                s_ = ydf[yt]['Close'].dropna()
                s_ = s_[s_ > 0] if sid != 'DCOILWTICO' else s_
                if len(s_) > 2:
                    series[sid] = {'d': ymd(s_.index), 'c': [round(float(v), 4) for v in s_.values], 'src': 'Yahoo'}
            except Exception as e:
                print('yahoo macro failed', sid, e, file=sys.stderr)
    except Exception as e:
        print('yahoo macro batch failed', e, file=sys.stderr)
    # 야후에 없는 지표만 FRED에서 (짧게 시도)
    for sid in ['T10Y2Y', 'BAMLH0A0HYM2', 'BAMLH0A0HYM2EY']:
        try:
            r = requests.get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=2000-01-01', headers=UA, timeout=20)
            df = pd.read_csv(io.StringIO(r.text))
            df.columns = ['date', 'v']
            df['v'] = pd.to_numeric(df['v'], errors='coerce'); df = df.dropna()
            series[sid] = {'d': [int(x.replace('-', '')) for x in df['date']], 'c': [round(float(v), 4) for v in df['v']], 'src': 'FRED'}
        except Exception as e:
            print('fred failed', sid, e, file=sys.stderr)
    # 지난번 성공한 값이 있으면 이어 쓰기 (실패해도 빈칸이 되지 않게)
    try:
        prev = requests.get('https://wwhhkk1377-tech.github.io/Moa/data/macro.json', timeout=20).json().get('series', {})
        for k, v in prev.items():
            if k not in series and v.get('d'): series[k] = v
    except Exception:
        pass
    try:
        r = requests.get('https://production.dataviz.cnn.io/index/fearandgreed/graphdata/2021-01-01', headers=UA, timeout=30)
        pts = r.json()['fear_and_greed_historical']['data']
        m = {}
        for p in pts: m[int(dt.datetime.utcfromtimestamp(p['x'] / 1000).strftime('%Y%m%d'))] = round(float(p['y']), 2)
        ks = sorted(m); series['FG'] = {'d': ks, 'c': [m[k] for k in ks], 'src': 'CNN'}
    except Exception as e:
        print('fear&greed failed', e, file=sys.stderr)
    try:  # 크립토 공포·탐욕 (alternative.me)
        pts = requests.get('https://api.alternative.me/fng/?limit=0&format=json', headers=UA, timeout=30).json()['data']
        m = {int(dt.datetime.utcfromtimestamp(int(p['timestamp'])).strftime('%Y%m%d')): float(p['value']) for p in pts}
        ks = sorted(m); series['CFG'] = {'d': ks, 'c': [m[k] for k in ks], 'src': 'alternative.me'}
    except Exception as e:
        print('crypto fear&greed failed', e, file=sys.stderr)
    now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    json.dump({'at': now, 'tickers': index}, open(os.path.join(OUT, 'index.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    json.dump({'at': now, 'series': series}, open(os.path.join(OUT, 'macro.json'), 'w'), separators=(',', ':'))
    print('macro', list(series))
    if len(px) < 10: sys.exit('too few tickers downloaded')

if __name__ == '__main__':
    main()
