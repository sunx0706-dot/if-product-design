"""调用 Claude。单独放一层，测试时可以换成假的模型，不花钱、不联网。"""
import anthropic


class ClaudeLLM:
    def __init__(self, settings, client=None):
        self.settings = settings
        # 不传 key 时，SDK 会自己读环境变量 ANTHROPIC_API_KEY
        self.client = client or anthropic.Anthropic()

    def create(self, system, messages, tools):
        kwargs = dict(
            model=self.settings.model,
            max_tokens=self.settings.max_tokens,
            system=system,
            messages=messages,
            output_config={'effort': self.settings.effort},
            # 对话历史也缓存（自动打在最后一条消息上）：同一段对话里下一句只按缓存读的价钱算之前说过的话
            cache_control={'type': 'ephemeral'},
            # 模型因安全原因拒答时，服务端自动换一个合适的模型接着答
            betas=['server-side-fallback-2026-07-01'],
            fallbacks='default',
        )
        if tools:
            kwargs['tools'] = tools
        return self.client.beta.messages.create(**kwargs)


def dump_blocks(content):
    """把模型返回的内容块原样转成可存储的 dict（思考块也原样保留，下次原样传回）。"""
    out = []
    for b in content:
        out.append(b if isinstance(b, dict) else b.model_dump(mode='json', exclude_none=True))
    return out
