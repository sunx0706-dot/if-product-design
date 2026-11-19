"""伊芙大脑的网络接口。设备、手机 App、小智服务端都通过它说话。

启动：uvicorn eve.server:create_app --factory --host 0.0.0.0 --port 8000
如果设置了环境变量 EVE_TOKEN，所有请求都要带 `Authorization: Bearer <EVE_TOKEN>`。
"""
import asyncio
import json
import logging
import os
import time
import traceback

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from . import faces as _faces
from . import integrations as integ
from . import companion, diary, music, outdoor, sms, voiceprint
from . import tools
from .agent import Agent, split_face
from .config import Settings
from .store import Store


class Pair(BaseModel):
    code: str
    name: str = '手机'


class NewUser(BaseModel):
    name: str
    region: str | None = None        # cn = 中国（千问 Max），intl = 海外（Claude Opus 5.5）；不填按 EVE_DEFAULT_REGION


class ChatIn(BaseModel):
    text: str
    role: str = tools.OWNER
    speaker: str | None = None


class ConfirmIn(BaseModel):
    method: str          # fingerprint / face_id / voice


class InboxIn(BaseModel):
    app: str            # 微信 / 短信
    sender: str
    text: str
    at: float | None = None


class PhoneResultIn(BaseModel):
    ok: bool
    route: str | None = None     # 用哪条路发的：siri（iPhone）/ oem_assistant（安卓手机自带语音助手）……
    error: str | None = None


class TopupIn(BaseModel):
    amount_fen: int


class Rules(BaseModel):
    monthly_cap_fen: int | None = None
    auto_topup: bool | None = None
    auto_topup_below_fen: int | None = None
    auto_topup_amount_fen: int | None = None


log = logging.getLogger('eve')
if os.environ.get('EVE_LOG_FILE'):            # 写进文件（满 5 MB 换一个，留 5 个）；不设就打在屏幕上
    from logging.handlers import RotatingFileHandler
    _h = RotatingFileHandler(os.environ['EVE_LOG_FILE'], maxBytes=5_000_000, backupCount=5, encoding='utf-8')
    _h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    log.addHandler(_h)
    log.setLevel(logging.INFO)


class RateLimiter:
    """每把钥匙一分钟最多 n 次（滑动窗口）。防的是钥匙泄露后被人刷、或者设备程序出错一直发"""

    def __init__(self, per_min):
        self.n, self.hits = per_min, {}

    def allow(self, who, now=None):
        now = now or time.time()
        q = [t for t in self.hits.get(who, []) if now - t < 60]
        if len(q) >= self.n:
            self.hits[who] = q
            return False
        q.append(now)
        self.hits[who] = q
        if len(self.hits) > 10000:                       # 别让记录无限长
            self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < 60}
        return True


def start_backups(store, folder, hours):
    import threading

    def loop():
        while True:
            try:
                store.backup(folder)
            except Exception as e:                       # 备份失败不能把大脑拖垮：记下来，下次再试
                store.log_error('backup', e)
                log.warning('备份失败：%s', e)
            time.sleep(hours * 3600)
    threading.Thread(target=loop, daemon=True, name='eve-backup').start()


def create_app(settings=None, llm=None, store=None, voice_embedder=None, llm_cn=None):
    settings = settings or Settings()
    store = store or Store(settings.db_path)
    if llm is None:
        from .llm import ClaudeLLM
        llm = ClaudeLLM(settings)
    if llm_cn is None and os.environ.get('DASHSCOPE_API_KEY'):
        from .qwen import QwenLLM
        llm_cn = QwenLLM(settings)                   # 中国的用户用千问 Max（见 qwen.py）
    agent = Agent(store, settings, llm, llm_cn)
    if voice_embedder is None and settings.voiceprint_model and os.path.exists(settings.voiceprint_model):
        voice_embedder = voiceprint.SherpaEmbedder(settings.voiceprint_model)
    voices = voiceprint.Voiceprints(store, voice_embedder, settings.voiceprint_threshold)
    if not music.SOURCES:
        music.configure(settings)
    if not outdoor.MAP['provider']:
        outdoor.configure(settings)
    if not sms.available():
        sms.configure(settings)
    app = FastAPI(title='伊芙大脑')
    limiter = RateLimiter(settings.rate_per_min)

    @app.middleware('http')
    async def rate_limit(request: Request, call_next):
        who = request.headers.get('authorization') or (request.client.host if request.client else '-')
        if not limiter.allow(who):
            return JSONResponse({'detail': '请求太频繁了，等一会儿再试'}, status_code=429)
        try:
            resp = await call_next(request)
        except Exception as e:
            # 没料到的错：记下来（「每日小结」里能看到），给对方一句人话，大脑接着跑
            parts = request.url.path.split('/')
            uid = parts[3] if len(parts) > 3 and parts[2] in ('users', 'u') else None
            store.log_error(request.url.path, f'{type(e).__name__}: {e}', traceback.format_exc(), uid)
            store.count('5xx')
            log.exception('出错：%s', request.url.path)
            return JSONResponse({'detail': '大脑出错了，已经记下来'}, status_code=500)
        store.count('requests')
        if resp.status_code >= 500:
            store.count('5xx')
        return resp

    if settings.backup_dir:
        start_backups(store, settings.backup_dir, settings.backup_hours)
    if settings.reminders and not settings.db_path.endswith(':memory:'):
        companion.start_reminders(store)
    # 手机 App 的网页预览（npx expo start --web）在别的地址上：EVE_CORS_ORIGINS=http://localhost:8081 才放行；手机上的 App 不需要
    if os.environ.get('EVE_CORS_ORIGINS'):
        from fastapi.middleware.cors import CORSMiddleware
        app.add_middleware(CORSMiddleware, allow_origins=os.environ['EVE_CORS_ORIGINS'].split(','),
                           allow_methods=['*'], allow_headers=['*'])
    token = os.environ.get('EVE_TOKEN')

    def auth(authorization: str | None = Header(default=None)):
        if token and authorization != f'Bearer {token}':
            raise HTTPException(401, '需要正确的 EVE_TOKEN')

    def device_auth(uid: str, authorization: str | None = Header(default=None)):
        # 设备用的接口：总密码可以，这个用户名下某台设备的钥匙也可以
        if not token or authorization == f'Bearer {token}':
            return
        key = (authorization or '').removeprefix('Bearer ')
        if not key.startswith('dk_') or store.device_key_user(key) != uid:
            raise HTTPException(401, '需要正确的 EVE_TOKEN 或这台设备的钥匙')

    def user_auth(uid: str, authorization: str | None = Header(default=None)):
        # 主人的手机 App：总密码可以，这个用户配对过的 App 钥匙也可以（只能看、改自己的）
        if not token or authorization == f'Bearer {token}':
            return
        key = (authorization or '').removeprefix('Bearer ')
        if not key.startswith('at_') or store.app_token_user(key) != uid:
            raise HTTPException(401, '需要正确的 EVE_TOKEN 或这个用户的 App 钥匙')

    def device_or_app_auth(uid: str, authorization: str | None = Header(default=None)):
        # 转通知：挂坠（设备钥匙）和安卓手机 App（App 钥匙）都会来
        key = (authorization or '').removeprefix('Bearer ')
        return (user_auth if key.startswith('at_') else device_auth)(uid, authorization)

    pair_fails = []                       # 配对码输错的时间：5 分钟里错 20 次就先停 5 分钟（防猜）

    def user_or_404(uid):
        u = store.user(uid)
        if not u:
            raise HTTPException(404, '没有这个用户')
        return u

    def tool_error(fn, *a):
        try:
            return fn(*a)
        except tools.ToolError as e:
            raise HTTPException(400, str(e))

    @app.post('/v1/pair')
    def pair(body: Pair):
        now = time.time()
        pair_fails[:] = [t for t in pair_fails if now - t < 300]
        if len(pair_fails) >= 20:
            raise HTTPException(429, '输错太多次了，过 5 分钟再试')
        got = store.redeem_pair_code(body.code.strip(), body.name)
        if not got:
            pair_fails.append(now)
            raise HTTPException(400, '配对码不对或过期了：请对伊芙说「绑定手机」再拿一个')
        return {'user_id': got[0], 'token': got[1]}

    @app.get('/v1/users/{uid}/app_tokens', dependencies=[Depends(user_auth)])
    def app_tokens(uid: str):
        user_or_404(uid)
        return store.app_tokens(uid)

    @app.delete('/v1/users/{uid}/app_tokens/{tid}', dependencies=[Depends(user_auth)])
    def revoke_app_token(uid: str, tid: str):
        if not store.revoke_app_token(uid, tid):
            raise HTTPException(404, '没有这个 App 登录')
        return {'ok': True}

    # 每日小结（只认总密码）：请求多少、出了什么错、几个人在用、扣了多少钱。day 不填 = 今天
    @app.get('/v1/admin/report', dependencies=[Depends(auth)])
    def report(day: str = ''):
        return store.report(day or time.strftime('%Y-%m-%d'))

    @app.post('/v1/users', dependencies=[Depends(auth)])
    def new_user(body: NewUser):
        if body.region not in (None, 'cn', 'intl'):
            raise HTTPException(400, 'region 只能是 cn 或 intl')
        return {'id': store.create_user(body.name, settings, region=body.region)}

    @app.get('/v1/users/{uid}', dependencies=[Depends(user_auth)])
    def get_user(uid: str):
        u = user_or_404(uid)
        return {**u, 'month_spent_fen': store.month_spent_fen(uid)}

    @app.patch('/v1/users/{uid}', dependencies=[Depends(user_auth)])
    def set_rules(uid: str, body: Rules):
        user_or_404(uid)
        store.update_user(uid, **{k: (int(v) if isinstance(v, bool) else v) for k, v in body.model_dump().items() if v is not None})
        return store.user(uid)

    @app.post('/v1/users/{uid}/chat', dependencies=[Depends(user_auth)])
    def chat(uid: str, body: ChatIn):
        user_or_404(uid)
        if body.role not in tools.ALLOWED:
            raise HTTPException(400, 'role 只能是 owner / family / guest')
        return agent.handle(uid, body.text, body.role, body.speaker)

    @app.get('/v1/users/{uid}/pending', dependencies=[Depends(user_auth)])
    def pending(uid: str):
        user_or_404(uid)
        return store.pending(uid)

    @app.post('/v1/users/{uid}/pending/{pid}/confirm', dependencies=[Depends(user_auth)])
    def confirm(uid: str, pid: str, body: ConfirmIn):
        user_or_404(uid)
        p = tool_error(tools.confirm, store, uid, pid, body.method)
        return {'ok': True, 'summary': p['summary']}

    @app.post('/v1/users/{uid}/pending/{pid}/cancel', dependencies=[Depends(user_auth)])
    def cancel(uid: str, pid: str):
        user_or_404(uid)
        tool_error(tools.cancel, store, uid, pid)
        return {'ok': True}

    # 手机 App / 挂坠把收到的微信、短信通知转过来（iPhone 经蓝牙通知通道，安卓读通知）
    @app.post('/v1/users/{uid}/inbox', dependencies=[Depends(device_or_app_auth)])
    def inbox_add(uid: str, body: InboxIn):
        user_or_404(uid)
        return {'id': store.add_inbox(uid, body.app, body.sender, body.text, body.at)}

    # 手机 App 来取要它做的事（比如确认过的微信），做完回报
    @app.get('/v1/users/{uid}/phone_tasks', dependencies=[Depends(user_auth)])
    def phone_tasks(uid: str):
        user_or_404(uid)
        return store.take_phone_tasks(uid)

    @app.post('/v1/users/{uid}/phone_tasks/{tid}/result', dependencies=[Depends(user_auth)])
    def phone_task_result(uid: str, tid: str, body: PhoneResultIn):
        user_or_404(uid)
        tool_error(tools.phone_result, store, uid, tid, body.ok, body.route, body.error)
        return {'ok': True}

    # 手机 App 首页一次拿全：余额、等你确认的事、球和挂坠在不在线、挂坠电量
    @app.get('/v1/users/{uid}/status', dependencies=[Depends(user_auth)])
    def status(uid: str):
        u = user_or_404(uid)
        now = time.time()
        seen = {t: store.kv(uid, f'poll_{t}') for t in ('sphere', 'pendant')}
        pend = store.kv(uid, 'pendant_state') or {}
        waiting = store.pending(uid)
        return {
            'name': u['name'], 'balance_fen': u['balance_fen'], 'auto_topup': bool(u['auto_topup']),
            'month_spent_fen': store.month_spent_fen(uid), 'monthly_cap_fen': u['monthly_cap_fen'],
            'pending': [{'id': p['id'], 'kind': p['kind'], 'summary': p['summary'], 'amount_fen': p['payload'].get('amount_fen')} for p in waiting],
            'sphere': {'online': bool(seen['sphere']) and now - seen['sphere'] < 60},
            'pendant': {'online': bool(seen['pendant']) and now - seen['pendant'] < 120, 'docked': pend.get('docked', False),
                        'earphone': pend.get('earphone', False), 'battery': pend.get('battery')},
            'live': live(uid, now),
        }

    def live(uid, now):
        """正在进行的事：手机的灵动岛、锁屏、桌面小组件显示（计时、导航、放歌、她此刻的表情）"""
        timers = [t for t in store.kv(uid, 'timers', []) if t['ends_at'] > now]
        nav = store.kv(uid, 'nav')
        m = store.music(uid)
        face = store.kv(uid, 'face') or {}
        return {
            'timers': sorted(timers, key=lambda t: t['ends_at']),
            'nav': {'dest': nav['dest'], 'next': nav['steps'][min(nav['i'], len(nav['steps']) - 1)]['text'] if nav['steps'] else '',
                    'step': nav['i'], 'steps': len(nav['steps'])} if nav else None,
            'music': {'title': m['track'].get('title', ''), 'artist': m['track'].get('artist', ''), 'status': m['status']}
                     if m['track'] and m['status'] != 'stopped' else None,
            'face': face.get('name', 'calm') if now - face.get('at', 0) < 600 else 'calm',
        }

    # ---------- 声纹 ----------
    # 小智服务端来认人（和 voiceprint-api 一样的接口，见 voiceprint.py）：钥匙在地址的 ?key= 里或 Authorization 头里
    def voice_user(key):
        uid = store.voice_key_user(key or '')
        if not uid:
            raise HTTPException(401, '声纹钥匙不对')
        return uid

    @app.get('/voiceprint/health')
    def voice_health(key: str = ''):
        voice_user(key)
        return {'status': 'healthy' if voices.ready else 'unhealthy: 没有声纹模型（EVE_VOICEPRINT_MODEL）'}

    @app.post('/voiceprint/identify')
    async def voice_identify(file: UploadFile = File(...), speaker_ids: str = Form(''),
                             authorization: str | None = Header(default=None)):
        uid = voice_user((authorization or '').removeprefix('Bearer '))
        if not voices.ready:
            raise HTTPException(503, '没有声纹模型')
        data = await file.read(5_000_001)
        if len(data) > 5_000_000:                 # 一句话的录音几百 KB；太大的不收
            raise HTTPException(413, '录音太长了')
        try:
            return voices.identify(uid, data)
        except (ValueError, EOFError) as e:
            raise HTTPException(400, f'录音读不了：{e}')

    @app.get('/v1/users/{uid}/voiceprints', dependencies=[Depends(user_auth)])
    def voiceprints_list(uid: str):
        user_or_404(uid)
        return voices_list(uid)

    def voices_list(uid):
        return [{**v, 'role_name': '主人' if v['role'] == 'owner' else '家人'} for v in store.voiceprints(uid)]

    @app.delete('/v1/users/{uid}/voiceprints/{vid}', dependencies=[Depends(user_auth)])
    def voiceprint_delete(uid: str, vid: str):
        user_or_404(uid)
        if not store.delete_voiceprint(uid, vid=vid):
            raise HTTPException(404, '没有这个声纹')
        return {'ok': True}

    # 配小智服务端用：拿到填进它配置里的声纹地址（renew=true 换一把新钥匙，旧的作废）
    @app.post('/v1/users/{uid}/voice_key', dependencies=[Depends(user_auth)])
    def voice_key(uid: str, request: Request, renew: bool = False):
        user_or_404(uid)
        key = store.voice_key(uid, renew)
        return {'key': key, 'url': f'{str(request.base_url).rstrip("/")}/voiceprint/health?key={key}'}

    # ---------- 接外部服务：Home Assistant、日历、邮箱（主人在 App 里填，加密存；接上前先试一下能不能用） ----------
    # ---------- 紧急联系人（挂坠长按 10 秒报警时，把位置发给这些人；也能跟伊芙说「紧急联系人设成妈妈」） ----------
    @app.get('/v1/users/{uid}/emergency_contacts', dependencies=[Depends(user_auth)])
    def emergency_get(uid: str):
        user_or_404(uid)
        return store.kv(uid, 'emergency_contacts', [])

    @app.get('/v1/users/{uid}/sms_status', dependencies=[Depends(user_auth)])
    def sms_status(uid: str):
        user_or_404(uid)
        return {'server_sms': sms.available(), 'provider': sms.CFG['provider']}

    @app.put('/v1/users/{uid}/emergency_contacts', dependencies=[Depends(user_auth)])
    def emergency_put(uid: str, body: list[dict]):
        user_or_404(uid)
        out = []
        for c in body[:10]:
            name = str(c.get('name', '')).strip()[:40]
            if name and name not in [x['name'] for x in out]:
                item = {'name': name, 'channel': '短信' if c.get('channel') == '短信' else '微信'}
                if c.get('phone'):
                    phone = sms.valid_phone(str(c['phone']))
                    if not phone:
                        raise HTTPException(400, f'{name}的手机号不对：中国大陆 11 位，国外的要带 +')
                    item['phone'] = phone
                out.append(item)
        store.set_kv(uid, 'emergency_contacts', out)
        return out

    @app.get('/v1/users/{uid}/integrations', dependencies=[Depends(user_auth)])
    def integrations(uid: str):
        user_or_404(uid)
        return store.integrations(uid)

    @app.put('/v1/users/{uid}/integrations/{kind}', dependencies=[Depends(user_auth)])
    def integration_set(uid: str, kind: str, body: dict):
        user_or_404(uid)
        if kind not in integ.KINDS:
            raise HTTPException(404, f'不认识 {kind}：能接的有 {"、".join(integ.KINDS)}')
        try:
            cfg = integ.check(kind, body)
        except integ.IntegrationError as e:
            raise HTTPException(400, str(e))
        store.set_integration(uid, kind, cfg)
        return {'ok': True, 'kind': kind}

    @app.delete('/v1/users/{uid}/integrations/{kind}', dependencies=[Depends(user_auth)])
    def integration_delete(uid: str, kind: str):
        if not store.delete_integration(uid, kind):
            raise HTTPException(404, '没接这个')
        return {'ok': True}

    @app.get('/v1/users/{uid}/memories', dependencies=[Depends(user_auth)])
    def memories(uid: str):
        user_or_404(uid)
        return store.memories(uid)

    @app.delete('/v1/users/{uid}/memories/{mid}', dependencies=[Depends(user_auth)])
    def forget(uid: str, mid: str):
        user_or_404(uid)
        if not store.delete_memory(uid, mid):
            raise HTTPException(404, '没有这条记忆')
        return {'ok': True}

    @app.get('/v1/users/{uid}/actions', dependencies=[Depends(user_auth)])
    def actions(uid: str):
        user_or_404(uid)
        return store.actions(uid)

    # ---------- 相册 / 日记：每天一页「今天和你做了什么」 ----------
    @app.get('/v1/users/{uid}/diary', dependencies=[Depends(user_auth)])
    def diary_days(uid: str, days: int = 14):
        user_or_404(uid)
        return diary.days(store, uid, settings.timezone, max(1, min(days, 90)))

    @app.post('/v1/users/{uid}/actions/{aid}/undo', dependencies=[Depends(user_auth)])
    def undo(uid: str, aid: str):
        user_or_404(uid)
        act = next((a for a in store.actions(uid, 500) if a['id'] == aid), None)
        if not act:
            raise HTTPException(404, '没有这条记录')
        tool_error(tools.undo, store, uid, act)
        return {'ok': True}

    @app.get('/v1/users/{uid}/devices', dependencies=[Depends(user_auth)])
    def devices(uid: str):
        user_or_404(uid)
        return store.devices(uid)

    @app.post('/v1/users/{uid}/topup', dependencies=[Depends(user_auth)])
    def topup(uid: str, body: TopupIn):
        user_or_404(uid)
        if body.amount_fen <= 0:
            raise HTTPException(400, '金额要大于 0')
        store.add_ledger(uid, 'topup', body.amount_fen, '手动充值')   # 真实接入时先走支付服务商
        return store.user(uid)

    @app.get('/v1/users/{uid}/ledger', dependencies=[Depends(user_auth)])
    def ledger(uid: str):
        user_or_404(uid)
        return store.ledger(uid)

    # ---------- 给小智服务端用的兼容接口 ----------
    # 小智开源服务端可以把「大模型」配置成一个 OpenAI 格式的地址。把它指向这里，
    # 小智设备说的话就会进到伊芙的大脑，回答念回去。用 `user` 字段（或 X-Eve-User 头）指定是哪个用户。
    # 手机 App 发来的定位（导航、地点提醒、紧急求助用）
    class LocationIn(BaseModel):
        lat: float
        lon: float
        coord: str = 'wgs84'                                     # 手机 GPS 一般是 wgs84；已经是国内地图坐标就填 gcj02

    @app.post('/v1/users/{uid}/location', dependencies=[Depends(user_auth)])
    def location(uid: str, body: LocationIn):
        user_or_404(uid)
        return {'fired': outdoor.on_location(store, uid, body.lat, body.lon, body.coord)}

    # 挂坠报自己的状态：在不在底座上、插没插耳机（在外面没戴耳机时，消息内容不直接念出来）
    class PendantStateIn(BaseModel):
        docked: bool = False
        earphone: bool = False
        battery: int | None = None                               # 电量 %（手机 App 首页显示）

    @app.post('/v1/users/{uid}/pendant_state', dependencies=[Depends(device_auth)])
    def pendant_state(uid: str, body: PendantStateIn):
        user_or_404(uid)
        store.set_kv(uid, 'pendant_state', {'docked': body.docked, 'earphone': body.earphone, 'battery': body.battery, 'at': time.time()})
        return {'ok': True}

    # 球的摄像头在本地判断：房间空了一阵后来了人（arrived）/ 没人好一阵了（empty）。画面不上传，只报这一个字
    class PresenceIn(BaseModel):
        state: str

    @app.post('/v1/users/{uid}/presence', dependencies=[Depends(device_auth)])
    def presence_in(uid: str, body: PresenceIn):
        user_or_404(uid)
        if body.state not in ('arrived', 'empty'):
            raise HTTPException(400, 'state 只能是 arrived 或 empty')
        return {'did': companion.on_presence(store, uid, body.state)}

    # 球待机时的「一眼看」：下一个日程还有几分钟（只给分钟数、不给标题——客人站在球前也看不出是什么事）。球每 5 分钟来取一次
    @app.get('/v1/users/{uid}/glance', dependencies=[Depends(device_auth)])
    def glance(uid: str):
        user_or_404(uid)
        return {'next_event_min': tools.next_event_minutes(store, uid)}

    # 每台设备的钥匙：小智服务端插件第一次把大脑地址交给设备时来领一把（用总密码），设备之后只拿这把钥匙来
    class DeviceKeyIn(BaseModel):
        device: str                                              # 设备编号（小智里是 MAC 地址）

    @app.post('/v1/users/{uid}/device_keys', dependencies=[Depends(user_auth)])
    def device_key_new(uid: str, body: DeviceKeyIn):
        user_or_404(uid)
        return {'key': store.issue_device_key(uid, body.device)}

    @app.get('/v1/users/{uid}/device_keys', dependencies=[Depends(user_auth)])
    def device_key_list(uid: str):
        user_or_404(uid)
        return store.device_keys(uid)

    @app.delete('/v1/users/{uid}/device_keys/{device}', dependencies=[Depends(user_auth)])
    def device_key_revoke(uid: str, device: str):
        user_or_404(uid)
        if not store.revoke_device_key(uid, device):
            raise HTTPException(404, '这台设备没有钥匙')
        return {'ok': True}

    # 设备命令：球（target=sphere）、挂坠（target=pendant）定时来取
    # wait=秒数：没有命令时先不回，等到有命令马上回（最多等 wait 秒，上限 30）。设备一直挂着一个这样的请求，
    # 有事 0.5 秒内就到，不用每隔几秒来问一次（快，挂坠也省电）
    @app.get('/v1/users/{uid}/device_cmds', dependencies=[Depends(device_auth)])
    async def device_cmds(uid: str, target: str = 'sphere', wait: int = 0):
        user_or_404(uid)
        end = time.time() + max(0, min(wait, 30))
        while True:
            store.set_kv(uid, f'poll_{target}', time.time())
            cmds = store.take_device_cmds(uid, target)
            if cmds or time.time() >= end:
                return {'cmds': cmds}
            await asyncio.sleep(0.5)

    # 歌放完了：直接换下一首（不经过模型），返回要设备执行的命令
    @app.post('/v1/users/{uid}/music/next', dependencies=[Depends(device_auth)])
    def music_next(uid: str):
        user_or_404(uid)
        msg = tool_error(tools.execute, store, uid, tools.OWNER, 'music_control', {'action': 'next'})
        return {'result': msg, 'cmds': store.take_device_cmds(uid, 'any')}

    @app.get('/v1/users/{uid}/music', dependencies=[Depends(device_auth)])
    def music_now(uid: str):
        user_or_404(uid)
        return store.music(uid)

    # 小智服务端的「OpenAI 兼容」大模型不带用户编号（也不能加自定义请求头），所以把用户编号放进地址里：
    # 小智配置 base_url 填 http://大脑/v1/u/<用户编号>，它就会请求 /v1/u/<用户编号>/chat/completions
    @app.post('/v1/u/{path_uid}/chat/completions', dependencies=[Depends(auth)])
    def compat_user(path_uid: str, body: dict):
        return compat(body, path_uid)

    @app.post('/v1/chat/completions', dependencies=[Depends(auth)])
    def compat(body: dict, x_eve_user: str | None = Header(default=None)):
        uid = x_eve_user or body.get('user')
        user_or_404(uid)
        last = next((m for m in reversed(body.get('messages', [])) if m.get('role') == 'user'), None)
        if not last:
            raise HTTPException(400, '没有用户消息')
        text = last['content'] if isinstance(last['content'], str) else ' '.join(
            p.get('text', '') for p in last['content'] if isinstance(p, dict))
        text = voiceprint.strip_speaker_json(text)
        enroll = voices.enroll_reply(uid)
        if text.startswith('【念出来】'):
            # 挂坠的导航提示、地点提醒：照着念，不用问模型（快、不花钱）
            out = {'reply': text[len('【念出来】'):].strip(), 'face': 'calm', 'pending': []}
        elif enroll:
            # 正在录声纹：念的是跟读的句子，伊芙只提示下一句
            face, said = split_face(enroll)
            out = {'reply': said, 'face': face, 'pending': []}
        else:
            role, speaker = voices.current(uid)            # 声纹认出来的人；没录过声纹 = 主人
            out = agent.handle(uid, text, role, speaker)
        # 最前面放这个表情的 emoji：小智服务端靠它知道表情（不会念出来），见 faces.py
        reply = _faces.EMOJI.get(out['face'], '') + out['reply']
        base = {'id': 'eve-' + str(int(time.time() * 1000)), 'created': int(time.time()), 'model': 'eve'}
        cmds = store.take_device_cmds(uid, 'any')                  # 球、挂坠的命令它们自己来取
        now = time.time()
        if any(now - store.kv(uid, f'poll_{t}', 0) > 600 for t in ('sphere', 'pendant')) and now - store.kv(uid, 'link_sent', 0) > 600:
            store.set_kv(uid, 'link_sent', now)                    # 有设备好久没来取命令：让插件把大脑地址交给它（10 分钟最多一次）
            cmds.append({'type': 'link'})
        if cmds:
            # 这一轮要设备做事（放歌、闹钟……）：回一个工具调用，小智服务端交给 eve_device 插件（xiaozhi-server/eve_device.py）
            # 去执行，要念的话也交给它（念完再接着放歌）
            call = {'id': 'call_' + base['id'], 'type': 'function',
                    'function': {'name': 'eve_device', 'arguments': json.dumps({'cmds': cmds, 'say': reply, 'user': uid}, ensure_ascii=False)}}
            if body.get('stream'):
                def gen_call():
                    chunk = {**base, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {
                        'role': 'assistant', 'content': None, 'tool_calls': [{'index': 0, **call}]}, 'finish_reason': None}]}
                    yield f'data: {json.dumps(chunk, ensure_ascii=False)}\n\n'
                    done = {**base, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}]}
                    yield f'data: {json.dumps(done)}\n\ndata: [DONE]\n\n'
                return StreamingResponse(gen_call(), media_type='text/event-stream')
            return {**base, 'object': 'chat.completion', 'eve': {'face': out['face'], 'pending': out['pending']},
                    'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': None, 'tool_calls': [call]},
                                 'finish_reason': 'tool_calls'}]}
        if body.get('stream'):
            def gen():
                chunk = {**base, 'object': 'chat.completion.chunk',
                         'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': reply}, 'finish_reason': None}]}
                yield f'data: {json.dumps(chunk, ensure_ascii=False)}\n\n'
                done = {**base, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]}
                yield f'data: {json.dumps(done)}\n\ndata: [DONE]\n\n'
            return StreamingResponse(gen(), media_type='text/event-stream')
        return {**base, 'object': 'chat.completion', 'eve': {'face': out['face'], 'pending': out['pending']},
                'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': reply}, 'finish_reason': 'stop'}]}

    return app

