"""명령을 일정 간격으로 되풀이해요. 미국 프리장~애프터장(동부 4~20시, 평일)과 주간거래(한국투자증권 키가 있을 때)에만 실행하고, 주말이면 바로 끝내요.
사용: loop.py <간격초> <총분> <명령...>"""
import subprocess, sys, time, datetime as dt
from zoneinfo import ZoneInfo
from chain import weekend
import kis
gap, total, cmd = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3:]
end = time.time() + total * 60
while time.time() < end and not weekend():
    n = dt.datetime.now(ZoneInfo('America/New_York'))
    t0 = time.time()
    if (n.weekday() < 5 and 4 <= n.hour < 20) or (kis.ready() and kis.is_day()):
        r = subprocess.run(cmd); print('exit', r.returncode, n.strftime('%H:%M ET'), flush=True)
    time.sleep(max(5, gap - (time.time() - t0)))
