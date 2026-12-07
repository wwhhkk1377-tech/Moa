"""텔레그램으로 알림 보내기. TELEGRAM_TOKEN(비밀)과 TELEGRAM_CHAT(변수)을 써요. 대화방 번호가 없으면 봇에 온 최근 메시지에서 찾아요."""
import os, sys, requests
def chat_id(tok):
    c = os.environ.get('TELEGRAM_CHAT', '').strip() or '8341180401'
    if c: return c
    me = requests.get(f'https://api.telegram.org/bot{tok}/getMe', timeout=20).json()
    print('getMe', me.get('ok'), (me.get('result') or {}).get('username'), me.get('description', ''))
    r = requests.get(f'https://api.telegram.org/bot{tok}/getUpdates', timeout=20).json()
    print('getUpdates', r.get('ok'), len(r.get('result', [])), r.get('description', ''))
    for u in reversed(r.get('result', [])):
        m = u.get('message') or u.get('my_chat_member') or {}
        if m.get('chat', {}).get('type') == 'private': return str(m['chat']['id'])
    return None
def send(title, msg, loud=True, kind='rsi'):
    # 가격 알림은 가격 전용 봇(TELEGRAM_TOKEN_PRICE)이 있으면 그 방으로, 없으면 기본 봇으로
    tok = (os.environ.get('TELEGRAM_TOKEN_PRICE', '').strip() if kind == 'price' else '') or os.environ.get('TELEGRAM_TOKEN', '').strip()
    if not tok: return False
    try:
        c = chat_id(tok)
        if not c: print('telegram: 대화방을 못 찾음 (봇에서 시작을 눌러 주세요)', file=sys.stderr); return False
        r = requests.post(f'https://api.telegram.org/bot{tok}/sendMessage', json={'chat_id': c, 'text': f'{title}\n{msg}', 'disable_notification': not loud}, timeout=20)
        print('telegram', r.status_code, 'chat', c); return r.ok
    except Exception as e:
        print('telegram fail', e, file=sys.stderr); return False
if __name__ == '__main__':
    if os.environ.get('TELEGRAM_TOKEN_PRICE'):
        send('💰 줍줍 가격 알림방 시험', '가격 알림은 이제 이 방으로 와요!', kind='price')
    ok = send(sys.argv[1] if len(sys.argv) > 1 else '🔔 줍줍 텔레그램 시험', sys.argv[2] if len(sys.argv) > 2 else '이 메시지가 보이면 텔레그램 알림 연결 성공이에요!')
    sys.exit(0 if ok else 1)
