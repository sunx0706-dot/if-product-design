"""在服务器上看「每日小结」：python -m eve.report [YYYY-MM-DD]（不填 = 今天）"""
import sys
import time

from .config import Settings
from .store import Store


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else time.strftime('%Y-%m-%d')
    r = Store(Settings().db_path).report(day)
    print(f'伊芙大脑 {r["day"]}')
    print(f'  请求 {r["requests"]} 次，出错 {r["server_errors"]} 次')
    print(f'  {r["active_users"]} 个人在用，调模型 {r["model_calls"]} 次，扣了 ¥{r["charged_fen"] / 100:.2f}')
    for u in r['top_users']:
        print(f'    {u["user_id"]}：¥{u["fen"] / 100:.2f}（{u["calls"]} 次）')
    if r['recent_errors']:
        print('  最近的错：')
        for e in r['recent_errors']:
            print(f'    {time.strftime("%H:%M:%S", time.localtime(e["at"]))}  {e["place"]}  {e["message"]}')


if __name__ == '__main__':
    main()
