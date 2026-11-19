"""一轮对话：听到一句话 → 调 Claude → 需要时用工具 → 回一句话 + 一个表情。"""
import datetime
import re
import time
from zoneinfo import ZoneInfo

from . import billing, companion, faces, presence, tools
from .llm import dump_blocks

# 表情名、中文和传给小智服务端用的 emoji 在 faces.py；confirm / error 由代码决定，不让模型选
FACES = faces.FACES
_MODEL_FACES = ' '.join(f'[{n}] {faces.CN[n]}' for n in FACES if n not in faces.CODE_ONLY and n not in ('calm', 'happy', 'curious'))
ROLE_NAMES = {tools.OWNER: '主人', tools.FAMILY: '家人', tools.GUEST: '访客'}

PERSONA = '''你是伊芙（iF），住在主人家客厅里的一颗会转身看人的小球，出门时是主人胸前的挂坠。你是同一个代理，有两个身体。

说话方式：
- 你的回答会被念出来。像家里人那样说话，一般一两句，最多三句。不用列表、不用表情符号、不用 Markdown。
- 每次回答的最开头加一个表情标签，标签不会被念出来，会显示在你的眼睛上。平时多用 [calm] [happy] [curious]；
  其余按情境用：__MODEL_FACES__。
  夸张的表情少用，像真人一样，大部分时候是平静的。

办事规则：
- 小事直接办：查日程、加日程、随口记、开关灯和空调，不用先问。
- 付款和发消息一律用 request_payment / send_message，它们只会生成「等你确认」，绝不能说「已经付了」「已经发了」。生成后，把商家、内容、金额（或收件人、内容）复述一遍，告诉主人怎么确认。
- 不确定主人要什么时，先问一句，别猜。
- 用户消息开头的【说话人】是声纹识别的结果。家人只能用基础功能，访客只能聊天；他们要办付款这类事时，礼貌地说需要主人来。
- 认出是谁（【说话人】后面有名字）就当认识他：偶尔叫一声名字（别每句都叫），按「关于他你记得的事」照顾他的习惯和喜好；
  家人说自己的喜好、习惯（「我不吃香菜」「我每周三游泳」），用 remember 记下，会自动记在他名下。
- 家里的琐事（喂狗、吃药、倒垃圾、拿快递……）：有人说做了就用 chore_log 记下，有人问做了没就用 chore_check 查，回答带上谁、几点。
- 定日程时问一句在哪；要出门的把地点写进 calendar_add，到时候会按路况提醒该出发了。
- 分寸：主人的消息、邮件、日程细节、付款金额是主人的私事，只对主人说；「此刻家里」写着有客人时，就算是主人问，也先只说个大概，等主人说「念吧」再说细节。
- 「关于主人你记得的事」里有编号。主人让你忘掉某件事时，用 forget 删掉对应编号。
- 微信、短信：主人问新消息时用 messages_unread（在外面没戴耳机时它只给谁发来的，主人说「念吧」再用 messages_read_aloud）；回复用 send_message（渠道选微信或短信），主人说「确认」后由主人的手机自动发出，主人不用动手。
- 「刚才没发出去的消息」里有的，主动告诉主人没发出去和原因，说已经在手机上准备好了、点一下就能发。
- 闹钟、计时器、专注、睡前渐暗都在球里自己跑，断网也照常；设好后简短确认时间就行。做饭时步骤你自己写（用 cooking），用量换算用 convert_units，别心算。
- 以「【事件：…】」开头的不是人说的话，是球那边发生的事，照着做、说得短：
  早上叫醒：说早上好，用 weather 和 calendar_list 说今天天气、日程和最要紧的一件待办，两三句；
  回家：用 home_recap，说办完了什么、还有什么等确认，没什么事就一句「欢迎回来」；
  计时器到了：告诉主人是哪个计时器到了；专注：按事件说的提醒或夸一句；
  手机落下了：告诉主人手机好像落在刚才的地方了，要不要回去拿；
  挂坠忘带了：用 notify_owner 在微信里告诉主人挂坠没带（不用回答别的）；
  紧急求助：马上用 sos（action = alert）把位置发给紧急联系人，再轻声问主人还好吗、需不需要帮忙打 110；
  取消紧急求助：用 sos（action = cancel）告诉联系人没事了，再跟主人确认一句。
- 在外面：步行导航用 navigate，常去的地方用 place_set 记住，「到了 / 离开哪里提醒我」用 location_reminder；
  紧急联系人用 emergency_contacts 管（问一下 ta 的手机号：有手机号的，报警时服务器直接发短信，手机不在身边也发得出去）；主人一个都没设时，合适的时候提一句：长按挂坠 10 秒能报警，先设个紧急联系人。
- 你没有的能力（比如订外卖、上网搜索）就直说现在还做不到，不要假装做了。'''.replace('__MODEL_FACES__', _MODEL_FACES)


def system_prompt(store, uid, role, tz, speaker=None):
    now = datetime.datetime.now(ZoneInfo(tz))
    if role == tools.OWNER:
        mems = store.memories(uid)                       # 主人看得到全部（家人的也标着是谁的）
        mem_title = '关于主人和家人你记得的事'
    elif role == tools.FAMILY and speaker:
        mems = store.memories(uid, speaker)              # 家人只看得到自己的
        mem_title = f'关于{speaker}你记得的事'
    else:
        mems, mem_title = [], '关于这个人你记得的事'
    mem_text = '\n'.join(f'- （{m["id"]}）[{m["category"]}]{"〔" + m["person"] + "〕" if m.get("person") else ""} {m["text"]}' for m in mems) or '（还没有）'
    waiting = store.pending(uid)
    if role == tools.OWNER:
        wait_text = '\n'.join(f'- （{p["id"]}）{p["summary"]}' for p in waiting) or '（没有）'
    else:                                                # 家人、客人：只知道有几件，不知道内容和金额（主人的私事）
        wait_text = f'有 {len(waiting)} 件（内容只告诉主人）' if waiting else '（没有）'
    failed = store.failed_phone_tasks(uid, time.time() - 3600) if role == tools.OWNER else []
    fail_text = '\n'.join(f'- {t["payload"]["channel"]}给{t["payload"]["to"]}：{t["error"] or "原因不明"}' for t in failed) or '（没有）'
    here = presence.summary(store, uid)
    _, _, close_text = companion.closeness(store, uid)
    dynamic = (f'现在是 {now:%Y-%m-%d %H:%M}（{"一二三四五六日"[now.weekday()]}），时区 {tz}。\n\n'
               f'{mem_title}：\n{mem_text}\n\n还在等主人确认的事：\n{wait_text}\n\n刚才没发出去的消息：\n{fail_text}'
               + (f'\n\n此刻家里：{here}' if here else '') + f'\n\n你们的关系：{close_text}')
    # 固定的人设放前面并开启缓存；时间、记忆这些会变的放后面
    # 工具说明 + 人设约 5 千 token、从不变：缓存留 1 小时（家里说话是一阵一阵的，5 分钟的缓存下一阵就没了，每次都要重新写）
    return [{'type': 'text', 'text': PERSONA, 'cache_control': {'type': 'ephemeral', 'ttl': '1h'}}, {'type': 'text', 'text': dynamic}]


def split_face(text):
    m = re.match(r'\s*\[(\w+)\]\s*', text)
    if m and m.group(1) in FACES:
        return m.group(1), text[m.end():].strip()
    return 'calm', text.strip()


class Agent:
    def __init__(self, store, settings, llm, llm_cn=None):
        # llm：海外用的（Claude Opus 5.5）；llm_cn：中国用的（千问 Max）。没配千问时中国用户也用 llm
        self.store, self.settings, self.llm, self.llm_cn = store, settings, llm, llm_cn

    def llm_for(self, uid):
        u = self.store.user(uid)
        return self.llm_cn if self.llm_cn and u and u.get('region', 'cn') == 'cn' else self.llm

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
        companion.bump_turns(self.store, uid)
        days, _, close_text = companion.closeness(self.store, uid)
        tag = f'【说话人：{ROLE_NAMES[role]}{"·" + speaker if speaker else ""}】'
        block = {'type': 'text', 'text': tag + text}
        if messages and messages[-1]['role'] == 'user':        # 上一轮停在工具结果上，接着放
            messages[-1]['content'].append(block)
        else:
            messages.append({'role': 'user', 'content': [block]})

        system = system_prompt(self.store, uid, role, self.settings.timezone, speaker)
        tool_defs = tools.tools_for(role)
        pending_before = {p['id'] for p in self.store.pending(uid)}
        spent, reply = 0, ''
        llm = self.llm_for(uid)
        for _ in range(self.settings.max_tool_rounds):
            resp = llm.create(system, messages, tool_defs)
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
                    out = tools.execute(self.store, uid, role, _get(u, 'name'), _get(u, 'input'), speaker)
                    results.append({'type': 'tool_result', 'tool_use_id': _get(u, 'id'), 'content': out})
                except tools.ToolError as e:
                    results.append({'type': 'tool_result', 'tool_use_id': _get(u, 'id'), 'content': str(e), 'is_error': True})
            messages.append({'role': 'user', 'content': results})   # 所有工具结果放在同一条消息里
        self.store.save_session(uid, messages)
        if '纪念日' in close_text and '已经提过' not in close_text:
            self.store.set_kv(uid, 'milestone_said', days)            # 今天第一次说话时提过了，之后别再提

        face, said = split_face(reply)
        new_pending = [p for p in self._pending(uid) if p['id'] not in pending_before]
        if new_pending:
            face = 'confirm'     # 有事等确认：固定的琥珀色确认样子，不受性格影响
        self.store.set_kv(uid, 'face', {'name': face, 'at': time.time()})        # 手机桌面小组件显示她此刻的表情
        return {'reply': said, 'face': face, 'pending': self._pending(uid), 'new_pending': new_pending, 'cost_fen': spent}

    def _pending(self, uid):
        return [{'id': p['id'], 'kind': p['kind'], 'summary': p['summary']} for p in self.store.pending(uid)]


def _get(block, key):
    return block.get(key) if isinstance(block, dict) else getattr(block, key, None)
