"""IF 大脑的网络接口。设备、手机 App、小智服务端都通过它说话。

启动：uvicorn eve.server:create_app --factory --host 0.0.0.0 --port 8000
如果设置了环境变量 EVE_TOKEN，所有请求都要带 `Authorization: Bearer <EVE_TOKEN>`。
"""
import json
import os
import time

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from . import faces as _faces
from . import tools
from .agent import Agent
from .config import Settings
from .store import Store


class NewUser(BaseModel):
    name: str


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


def create_app(settings=None, llm=None, store=None):
    settings = settings or Settings()
    store = store or Store(settings.db_path)
    if llm is None:
        from .llm import ClaudeLLM
        llm = ClaudeLLM(settings)
    agent = Agent(store, settings, llm)
    app = FastAPI(title='IF 大脑')
    token = os.environ.get('EVE_TOKEN')

    def auth(authorization: str | None = Header(default=None)):
        if token and authorization != f'Bearer {token}':
            raise HTTPException(401, '需要正确的 EVE_TOKEN')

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

    @app.post('/v1/users', dependencies=[Depends(auth)])
    def new_user(body: NewUser):
        return {'id': store.create_user(body.name, settings)}

    @app.get('/v1/users/{uid}', dependencies=[Depends(auth)])
    def get_user(uid: str):
        u = user_or_404(uid)
        return {**u, 'month_spent_fen': store.month_spent_fen(uid)}

    @app.patch('/v1/users/{uid}', dependencies=[Depends(auth)])
    def set_rules(uid: str, body: Rules):
        user_or_404(uid)
        store.update_user(uid, **{k: (int(v) if isinstance(v, bool) else v) for k, v in body.model_dump().items() if v is not None})
        return store.user(uid)

    @app.post('/v1/users/{uid}/chat', dependencies=[Depends(auth)])
    def chat(uid: str, body: ChatIn):
        user_or_404(uid)
        if body.role not in tools.ALLOWED:
            raise HTTPException(400, 'role 只能是 owner / family / guest')
        return agent.handle(uid, body.text, body.role, body.speaker)

    @app.get('/v1/users/{uid}/pending', dependencies=[Depends(auth)])
    def pending(uid: str):
        user_or_404(uid)
        return store.pending(uid)

    @app.post('/v1/users/{uid}/pending/{pid}/confirm', dependencies=[Depends(auth)])
    def confirm(uid: str, pid: str, body: ConfirmIn):
        user_or_404(uid)
        p = tool_error(tools.confirm, store, uid, pid, body.method)
        return {'ok': True, 'summary': p['summary']}

    @app.post('/v1/users/{uid}/pending/{pid}/cancel', dependencies=[Depends(auth)])
    def cancel(uid: str, pid: str):
        user_or_404(uid)
        tool_error(tools.cancel, store, uid, pid)
        return {'ok': True}

    # 手机 App / 挂坠把收到的微信、短信通知转过来（iPhone 经蓝牙通知通道，安卓读通知）
    @app.post('/v1/users/{uid}/inbox', dependencies=[Depends(auth)])
    def inbox_add(uid: str, body: InboxIn):
        user_or_404(uid)
        return {'id': store.add_inbox(uid, body.app, body.sender, body.text, body.at)}

    # 手机 App 来取要它做的事（比如确认过的微信），做完回报
    @app.get('/v1/users/{uid}/phone_tasks', dependencies=[Depends(auth)])
    def phone_tasks(uid: str):
        user_or_404(uid)
        return store.take_phone_tasks(uid)

    @app.post('/v1/users/{uid}/phone_tasks/{tid}/result', dependencies=[Depends(auth)])
    def phone_task_result(uid: str, tid: str, body: PhoneResultIn):
        user_or_404(uid)
        tool_error(tools.phone_result, store, uid, tid, body.ok, body.route, body.error)
        return {'ok': True}

    @app.get('/v1/users/{uid}/memories', dependencies=[Depends(auth)])
    def memories(uid: str):
        user_or_404(uid)
        return store.memories(uid)

    @app.delete('/v1/users/{uid}/memories/{mid}', dependencies=[Depends(auth)])
    def forget(uid: str, mid: str):
        user_or_404(uid)
        if not store.delete_memory(uid, mid):
            raise HTTPException(404, '没有这条记忆')
        return {'ok': True}

    @app.get('/v1/users/{uid}/actions', dependencies=[Depends(auth)])
    def actions(uid: str):
        user_or_404(uid)
        return store.actions(uid)

    @app.post('/v1/users/{uid}/actions/{aid}/undo', dependencies=[Depends(auth)])
    def undo(uid: str, aid: str):
        user_or_404(uid)
        act = next((a for a in store.actions(uid, 500) if a['id'] == aid), None)
        if not act:
            raise HTTPException(404, '没有这条记录')
        tool_error(tools.undo, store, uid, act)
        return {'ok': True}

    @app.get('/v1/users/{uid}/devices', dependencies=[Depends(auth)])
    def devices(uid: str):
        user_or_404(uid)
        return store.devices(uid)

    @app.post('/v1/users/{uid}/topup', dependencies=[Depends(auth)])
    def topup(uid: str, body: TopupIn):
        user_or_404(uid)
        if body.amount_fen <= 0:
            raise HTTPException(400, '金额要大于 0')
        store.add_ledger(uid, 'topup', body.amount_fen, '手动充值')   # 真实接入时先走支付服务商
        return store.user(uid)

    @app.get('/v1/users/{uid}/ledger', dependencies=[Depends(auth)])
    def ledger(uid: str):
        user_or_404(uid)
        return store.ledger(uid)

    # ---------- 给小智服务端用的兼容接口 ----------
    # 小智开源服务端可以把「大模型」配置成一个 OpenAI 格式的地址。把它指向这里，
    # 小智设备说的话就会进到 IF 的大脑，回答念回去。用 `user` 字段（或 X-Eve-User 头）指定是哪个用户。
    @app.post('/v1/chat/completions', dependencies=[Depends(auth)])
    def compat(body: dict, x_eve_user: str | None = Header(default=None)):
        uid = x_eve_user or body.get('user')
        user_or_404(uid)
        last = next((m for m in reversed(body.get('messages', [])) if m.get('role') == 'user'), None)
        if not last:
            raise HTTPException(400, '没有用户消息')
        text = last['content'] if isinstance(last['content'], str) else ' '.join(
            p.get('text', '') for p in last['content'] if isinstance(p, dict))
        out = agent.handle(uid, text)
        # 最前面放这个表情的 emoji：小智服务端靠它知道表情（不会念出来），见 faces.py
        reply = _faces.EMOJI.get(out['face'], '') + out['reply']
        base = {'id': 'eve-' + str(int(time.time() * 1000)), 'created': int(time.time()), 'model': 'eve'}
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

