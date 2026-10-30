"""在微信里跟伊芙说话：接腾讯官方的「微信 ClawBot」（iLink Bot 接口，https://ilinkai.weixin.qq.com）。

能做的：主人用自己的微信扫一次码，微信里就多一个联系人「伊芙」——
  - 跟它打字或发语音，就是跟伊芙说话（和对着球、挂坠说一样，同一个大脑、同一份记忆）；
  - 回复「确认」「取消」就能确认或取消等着的事（发消息可以；付款仍然只能按指纹或面容）；
  - 伊芙有事也能在这里告诉主人（提醒、没发出去的消息）。
不能做的：替主人给别人发微信。腾讯的条款（3.1）里这个功能只用于「用户与其自身使用的 AI 服务进行信息交互」，
消息只在主人和这个联系人之间来回。替主人回别人的微信走手机那条路（tools.PHONE_CHANNELS）。

用法：
  python3 -m eve.wechat_bridge login <用户 id>   # 打印二维码链接，用微信扫，扫完就绑定好了
  python3 -m eve.wechat_bridge run               # 一直收消息、回消息（所有绑定了微信的用户）
"""
import base64
import json
import random
import sys
import threading
import time
import urllib.request

from . import tools
from .agent import Agent
from .config import Settings
from .store import Store

BASE_URL = 'https://ilinkai.weixin.qq.com'
CHANNEL_VERSION = '1.0.2'
CONFIRM_WORDS = {'确认', '确定', '发吧', '好的发', '可以发'}
CANCEL_WORDS = {'取消', '不发了', '算了'}


def http_json(method, url, body=None, headers=None, timeout=40):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Content-Type': 'application/json', **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or '{}')


class ILink:
    """iLink 接口的一层薄封装。http 可以换成假的（测试用）。"""

    def __init__(self, base_url=BASE_URL, token=None, http=http_json):
        self.base_url, self.token, self.http = base_url.rstrip('/'), token, http

    def _headers(self):
        h = {'AuthorizationType': 'ilink_bot_token',
             'X-WECHAT-UIN': base64.b64encode(str(random.getrandbits(32)).encode()).decode()}   # 每次随机，防重放
        if self.token:
            h['Authorization'] = f'Bearer {self.token}'
        return h

    def get(self, path):
        return self.http('GET', f'{self.base_url}/{path}', None, self._headers())

    def post(self, path, body):
        return self.http('POST', f'{self.base_url}/{path}', {**body, 'base_info': {'channel_version': CHANNEL_VERSION}}, self._headers())

    # 登录：拿二维码 → 等主人扫 → 拿到 bot_token
    def qrcode(self):
        return self.get('ilink/bot/get_bot_qrcode?bot_type=3')

    def qrcode_status(self, qrcode):
        return self.get(f'ilink/bot/get_qrcode_status?qrcode={qrcode}')

    def updates(self, cursor):
        return self.post('ilink/bot/getupdates', {'get_updates_buf': cursor})

    def send_text(self, to_user, context_token, text):
        return self.post('ilink/bot/sendmessage', {'msg': {
            'to_user_id': to_user, 'message_type': 2, 'message_state': 2, 'context_token': context_token,
            'item_list': [{'type': 1, 'text_item': {'text': text}}]}})


def message_text(msg):
    """一条收到的消息里的文字：文字直接用；语音用微信自带的转文字"""
    for item in msg.get('item_list') or []:
        if item.get('type') == 1:
            return (item.get('text_item') or {}).get('text', '').strip()
        if item.get('type') == 3:
            v = item.get('voice_item') or {}
            return (v.get('text') or v.get('voice_text') or '').strip()
    return ''


class Bridge:
    def __init__(self, store, agent, http=http_json):
        self.store, self.agent, self.http = store, agent, http

    def login(self, uid, wait=True, poll_s=1.0, timeout_s=300):
        """返回二维码；wait=True 时一直等到扫码确认，把 bot_token 存起来"""
        api = ILink(http=self.http)
        q = api.qrcode()
        if not wait:
            return q
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            s = api.qrcode_status(q['qrcode'])
            if s.get('status') == 'confirmed':
                self.store.link_wechat(uid, s['bot_token'], s.get('baseurl') or BASE_URL)
                return q
            time.sleep(poll_s)
        raise TimeoutError('二维码过期了，重新登录一次')

    def poll_once(self, uid):
        """收一轮消息并回复。返回这轮处理了几条。"""
        link = self.store.wechat_link(uid)
        api = ILink(link['base_url'], link['bot_token'], self.http)
        r = api.updates(link['cursor'] or '')
        if r.get('get_updates_buf'):
            self.store.update_wechat(uid, cursor=r['get_updates_buf'])
        n = 0
        for msg in r.get('msgs') or []:
            if msg.get('message_type') != 1:            # 只处理主人发来的（2 是机器人自己发的）
                continue
            self.store.update_wechat(uid, peer=msg['from_user_id'], context_token=msg.get('context_token'))
            text = message_text(msg)
            if not text:
                continue
            reply = self.handle_text(uid, text)
            if reply:
                api.send_text(msg['from_user_id'], msg.get('context_token'), reply)
            n += 1
        return n

    def handle_text(self, uid, text):
        waiting = self.store.pending(uid)
        if text in CONFIRM_WORDS and waiting:
            p = waiting[-1]
            if p['kind'] == 'payment':
                return f'「{p["summary"]}」要按底座的指纹，或者在手机上用面容确认，微信里不能直接付款。'
            tools.confirm(self.store, uid, p['id'], 'wechat')
            return f'好，{p["summary"]}，交给你的手机发出去了。' if p['payload'].get('channel') in tools.PHONE_CHANNELS else f'好，{p["summary"]}，发出去了。'
        if text in CANCEL_WORDS and waiting:
            p = waiting[-1]
            tools.cancel(self.store, uid, p['id'])
            return f'好，「{p["summary"]}」不办了。'
        out = self.agent.handle(uid, text, role=tools.OWNER, speaker='微信')
        return out['reply']

    def notify(self, uid, text):
        """伊芙主动在微信里告诉主人一件事（用最近一次对话的 context_token）"""
        link = self.store.wechat_link(uid)
        if not link or not link['peer']:
            return False
        ILink(link['base_url'], link['bot_token'], self.http).send_text(link['peer'], link['context_token'], text)
        return True

    def flush_notices(self, uid):
        """大脑要在微信里告诉主人的事（notify_owner，比如「挂坠忘带了」）：发出去"""
        n = 0
        for cmd in self.store.take_device_cmds(uid, 'wechat'):
            if self.notify(uid, cmd['text']):
                n += 1
        return n

    def run(self):
        def loop(uid):
            while True:
                try:
                    self.flush_notices(uid)
                    self.poll_once(uid)
                except Exception as e:                   # 断网、超时：歇一下再接着收
                    print('微信', uid, e, file=sys.stderr)
                    time.sleep(5)
        threads = [threading.Thread(target=loop, args=(uid,), daemon=True) for uid in self.store.wechat_users()]
        for t in threads:
            t.start()
        for t in threads:
            t.join()


def main(argv):
    from .llm import ClaudeLLM
    settings = Settings()
    store = Store(settings.db_path)
    bridge = Bridge(store, Agent(store, settings, ClaudeLLM(settings)))
    if argv[:1] == ['login'] and len(argv) == 2:
        api = ILink()
        q = api.qrcode()
        print('用微信扫这个二维码：', q.get('qrcode_img_content') or q.get('url') or q['qrcode'])
        while True:
            s = api.qrcode_status(q['qrcode'])
            if s.get('status') == 'confirmed':
                store.link_wechat(argv[1], s['bot_token'], s.get('baseurl') or BASE_URL)
                print('绑定好了。在微信里给「伊芙」发条消息试试。')
                return
            time.sleep(1)
    elif argv[:1] == ['run']:
        bridge.run()
    else:
        print(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
