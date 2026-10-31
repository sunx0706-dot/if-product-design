"""按用量计费：每次调用模型都按实际 token 扣余额；余额不够时自动充值（如果打开了），到了月上限就停下来。"""
import math


class OutOfBalance(Exception):
    pass


def cost_fen(settings, usage):
    """把一次调用的 token 用量换算成人民币「分」（向上取整，至少 1 分）。"""
    if getattr(usage, 'provider', None) == 'qwen':
        return _qwen_fen(settings, usage)
    # 缓存写：留 1 小时的按输入价 × 2 算（人设那段），留 5 分钟的 × 1.25；分不清时按 × 2 算
    cc = getattr(usage, 'cache_creation', None)
    w1h = (getattr(cc, 'ephemeral_1h_input_tokens', None) if cc else None)
    w5m = (getattr(cc, 'ephemeral_5m_input_tokens', None) if cc else None)
    if w1h is None and w5m is None:
        w1h, w5m = (getattr(usage, 'cache_creation_input_tokens', 0) or 0), 0
    tokens_in = (getattr(usage, 'input_tokens', 0) or 0) + (w1h or 0) * 2 + (w5m or 0) * 1.25
    tokens_out = getattr(usage, 'output_tokens', 0) or 0
    reads = getattr(usage, 'cache_read_input_tokens', 0) or 0
    usd = tokens_in / 1e6 * settings.price_in_per_mtok + reads / 1e6 * settings.price_cache_read_per_mtok \
        + tokens_out / 1e6 * settings.price_out_per_mtok
    return max(1, math.ceil(usd * settings.usd_to_cny * settings.markup * 100))


def _qwen_fen(settings, usage):
    """千问按人民币算：输入长度 ≤ 32K 一个价，超过贵一档；缓存命中按命中价"""
    fresh = getattr(usage, 'input_tokens', 0) or 0
    cached = getattr(usage, 'cache_read_input_tokens', 0) or 0
    out = getattr(usage, 'output_tokens', 0) or 0
    long = fresh + cached > 32_000
    pin = settings.qwen_price_in_32k if long else settings.qwen_price_in
    pout = settings.qwen_price_out_32k if long else settings.qwen_price_out
    pcached = pin * settings.qwen_price_cached / settings.qwen_price_in
    cny = fresh / 1e6 * pin + cached / 1e6 * pcached + out / 1e6 * pout
    return max(1, math.ceil(cny * settings.markup * 100))


def ensure_can_spend(store, uid, charge=None):
    """开始一轮对话前检查：到月上限就拒绝；余额不足且开了自动充值就先充。"""
    u = store.user(uid)
    if store.month_spent_fen(uid) >= u['monthly_cap_fen']:
        raise OutOfBalance('这个月的用量已经到你设的上限了，要继续的话在 App 里调高上限。')
    if u['balance_fen'] < u['auto_topup_below_fen'] and u['auto_topup']:
        amount = u['auto_topup_amount_fen']
        ok = (charge or (lambda uid, fen: True))(uid, amount)   # 真实接入时调用支付服务商
        if ok:
            store.add_ledger(uid, 'topup', amount, '自动充值')
            u = store.user(uid)
    if u['balance_fen'] <= 0:
        raise OutOfBalance('余额用完了，充值后我就能接着帮你。')


def charge_usage(store, settings, uid, usage, note=''):
    fen = cost_fen(settings, usage)
    store.add_ledger(uid, 'usage', -fen, note)
    return fen
