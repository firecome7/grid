"""
5 币网格状态一览
"""
import ccxt, json, subprocess, sys

keys = json.load(open('/home/admin/live_bollinger/gate_keys.json'))
EX = ccxt.gateio({'apiKey': keys['apiKey'], 'secret': keys['secret'], 'options': {'defaultType': 'swap'}})

target = sys.argv[1:] if len(sys.argv) > 1 else ['H', 'HYPE', 'XLM', 'XRP', 'DOGE', 'ZEC']

# 进程状态
import os
for coin in target:
    log = f'/tmp/grid_{coin}.log'
    alive = False
    try:
        out = subprocess.check_output(['pgrep', '-f', f'grid_run.py {coin}'], timeout=2).decode()
        alive = bool(out.strip())
    except:
        pass
    last_line = ''
    try:
        with open(log) as f:
            lines = f.readlines()
            last_line = lines[-1].strip() if lines else ''
    except:
        last_line = 'no log'
    print(f'[{coin}] {"RUN" if alive else "DEAD"} | {last_line[:80]}')

print()

# 持仓
pos = EX.privateFuturesGetSettlePositions({'settle': 'usdt'})
for p in pos:
    sz = float(p.get('size', 0))
    if sz == 0:
        continue
    ctr = p.get('contract', '').replace('_USDT', '')
    if ctr not in target:
        continue
    upnl = float(p.get('unrealised_pnl', 0))
    ep = p.get('entry_price', '?')
    print(f'{ctr:6s} sz={sz:>8.0f} ep={str(ep):>12s} upnl={upnl:>+8.4f}')

# 挂单
print()
for coin in target:
    try:
        sym = f'{coin}/USDT:USDT'
        ords = EX.fetch_open_orders(sym)
        if ords:
            parts = []
            for o in ords:
                parts.append(f'{o["side"]} {o["amount"]}@{o["price"]}')
            print(f'{coin:6s} 挂: {", ".join(parts)}')
    except:
        pass
