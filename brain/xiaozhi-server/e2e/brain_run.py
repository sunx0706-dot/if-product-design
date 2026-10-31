# 端到端测试用的大脑：真的大脑代码，只把模型换成按关键词回答的假模型（这里没有模型密钥）
import os, pathlib
HERE = str(pathlib.Path(__file__).resolve().parent)
BRAIN = str(pathlib.Path(__file__).resolve().parents[2])
import os, sys, time
sys.path.insert(0, BRAIN)
os.environ['EVE_TOKEN'] = 'e2e-secret'
from types import SimpleNamespace
from eve.config import Settings
from eve.server import create_app
from eve.store import Store
from eve import voiceprint

class ScriptLLM:
    def create(self, system, messages, tools):
        last = messages[-1]['content']
        u = SimpleNamespace(input_tokens=1200, output_tokens=60, cache_creation_input_tokens=0, cache_read_input_tokens=0)
        if any(b.get('type') == 'tool_result' for b in last):
            return SimpleNamespace(content=[{'type': 'text', 'text': '[happy] 好的，办好了。'}], stop_reason='end_turn', usage=u)
        text = ''.join(b.get('text', '') for b in last if b.get('type') == 'text')
        open(HERE + '/heard.log', 'a').write(text + '\n')     # 记下大脑听到的话（含【说话人】）
        def tool(name, inp):
            return SimpleNamespace(content=[{'type': 'tool_use', 'id': 't1', 'name': name, 'input': inp}], stop_reason='tool_use', usage=u)
        names = [t['name'] for t in tools]
        if ('闹钟' in text or '报钟' in text) and 'alarm_set' in names:
            return tool('alarm_set', {'time': '07:30', 'label': '起床'})
        if '记住我的' in text and 'voiceprint_enroll' in names:
            return tool('voiceprint_enroll', {'name': '小林', 'role': 'owner'})
        if '难过' in text:
            return SimpleNamespace(content=[{'type': 'text', 'text': '[sad] 抱抱你。'}], stop_reason='end_turn', usage=u)
        return SimpleNamespace(content=[{'type': 'text', 'text': '[happy] 你好呀，我是伊芙。'}], stop_reason='end_turn', usage=u)

db = HERE + '/brain.db'
if os.path.exists(db): os.remove(db)
store = Store(db)
store.create_user('小林', Settings(), user_id='u1')
store.add_ledger('u1', 'topup', 5000, '测试')
old = open(HERE + '/voice_key.txt').read().strip() if os.path.exists(HERE + '/voice_key.txt') else ''
if old:
    store._q('INSERT OR REPLACE INTO voice_keys VALUES (?,?)', (old, 'u1'))
else:
    open(HERE + '/voice_key.txt', 'w').write(store.voice_key('u1'))
app = create_app(Settings(db_path=db), llm=ScriptLLM(), store=store,
                 voice_embedder=voiceprint.SherpaEmbedder(os.environ['EVE_VOICEPRINT_MODEL']))
import uvicorn
uvicorn.run(app, host='127.0.0.1', port=8100, log_level='warning')
