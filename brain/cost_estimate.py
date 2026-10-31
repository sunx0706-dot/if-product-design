"""每家每天的模型费用估算：python3 cost_estimate.py（中国千问、海外 Claude，元 / 月，含 1.2 倍服务费）

按经验估的（每句话多长、用不用工具、思考多少），上线后用 python -m eve.report 看真实的数换掉。千问价钱是百炼北京、≤32K 输入那一档。
"""
FEE = 1.2
# 名字: (输入, 输出, 缓存命中, 缓存写倍率, 每次输出 token, 币种)
M = {
  '千问 Flash（qwen-flash）':        (0.15, 1.5, 0.03, 1.0, 80, 'cny'),
  '千问 Plus（qwen-plus，不思考）':  (0.8, 2.0, 0.16, 1.0, 80, 'cny'),
  '千问 Max（qwen3-max）':           (2.5, 10.0, 0.5, 1.0, 80, 'cny'),
  'Claude Haiku 5.5':               (0.10, 0.50, 0.01, 2.0, 280, 'usd'),
  'Claude Sonnet 5.5':              (2.00, 10.00, 0.20, 2.0, 280, 'usd'),
  'Claude Opus 5.5':                (4.00, 20.00, 0.20, 2.0, 280, 'usd'),
}
PREFIX, DYN, HIST, CALLS = 5200, 350, 1500, 1.4
def month(name, turns, bursts):
    pin, pout, pread, wmul, out, cur = M[name]
    k = 7.2 if cur == 'usd' else 1.0
    calls = turns * CALLS
    misses = max(1, bursts // 3)
    hit = PREFIX * pread + DYN * pin + HIST * pread + out * pout
    miss = PREFIX * pin * wmul + DYN * pin + HIST * pin + out * pout
    return ((calls - misses) * hit + misses * miss) / 1e6 * k * FEE * 30
for n in M:
    print(f'{n:28s}', '  '.join(f'¥{month(n, t, b):6.1f}' for t, b in [(10, 4), (30, 10), (80, 20)]))
