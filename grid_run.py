"""
网格策略 通用版 — 币种参数化
用法: python3 grid_run.py COIN
"""
import ccxt, json, time, sys, urllib.request
from datetime import datetime

COIN = sys.argv[1]
SYM = f'{COIN}/USDT:USDT'
GRID = 0.7
SL_PCT = 1.0
VAL = 100  # 每仓目标价值 USD
MAX_POS = 4

keys = json.load(open('/home/admin/live_bollinger/gate_keys.json'))
EX = ccxt.gateio({'apiKey': keys['apiKey'], 'secret': keys['secret'], 'options': {'defaultType': 'swap'}})

# 获取 quanto_multiplier
try:
    url = f'https://api.gateio.ws/api/v4/futures/usdt/contracts/{COIN}_USDT'
    data = json.loads(urllib.request.urlopen(url).read())
    QM = float(data['quanto_multiplier'])
except:
    QM = 1.0
print(f'{COIN} QM={QM} GRID={GRID}% SL={SL_PCT}% VAL=${VAL}')


def count_positions():
    r = EX.privateFuturesGetSettlePositions({'settle': 'usdt'})
    n = 0
    for p in r:
        if p.get('contract') == f'{COIN}_USDT' and float(p.get('size', 0)) != 0:
            n += 1
    return n


# 随机错峰启动
import random
delay = random.randint(1, 8)
print(f'(delay={delay}s)')
time.sleep(delay)

while True:
    now = datetime.now()
    sec = now.second
    if sec > 55:
        time.sleep(65 - sec)
        continue

    # 撤旧入场单
    try:
        for o in EX.fetch_open_orders(SYM):
            EX.cancel_order(o['id'], SYM)
            time.sleep(0.1)
    except:
        pass

    try:
        price = EX.fetch_ticker(SYM)['last']
    except Exception as e:
        print(f'[{now:%H:%M:%S}] ticker FAIL: {e}')
        time.sleep(5)
        continue

    used = count_positions()
    amt = max(1, round(VAL / (QM * price)))
    print(f'[{now:%H:%M:%S}] {COIN} p={price:.5f} amt={amt} pos={used}/{MAX_POS}')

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
                EX.create_order(SYM, 'limit', side, amt, ep, {
                    'tpsl_tp_trigger_price': tp,
                    'tpsl_sl_trigger_price': sl,
                    'text': 't-grid',
                })
                print(f'  {label}: {amt}@{ep} tp={tp} sl={sl}')
            except Exception as e:
                print(f'  {label} FAIL: {e}')
            time.sleep(0.2)

    wait = 60 - datetime.now().second
    if wait > 0:
        time.sleep(wait + 1 + hash(COIN) % 5)
