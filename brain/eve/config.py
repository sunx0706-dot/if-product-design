"""所有可调的设置，都能用环境变量覆盖。"""
import os
from dataclasses import dataclass, field


def _env(name, default):
    return type(default)(os.environ.get(name, default))


@dataclass
class Settings:
    db_path: str = field(default_factory=lambda: _env('EVE_DB', 'eve.db'))
    model: str = field(default_factory=lambda: _env('EVE_MODEL', 'claude-opus-5-5'))
    # 语音对话要快：默认低思考强度；复杂任务可以调高
    effort: str = field(default_factory=lambda: _env('EVE_EFFORT', 'low'))
    max_tokens: int = field(default_factory=lambda: _env('EVE_MAX_TOKENS', 16000))
    max_tool_rounds: int = field(default_factory=lambda: _env('EVE_MAX_TOOL_ROUNDS', 8))
    # 一段对话超过这么久没说话、或者消息太多，就开新的一段（长期的事靠「记忆」接上）
    session_idle_minutes: int = field(default_factory=lambda: _env('EVE_SESSION_IDLE_MINUTES', 30))
    session_max_messages: int = field(default_factory=lambda: _env('EVE_SESSION_MAX_MESSAGES', 60))
    # 计费：模型每百万 token 的美元价格 → 人民币「分」。markup 是平台服务费倍率
    price_in_per_mtok: float = field(default_factory=lambda: _env('EVE_PRICE_IN', 4.0))
    price_out_per_mtok: float = field(default_factory=lambda: _env('EVE_PRICE_OUT', 20.0))
    price_cache_read_per_mtok: float = field(default_factory=lambda: _env('EVE_PRICE_CACHE_READ', 0.20))   # Opus 5.5：缓存读 $0.20 / 百万
    usd_to_cny: float = field(default_factory=lambda: _env('EVE_USD_TO_CNY', 7.2))
    markup: float = field(default_factory=lambda: _env('EVE_MARKUP', 1.2))
    # 用户在哪：cn = 中国（用千问 Max），intl = 海外（用 Claude Opus 5.5）。新用户默认哪个
    default_region: str = field(default_factory=lambda: _env('EVE_DEFAULT_REGION', 'cn'))
    # 千问（qwen.py）：阿里云百炼，北京。价钱是元 / 百万 token，按输入长度分档（≤32K 一档，32K–128K 一档）
    qwen_model: str = field(default_factory=lambda: _env('EVE_QWEN_MODEL', 'qwen3-max'))
    qwen_base_url: str = field(default_factory=lambda: _env('EVE_QWEN_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1'))
    qwen_price_in: float = field(default_factory=lambda: _env('EVE_QWEN_PRICE_IN', 2.5))
    qwen_price_out: float = field(default_factory=lambda: _env('EVE_QWEN_PRICE_OUT', 10.0))
    qwen_price_cached: float = field(default_factory=lambda: _env('EVE_QWEN_PRICE_CACHED', 0.5))
    qwen_price_in_32k: float = field(default_factory=lambda: _env('EVE_QWEN_PRICE_IN_32K', 4.0))
    qwen_price_out_32k: float = field(default_factory=lambda: _env('EVE_QWEN_PRICE_OUT_32K', 16.0))
    # 新用户默认规则（App 里能改）。月上限按地区：中国千问 Max 一般用法约 ¥9 / 月，海外 Opus 5.5 约 ¥127 / 月
    default_monthly_cap_fen: int = field(default_factory=lambda: _env('EVE_MONTHLY_CAP_FEN', 8000))
    default_monthly_cap_fen_intl: int = field(default_factory=lambda: _env('EVE_MONTHLY_CAP_FEN_INTL', 20000))
    default_auto_topup_below_fen: int = field(default_factory=lambda: _env('EVE_AUTO_TOPUP_BELOW_FEN', 1000))
    default_auto_topup_amount_fen: int = field(default_factory=lambda: _env('EVE_AUTO_TOPUP_AMOUNT_FEN', 3000))
    timezone: str = field(default_factory=lambda: _env('EVE_TZ', 'Asia/Shanghai'))
    # 备份：设了文件夹就每天把数据库拷一份过去（只留最近 14 份）。最好是另一块盘或网盘挂载的文件夹
    backup_dir: str = field(default_factory=lambda: _env('EVE_BACKUP_DIR', ''))
    backup_hours: float = field(default_factory=lambda: _env('EVE_BACKUP_HOURS', 24.0))
    reminders: bool = field(default_factory=lambda: _env('EVE_REMINDERS', '1') not in ('0', 'false', 'no'))   # 出门提醒的后台检查（每 5 分钟）
    # 防刷：同一把钥匙（或同一个地址）每分钟最多这么多次请求；配对、认人之外的接口都算
    rate_per_min: int = field(default_factory=lambda: _env('EVE_RATE_PER_MIN', 240))
    # 声纹（voiceprint.py）：3D-Speaker 中文声纹模型文件；相似度到这个数才算认出来（越高越严，认错的少、认不出的多）
    voiceprint_model: str = field(default_factory=lambda: _env('EVE_VOICEPRINT_MODEL', ''))
    voiceprint_threshold: float = field(default_factory=lambda: _env('EVE_VOICEPRINT_THRESHOLD', 0.65))
    # 放歌的曲库（见 music.py）：本地文件夹，和 / 或自己架的 Navidrome / Subsonic
    music_dir: str = field(default_factory=lambda: _env('EVE_MUSIC_DIR', ''))
    subsonic_url: str = field(default_factory=lambda: _env('EVE_SUBSONIC_URL', ''))
    subsonic_user: str = field(default_factory=lambda: _env('EVE_SUBSONIC_USER', ''))
    subsonic_password: str = field(default_factory=lambda: _env('EVE_SUBSONIC_PASSWORD', ''))
    # 步行导航、地点提醒用的地图（高德 Web 服务的 key）
    amap_key: str = field(default_factory=lambda: _env('EVE_AMAP_KEY', ''))
    # 紧急求助时服务器直接发短信（sms.py）：aliyun（中国大陆，要先审核签名和模板）或 twilio（海外）；不配就只靠主人的手机发
    sms_provider: str = field(default_factory=lambda: _env('EVE_SMS_PROVIDER', ''))
    aliyun_ak_id: str = field(default_factory=lambda: _env('EVE_ALIYUN_AK_ID', ''))
    aliyun_ak_secret: str = field(default_factory=lambda: _env('EVE_ALIYUN_AK_SECRET', ''))
    aliyun_sms_sign: str = field(default_factory=lambda: _env('EVE_ALIYUN_SMS_SIGN', ''))
    aliyun_sms_tpl_sos: str = field(default_factory=lambda: _env('EVE_ALIYUN_SMS_TPL_SOS', ''))
    aliyun_sms_tpl_cancel: str = field(default_factory=lambda: _env('EVE_ALIYUN_SMS_TPL_CANCEL', ''))
    twilio_sid: str = field(default_factory=lambda: _env('EVE_TWILIO_SID', ''))
    twilio_token: str = field(default_factory=lambda: _env('EVE_TWILIO_TOKEN', ''))
    twilio_from: str = field(default_factory=lambda: _env('EVE_TWILIO_FROM', ''))
