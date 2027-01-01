"""한국투자증권 Open API: 해외주식 분봉 '조회' 전용. 주문 기능은 넣지 않아요.
접근 토큰은 하루 1회 발급이 원칙이라 모든 작업이 하나를 나눠 써요. 저장소가 공개라서 kis-token 브랜치에는
앱 시크릿에서 만든 키로 암호화한 값만 두고, 로그에는 남기지 않아요."""
import base64, datetime as dt, hashlib, json, os, sys, time
import pandas as pd, requests
BASE = 'https://openapi.koreainvestment.com:9443'
_tok = {'v': None, 'exp': 0, 'iat': 0}

def ready():
    return bool(os.environ.get('KIS_APP_KEY', '').strip() and os.environ.get('KIS_APP_SECRET', '').strip())

def _creds():
    return os.environ['KIS_APP_KEY'].strip(), os.environ['KIS_APP_SECRET'].strip()

REPO_API = 'https://api.github.com/repos/' + os.environ.get('GITHUB_REPOSITORY', 'wwhhkk1377-tech/Moa') + '/contents/token.enc'

def _box():
    from cryptography.fernet import Fernet
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b'jupjup-kis-token:' + ':'.join(_creds()).encode()).digest()))

def _gh():
    return {'Authorization': 'Bearer ' + os.environ['KIS_GH'], 'Accept': 'application/vnd.github+json'}

def _load():
    """(저장된 토큰, 파일 sha). 없거나 못 풀면 (None, sha). 저장소를 못 읽으면 예외."""
    r = requests.get(REPO_API, headers=_gh(), params={'ref': 'kis-token', 't': int(time.time())}, timeout=20)
    if r.status_code == 404: return None, None
    r.raise_for_status(); j = r.json()
    try: return json.loads(_box().decrypt(base64.b64decode(j['content']))), j['sha']
    except Exception: return None, j['sha']

def _mask(v):
    if os.environ.get('GITHUB_ACTIONS'): print('::add-mask::' + v, flush=True)

def _use(o):
    _mask(o['v']); _tok.update(v=o['v'], exp=o['exp'], iat=o['iat'])
    f = _file()
    if f:
        with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as h: json.dump(o, h)
    return o['v']

def _file():
    return os.path.join(os.environ['RUNNER_TEMP'], 'kis_token.json') if os.environ.get('RUNNER_TEMP') else None

def token(bad=None):
    """bad: 서버가 거절한 토큰. 그것과 다른 토큰을 찾고, 없을 때만 새로 발급해요."""
    ok = lambda o: o and o['v'] != bad and time.time() < o['exp']
    if ok(_tok if _tok['v'] else None): return _tok['v']
    f = _file()
    if f and os.path.exists(f):
        o = json.load(open(f))
        if ok(o): return _use(o)
    o, sha = _load()
    if not ok(o) and os.environ.get('KIS_WAIT'):  # 여러 작업이 동시에 발급하지 않게 조금 기다렸다 다시 확인
        time.sleep(float(os.environ['KIS_WAIT'])); o, sha = _load()
    if ok(o): return _use(o)
    if o and time.time() - o['iat'] < 1800: raise RuntimeError('방금 발급한 토큰이 거절됨. 30분 뒤 다시 시도')
    k, s = _creds()
    r = requests.post(BASE + '/oauth2/tokenP', json={'grant_type': 'client_credentials', 'appkey': k, 'appsecret': s}, timeout=20)
    j = r.json()
    if 'access_token' not in j: raise RuntimeError(f"KIS 토큰 실패 {r.status_code} {j.get('error_code')} {j.get('error_description')}")
    _mask(j['access_token']); now = time.time()
    o = {'v': j['access_token'], 'iat': now, 'exp': now + int(j.get('expires_in', 3600)) - 900}
    body = {'message': 'token', 'branch': 'kis-token', 'content': base64.b64encode(_box().encrypt(json.dumps(o).encode())).decode()}
    if sha: body['sha'] = sha
    w = requests.put(REPO_API, headers=_gh(), json=body, timeout=20)
    print('KIS 토큰 새로 발급, 저장', w.status_code, f"{(o['exp'] - now) / 3600:.1f}시간", file=sys.stderr, flush=True)
    return _use(o)

def minutes(symb, excd='NAS', nmin=1, nrec=120):
    """excd: NAS/NYS/AMS(정규·프리·애프터), BAQ/BAY/BAA(주간거래). 종가 Series(미 동부 시각)를 돌려줘요."""
    k, s = _creds()
    for i in range(8):  # 초당 횟수 제한(EGW00201)에 걸리면 잠깐 쉬고 다시
        r = requests.get(BASE + '/uapi/overseas-price/v1/quotations/inquire-time-itemchartprice', timeout=20,
            headers={'authorization': 'Bearer ' + token(), 'appkey': k, 'appsecret': s, 'tr_id': 'HHDFS76950200', 'custtype': 'P'},
            params={'AUTH': '', 'EXCD': excd, 'SYMB': symb, 'NMIN': str(nmin), 'PINC': '1', 'NEXT': '', 'NREC': str(nrec), 'FILL': '', 'KEYB': ''})
        j = r.json()
        if j.get('msg_cd') in ('EGW00121', 'EGW00123') and i < 2:  # 토큰 만료·무효
            token(bad=_tok['v']); continue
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
