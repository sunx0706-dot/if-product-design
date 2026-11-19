"""数据都存在一个 SQLite 文件里：用户、记忆、待确认的事、账本、日历、随口记、智能家居状态、对话。

每个用户的数据只用自己的 user_id 读写，互不相通（对应产品里「每人一个隔离环境」）。
"""
import json
import secrets
import sqlite3
import threading
import time
import uuid

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY, name TEXT, created REAL,
  balance_fen INTEGER DEFAULT 0, monthly_cap_fen INTEGER, auto_topup INTEGER DEFAULT 1,
  auto_topup_below_fen INTEGER, auto_topup_amount_fen INTEGER, small_task_limit_fen INTEGER DEFAULT 10000
);
CREATE TABLE IF NOT EXISTS memories (
  id TEXT PRIMARY KEY, user_id TEXT, category TEXT, text TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS pending (
  id TEXT PRIMARY KEY, user_id TEXT, kind TEXT, summary TEXT, payload TEXT,
  status TEXT, created REAL, decided REAL, method TEXT
);
CREATE TABLE IF NOT EXISTS ledger (
  id TEXT PRIMARY KEY, user_id TEXT, kind TEXT, amount_fen INTEGER, note TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, user_id TEXT, title TEXT, start TEXT, end TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS notes (
  id TEXT PRIMARY KEY, user_id TEXT, text TEXT, due TEXT, done INTEGER DEFAULT 0, created REAL
);
CREATE TABLE IF NOT EXISTS devices (
  id TEXT, user_id TEXT, name TEXT, room TEXT, kind TEXT, state TEXT, PRIMARY KEY (user_id, id)
);
CREATE TABLE IF NOT EXISTS sessions (
  user_id TEXT PRIMARY KEY, messages TEXT, updated REAL
);
CREATE TABLE IF NOT EXISTS actions_log (
  id TEXT PRIMARY KEY, user_id TEXT, text TEXT, undo TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS phone_tasks (
  id TEXT PRIMARY KEY, user_id TEXT, kind TEXT, payload TEXT, status TEXT, route TEXT, error TEXT, created REAL, updated REAL
);
CREATE TABLE IF NOT EXISTS wechat_links (
  user_id TEXT PRIMARY KEY, bot_token TEXT, base_url TEXT, cursor TEXT, peer TEXT, context_token TEXT, linked REAL
);
CREATE TABLE IF NOT EXISTS device_cmds (
  id TEXT PRIMARY KEY, user_id TEXT, cmd TEXT, created REAL, taken REAL, target TEXT
);
CREATE TABLE IF NOT EXISTS music_state (
  user_id TEXT PRIMARY KEY, track TEXT, queue TEXT, status TEXT, updated REAL
);
CREATE TABLE IF NOT EXISTS kv (
  user_id TEXT, key TEXT, value TEXT, PRIMARY KEY (user_id, key)
);
CREATE TABLE IF NOT EXISTS device_keys (
  key TEXT PRIMARY KEY, user_id TEXT, device TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS pair_codes (
  code TEXT PRIMARY KEY, user_id TEXT, expires REAL
);
CREATE TABLE IF NOT EXISTS app_tokens (
  token TEXT PRIMARY KEY, id TEXT, user_id TEXT, name TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS voiceprints (
  id TEXT PRIMARY KEY, user_id TEXT, name TEXT, role TEXT, embedding TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS voice_keys (
  key TEXT PRIMARY KEY, user_id TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS errors (
  id TEXT PRIMARY KEY, at REAL, place TEXT, user_id TEXT, message TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS metrics (
  day TEXT, key TEXT, n INTEGER, PRIMARY KEY (day, key)
);
CREATE TABLE IF NOT EXISTS integrations (
  user_id TEXT, kind TEXT, config TEXT, created REAL, PRIMARY KEY (user_id, kind)
);
CREATE TABLE IF NOT EXISTS inbox (
  id TEXT PRIMARY KEY, user_id TEXT, app TEXT, sender TEXT, text TEXT, at REAL, read INTEGER DEFAULT 0
);
'''

# 新用户家里默认有几台演示设备，方便第一次试用「开灯」「开空调」
DEMO_DEVICES = [
    ('living_light', '客厅吸顶灯', '客厅', 'light', {'on': False, 'brightness': 80}),
    ('living_ac', '客厅空调', '客厅', 'ac', {'on': False, 'temp': 26}),
    ('living_curtain', '客厅窗帘', '客厅', 'curtain', {'open': 0}),
    ('bedroom_light', '床头灯', '卧室', 'light', {'on': False, 'brightness': 40}),
]


def _fernet():
    import os
    k = os.environ.get('EVE_DATA_KEY')
    if not k:
        return None
    import base64
    import hashlib
    from cryptography.fernet import Fernet
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(k.encode()).digest()))


def new_id():
    return uuid.uuid4().hex[:12]


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript(SCHEMA)
            cols = {r[1] for r in self.db.execute('PRAGMA table_info(device_cmds)')}
            if 'target' not in cols:                                 # 老数据库：补上这一列
                self.db.execute("ALTER TABLE device_cmds ADD COLUMN target TEXT DEFAULT 'any'")
                self.db.commit()
            if 'region' not in {r[1] for r in self.db.execute('PRAGMA table_info(users)')}:     # 老数据库：补上地区（老用户算中国）
                self.db.execute("ALTER TABLE users ADD COLUMN region TEXT DEFAULT 'cn'")
                self.db.commit()
            if 'last_used' not in {r[1] for r in self.db.execute('PRAGMA table_info(app_tokens)')}:
                self.db.execute('ALTER TABLE app_tokens ADD COLUMN last_used REAL')
                self.db.commit()
            if 'location' not in {r[1] for r in self.db.execute('PRAGMA table_info(events)')}:   # 日程的地点（出门提醒用）
                self.db.execute('ALTER TABLE events ADD COLUMN location TEXT')
                self.db.commit()
            if 'person' not in {r[1] for r in self.db.execute('PRAGMA table_info(memories)')}:   # 记忆分人：家人自己的事记在自己名下
                self.db.execute('ALTER TABLE memories ADD COLUMN person TEXT')
                self.db.commit()

    def _q(self, sql, args=()):
        with self.lock:
            rows = self.db.execute(sql, args).fetchall()   # 先取完结果再提交（RETURNING 需要）
            self.db.commit()
            return rows

    # ---------- 备份：整个数据库拷一份（正在用也能拷，不会拷到一半的数据） ----------
    def backup(self, folder, keep=14):
        import os
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, time.strftime('eve-%Y%m%d-%H%M%S.db'))
        dst = sqlite3.connect(path)
        with self.lock:
            self.db.backup(dst)
        dst.close()
        olds = sorted(f for f in os.listdir(folder) if f.startswith('eve-') and f.endswith('.db'))
        for f in olds[:-keep]:                                      # 只留最近 keep 份
            os.remove(os.path.join(folder, f))
        return path

    # ---------- 接的外部服务（Home Assistant、日历、邮箱）：地址和密码加密存（设了 EVE_DATA_KEY 时） ----------
    def set_integration(self, uid, kind, config):
        self._q('INSERT OR REPLACE INTO integrations VALUES (?,?,?,?)', (uid, kind, self._seal(config), time.time()))

    def integration(self, uid, kind):
        r = self._q('SELECT config FROM integrations WHERE user_id=? AND kind=?', (uid, kind))
        return self._unseal(r[0]['config']) if r else None

    def integrations(self, uid):
        return [{'kind': r['kind'], 'created': r['created']} for r in self._q('SELECT kind, created FROM integrations WHERE user_id=?', (uid,))]

    def delete_integration(self, uid, kind):
        return len(self._q('DELETE FROM integrations WHERE user_id=? AND kind=? RETURNING kind', (uid, kind))) > 0

    # ---------- 出错记录和每天的数（给「每日小结」用） ----------
    def log_error(self, place, message, detail='', uid=None):
        self._q('INSERT INTO errors VALUES (?,?,?,?,?,?)', (new_id(), time.time(), place, uid, str(message)[:500], str(detail)[:4000]))
        self._q('DELETE FROM errors WHERE at < ?', (time.time() - 90 * 86400,))     # 只留 90 天

    def count(self, key, n=1, day=None):
        day = day or time.strftime('%Y-%m-%d')
        self._q('INSERT INTO metrics VALUES (?,?,?) ON CONFLICT(day, key) DO UPDATE SET n = n + excluded.n', (day, key, n))

    def report(self, day):
        """某一天（本地时间 YYYY-MM-DD）的小结：请求多少、出了什么错、谁在用、花了多少"""
        t0 = time.mktime(time.strptime(day, '%Y-%m-%d'))
        t1 = t0 + 86400
        metrics = {r['key']: r['n'] for r in self._q('SELECT key, n FROM metrics WHERE day=?', (day,))}
        errs = [dict(r) for r in self._q('SELECT at, place, user_id, message FROM errors WHERE at>=? AND at<? ORDER BY at DESC', (t0, t1))]
        usage = self._q("SELECT COUNT(*) AS calls, COUNT(DISTINCT user_id) AS users, COALESCE(SUM(-amount_fen),0) AS fen "
                        "FROM ledger WHERE kind='usage' AND created>=? AND created<?", (t0, t1))[0]
        top = [dict(r) for r in self._q("SELECT user_id, SUM(-amount_fen) AS fen, COUNT(*) AS calls FROM ledger "
                                        "WHERE kind='usage' AND created>=? AND created<? GROUP BY user_id ORDER BY fen DESC LIMIT 5", (t0, t1))]
        return {'day': day, 'requests': metrics.get('requests', 0), 'server_errors': metrics.get('5xx', 0),
                'model_calls': usage['calls'], 'active_users': usage['users'], 'charged_fen': usage['fen'],
                'top_users': top, 'errors': len(errs), 'recent_errors': errs[:10]}

    # ---------- 用户 ----------
    def create_user(self, name, settings, user_id=None, region=None):
        uid = user_id or new_id()
        region = region or settings.default_region
        cap = settings.default_monthly_cap_fen_intl if region == 'intl' else settings.default_monthly_cap_fen
        self._q('INSERT INTO users (id, name, created, monthly_cap_fen, auto_topup_below_fen, auto_topup_amount_fen, region) VALUES (?,?,?,?,?,?,?)',
                (uid, name, time.time(), cap, settings.default_auto_topup_below_fen, settings.default_auto_topup_amount_fen, region))
        for did, dname, room, kind, state in DEMO_DEVICES:
            self._q('INSERT INTO devices VALUES (?,?,?,?,?,?)', (did, uid, dname, room, kind, json.dumps(state)))
        return uid

    def user_ids(self):
        return [r['id'] for r in self._q('SELECT id FROM users')]

    def user(self, uid):
        rows = self._q('SELECT * FROM users WHERE id=?', (uid,))
        return dict(rows[0]) if rows else None

    def update_user(self, uid, **fields):
        allowed = {'name', 'monthly_cap_fen', 'auto_topup', 'auto_topup_below_fen', 'auto_topup_amount_fen', 'small_task_limit_fen', 'region'}
        for k, v in fields.items():
            if k in allowed:
                self._q(f'UPDATE users SET {k}=? WHERE id=?', (v, uid))

    # ---------- 账本 ----------
    def add_ledger(self, uid, kind, amount_fen, note=''):
        self._q('INSERT INTO ledger VALUES (?,?,?,?,?,?)', (new_id(), uid, kind, amount_fen, note, time.time()))
        self._q('UPDATE users SET balance_fen = balance_fen + ? WHERE id=?', (amount_fen, uid))

    def month_spent_fen(self, uid):
        t = time.localtime()
        start = time.mktime((t.tm_year, t.tm_mon, 1, 0, 0, 0, 0, 0, -1))
        rows = self._q("SELECT COALESCE(SUM(-amount_fen),0) AS s FROM ledger WHERE user_id=? AND kind='usage' AND created>=?", (uid, start))
        return rows[0]['s']

    def ledger(self, uid, limit=50):
        return [dict(r) for r in self._q('SELECT * FROM ledger WHERE user_id=? ORDER BY created DESC LIMIT ?', (uid, limit))]

    # ---------- 记忆 ----------
    def add_memory(self, uid, category, text, person=None):
        """person：这条是关于哪位家人的（声纹里的名字）；关于主人的 = None"""
        mid = new_id()
        self._q('INSERT INTO memories (id, user_id, category, text, created, person) VALUES (?,?,?,?,?,?)',
                (mid, uid, category, text, time.time(), person or None))
        return mid

    def memories(self, uid, person=...):
        """person 不传 = 全部；传名字 = 只要这个人的；传 None = 只要关于主人的"""
        if person is ...:
            return [dict(r) for r in self._q('SELECT * FROM memories WHERE user_id=? ORDER BY created', (uid,))]
        if person is None:
            return [dict(r) for r in self._q('SELECT * FROM memories WHERE user_id=? AND person IS NULL ORDER BY created', (uid,))]
        return [dict(r) for r in self._q('SELECT * FROM memories WHERE user_id=? AND person=? ORDER BY created', (uid, person))]

    def delete_memory(self, uid, mid, person=...):
        if person is ...:
            return self._q('DELETE FROM memories WHERE user_id=? AND id=? RETURNING id', (uid, mid))
        return self._q('DELETE FROM memories WHERE user_id=? AND id=? AND person=? RETURNING id', (uid, mid, person))

    # ---------- 待确认 ----------
    def add_pending(self, uid, kind, summary, payload):
        pid = new_id()
        self._q('INSERT INTO pending VALUES (?,?,?,?,?,?,?,?,?)', (pid, uid, kind, summary, json.dumps(payload, ensure_ascii=False), 'waiting', time.time(), None, None))
        return pid

    def pending(self, uid, status='waiting'):
        rows = self._q('SELECT * FROM pending WHERE user_id=? AND status=? ORDER BY created', (uid, status))
        return [dict(r, payload=json.loads(r['payload'])) for r in rows]

    def get_pending(self, uid, pid):
        rows = self._q('SELECT * FROM pending WHERE user_id=? AND id=?', (uid, pid))
        return dict(rows[0], payload=json.loads(rows[0]['payload'])) if rows else None

    def decide_pending(self, uid, pid, status, method=None):
        self._q('UPDATE pending SET status=?, decided=?, method=? WHERE user_id=? AND id=?', (status, time.time(), method, uid, pid))

    # ---------- 日历 / 随口记 ----------
    def add_event(self, uid, title, start, end, location=None):
        eid = new_id()
        self._q('INSERT INTO events (id, user_id, title, start, end, created, location) VALUES (?,?,?,?,?,?,?)',
                (eid, uid, title, start, end, time.time(), location or None))
        return eid

    def events(self, uid, day_prefix=None):
        if day_prefix:
            rows = self._q('SELECT * FROM events WHERE user_id=? AND start LIKE ? ORDER BY start', (uid, day_prefix + '%'))
        else:
            rows = self._q('SELECT * FROM events WHERE user_id=? ORDER BY start', (uid,))
        return [dict(r) for r in rows]

    def delete_event(self, uid, eid):
        self._q('DELETE FROM events WHERE user_id=? AND id=?', (uid, eid))

    def add_note(self, uid, text, due=None):
        nid = new_id()
        self._q('INSERT INTO notes VALUES (?,?,?,?,?,?)', (nid, uid, text, due, 0, time.time()))
        return nid

    def notes(self, uid):
        return [dict(r) for r in self._q('SELECT * FROM notes WHERE user_id=? AND done=0 ORDER BY created', (uid,))]

    # ---------- 智能家居 ----------
    def devices(self, uid):
        return [dict(r, state=json.loads(r['state'])) for r in self._q('SELECT * FROM devices WHERE user_id=?', (uid,))]

    def set_device_state(self, uid, did, state):
        self._q('UPDATE devices SET state=? WHERE user_id=? AND id=?', (json.dumps(state), uid, did))

    # ---------- 对话（一段对话内只追加，不改历史） ----------
    def session(self, uid):
        rows = self._q('SELECT * FROM sessions WHERE user_id=?', (uid,))
        if not rows:
            return [], 0.0
        return json.loads(rows[0]['messages']), rows[0]['updated']

    def save_session(self, uid, messages):
        self._q('INSERT OR REPLACE INTO sessions VALUES (?,?,?)', (uid, json.dumps(messages, ensure_ascii=False), time.time()))

    # ---------- 交给手机去做的事（比如用微信发消息） ----------
    # 状态：queued 等手机来取 → sending 手机正在发 → sent 发出去了 / failed 没发出去
    def add_phone_task(self, uid, kind, payload):
        tid = new_id()
        now = time.time()
        self._q('INSERT INTO phone_tasks VALUES (?,?,?,?,?,?,?,?,?)', (tid, uid, kind, json.dumps(payload, ensure_ascii=False), 'queued', None, None, now, now))
        return tid

    def take_phone_tasks(self, uid):
        """手机来取活：把排着队的都标成「正在发」并交出去"""
        rows = self._q("UPDATE phone_tasks SET status='sending', updated=? WHERE user_id=? AND status='queued' RETURNING *", (time.time(), uid))
        return sorted((dict(r, payload=json.loads(r['payload'])) for r in rows), key=lambda r: r['created'])

    def phone_task(self, uid, tid):
        rows = self._q('SELECT * FROM phone_tasks WHERE user_id=? AND id=?', (uid, tid))
        return dict(rows[0], payload=json.loads(rows[0]['payload'])) if rows else None

    def finish_phone_task(self, uid, tid, ok, route=None, error=None):
        self._q('UPDATE phone_tasks SET status=?, route=?, error=?, updated=? WHERE user_id=? AND id=?',
                ('sent' if ok else 'failed', route, error, time.time(), uid, tid))

    def failed_phone_tasks(self, uid, since):
        rows = self._q("SELECT * FROM phone_tasks WHERE user_id=? AND status='failed' AND updated>=? ORDER BY updated", (uid, since))
        return [dict(r, payload=json.loads(r['payload'])) for r in rows]

    # ---------- 微信 ClawBot 绑定（在微信里跟伊芙说话） ----------
    def link_wechat(self, uid, bot_token, base_url):
        self._q('INSERT OR REPLACE INTO wechat_links VALUES (?,?,?,?,?,?,?)', (uid, bot_token, base_url, '', None, None, time.time()))

    def wechat_link(self, uid):
        rows = self._q('SELECT * FROM wechat_links WHERE user_id=?', (uid,))
        return dict(rows[0]) if rows else None

    def update_wechat(self, uid, **fields):
        for k, v in fields.items():
            if k in ('cursor', 'peer', 'context_token') and v is not None:
                self._q(f'UPDATE wechat_links SET {k}=? WHERE user_id=?', (v, uid))

    def wechat_users(self):
        return [r['user_id'] for r in self._q('SELECT user_id FROM wechat_links')]

    # ---------- 收到的消息（手机或挂坠转过来的微信、短信通知） ----------
    def add_inbox(self, uid, app, sender, text, at=None):
        mid = new_id()
        self._q('INSERT INTO inbox VALUES (?,?,?,?,?,?,?)', (mid, uid, app, sender, text, at or time.time(), 0))
        return mid

    def inbox(self, uid, unread_only=True, limit=50):
        sql = 'SELECT * FROM inbox WHERE user_id=?' + (' AND read=0' if unread_only else '') + ' ORDER BY at LIMIT ?'
        return [dict(r) for r in self._q(sql, (uid, limit))]

    def mark_inbox_read(self, uid, ids):
        for mid in ids:
            self._q('UPDATE inbox SET read=1 WHERE user_id=? AND id=?', (uid, mid))

    # ---------- 她做过的事 ----------
    # ---------- 给设备的命令（放歌、闹钟、导航提示……） ----------
    # target：sphere（球）、pendant（挂坠）、any（正在说话的那个，放歌用，随对话一起交过去）。
    # 球和挂坠自己定时来取（GET /v1/users/{id}/device_cmds?target=…），所以在微信里说的、或者走在路上要提醒的，也能送到。
    def add_device_cmd(self, uid, cmd, target='any'):
        cid = new_id()
        self._q('INSERT INTO device_cmds VALUES (?,?,?,?,NULL,?)',
                (cid, uid, json.dumps(cmd, ensure_ascii=False), time.time(), target))
        return cid

    def take_device_cmds(self, uid, target=None):
        """取走命令；target = None 取全部"""
        if target is None:
            rows = self._q('UPDATE device_cmds SET taken=? WHERE user_id=? AND taken IS NULL RETURNING id, cmd, created',
                           (time.time(), uid))
        else:
            rows = self._q('UPDATE device_cmds SET taken=? WHERE user_id=? AND taken IS NULL AND target=? RETURNING id, cmd, created',
                           (time.time(), uid, target))
        return [{'id': r['id'], **json.loads(r['cmd'])} for r in sorted(rows, key=lambda r: r['created'])]

    # ---------- 零碎的设置和状态（闹钟、城市、做到第几步……） ----------
    def kv(self, uid, key, default=None):
        r = self._q('SELECT value FROM kv WHERE user_id=? AND key=?', (uid, key))
        return json.loads(r[0]['value']) if r else default

    def set_kv(self, uid, key, value):
        self._q('INSERT OR REPLACE INTO kv VALUES (?,?,?)', (uid, key, json.dumps(value, ensure_ascii=False)))

    # ---------- 每台设备自己的钥匙 ----------
    # 球、挂坠来取命令、报状态用自己的钥匙，不用大脑的总密码：一台丢了，只作废它那一把，别的设备和总密码都不受影响。
    def issue_device_key(self, uid, device):
        key = 'dk_' + secrets.token_urlsafe(24)
        self._q('DELETE FROM device_keys WHERE user_id=? AND device=?', (uid, device))   # 一台设备只留最新的一把
        self._q('INSERT INTO device_keys VALUES (?,?,?,?)', (key, uid, device, time.time()))
        return key

    def device_key_user(self, key):
        r = self._q('SELECT user_id FROM device_keys WHERE key=?', (key,))
        return r[0]['user_id'] if r else None

    def device_keys(self, uid):
        return [{'device': r['device'], 'created': r['created'], 'tail': r['key'][-4:]}
                for r in self._q('SELECT * FROM device_keys WHERE user_id=? ORDER BY created', (uid,))]

    def revoke_device_key(self, uid, device):
        return len(self._q('DELETE FROM device_keys WHERE user_id=? AND device=? RETURNING key', (uid, device))) > 0

    # ---------- 手机 App 的登录：伊芙当面给一个 6 位配对码，App 输进去换一把自己的钥匙 ----------
    PAIR_TTL = 300

    def new_pair_code(self, uid):
        self._q('DELETE FROM pair_codes WHERE user_id=? OR expires<?', (uid, time.time()))   # 一个用户同时只有一个码
        while True:
            code = f'{secrets.randbelow(10 ** 6):06d}'
            if not self._q('SELECT 1 FROM pair_codes WHERE code=?', (code,)):
                break
        self._q('INSERT INTO pair_codes VALUES (?,?,?)', (code, uid, time.time() + self.PAIR_TTL))
        return code

    def redeem_pair_code(self, code, name):
        """配对码换钥匙；码只能用一次。返回 (用户, 钥匙) 或 None。"""
        r = self._q('DELETE FROM pair_codes WHERE code=? AND expires>=? RETURNING user_id', (code, time.time()))
        if not r:
            return None
        uid, token = r[0]['user_id'], 'at_' + secrets.token_urlsafe(32)
        now = time.time()
        self._q('INSERT INTO app_tokens (token, id, user_id, name, created, last_used) VALUES (?,?,?,?,?,?)',
                (token, uuid.uuid4().hex[:8], uid, name or '手机', now, now))
        return uid, token

    APP_TOKEN_IDLE = 90 * 86400          # App 钥匙 90 天没用过就失效（手机丢了没发现也不会一直能用）

    def app_token_user(self, token):
        r = self._q('SELECT user_id, created, last_used FROM app_tokens WHERE token=?', (token,))
        if not r:
            return None
        now, last = time.time(), r[0]['last_used'] or r[0]['created']
        if now - last > self.APP_TOKEN_IDLE:
            self._q('DELETE FROM app_tokens WHERE token=?', (token,))
            return None
        if now - last > 3600:                                       # 一小时记一次就够
            self._q('UPDATE app_tokens SET last_used=? WHERE token=?', (now, token))
        return r[0]['user_id']

    def app_tokens(self, uid):
        return [{'id': r['id'], 'name': r['name'], 'created': r['created'], 'last_used': r['last_used']}
                for r in self._q('SELECT * FROM app_tokens WHERE user_id=? ORDER BY created', (uid,))]

    def revoke_app_token(self, uid, tid):
        return len(self._q('DELETE FROM app_tokens WHERE user_id=? AND id=? RETURNING id', (uid, tid))) > 0

    # ---------- 声纹（只存特征，不存录音；设了 EVE_DATA_KEY 就加密存） ----------
    def _seal(self, obj):
        raw = json.dumps(obj)
        f = _fernet()
        return 'enc:' + f.encrypt(raw.encode()).decode() if f else raw

    def _unseal(self, text):
        if text.startswith('enc:'):
            f = _fernet()
            if not f:
                raise RuntimeError('声纹是加密存的：要设 EVE_DATA_KEY 才能读')
            text = f.decrypt(text[4:].encode()).decode()
        return json.loads(text)

    def add_voiceprint(self, uid, name, role, embedding):
        vid = new_id()
        self._q('DELETE FROM voiceprints WHERE user_id=? AND name=?', (uid, name))     # 同一个人重录：换掉旧的
        self._q('INSERT INTO voiceprints VALUES (?,?,?,?,?,?)', (vid, uid, name, role, self._seal(embedding), time.time()))
        return vid

    def voiceprints(self, uid, with_embedding=False):
        rows = self._q('SELECT * FROM voiceprints WHERE user_id=? ORDER BY created', (uid,))
        return [{'id': r['id'], 'name': r['name'], 'role': r['role'], 'created': r['created'],
                 **({'embedding': self._unseal(r['embedding'])} if with_embedding else {})} for r in rows]

    def delete_voiceprint(self, uid, vid=None, name=None):
        r = self._q('DELETE FROM voiceprints WHERE user_id=? AND (id=? OR name=?) RETURNING id', (uid, vid, name))
        return len(r) > 0

    def voice_key(self, uid, renew=False):
        """小智服务端来认人时带的钥匙（只能用在声纹接口上）"""
        r = self._q('SELECT key FROM voice_keys WHERE user_id=?', (uid,))
        if r and not renew:
            return r[0]['key']
        key = 'vk_' + secrets.token_urlsafe(24)
        self._q('INSERT OR REPLACE INTO voice_keys VALUES (?,?)', (key, uid))
        return key

    def voice_key_user(self, key):
        r = self._q('SELECT user_id FROM voice_keys WHERE key=?', (key,))
        return r[0]['user_id'] if r else None

    # ---------- 正在放的歌 ----------
    def music(self, uid):
        r = self._q('SELECT * FROM music_state WHERE user_id=?', (uid,))
        if not r:
            return {'track': None, 'queue': [], 'status': 'stopped'}
        return {'track': json.loads(r[0]['track']) if r[0]['track'] else None, 'queue': json.loads(r[0]['queue'] or '[]'),
                'status': r[0]['status']}

    def set_music(self, uid, track, queue, status):
        self._q('INSERT OR REPLACE INTO music_state VALUES (?,?,?,?,?)',
                (uid, json.dumps(track, ensure_ascii=False) if track else None, json.dumps(queue, ensure_ascii=False), status, time.time()))

    def log_action(self, uid, text, undo=None):
        self._q('INSERT INTO actions_log VALUES (?,?,?,?,?)', (new_id(), uid, text, json.dumps(undo, ensure_ascii=False) if undo else None, time.time()))

    def actions(self, uid, limit=50):
        rows = self._q('SELECT * FROM actions_log WHERE user_id=? ORDER BY created DESC LIMIT ?', (uid, limit))
        return [dict(r, undo=json.loads(r['undo']) if r['undo'] else None) for r in rows]
