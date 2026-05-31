"""第一分钟流程测试: 挂单→等→撤入场单不动触发单"""
import ccxt, json, time, hashlib, hmac, requests
from datetime import datetime

GRID_PCT = 0.5
SL_PCT = 1.0

keys = json.load(open('/home/admin/live_bollinger/gate_keys.json'))
ex = ccxt.gateio({
    'apiKey': keys['apiKey'],
    'secret': keys['secret'],
    'options': {'defaultType': 'swap'},
})

coin = 'H'
sym = 'H/USDT:USDT'

# ====== 1. 取现价 ======
ticker = ex.fetch_ticker(sym)
price = ticker['last']
print(f'[{datetime.now():%H:%M:%S}] 现价: {price:.5f}')

# ====== 2. 下单 ======
# 多: buy limit @ price*0.995, tp=price*0.995*1.005, sl=price*0.995*0.99
long_entry = round(price * (1 - GRID_PCT/100), 5)
long_tp    = round(long_entry * (1 + GRID_PCT/100), 5)
long_sl    = round(long_entry * (1 - SL_PCT/100), 5)

# 空: sell limit @ price*1.005, tp=price*1.005*0.995, sl=price*1.005*1.01
short_entry = round(price * (1 + GRID_PCT/100), 5)
short_tp    = round(short_entry * (1 - GRID_PCT/100), 5)
short_sl    = round(short_entry * (1 + SL_PCT/100), 5)

print(f'多: entry={long_entry} tp={long_tp} sl={long_sl}')
print(f'空: entry={short_entry} tp={short_tp} sl={short_sl}')

# 下单带 tpsl
try:
    lo = ex.create_order(sym, 'limit', 'buy', 1, long_entry, {
        'tpsl_tp_trigger_price': str(long_tp),
        'tpsl_sl_trigger_price': str(long_sl),
    })
    long_id = lo['id']
    print(f'多单: id={long_id} status={lo["status"]}')
except Exception as e:
    print(f'多单失败: {e}')
    long_id = None

time.sleep(0.3)

try:
    so = ex.create_order(sym, 'limit', 'sell', 1, short_entry, {
        'tpsl_tp_trigger_price': str(short_tp),
        'tpsl_sl_trigger_price': str(short_sl),
    })
    short_id = so['id']
    print(f'空单: id={short_id} status={so["status"]}')
except Exception as e:
    print(f'空单失败: {e}')
    short_id = None

# ====== 3. 等本分钟结束 ======
now = datetime.now()
secs_left = 60 - now.second
print(f'等待 {secs_left}s 到本分钟结束...')
time.sleep(secs_left + 1)

# ====== 4. 撤掉未成交入场单 ======
print(f'\n[{datetime.now():%H:%M:%S}] 分钟结束，撤入场单...')

for label, oid in [('多', long_id), ('空', short_id)]:
    if oid:
        try:
            ex.cancel_order(oid, sym)
            print(f'  撤{label}: ok')
        except Exception as e:
            print(f'  撤{label}: {e}')

# ====== 5. 验证：挂单=0，触发单保留 ======
print()
print('=== 验证 ===')

open_orders = ex.fetch_open_orders(sym)
print(f'普通挂单: {len(open_orders)}个')
for o in open_orders:
    print(f'  {o["side"]} {o["amount"]} @{o["price"]}')

# 查触发单 — 用原生 API
resp = ex.privateFuturesGetSettlePriceOrders({'settle': 'usdt', 'contract': f'{coin}_USDT', 'status': 'open'})
trigger_count = sum(1 for o in resp if isinstance(o, dict))
print(f'触发单: {trigger_count}个')
for o in resp:
    if isinstance(o, dict):
        t = o.get('trigger', {})
        print(f'  type={o.get("order_type","-")} trig={t.get("price")} rule={t.get("rule")}')

# 仓位
positions = ex.fetch_positions()
has_pos = False
for p in positions:
    sz = float(p.get('contracts', 0) or 0)
    if sz != 0:
        has_pos = True
        print(f'仓位: {p["symbol"]} {p["side"]} size={sz} entry={p.get("entryPrice")}')
if not has_pos:
    print('仓位: 无')

print('\n=== 结论 ===')
print(f'入场单: {"全撤✓" if len(open_orders)==0 else "有残留✗"}')
print(f'触发单: {"保留✓" if trigger_count>0 else "被误删✗" if len(open_orders)==0 and trigger_count==0 else "无触发单(未成交)"}')
