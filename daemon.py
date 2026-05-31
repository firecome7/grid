"""
网格守护 — 独立进程，Hermes断了也不死
用法: python3 daemon.py ALLO WLD H AIA
"""
import subprocess, sys, time

COINS = sys.argv[1:] if len(sys.argv) > 1 else ['ALLO', 'WLD', 'H']

for coin in COINS:
    log_path = f'/tmp/grid_{coin}.log'
    p = subprocess.Popen(
        ['python3', '-u', '/home/admin/grid/grid_run.py', coin, log_path],
        start_new_session=True,
    )
    print(f'{coin} PID={p.pid}')
    time.sleep(3)

print('守护启动完成，进程已脱离。')
