"""
网格守护 — 独立进程，Hermes断了也不死
用法: python3 daemon.py ZEC WLD SUI H AIA
"""
import subprocess, sys, time, os

COINS = sys.argv[1:] if len(sys.argv) > 1 else ['ALLO', 'LAB', 'WLD', 'H', 'AIA']

for coin in COINS:
    log = open(f'/tmp/grid_{coin}.log', 'w')
    p = subprocess.Popen(
        ['python3', '-u', '/home/admin/grid/grid_run.py', coin],
        stdout=log, stderr=subprocess.STDOUT,
        start_new_session=True,  # setsid
    )
    print(f'{coin} PID={p.pid}')
    time.sleep(3)

print('守护启动完成，进程已脱离。')
# 守护可以退出了
