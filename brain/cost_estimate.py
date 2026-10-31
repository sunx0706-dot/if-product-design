"""每家每天的模型费用估算（美元 → 人民币，含 1.2 倍服务费）：python3 cost_estimate.py

这些数是估的（每句话的长短、用不用工具、思考多少都是按经验填的），上线后用 python -m eve.report 看真实的数换掉。
"""
PRICES = {  # 每百万 token：输入、输出、缓存读；缓存写 = 输入 × 1.25（5 分钟）或 × 2（1 小时）
    'Opus 5.5':   (4.00, 20.00, 0.20),
    'Sonnet 5.5': (2.00, 10.00, 0.20),
    'Haiku 5.5':  (0.10, 0.50, 0.01),
}
PREFIX = 5200        # 工具说明 + 人设（可缓存）
DYNAMIC = 350        # 时间、记忆、等你确认（每次都变）
HISTORY = 1500       # 这一段对话之前说过的话（平均）
OUT = 80 + 200       # 回答 ≈ 80 token + 思考（effort=low）≈ 200
CALLS_PER_TURN = 1.4 # 有的话要用工具，要调两次模型
USD = 7.2 * 1.2

def day(model, turns, bursts, cache_history=False, ttl='5m'):
    pin, pout, pread = PRICES[model]
    pwrite = pin * (2.0 if ttl == '1h' else 1.25)
    calls = turns * CALLS_PER_TURN
    misses = bursts if ttl == '5m' else max(1, bursts // 3)       # 每「一阵」说话的第一句缓存没了；1 小时缓存少很多
    hits = calls - misses
    hist_in = HISTORY * (pread if cache_history else pin)
    per_hit = (PREFIX * pread + DYNAMIC * pin + hist_in + OUT * pout) / 1e6
    per_miss = (PREFIX * pwrite + DYNAMIC * pin + HISTORY * pin + OUT * pout) / 1e6
    return (hits * per_hit + misses * per_miss) * USD

uses = [('少用（每天 10 句，4 阵）', 10, 4), ('一般（每天 30 句，10 阵）', 30, 10), ('多用（每天 80 句，20 阵）', 80, 20)]
for label, kw in [('改之前：只缓存人设、留 5 分钟', {}), ('加上：对话历史也缓存', {'cache_history': True}), ('现在的做法：再加上人设缓存留 1 小时', {'cache_history': True, 'ttl': '1h'})]:
    print(f'\n## {label}（元 / 天，括号里是 / 月）')
    for m in PRICES:
        print(f'  {m:11s}', '  '.join(f'{u[0][:2]} ¥{day(m, u[1], u[2], **kw):.2f}（¥{day(m, u[1], u[2], **kw) * 30:.0f}）' for u in uses))
