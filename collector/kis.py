"""한국투자증권 Open API: 해외주식 분봉 '조회' 전용. 주문 기능은 넣지 않아요.
접근 토큰은 실행할 때마다 메모리에만 두고 파일·로그·캐시에 남기지 않아요(공개 저장소)."""
import os, time
import pandas as pd, requests
BASE = 'https://openapi.koreainvestment.com:9443'
_tok = {'v': None, 'exp': 0}

def ready():
    return bool(os.environ.get('KIS_APP_KEY', '').strip() and os.environ.get('KIS_APP_SECRET', '').strip())

def _creds():
    return os.environ['KIS_APP_KEY'].strip(), os.environ['KIS_APP_SECRET'].strip()

def token():
    if _tok['v'] and time.time() < _tok['exp']: return _tok['v']
    k, s = _creds()
    r = requests.post(BASE + '/oauth2/tokenP', json={'grant_type': 'client_credentials', 'appkey': k, 'appsecret': s}, timeout=20)
    j = r.json()
    if 'access_token' not in j: raise RuntimeError(f"KIS 토큰 실패 {r.status_code} {j.get('error_code')} {j.get('error_description')}")
    if os.environ.get('GITHUB_ACTIONS'): print('::add-mask::' + j['access_token'], flush=True)
    _tok.update(v=j['access_token'], exp=time.time() + min(int(j.get('expires_in', 3600)), 20 * 3600))
    return _tok['v']

def minutes(symb, excd='NAS', nmin=1, nrec=120):
    """excd: NAS/NYS/AMS(정규·프리·애프터), BAQ/BAY/BAA(주간거래). 종가 Series(미 동부 시각)를 돌려줘요."""
    k, s = _creds()
    r = requests.get(BASE + '/uapi/overseas-price/v1/quotations/inquire-time-itemchartprice', timeout=20,
        headers={'authorization': 'Bearer ' + token(), 'appkey': k, 'appsecret': s, 'tr_id': 'HHDFS76950200', 'custtype': 'P'},
        params={'AUTH': '', 'EXCD': excd, 'SYMB': symb, 'NMIN': str(nmin), 'PINC': '1', 'NEXT': '', 'NREC': str(nrec), 'FILL': '', 'KEYB': ''})
    j = r.json()
    if j.get('rt_cd') != '0': raise RuntimeError(f"KIS 조회 실패 {r.status_code} {j.get('msg_cd')} {j.get('msg1')}")
    rows = [x for x in (j.get('output2') or []) if x.get('last') and x.get('kymd')]
    if not rows: return pd.Series(dtype=float)
    ix = pd.to_datetime([x['kymd'] + x['khms'].zfill(6) for x in rows], format='%Y%m%d%H%M%S').tz_localize('Asia/Seoul').tz_convert('America/New_York')
    c = pd.Series([float(x['last']) for x in rows], index=ix)
    return c[~c.index.duplicated()].sort_index()
