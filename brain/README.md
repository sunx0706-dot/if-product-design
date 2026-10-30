# 伊芙的大脑（云端后端，第一版）

伊芙说的每一句话、办的每一件事，都从这里过：

```
设备听到一句话 → 大脑调用 Claude → 需要时用工具办事 → 回一句话 + 一个表情 → 设备念出来、眼睛变表情
```

## 已经能做的

| 能力 | 说明 |
| --- | --- |
| 对话 | 伊芙的性格、口语化短回答；每句话开头带一个表情，设备用它切换眼睛 |
| 日程 | 查某天日程、加日程（能撤销） |
| 随口记 | 「提醒我买创可贴」这类待办 |
| 智能家居 | 开关灯、调亮度、空调温度、窗帘（现在是演示设备，以后接米家 / HomeKit / Matter） |
| 付款 | 只会生成「等你确认」；**只认指纹或面容**，确认后才付（现在是模拟付款，以后接支付服务商） |
| 发消息 | 同样先等确认，口头说「确认」也行 |
| 放歌 | 「放一首晴天」「随便放点」「下一首」「暂停」「继续」；球上显示这首歌的专辑封面，慢慢绕着球转，颜色从封面上融化下来（见下面「放歌」） |
| 记忆 | 记住人、习惯、地点、约定；每条都能删，删了就真没了 |
| 身份 | 主人什么都能做；家人只能用基础功能；访客只能聊天（身份由设备上的声纹识别传进来） |
| 计费 | 按实际用量扣余额（人民币「分」）；余额低自动充值；到月上限就停 |
| 她做过的事 | 每个改了东西的操作都有记录，能撤销的可以一键撤销 |

这些规则写在代码里，不靠模型自觉：就算模型想直接付款，代码也只会生成待确认。

## 在电脑上试（需要一个 Claude 接口密钥）

```bash
cd brain
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=你的密钥
python -m eve.cli
```

然后直接打字跟她说话，比如「把客厅灯调暗一点」「帮我订明晚湖边那家酒店，468」。
付款会显示一个编号，输入 `/确认 编号 指纹` 才会「付」。其他命令：`/待确认` `/记忆` `/做过的事` `/余额` `/设备`。

## 跑成服务（给设备和 App 用）

```bash
export ANTHROPIC_API_KEY=你的密钥
export EVE_TOKEN=自己设一个长密码      # 所有请求都要带 Authorization: Bearer 这个密码
uvicorn eve.server:create_app --factory --host 0.0.0.0 --port 8000
```

打开 `http://服务器地址:8000/docs` 能看到所有接口并直接试。主要接口：

| 接口 | 用途 |
| --- | --- |
| `POST /v1/users` | 新建用户 |
| `POST /v1/users/{id}/chat` | 说一句话（`text`、`role`、`speaker`），返回 `reply`、`face`、`pending` |
| `POST /v1/users/{id}/pending/{pid}/confirm` | 确认：`method` = `fingerprint` / `face_id` / `voice` |
| `GET /v1/users/{id}/memories`、`DELETE …/memories/{mid}` | 看记忆、删记忆 |
| `GET /v1/users/{id}/actions`、`POST …/actions/{aid}/undo` | 她做过的事、撤销 |
| `POST /v1/users/{id}/topup`、`PATCH /v1/users/{id}` | 充值、改月上限和自动充值 |
| `POST /v1/chat/completions` | 给小智服务端用的兼容接口（见下） |

## 接上买来的小智 AI（计划，待实测）

小智设备负责听和说（语音识别、语音合成在小智的开源服务端 `xiaozhi-esp32-server` 里），我们只替换它的「大模型」：

1. 在一台云服务器上同时跑小智服务端和这个大脑。
2. 在小智服务端的配置里，把大模型设成「OpenAI 兼容」类型，地址填 `http://127.0.0.1:8000/v1`，密钥填 `EVE_TOKEN`，并让它在请求里带上用户编号（`user` 字段或 `X-Eve-User` 头）。
3. 把小智固件里设备烧录的服务器地址指向你的小智服务端。

小智服务端的具体配置项要等设备到手后按它的版本核对，这一步我会再写一份图文步骤。

### 表情怎么传到球上（38 个表情都能用）

小智服务端只看回答里的**第一个 emoji** 决定表情，它自己只认 21 个，不认识的一律当「开心」。所以：

- 大脑每句回答最前面放一个 emoji（每个表情一个，表在 `eve/faces.py`）。emoji 不会被念出来。
- 和小智标准表情对得上的（开心、难过、亲亲……21 个）用小智认识的 emoji，没打补丁也能对上。
- 伊芙特有的（问号、星星眼、晕乎乎、委屈……）要给小智服务端打一个小补丁才认识：

```bash
python3 brain/xiaozhi-server/patch_emotions.py /path/to/xiaozhi-esp32-server
```

补丁只改它的 `core/utils/textUtils.py`：在 emoji 对照表后面加上伊芙的 38 个 emoji → 伊芙的表情名；球里的程序直接认这些名字。
小智服务端更新后重新跑一次就行（重复运行不会加两份）。

## 设置项（环境变量）

`EVE_MODEL`（默认 claude-opus-5-5）、`EVE_EFFORT`（默认 low，语音对话要快）、`EVE_DB`（数据库文件）、`EVE_MARKUP`（服务费倍率，默认 1.2）、`EVE_MONTHLY_CAP_FEN`（默认月上限 8000 分）、`EVE_TZ`（默认 Asia/Shanghai）。完整列表见 `eve/config.py`。

模型因安全原因拒答时，会自动换一个合适的模型接着回答（服务端兜底，已默认打开）。

## 测试

```bash
pytest -q
```

测试用一个「按剧本回答」的假模型，不联网、不花钱：付款必须生物识别确认、家人不能付款、访客没有工具、撤销、记忆进提示词和删除、对话只追加不改写、计费与月上限、自动充值、网络接口和小智兼容接口。

## 还没做（下一版）

- 真实的日历、邮箱、出行、外卖账号授权（OAuth）
- 真实的智能家居接入（Matter / 米家 / HomeKit）
- 真实的支付和充值（支付服务商）
- 每个设备、每个用户单独的登录凭证（现在是一个总密码）
- 挂坠和底座之间的交接、回家复盘的推送

## 放歌

```
「放一首晴天」→ 大脑在曲库里找到歌 → 回小智服务端一个工具调用 eve_device（要念的话 + 放这首 + 封面小图）
            → 小智服务端的 eve_device 插件：念「好，放《晴天》」，接着把歌推给球；把封面交给球（MCP 工具 self.light.cover）
            → 球：封面贴在球上慢慢转（48 秒一圈），走过的地方颜色往下淌、晕开，整球都是封面的颜色；换歌时封面渐变
```

- **曲库**（`eve/music.py`，可以同时接好几个）：
  - 本地文件夹：`EVE_MUSIC_DIR=/srv/music`。文件名「歌手 - 歌名.mp3」，子文件夹名当专辑名，封面放同名 .jpg 或文件夹里的 cover.jpg；
  - 自己架的 Navidrome / Subsonic：`EVE_SUBSONIC_URL`、`EVE_SUBSONIC_USER`、`EVE_SUBSONIC_PASSWORD`（手机上也能用 Subsonic 客户端听同一个曲库）；
  - QQ 音乐、网易云音乐：要拿到它们开放平台的授权才能接（没有公开的播放接口），拿到后照 `Source` 写一个就行。
- **封面**：取中间的正方形，缩成 24×24（按面积平均，不会有锯齿），饱和度提一点（隔着熏黑球壳颜色会淡）。没有封面的歌按歌名生成一张两色渐变。
- **小智服务端**：把 `xiaozhi-server/eve_device.py` 复制到它的 `plugins_func/functions/`，Intent 用 `function_call`，functions 里加 `eve_device`，
  插件配置 `plugins.eve_device.url`（大脑地址）和 `token`（EVE_TOKEN）。歌放完插件自动要下一首；暂停记住放到哪儿，继续时接着放。
- 接口：`GET /v1/users/{id}/music`（正在放什么）、`POST /v1/users/{id}/music/next`（下一首，不经过模型）、
  `GET /v1/users/{id}/device_cmds`（没经过小智对话交代给设备的事，比如在微信里说「放首歌」）。
- 家人、客人也能点歌。

## 微信

- **在微信里跟伊芙说话**（`eve/wechat_bridge.py`）：接腾讯官方的「微信 ClawBot」（iLink Bot 接口）。
  `python3 -m eve.wechat_bridge login <用户 id>` 打印二维码，主人用微信扫一次；`python3 -m eve.wechat_bridge run` 一直收消息、回消息。
  打字或语音都行；回「确认」「取消」处理等着的事（付款除外）；伊芙也能主动在这里提醒主人。只能主人和伊芙之间来回，不能替主人发给别人。
- **读主人收到的微信、替主人回**：手机 App（安卓读通知）或挂坠（iPhone 蓝牙通知通道）把收到的微信转到 `POST /v1/users/{id}/inbox`；
  主人说「确认」后，要发的消息进手机任务队列，手机 App 用 `GET /v1/users/{id}/phone_tasks` 取走，用 Siri / 手机语音助手发出，再 `POST .../phone_tasks/{任务}/result` 回报。
