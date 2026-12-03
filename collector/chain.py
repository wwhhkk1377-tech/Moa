"""GitHub 예약 실행(cron)이 잘 안 돌아서, 워크플로가 끝날 때 스스로 다음 실행을 이어 붙여요.
- 사용: chain.py next <workflow파일>      (자기 자신 이어가기)
        chain.py kick <파일> [<파일> ...]   (안 돌고 있으면 시작)
- 주말(미국 동부 금 20시 ~ 일 12시)에는 멈춰요. 월요일은 아침 브리핑 업로드 때 데이터 업데이트가 다시 깨워요."""
import datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo
REPO = os.environ.get('GITHUB_REPOSITORY', 'wwhhkk1377-tech/Moa')
ME = os.environ.get('GITHUB_RUN_ID', '')

def weekend(now=None):
    n = (now or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo('America/New_York'))
    w, h = n.weekday(), n.hour
    return (w == 4 and h >= 20) or w == 5 or (w == 6 and h < 12)

def busy(wf):
    for st in ('queued', 'in_progress', 'waiting', 'pending'):
        out = subprocess.run(['gh', 'api', f'repos/{REPO}/actions/workflows/{wf}/runs?status={st}&per_page=20', '-q', '[.workflow_runs[].id]'],
                             capture_output=True, text=True).stdout.strip() or '[]'
        if any(str(i) != ME for i in json.loads(out)): return True
    return False

def run(wf):
    if weekend(): print(wf, '주말이라 멈춤'); return
    if busy(wf): print(wf, '이미 돌고 있음'); return
    r = subprocess.run(['gh', 'workflow', 'run', wf, '--repo', REPO, '--ref', 'main'], capture_output=True, text=True)
    print(wf, '시작' if r.returncode == 0 else '실패 ' + r.stderr)

if __name__ == '__main__':
    mode, wfs = sys.argv[1], sys.argv[2:]
    for wf in wfs: run(wf)
