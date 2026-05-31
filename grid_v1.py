"""
网格策略 v1 — 每分钟双开 + tpsl止盈止损 + 分钟结束撤入场单不动触发单
"""
import ccxt, json, time, hashlib, hmac, requests
from datetime import datetime

# ====== 配置 ======
COIN = 'H'
SYM = 'H/USDT:USDT'
GRID_PCT = 0.5   # 网格间距 %
SL_PCT = 1.0      # 止损 %
FEE = 0.0005      # 手续费
AMT = 1           # 每单张数(测试)
MAX_POS = 4       # 最大方向数

# ====== 加载密钥 ======
keys = json.load(open('/home/admin/live_bollinger/gate_keys.json'))
EX = ccxt.gateio({
    'apiKey': keys['apiKey'],
    'secret': keys['secret'],
    'options': {'defaultType': 'swap'},
})
API_KEY = keys['apiKey']
API_SECRET = keys['secret']
API_SECRET = keys['secret']


def price_trigger(trigger_price, rule, size):
    """创建价格触发单（止盈止损用）"""
    body = json.dumps({
        'trigger': {'price': f'{trigger_price:.5f}', 'rule': rule, 'expiration': 0},
        'initial': {'contract': f'{COIN}_USDT', 'size': int(abs(size)),
                    'price': '0', 'tif': 'ioc', 'reduce_only': True},
    })
    path = '/api/v4/futures/usdt/price_orders'
    host = 'https://api.gateio.ws'
    ts = str(int(time.time()))
    payload_hash = hashlib.sha512(body.encode()).hexdigest()
    sign_str = f'POST\n{path}\n\n{payload_hash}\n{ts}'
    sig = hmac.new(API_SECRET.encode(), sign_str.encode(), hashlib.sha512).hexdigest()
    resp = requests.post(host + path, data=body,
                         headers={'KEY': API_KEY, 'SIGN': sig, 'Timestamp': ts,
                                  'Content-Type': 'application/json'}, timeout=10)
    return resp.status_code in (200, 201)


def get_triggers():
    """获取当前开放的触发单"""
    resp = EX.privateFuturesGetSettlePriceOrders(
        {'settle': 'usdt', 'contract': f'{COIN}_USDT', 'status': 'open'})
    return [o for o in resp if isinstance(o, dict)]


def cancel_trigger(oid):
    """取消单个触发单"""
    try:
        EX.privateFuturesDeleteSettlePriceOrdersOrderId(
            {'settle': 'usdt', 'order_id': oid})
    except:
        pass


def ensure_triggers(side, entry, amt):
    """确保仓位有止盈止损触发单"""
    if side == 'long':
        tp_p = entry * (1 + GRID_PCT / 100)
        sl_p = entry * (1 - SL_PCT / 100)
        tp_rule, sl_rule = 1, 2
    else:
        tp_p = entry * (1 - GRID_PCT / 100)
        sl_p = entry * (1 + SL_PCT / 100)
        tp_rule, sl_rule = 2, 1

    # 取消旧触发单
    for t in get_triggers():
        t_price = float(t['trigger']['price'])
        # 判断属于哪个方向：long的触发单是sell(rule=1 tp, rule=2 sl), short是buy
        is_mine = False
        if side == 'long' and t['trigger']['rule'] in (1, 2):
            if abs(t_price - tp_p) < 0.01 or abs(t_price - sl_p) < 0.01:
                is_mine = True
        elif side == 'short' and t['trigger']['rule'] in (1, 2):
            if abs(t_price - tp_p) < 0.01 or abs(t_price - sl_p) < 0.01:
                is_mine = True
        if is_mine:
            cancel_trigger(t['id'])

    # 创建新触发单
    time.sleep(0.1)
    r1 = price_trigger(tp_p, tp_rule, amt)
    time.sleep(0.1)
    r2 = price_trigger(sl_p, sl_rule, amt)
    if r1 and r2:
        print(f'  TP/SL {side} tp={tp_p:.5f} sl={sl_p:.5f}')
    return r1 and r2


def cancel_entry_orders():
    """撤销所有未成交的入场限价单（不动触发单）"""
    for o in EX.fetch_open_orders(SYM):
        info = o.get('info', {})
        # 只撤普通入场单，不撤有tpsl的
        EX.cancel_order(o['id'], SYM)


def get_position(side):
    """获取(long/short)仓位信息，返回 (size, entry_price) 或 (0, 0)"""
    for p in EX.fetch_positions():
        if p['symbol'] == SYM:
            if side == 'long' and p['side'] == 'long':
                return float(p.get('contracts', 0) or 0), float(p.get('entryPrice', 0) or 0)
            elif side == 'short' and p['side'] == 'short':
                return abs(float(p.get('contracts', 0) or 0)), float(p.get('entryPrice', 0) or 0)
    return 0, 0


# ====== 主循环 ======
print(f'网格v1 启动 {COIN} GRID={GRID_PCT}% SL={SL_PCT}%')
last_entry_ids = {'long': None, 'short': None}

while True:
    now = datetime.now()
    sec = now.second
    if sec > 55:  # 快结束，等下一分钟
        time.sleep(65 - sec)
        continue

    minute_start = now.replace(second=0, microsecond=0)
    price = EX.fetch_ticker(SYM)['last']
    print(f'\n[{now:%H:%M:%S}] 现价={price:.5f}')

    # 查当前持仓
    long_sz, long_entry = get_position('long')
    short_sz, short_entry = get_position('short')
    print(f'  持仓: 多{long_sz}@{long_entry:.5f}  空{short_sz}@{short_entry:.5f}')

    # 下单：多单 + 空单
    long_price = round(price * (1 - GRID_PCT / 100), 5)
    short_price = round(price * (1 + GRID_PCT / 100), 5)

    try:
        lo = EX.create_order(SYM, 'limit', 'buy', AMT, long_price, {
            'tpsl_tp_trigger_price': str(round(long_price * 1.005, 5)),
            'tpsl_sl_trigger_price': str(round(long_price * 0.99, 5)),
        })
        last_entry_ids['long'] = lo['id']
        print(f'  多单: {AMT}@{long_price}')
    except Exception as e:
        print(f'  多单失败: {e}')

    time.sleep(0.2)
    try:
        so = EX.create_order(SYM, 'limit', 'sell', AMT, short_price, {
            'tpsl_tp_trigger_price': str(round(short_price * 0.995, 5)),
            'tpsl_sl_trigger_price': str(round(short_price * 1.01, 5)),
        })
        last_entry_ids['short'] = so['id']
        print(f'  空单: {AMT}@{short_price}')
    except Exception as e:
        print(f'  空单失败: {e}')

    # 等本分钟结束
    sec = datetime.now().second
    wait = 60 - sec
    if wait > 0:
        time.sleep(wait + 1)

    # 撤入场单
    print(f'[{datetime.now():%H:%M:%S}] 撤入场单...')
    cancel_entry_orders()

    # 检查成交：有仓位但没触发单？→ 手动补
    for side in ('long', 'short'):
        sz, entry = get_position(side)
        if sz > 0:
            triggers = get_triggers()
            has_tp = any(
                t['trigger']['rule'] == (1 if side == 'long' else 2)
                for t in triggers if isinstance(t, dict))
            if not has_tp:
                print(f'  [{side}] 补TP/SL...')
                ensure_triggers(side, entry, sz)

    print(f'[{datetime.now():%H:%M:%S}] 等待下一分钟...')
