"""
网格策略 H 实盘 v3 — 极简版
下单自带 tpsl，不手动管触发单
"""
import ccxt, json, time
from datetime import datetime

COIN = 'H'
SYM = 'H/USDT:USDT'
GRID = 0.7
SL_PCT = 1.0
AMT = 26
MAX_POS = 4

keys = json.load(open('/home/admin/live_bollinger/gate_keys.json'))
EX = ccxt.gateio({'apiKey': keys['apiKey'], 'secret': keys['secret'], 'options': {'defaultType': 'swap'}})


def count_positions():
    r = EX.privateFuturesGetSettlePositions({'settle': 'usdt'})
    n = 0
    for p in r:
        if p.get('contract') == f'{COIN}_USDT' and float(p.get('size', 0)) != 0:
            n += 1
    return n


print(f'H v3 GRID={GRID}% SL={SL_PCT}%')

while True:
    now = datetime.now()
    sec = now.second
    if sec > 55:
        time.sleep(65 - sec)
        continue

    # 撤旧入场单
    for o in EX.fetch_open_orders(SYM):
        EX.cancel_order(o['id'], SYM)
        time.sleep(0.1)

    price = EX.fetch_ticker(SYM)['last']
    used = count_positions()
    print(f'\n[{now:%H:%M:%S}] p={price:.5f} pos={used}/{MAX_POS}')

    if used < MAX_POS:
        long_p = round(price * (1 - GRID / 100), 5)
        short_p = round(price * (1 + GRID / 100), 5)

        for label, side, ep in [
            ('多', 'buy', long_p),
            ('空', 'sell', short_p),
        ]:
            tp = str(round(ep * (1 + GRID / 100), 5) if side == 'buy' else round(ep * (1 - GRID / 100), 5))
            sl = str(round(ep * (1 - SL_PCT / 100), 5) if side == 'buy' else round(ep * (1 + SL_PCT / 100), 5))
            try:
                EX.create_order(SYM, 'limit', side, AMT, ep, {
                    'tpsl_tp_trigger_price': tp,
                    'tpsl_sl_trigger_price': sl,
                    'text': 't-grid',
                })
                print(f'  {label}: {AMT}@{ep} tp={tp} sl={sl}')
            except Exception as e:
                print(f'  {label} FAIL: {e}')
            time.sleep(0.15)

    wait = 60 - datetime.now().second
    if wait > 0:
        time.sleep(wait + 1)
