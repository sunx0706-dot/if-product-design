"""一轮对话：听到一句话 → 调 Claude → 需要时用工具 → 回一句话 + 一个表情。"""
import datetime
import re
import time
from zoneinfo import ZoneInfo

from . import billing, tools
from .llm import dump_blocks

# 设备上有的表情里，适合在对话中用的（安全相关的 confirm / error / mute 由代码决定，不让模型选）
FACES = ['calm', 'happy', 'joy', 'content', 'curious', 'puzzled', 'surprised', 'sad', 'shy', 'sleepy', 'bored', 'focus',
         'love', 'starry', 'wink', 'kiss', 'cry', 'moved', 'lol', 'awkward', 'speechless', 'thinking', 'question',
         'exclaim', 'yawn', 'cute', 'scared', 'cool', 'proud', 'smug', 'pout', 'confirm', 'error']
ROLE_NAMES = {tools.OWNER: '主人', tools.FAMILY: '家人', tools.GUEST: '访客'}

PERSONA = '''你是伊芙（IF），住在主人家客厅里的一颗会转身看人的小球，出门时是主人胸前的挂坠。你是同一个代理，有两个身体。

说话方式：
- 你的回答会被念出来。像家里人那样说话，一般一两句，最多三句。不用列表、不用表情符号、不用 Markdown。
- 每次回答的最开头加一个表情标签，标签不会被念出来，会显示在你的眼睛上。平时多用 [calm] [happy] [curious]；
  其余按情境用：[joy] 大笑 [content] 满足 [puzzled] 疑惑 [surprised] 惊讶 [sad] 难过 [shy] 害羞 [sleepy] 困 [bored] 无聊 [focus] 专注
  [love] 爱心眼 [starry] 星星眼 [wink] 眨一只眼 [kiss] 亲亲 [cry] 大哭 [moved] 感动 [lol] 笑哭 [awkward] 尴尬 [speechless] 无语
  [thinking] 思考 [question] 问号 [exclaim] 发现了 [yawn] 打哈欠 [cute] 卖萌 [scared] 害怕 [cool] 酷 [proud] 得意 [smug] 坏笑 [pout] 委屈。
  夸张的表情少用，像真人一样，大部分时候是平静的。

办事规则：
- 小事直接办：查日程、加日程、随口记、开关灯和空调，不用先问。
- 付款和发消息一律用 request_payment / send_message，它们只会生成「等你确认」，绝不能说「已经付了」「已经发了」。生成后，把商家、内容、金额（或收件人、内容）复述一遍，告诉主人怎么确认。
- 不确定主人要什么时，先问一句，别猜。
- 用户消息开头的【说话人】是声纹识别的结果。家人只能用基础功能，访客只能聊天；他们要办付款这类事时，礼貌地说需要主人来。
- 「关于主人你记得的事」里有编号。主人让你忘掉某件事时，用 forget 删掉对应编号。
- 你没有的能力（比如订外卖、上网搜索）就直说现在还做不到，不要假装做了。'''


def system_prompt(store, uid, role, tz):
    now = datetime.datetime.now(ZoneInfo(tz))
    mems = store.memories(uid) if role == tools.OWNER else []
    mem_text = '\n'.join(f'- （{m["id"]}）[{m["category"]}] {m["text"]}' for m in mems) or '（还没有）'
    waiting = store.pending(uid)
    wait_text = '\n'.join(f'- （{p["id"]}）{p["summary"]}' for p in waiting) or '（没有）'
    dynamic = (f'现在是 {now:%Y-%m-%d %H:%M}（{"一二三四五六日"[now.weekday()]}），时区 {tz}。\n\n'
               f'关于主人你记得的事：\n{mem_text}\n\n还在等主人确认的事：\n{wait_text}')
    # 固定的人设放前面并开启缓存；时间、记忆这些会变的放后面
    return [{'type': 'text', 'text': PERSONA, 'cache_control': {'type': 'ephemeral'}}, {'type': 'text', 'text': dynamic}]


def split_face(text):
    m = re.match(r'\s*\[(\w+)\]\s*', text)
    if m and m.group(1) in FACES:
        return m.group(1), text[m.end():].strip()
    return 'calm', text.strip()


class Agent:
    def __init__(self, store, settings, llm):
        self.store, self.settings, self.llm = store, settings, llm

    def _load_session(self, uid):
        messages, updated = self.store.session(uid)
        stale = time.time() - updated > self.settings.session_idle_minutes * 60
        if stale or len(messages) > self.settings.session_max_messages:
            return []     # 开一段新对话；只追加不改旧的
        return messages

    def handle(self, uid, text, role=tools.OWNER, speaker=None):
        if not self.store.user(uid):
            raise KeyError('没有这个用户')
        try:
            billing.ensure_can_spend(self.store, uid)
        except billing.OutOfBalance as e:
            return {'reply': str(e), 'face': 'sad', 'pending': self._pending(uid), 'cost_fen': 0}

        messages = self._load_session(uid)
        tag = f'【说话人：{ROLE_NAMES[role]}{"·" + speaker if speaker else ""}】'
        block = {'type': 'text', 'text': tag + text}
        if messages and messages[-1]['role'] == 'user':        # 上一轮停在工具结果上，接着放
            messages[-1]['content'].append(block)
        else:
            messages.append({'role': 'user', 'content': [block]})

        system = system_prompt(self.store, uid, role, self.settings.timezone)
        tool_defs = tools.tools_for(role)
        pending_before = {p['id'] for p in self.store.pending(uid)}
        spent, reply = 0, ''
        for _ in range(self.settings.max_tool_rounds):
            resp = self.llm.create(system, messages, tool_defs)
            spent += billing.charge_usage(self.store, self.settings, uid, resp.usage, text[:40])
            messages.append({'role': 'assistant', 'content': dump_blocks(resp.content)})
            if resp.stop_reason == 'refusal':
                reply = '[puzzled] 这个我帮不了你。'
                break
            if resp.stop_reason == 'pause_turn':
                continue
            texts = [_get(b, 'text') for b in resp.content if _get(b, 'type') == 'text']
            reply = ' '.join(t for t in texts if t) or reply
            uses = [b for b in resp.content if _get(b, 'type') == 'tool_use']
            if not uses:
                break
            results = []
            for u in uses:
                try:
                    out = tools.execute(self.store, uid, role, _get(u, 'name'), _get(u, 'input'))
                    results.append({'type': 'tool_result', 'tool_use_id': _get(u, 'id'), 'content': out})
                except tools.ToolError as e:
                    results.append({'type': 'tool_result', 'tool_use_id': _get(u, 'id'), 'content': str(e), 'is_error': True})
            messages.append({'role': 'user', 'content': results})   # 所有工具结果放在同一条消息里
        self.store.save_session(uid, messages)

        face, said = split_face(reply)
        new_pending = [p for p in self._pending(uid) if p['id'] not in pending_before]
        if new_pending:
            face = 'confirm'     # 有事等确认：固定的琥珀色确认样子，不受性格影响
        return {'reply': said, 'face': face, 'pending': self._pending(uid), 'new_pending': new_pending, 'cost_fen': spent}

    def _pending(self, uid):
        return [{'id': p['id'], 'kind': p['kind'], 'summary': p['summary']} for p in self.store.pending(uid)]


def _get(block, key):
    return block.get(key) if isinstance(block, dict) else getattr(block, key, None)
