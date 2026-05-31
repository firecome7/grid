"""
启动 5 币网格 — 每币独立进程，错峰启动
"""
import subprocess, time, sys

COINS = sys.argv[1:] if len(sys.argv) > 1 else ['HYPE', 'XLM', 'XRP', 'DOGE', 'ZEC']

procs = []
for coin in COINS:
    log = f'/tmp/grid_{coin}.log'
    p = subprocess.Popen(
        ['python3', '-u', '/home/admin/grid/grid_run.py', coin],
        stdout=open(log, 'w'), stderr=subprocess.STDOUT,
    )
    procs.append((coin, p, log))
    print(f'{coin} PID={p.pid} log={log}')
    time.sleep(3)  # 启动间隔 3 秒

print(f'\n全部启动，{len(procs)} 进程。tail -f /tmp/grid_*.log 查看')
for coin, p, log in procs:
    p.wait()
