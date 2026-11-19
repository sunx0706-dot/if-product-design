# 伊芙的大脑（云端后端，第一版）

伊芙说的每一句话、办的每一件事，都从这里过：

```
设备听到一句话 → 大脑调用 Claude → 需要时用工具办事 → 回一句话 + 一个表情 → 设备念出来、眼睛变表情
```

## 已经能做的

| 能力 | 说明 |
| --- | --- |
| 对话 | 伊芙的性格、口语化短回答；每句话开头带一个表情，设备用它切换眼睛 |
| 日程 | 查某天日程、加日程（能撤销）：接主人自己的日历（CalDAV：iCloud、QQ 邮箱…），没接就存在大脑里 |
| 邮件 | 有没有新邮件、谁发的、念内容（IMAP：QQ、163、Gmail…；只看不动） |
| 随口记 | 「提醒我买创可贴」这类待办 |
| 智能家居 | 开关灯、调亮度、空调温度、窗帘、开关、风扇：接主人自己的 Home Assistant（米家、HomeKit、Matter 都经它）；没接就是演示设备 |
| 付款 | 只会生成「等你确认」；**只认指纹或面容**，确认后才付（现在是模拟付款，以后接支付服务商） |
| 发消息 | 同样先等确认，口头说「确认」也行 |
| 放歌 | 「放一首晴天」「随便放点」「下一首」「暂停」「继续」；整球是专辑封面颜色的海，封面浮在上面慢慢绕着球转（见下面「放歌」） |
| 记忆 | 记住人、习惯、地点、约定；每条都能删，删了就真没了 |
| 身份 | 主人什么都能做；家人只能用基础功能；访客只能聊天（身份由大脑里的声纹识别认出来，见下面「声纹」） |
| 认人和分寸 | 认出是谁：叫名字、家人自己的喜好记在他名下（记忆表多一列 `person`）、家人加的日程标名字；家人只知道「有几件等确认」，看不到内容和金额。`eve/presence.py`：10 分钟内听到过认不出的声音 = 有客人，消息、邮件只说谁发来的和几条；声音差一点到门槛、主人手机定位在「家」300 米内 = 算主人 |
| 像家里一员（`eve/companion.py`） | **家务共享记录**（chore_log / chore_check：谁、几点喂的狗、吃的药）；**越处越熟**（认识天数 + 说过的话 → 刚认识 / 熟悉了 / 老朋友，说话和表情跟着变；第 7、30、100、200、365 天提一句纪念日）；**看到人就开灯**（auto_lights：球报 `POST /v1/users/{id}/presence` arrived / empty，天黑来人开选好的 Home Assistant 灯、没人 30 分钟关伊芙开的灯）；**出门提醒**（日程带地点 → 高德按路况算开车时间，提前 10 分钟提醒，下雨提醒带伞；挂坠戴着就从挂坠说，不然从球说；后台每 5 分钟查一次，`EVE_REMINDERS=0` 关掉） |
| 球的待机 | `GET /v1/users/{id}/glance`：下一个日程还有几分钟（不给标题），球每 5 分钟取一次，走近了显示 |
| 计费 | 按实际用量扣余额（人民币「分」）；余额低自动充值；到月上限就停 |
| 她做过的事 | 每个改了东西的操作都有记录，能撤销的可以一键撤销 |

这些规则写在代码里，不靠模型自觉：就算模型想直接付款，代码也只会生成待确认。

## 在电脑上试（需要一个 Claude 接口密钥）

```bash
cd brain
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=你的密钥          # 海外用户（Claude）
export DASHSCOPE_API_KEY=百炼的密钥        # 中国用户（千问 Max）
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
| `GET /voiceprint/health`、`POST /voiceprint/identify` | 给小智服务端认人用的声纹接口（见「声纹」） |
| `GET /v1/users/{id}/voiceprints`、`DELETE …/voiceprints/{vid}` | 看声纹、删声纹 |

## 接上小智服务端（已经实际跑通，见 `xiaozhi-server/e2e/`）

小智设备负责听和说，语音识别、语音合成在小智的开源服务端 `xiaozhi-esp32-server` 里；我们只把它的「大模型」换成伊芙的大脑，再装一个插件、打一个小补丁。
2026-10-31 用真的小智服务端 + 模拟的球跑过一遍整条链路（说话 → 认人 → 大脑 → 表情和命令回到设备），步骤如下：

1. 同一台服务器上跑小智服务端和这个大脑（大脑别和小智抢 8000 端口，比如 `--port 8100`）。
2. 小智服务端的 `data/.config.yaml`（完整的例子：`xiaozhi-server/e2e/xiaozhi-config.yaml`）：

```yaml
selected_module:
  LLM: EveLLM
  Intent: function_call
Intent:
  function_call:
    type: function_call
    functions: [eve_device]
LLM:
  EveLLM:
    type: openai
    base_url: http://127.0.0.1:8100/v1/u/<用户编号>   # 小智不带用户编号，所以放在地址里
    model_name: eve
    api_key: <EVE_TOKEN>
plugins:
  eve_device:
    url: http://127.0.0.1:8100
    token: <EVE_TOKEN>
voiceprint:                                          # 见上面「声纹」
  url: <POST /v1/users/{id}/voice_key 拿到的地址>
  speakers: ["owner,主人,伊芙的主人", "family,家人,主人的家人"]
  similarity_threshold: 0.1
```

3. 把 `xiaozhi-server/eve_device.py` 拷进小智的 `plugins_func/functions/`，跑一次 `python3 xiaozhi-server/patch_emotions.py <小智服务端文件夹>`（小智升级后再跑一次）。
4. 小智固件里设备烧录的服务器地址指向你的小智服务端。

### 表情怎么传到球上（46 个表情都能用）

小智服务端只看回答里的**第一个 emoji** 决定表情，它自己只认 21 个，不认识的一律当「开心」。所以：

- 大脑每句回答最前面放一个 emoji（每个表情一个，表在 `eve/faces.py`）。emoji 不会被念出来。
- 和小智标准表情对得上的（开心、难过、亲亲……21 个）用小智认识的 emoji，没打补丁也能对上。
- 伊芙特有的（问号、星星眼、晕乎乎、委屈……）要给小智服务端打一个小补丁才认识：

```bash
python3 brain/xiaozhi-server/patch_emotions.py /path/to/xiaozhi-esp32-server
```

补丁只改它的 `core/utils/textUtils.py`：在 emoji 对照表后面加上伊芙的 46 个 emoji → 伊芙的表情名；球里的程序直接认这些名字。
小智服务端更新后重新跑一次就行（重复运行不会加两份）。

## 设置项（环境变量）

`EVE_MODEL`（默认 claude-opus-5-5）、`EVE_EFFORT`（默认 low，语音对话要快）、`EVE_DB`（数据库文件）、`EVE_MARKUP`（服务费倍率，默认 1.2）、`EVE_MONTHLY_CAP_FEN`（默认月上限 8000 分）、`EVE_TZ`（默认 Asia/Shanghai）。完整列表见 `eve/config.py`。

模型因安全原因拒答时，会自动换一个合适的模型接着回答（服务端兜底，已默认打开）。

## 用哪个模型、每家每天大概花多少钱

**中国的用户用通义千问 Max（`qwen3-max`），海外的用户用 Claude Opus 5.5。** 每个用户建的时候定地区：`POST /v1/users` 带 `region`
（`cn` / `intl`，不填按 `EVE_DEFAULT_REGION`，默认 `cn`）。千问走阿里云百炼的 OpenAI 兼容接口（`eve/qwen.py`），要设 `DASHSCOPE_API_KEY`；
没设时中国用户也用 Claude。对话、工具、记忆、计费都是同一套，`qwen.py` 每次把格式翻过去、翻回来。

估算（`cost_estimate.py`，一句话约：工具说明 + 人设 5 千 token、时间和记忆 350、之前说的话平均 1,500；三句里一句要用工具）。含 1.2 倍服务费：

| 用得多少 | 中国：千问 Max | 海外：Claude Opus 5.5 |
| --- | --- | --- |
| 少用：每天 10 句 | 约 ¥3 / 月 | 约 ¥42 / 月 |
| 一般：每天 30 句 | 约 **¥9 / 月** | 约 **¥127 / 月** |
| 多用：每天 80 句 | 约 ¥23 / 月 | 约 ¥314 / 月 |

千问便宜这么多：单价低（北京，32K 以内输入 2.5 元、输出 10 元每百万 token，缓存命中按 20%），而且千问 Max 不思考，每句只出约 80 token；
Opus 5.5 的思考关不掉，每句约 280 token（已经做了两处省钱：对话历史也缓存、人设缓存留 1 小时）。

默认月上限按地区：中国 ¥80（`EVE_MONTHLY_CAP_FEN`），海外 ¥200（`EVE_MONTHLY_CAP_FEN_INTL`），一般用法都用不到上限。
价钱都能用环境变量改（`eve/config.py`）。上线以后用 `python -m eve.report` 看真实的花费，再把这张表换掉。

## 部署（中国一套、海外一套）

见 `deploy/README.md`：同一份代码，国内用 `deploy/cn.env`（千问 Max，数据留在国内），海外用 `deploy/intl.env`（Claude Opus 5.5）；附系统服务和 HTTPS 的配置。

## 正式给人用之前（安全）

1. **一定要走 HTTPS**：大脑本身只说 HTTP，前面放一个会自动申请证书的反向代理。最省事的是 Caddy，`Caddyfile` 就三行：

   ```
   eve.你的域名.com {
       reverse_proxy 127.0.0.1:8000
   }
   ```

   大脑只监听本机（`uvicorn … --host 127.0.0.1`），外面只能经过 Caddy 进来。手机 App、小智服务端里填 `https://eve.你的域名.com`。
2. **总密码**：`EVE_TOKEN` 设一个长的随机串（`python3 -c "import secrets; print(secrets.token_urlsafe(32))"`），只放在服务器和小智服务端的配置里，不给手机。
3. **加密**：`EVE_DATA_KEY` 设一个长的随机串，声纹特征就加密存（这个串丢了，声纹要重录）。
4. **备份**：`EVE_BACKUP_DIR=/某个文件夹` 每天把数据库拷一份过去，只留最近 14 份（`EVE_BACKUP_HOURS` 改间隔）。
   最好是另一块盘或网盘挂载的文件夹；备份文件就是一个普通的数据库文件，要恢复时把它换成 `EVE_DB` 指的那个文件。
5. **已经自带的**：
   - 防刷：同一把钥匙每分钟最多 240 次请求（`EVE_RATE_PER_MIN`），超了回「太频繁」；
   - 配对码：5 分钟有效、只能用一次，5 分钟里错 20 次先停 5 分钟；
   - 手机 App 的钥匙 90 天没用过自动失效，App 里能让丢了的手机退出；设备钥匙、声纹钥匙都能单独作废、换新。
6. **出错能看到**：没料到的错都记下来（留 90 天），对方只收到「大脑出错了，已经记下来」，大脑接着跑。
   `EVE_LOG_FILE=/某个文件` 把日志写进文件（满 5 MB 换一个，留 5 个）。每天看一眼小结：
   `python -m eve.report`（或 `GET /v1/admin/report?day=2026-10-31`，只认总密码）——请求多少、出错多少和最近的错、几个人在用、调了几次模型、扣了多少钱、谁用得最多。
7. **还没有的**：付款确认时大脑相信手机说「面容 / 指纹过了」——接真实支付时，要让支付平台自己验证本人（Apple Pay、微信支付都会），不能只靠这一步。

## 测试

```bash
pytest -q
```

测试用一个「按剧本回答」的假模型，不联网、不花钱：付款必须生物识别确认、家人不能付款、访客没有工具、撤销、记忆进提示词和删除、对话只追加不改写、计费与月上限、自动充值、网络接口和小智兼容接口。

## 还没做（下一版）

- 出行、外卖、订票这些要平台合作的账号授权
- 发邮件（现在只看不发）
- 真实的支付和充值（支付服务商）

## 放歌

```
「放一首晴天」→ 大脑在曲库里找到歌 → 回小智服务端一个工具调用 eve_device（要念的话 + 放这首 + 封面小图）
            → 小智服务端的 eve_device 插件：念「好，放《晴天》」，接着把歌推给球；把封面交给球（MCP 工具 self.light.cover）
            → 球：整球是封面颜色化成的一片海、慢慢流动起伏，封面浮在海上慢慢绕着转（48 秒一圈）；换歌时封面和海一起渐变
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

## 家里的场景（球）

闹钟（可以提前「日出」）、计时器、专注（番茄钟）、做饭步骤和用量换算、睡前渐暗和白噪音、待机样式、城市和天气、回家回顾，都在 `eve/home.py`。
闹钟、计时器、专注、睡前**在球里自己跑**（断网照常响），大脑只是帮主人设好；天气用 open-meteo（免费、不用密钥）。
球那边发生的事以「【事件：…】」开头的一句话进来（闹钟停了 → 早上好和今天的安排；挂坠放回底座 → 回家回顾；计时器到了……），人设里写了怎么接。

## 在外面（挂坠）

步行导航、常去的地方、地点提醒、紧急求助在 `eve/outdoor.py`。要接高德：`EVE_AMAP_KEY`（Web 服务 key）。
- 手机 App 定时把定位发过来：`POST /v1/users/{id}/location`（`lat`、`lon`、`coord` = wgs84 或 gcj02），这里判断该不该提示；
- 挂坠报自己在不在底座上、插没插耳机：`POST /v1/users/{id}/pendant_state`。在外面没戴耳机时，新消息只说谁发来的，主人说「念吧」才念；
- 紧急求助：主人平时设好紧急联系人（`emergency_contacts`，或 App 里 `PUT /v1/users/{id}/emergency_contacts`）；挂坠长按 10 秒报警时（【事件：紧急求助】）`sos` 直接发给所有联系人，不再等确认：联系人有手机号、又配了短信服务（`eve/sms.py`：中国大陆用阿里云短信，海外用 Twilio，环境变量见 `deploy/cn.env`、`deploy/intl.env`）就由**服务器直接发短信**，主人的手机不在身边也发得出去；选「微信」的、或者服务器短信没发成的，再交给主人的手机发；30 秒内按两下取消，同样的路子告诉联系人是误报；
- 「挂坠忘带了」由大脑在微信里（ClawBot 那条对话）告诉主人（`notify_owner`）。

## 设备怎么拿到命令

球和挂坠一直挂着一个请求等命令：`GET /v1/users/{id}/device_cmds?target=sphere|pendant&wait=25`——大脑有命令马上回（0.5 秒内），没有就 25 秒后回空的，设备再挂上。比每隔几秒来问一次快，挂坠也省电。
所以不管主人是对球说、对挂坠说、还是在微信里说的，命令都能送到该去的设备。放歌是例外：随这一轮对话一起交给正在说话的那个设备（eve_device 插件）。
大脑地址、钥匙、用户编号：设备好一阵没来取命令时，大脑让 eve_device 插件把这些交给设备（MCP 工具 `self.eve.link`），设备存起来。
**每台设备一把自己的钥匙**：插件先用总密码给这台设备领一把（`POST /v1/users/{id}/device_keys`，按设备编号；再领就换新的、旧的作废），
交给设备的是这把钥匙，总密码只留在服务端。钥匙只能用在设备的那几个接口（取命令、报挂坠状态、转通知、放歌），而且只能是自己主人的。
挂坠丢了：`DELETE /v1/users/{id}/device_keys/{设备编号}`，那一把立刻作废；`GET …/device_keys` 看有哪些（只显示末 4 位）。
挂坠的导航提示、地点提醒要「念出来」：设备发一句「【念出来】……」，大脑照着念，不经过模型（快、不花钱）。

## 接主人自己的智能家居、日历、邮箱

主人在手机 App「设置」里填（也可以 `PUT /v1/users/{id}/integrations/{home_assistant|caldav|imap}`）；大脑先试连，对了才存，地址和密码加密存（`EVE_DATA_KEY`）。

| 接什么 | 填什么 | 说明 |
| --- | --- | --- |
| 智能家居 `home_assistant` | Home Assistant 地址、长期访问令牌 | 米家、HomeKit、Matter 的设备都经 Home Assistant 控制；地址要外网能访问（Home Assistant Cloud 或内网穿透）。灯、空调、窗帘、开关、风扇；能撤销 |
| 日历 `caldav` | 服务器、账号、App 专用密码 | iCloud 是 `https://caldav.icloud.com`；自动找到能放日程的那个日历。加的日程手机上马上看得到，能撤销 |
| 邮箱 `imap` | IMAP 服务器、邮箱、授权码 | 只读，不标已读、不删、不发；只有主人能让伊芙看邮件 |

## 声纹：认出是谁在说话

- **录**：主人对伊芙说「记住我的声音」（或「记住我妈妈的声音」）。伊芙先说清楚用途、征得同意，再请那个人跟着念三句话，每句之后她提示下一句，念完说「录好了」。小孩不录。
- **认**：每句话小智服务端都把录音送来认人（和转文字同时进行，不多花时间）。认出来是主人 → 什么都能办；是家人 → 基础功能；
  认不出来 → 当不认识的人，只能聊天、点歌，付款、发消息、看日程都不行。还没录过任何声纹时，谁说话都当主人（和以前一样）。
- **存**：只存特征（一串数字，还原不出声音），不存录音；设了 `EVE_DATA_KEY` 就加密存。App「设置 → 声纹」里能看、能删，也可以对伊芙说「别记妈妈的声音了」。
- **模型**：3D-Speaker 中文声纹模型，CPU 就够（每句约 0.1 秒）。下载 [3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx](https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx)（约 40 MB），
  `EVE_VOICEPRINT_MODEL=模型文件路径`。认得多严：`EVE_VOICEPRINT_THRESHOLD`（默认 0.65；同一个人一般 0.8 以上，不同的人 0.6 以下，到真机上再调）。

**接到小智服务端**（它自带声纹识别，伊芙的大脑就当它的声纹服务，不用改它的代码）：

1. 拿地址：`POST /v1/users/{id}/voice_key`（App 钥匙或总密码），返回 `url`（带一把只能用来认人的钥匙；`?renew=true` 换新的、旧的作废）。
2. 在小智服务端的 `data/.config.yaml` 里加：

```yaml
voiceprint:
  url: 上一步的 url
  speakers:                 # 这两行照抄：大脑认出来回「owner」或「family」，具体是谁大脑自己记着
    - "owner,主人,伊芙的主人"
    - "family,家人,主人的家人"
  similarity_threshold: 0.1 # 大脑已经按 EVE_VOICEPRINT_THRESHOLD 判过了，这里设低，别再挡一次
```

## 手机 App 怎么登录

不用账号密码、不用短信：主人对伊芙说「绑定手机」，伊芙念一个 6 位配对码（5 分钟内有效、只能用一次），
App 里输入 → `POST /v1/pair`（`code`、`name`）换到一把 App 自己的钥匙（`at_` 开头），以后都带着它。
- 只有主人能拿配对码（家人、客人说了也不给）；码输错 5 分钟里超过 20 次就先停 5 分钟，防人乱猜。
- App 钥匙只能用在这个主人自己的接口上；建用户、给小智服务端用的对话接口还是只认总密码。
- 手机丢了：`GET /v1/users/{id}/app_tokens` 看登录过的手机，`DELETE …/app_tokens/{编号}` 让它退出。

## 微信

- **在微信里跟伊芙说话**（`eve/wechat_bridge.py`）：接腾讯官方的「微信 ClawBot」（iLink Bot 接口）。
  `python3 -m eve.wechat_bridge login <用户 id>` 打印二维码，主人用微信扫一次；`python3 -m eve.wechat_bridge run` 一直收消息、回消息。
  打字或语音都行；回「确认」「取消」处理等着的事（付款除外）；伊芙也能主动在这里提醒主人。只能主人和伊芙之间来回，不能替主人发给别人。
- **读主人收到的微信、替主人回**：手机 App（安卓读通知）或挂坠（iPhone 蓝牙通知通道）把收到的微信转到 `POST /v1/users/{id}/inbox`；
  主人说「确认」后，要发的消息进手机任务队列，手机 App 用 `GET /v1/users/{id}/phone_tasks` 取走（App 第一版：短信打开发短信界面，微信复制好内容打开微信、主人粘贴发出；目标是走 Siri / 手机语音助手、不用动手），再 `POST .../phone_tasks/{任务}/result` 回报。
