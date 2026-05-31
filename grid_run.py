"""
网格策略 通用版 — 币种参数化
用法: python3 grid_run.py COIN
"""
import ccxt, json, time, sys, urllib.request
from datetime import datetime

COIN = sys.argv[1]
SYM = f'{COIN}/USDT:USDT'
GRID = 0.5  # 挂单间距
TP_PCT = 0.7  # 止盈
SL_PCT = 1.0  # 止损
VAL = 100  # 每仓目标价值 USD
MAX_POS = 4

keys = json.load(open('/home/admin/live_bollinger/gate_keys.json'))
EX = ccxt.gateio({'apiKey': keys['apiKey'], 'secret': keys['secret'], 'options': {'defaultType': 'swap'}})

# 获取 quanto_multiplier + min_amount (只用合约API，不用fetch_markets省内存)
try:
    url = f'https://api.gateio.ws/api/v4/futures/usdt/contracts/{COIN}_USDT'
    data = json.loads(urllib.request.urlopen(url).read())
    QM = float(data['quanto_multiplier'])
    try:
        MIN_AMT = float(data['order_size_min'])
    except:
        MIN_AMT = 1.0
    # 从 order_size_min 推导小数位数
    if MIN_AMT < 1:
        AMT_PREC = len(str(MIN_AMT).split('.')[-1])
    else:
        AMT_PREC = 0
except:
    QM = 1.0
    MIN_AMT = 1.0
    AMT_PREC = 0

print(f'{COIN} QM={QM} min={MIN_AMT} prec={AMT_PREC} GRID={GRID}% TP={TP_PCT}%')


def count_positions():
    r = EX.privateFuturesGetSettlePositions({'settle': 'usdt'})
    n = 0
    for p in r:
        if p.get('contract') == f'{COIN}_USDT' and float(p.get('size', 0)) != 0:
            n += 1
    return n


def calc_amt(price):
    raw = VAL / (QM * price)
    # AMT_PREC 是精度(如0.01=2位), 转为 round ndigits
    ndigits = len(str(AMT_PREC).split('.')[-1]) if 0 < AMT_PREC < 1 else 0
    amt = round(raw, ndigits)
    return max(MIN_AMT, amt)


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
    amt = calc_amt(price)
    print(f'[{now:%H:%M:%S}] {COIN} p={price:.5f} amt={amt} pos={used}/{MAX_POS}')

    if used < MAX_POS:
        long_p = round(price * (1 - GRID / 100), 5)
        short_p = round(price * (1 + GRID / 100), 5)

        for label, side, ep in [
            ('多', 'buy', long_p),
            ('空', 'sell', short_p),
        ]:
            tp = str(round(ep * (1 + TP_PCT / 100), 5) if side == 'buy' else round(ep * (1 - TP_PCT / 100), 5))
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
