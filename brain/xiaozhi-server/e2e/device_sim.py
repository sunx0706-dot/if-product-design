# 模拟一台球：按小智设备的 websocket 协议连上小智服务端，像真设备一样说话（Opus 音频）、回应 MCP 工具调用，
# 把服务端发来的每条消息记下来
import os, pathlib
HERE = str(pathlib.Path(__file__).resolve().parent)
BRAIN = str(pathlib.Path(__file__).resolve().parents[2])
import asyncio, json, sys, time, wave
import numpy as np
import opuslib_next as opuslib
import websockets

URL = 'ws://127.0.0.1:8000/xiaozhi/v1/'
TOOLS = [  # 球在 eve_sphere_board.cc 里注册的工具（这里只列测试要用的）
    {'name': 'self.eve.link', 'description': '记住伊芙大脑的地址', 'inputSchema': {'type': 'object', 'properties': {
        'url': {'type': 'string'}, 'token': {'type': 'string'}, 'user': {'type': 'string'}}, 'required': ['url', 'token', 'user']}},
    {'name': 'self.eve.cmd', 'description': '伊芙大脑交给球的命令', 'inputSchema': {'type': 'object', 'properties': {
        'cmd': {'type': 'string'}}, 'required': ['cmd']}},
    {'name': 'self.light.cover', 'description': '封面', 'inputSchema': {'type': 'object', 'properties': {
        'cover': {'type': 'string'}, 'title': {'type': 'string'}}}},
]
log = []


def frames(path):
    with wave.open(path) as w:
        pcm = w.readframes(w.getnframes())
    enc = opuslib.Encoder(16000, 1, opuslib.APPLICATION_VOIP)
    step = 960 * 2                                   # 60 ms × 16 kHz × 16 位
    for i in range(0, len(pcm) - step + 1, step):
        yield enc.encode(pcm[i:i + step], 960)


async def run(script):
    hdr = {'device-id': 'aa:bb:cc:dd:ee:01', 'client-id': 'sim-1', 'protocol-version': '1', 'authorization': 'Bearer test'}
    async with websockets.connect(URL, additional_headers=hdr, max_size=None) as ws:
        await ws.send(json.dumps({'type': 'hello', 'version': 1, 'features': {'mcp': True}, 'transport': 'websocket',
                                  'audio_params': {'format': 'opus', 'sample_rate': 16000, 'channels': 1, 'frame_duration': 60}}))
        state = {'tts_stop': asyncio.Event()}

        async def reader():
            async for m in ws:
                if isinstance(m, bytes):
                    continue
                j = json.loads(m)
                log.append(j)
                if j.get('type') == 'tts' and j.get('state') == 'stop':
                    state['tts_stop'].set()
                if j.get('type') == 'mcp':
                    p = j['payload']
                    if 'method' not in p or 'id' not in p:
                        continue
                    if p['method'] == 'initialize':
                        res = {'protocolVersion': '2024-11-05', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'eve-sphere-sim', 'version': '1'}}
                    elif p['method'] == 'tools/list':
                        res = {'tools': TOOLS}
                    elif p['method'] == 'tools/call':
                        res = {'content': [{'type': 'text', 'text': '好了'}], 'isError': False}
                    else:
                        res = {}
                    await ws.send(json.dumps({'session_id': j.get('session_id', ''), 'type': 'mcp',
                                              'payload': {'jsonrpc': '2.0', 'id': p['id'], 'result': res}}))
        rd = asyncio.create_task(reader())
        await asyncio.sleep(2)
        for name, path in script:
            log.append({'_say': name})
            state['tts_stop'].clear()
            await ws.send(json.dumps({'type': 'listen', 'state': 'start', 'mode': 'manual'}))
            for f in frames(path):
                await ws.send(f)
                await asyncio.sleep(0.02)
            await ws.send(json.dumps({'type': 'listen', 'state': 'stop'}))
            try:
                await asyncio.wait_for(state['tts_stop'].wait(), 40)
            except asyncio.TimeoutError:
                log.append({'_timeout': name})
            await asyncio.sleep(1.5)
        rd.cancel()

script = [(a, f'{HERE}/say/{a}.wav') for a in sys.argv[1:]]
asyncio.run(run(script))
for j in log:
    if j.get('type') in ('stt', 'llm', 'mcp') or '_say' in j or '_timeout' in j or (j.get('type') == 'tts' and j.get('state') == 'sentence_start'):
        if j.get('type') == 'mcp' and j['payload'].get('method') in ('initialize', 'tools/list', None):
            continue
        print(json.dumps(j, ensure_ascii=False)[:300])
