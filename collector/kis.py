"""한국투자증권 Open API: 해외주식 분봉 '조회' 전용. 주문 기능은 넣지 않아요.
접근 토큰은 실행이 끝나면 사라지는 임시 폴더(RUNNER_TEMP)에만 두고 로그·저장소·캐시에는 남기지 않아요(공개 저장소)."""
import datetime as dt, json, os, time
import pandas as pd, requests
BASE = 'https://openapi.koreainvestment.com:9443'
_tok = {'v': None, 'exp': 0}

def ready():
    return bool(os.environ.get('KIS_APP_KEY', '').strip() and os.environ.get('KIS_APP_SECRET', '').strip())

def _creds():
    return os.environ['KIS_APP_KEY'].strip(), os.environ['KIS_APP_SECRET'].strip()

def token():
    if _tok['v'] and time.time() < _tok['exp']: return _tok['v']
    f = os.path.join(os.environ['RUNNER_TEMP'], 'kis_token.json') if os.environ.get('RUNNER_TEMP') else None
    if f and os.path.exists(f):
        _tok.update(json.load(open(f)))
        if time.time() < _tok['exp']: return _tok['v']
    k, s = _creds()
    r = requests.post(BASE + '/oauth2/tokenP', json={'grant_type': 'client_credentials', 'appkey': k, 'appsecret': s}, timeout=20)
    j = r.json()
    if 'access_token' not in j: raise RuntimeError(f"KIS 토큰 실패 {r.status_code} {j.get('error_code')} {j.get('error_description')}")
    if os.environ.get('GITHUB_ACTIONS'): print('::add-mask::' + j['access_token'], flush=True)
    # 6시간 안에 다시 받으면 같은 토큰이 와서 남은 시간이 짧을 수 있어요. 한 번 실행은 80분 이내라 2시간만 써요.
    _tok.update(v=j['access_token'], exp=time.time() + min(int(j.get('expires_in', 3600)), 2 * 3600))
    if f:
        with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as h: json.dump(_tok, h)
    return _tok['v']

def minutes(symb, excd='NAS', nmin=1, nrec=120):
    """excd: NAS/NYS/AMS(정규·프리·애프터), BAQ/BAY/BAA(주간거래). 종가 Series(미 동부 시각)를 돌려줘요."""
    k, s = _creds()
    for i in range(8):  # 초당 횟수 제한(EGW00201)에 걸리면 잠깐 쉬고 다시
        r = requests.get(BASE + '/uapi/overseas-price/v1/quotations/inquire-time-itemchartprice', timeout=20,
            headers={'authorization': 'Bearer ' + token(), 'appkey': k, 'appsecret': s, 'tr_id': 'HHDFS76950200', 'custtype': 'P'},
            params={'AUTH': '', 'EXCD': excd, 'SYMB': symb, 'NMIN': str(nmin), 'PINC': '1', 'NEXT': '', 'NREC': str(nrec), 'FILL': '', 'KEYB': ''})
        j = r.json()
        if j.get('msg_cd') != 'EGW00201': break
        time.sleep(0.5 + 0.3 * i)
    if j.get('rt_cd') != '0': raise RuntimeError(f"KIS 조회 실패 {r.status_code} {j.get('msg_cd')} {j.get('msg1')}")
    rows = [x for x in (j.get('output2') or []) if x.get('last') and x.get('kymd')]
    if not rows: return pd.Series(dtype=float)
    ix = pd.to_datetime([x['kymd'] + x['khms'].zfill(6) for x in rows], format='%Y%m%d%H%M%S').tz_localize('Asia/Seoul').tz_convert('America/New_York')
    c = pd.Series([float(x['last']) for x in rows], index=ix)
    return c[~c.index.duplicated()].sort_index()

DAY = {'NAS': 'BAQ', 'NYS': 'BAY', 'AMS': 'BAA'}
_ex = {}

def is_day(now=None):
    """미국 주식 주간거래 시간인지: 동부 20시~다음날 4시 (일요일 밤 ~ 금요일 새벽)"""
    n = pd.Timestamp(now or dt.datetime.now(dt.timezone.utc)).tz_convert('America/New_York')
    w, h = n.weekday(), n.hour
    return (h >= 20 and w in (6, 0, 1, 2, 3)) or (h < 4 and w < 5)

def session(ts):
    n = ts.tz_convert('America/New_York'); m = n.hour * 60 + n.minute
    return '주간거래' if m < 240 or m >= 1200 else '프리장' if m < 570 else '정규장' if m < 960 else '애프터장'

def exchange(t):
    if t not in _ex:
        for e in DAY:
            if len(minutes(t, e, 5, 10)): _ex[t] = e; break
            time.sleep(0.3)
        else: raise RuntimeError(f'{t} 거래소를 못 찾음')
    return _ex[t]

def day_bars(t, nmin):
    """직전 애프터장 봉 뒤에 주간거래 봉을 이어 붙여요(장 시작 직후에도 RSI가 나오게)."""
    e = exchange(t); a = minutes(t, e, nmin); time.sleep(0.3); b = minutes(t, DAY[e], nmin)
    parts = [x for x in (a, b) if len(x)]
    c = pd.concat(parts).sort_index()
    return c[~c.index.duplicated(keep='last')]

def fresh(c, minutes_=15):
    """마지막 봉이 최근 것인지 (휴장일·거래 없는 시간에 옛 값으로 알리지 않게)"""
    return len(c) > 0 and pd.Timestamp.now(tz='UTC') - c.index[-1].tz_convert('UTC') <= pd.Timedelta(minutes=minutes_)
