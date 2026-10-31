"""中国的用户用通义千问（阿里云百炼的 OpenAI 兼容接口），海外用 Claude（llm.py）。

大脑里的对话都按 Claude 的格式存（内容块、tool_use / tool_result）。这里每次调用时翻成千问要的格式，
回来的结果再翻回 Claude 的样子，所以对话、工具、计费的代码不用分两套。

千问 Max（qwen3-max）只有不思考的模式，回答快，适合语音。设 DASHSCOPE_API_KEY（百炼控制台里拿）。
"""
import json
import os
from types import SimpleNamespace

import httpx


def _blocks_text(blocks):
    return ''.join(b.get('text', '') for b in blocks if b.get('type') == 'text')


def to_openai(system, messages, tools):
    """Claude 格式 → OpenAI 格式（千问用这个）"""
    out = [{'role': 'system', 'content': _blocks_text(system) if isinstance(system, list) else system}]
    for m in messages:
        content = m['content'] if isinstance(m['content'], list) else [{'type': 'text', 'text': m['content']}]
        if m['role'] == 'assistant':
            calls = [{'id': b['id'], 'type': 'function',
                      'function': {'name': b['name'], 'arguments': json.dumps(b.get('input') or {}, ensure_ascii=False)}}
                     for b in content if b.get('type') == 'tool_use']
            msg = {'role': 'assistant', 'content': _blocks_text(content) or None}
            if calls:
                msg['tool_calls'] = calls
            out.append(msg)
            continue
        # 用户这一条：工具结果先放（必须紧跟在调用它们的那条后面），再放说的话
        for b in content:
            if b.get('type') == 'tool_result':
                c = b.get('content')
                text = c if isinstance(c, str) else _blocks_text(c or [])
                out.append({'role': 'tool', 'tool_call_id': b['tool_use_id'], 'content': ('出错：' if b.get('is_error') else '') + text})
        text = _blocks_text(content)
        if text:
            out.append({'role': 'user', 'content': text})
    fns = [{'type': 'function', 'function': {'name': t['name'], 'description': t.get('description', ''),
                                             'parameters': t['input_schema']}} for t in tools or []]
    return out, fns


def from_openai(data):
    """千问的回答 → Claude 的样子（content 块 + stop_reason + usage）"""
    choice = data['choices'][0]
    msg = choice.get('message') or {}
    blocks = []
    if msg.get('content'):
        blocks.append({'type': 'text', 'text': msg['content']})
    for c in msg.get('tool_calls') or []:
        try:
            args = json.loads(c['function'].get('arguments') or '{}')
        except ValueError:
            args = {}
        blocks.append({'type': 'tool_use', 'id': c['id'], 'name': c['function']['name'], 'input': args})
    finish = choice.get('finish_reason')
    stop = 'tool_use' if msg.get('tool_calls') else 'refusal' if finish == 'content_filter' else 'end_turn'
    u = data.get('usage') or {}
    cached = ((u.get('prompt_tokens_details') or {}).get('cached_tokens')) or 0
    usage = SimpleNamespace(provider='qwen', input_tokens=(u.get('prompt_tokens') or 0) - cached, cache_read_input_tokens=cached,
                            cache_creation_input_tokens=0, output_tokens=u.get('completion_tokens') or 0)
    return SimpleNamespace(content=blocks, stop_reason=stop, usage=usage)


class QwenLLM:
    def __init__(self, settings, client=None):
        self.settings = settings
        self.client = client or httpx.Client(timeout=60)

    def create(self, system, messages, tools):
        msgs, fns = to_openai(system, messages, tools)
        body = {'model': self.settings.qwen_model, 'messages': msgs}
        if fns:
            body['tools'] = fns
        r = self.client.post(self.settings.qwen_base_url.rstrip('/') + '/chat/completions', json=body,
                             headers={'Authorization': f'Bearer {os.environ.get("DASHSCOPE_API_KEY", "")}'})
        if r.status_code == 400 and 'data_inspection_failed' in r.text:
            # 百炼的内容审核没通过：当成「这个帮不了」，不当出错
            return SimpleNamespace(content=[], stop_reason='refusal',
                                   usage=SimpleNamespace(provider='qwen', input_tokens=0, output_tokens=0,
                                                         cache_read_input_tokens=0, cache_creation_input_tokens=0))
        r.raise_for_status()
        return from_openai(r.json())
