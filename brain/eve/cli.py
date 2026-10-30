"""在电脑终端里直接跟 IF 说话（不用设备），用来试她的性格和本事。

用法（先设置 ANTHROPIC_API_KEY）：python -m eve.cli
  直接打字 = 对她说话
  /确认 编号 指纹|面容|口头   /取消 编号   /待确认   /记忆   /做过的事   /余额   /设备   /退出
"""
from . import tools
from .agent import Agent
from .config import Settings
from .llm import ClaudeLLM
from .store import Store

METHODS = {'指纹': 'fingerprint', '面容': 'face_id', '口头': 'voice'}


def main():
    settings = Settings()
    store = Store(settings.db_path)
    uid = 'me'
    if not store.user(uid):
        store.create_user('我', settings, user_id=uid)
        store.add_ledger(uid, 'topup', 2000, '试用赠送')
    agent = Agent(store, settings, ClaudeLLM(settings))
    print('IF 在听。/退出 结束。')
    while True:
        try:
            line = input('你：').strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        cmd, *args = line.split()
        try:
            if cmd == '/退出':
                break
            elif cmd == '/确认' and len(args) == 2:
                p = tools.confirm(store, uid, args[0], METHODS.get(args[1], args[1]))
                print(f'  ✓ 已确认：{p["summary"]}')
            elif cmd == '/取消' and args:
                tools.cancel(store, uid, args[0])
                print('  已取消')
            elif cmd == '/待确认':
                for p in store.pending(uid):
                    print(f'  {p["id"]}  {p["summary"]}')
            elif cmd == '/记忆':
                for m in store.memories(uid):
                    print(f'  {m["id"]}  [{m["category"]}] {m["text"]}')
            elif cmd == '/做过的事':
                for a in store.actions(uid, 10):
                    print(f'  {a["text"]}')
            elif cmd == '/余额':
                u = store.user(uid)
                print(f'  余额 ¥{u["balance_fen"] / 100:.2f}，本月已用 ¥{store.month_spent_fen(uid) / 100:.2f}')
            elif cmd == '/设备':
                for d in store.devices(uid):
                    print(f'  {d["id"]}  {d["name"]}  {d["state"]}')
            else:
                out = agent.handle(uid, line)
                print(f'IF ({out["face"]})：{out["reply"]}   [花费 ¥{out["cost_fen"] / 100:.2f}]')
                for p in out.get('new_pending', []):
                    print(f'  ⏳ 等你确认 {p["id"]}：{p["summary"]}   → /确认 {p["id"]} 指纹')
        except tools.ToolError as e:
            print('  ✗', e)


if __name__ == '__main__':
    main()
