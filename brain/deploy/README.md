# 部署：中国一套、海外一套

两套用的是**同一份代码**，只是配置不同（`cn.env` / `intl.env`）。分开部署是因为：

- 中国用户的数据（对话、记忆、声纹特征、日历和邮箱的授权）按法规要留在国内，模型用通义千问 Max；
- 海外用户用 Claude Opus 5.5。两边的用户、余额、数据互不相通。

| | 中国 | 海外 |
| --- | --- | --- |
| 云 | 国内云（如阿里云北京、杭州） | 海外云（如新加坡、美国） |
| 模型 | 通义千问 Max（`DASHSCOPE_API_KEY`） | Claude Opus 5.5（`ANTHROPIC_API_KEY`） |
| 配置模板 | `cn.env` | `intl.env` |
| 一般用法每家每月 | 约 ¥9 | 约 ¥127 |
| 默认月上限 | ¥80 | ¥200 |
| 上线前要办的 | 域名 ICP 备案；生成式人工智能服务的备案 / 登记（问专业的律师或咨询公司）；隐私政策写清楚声纹（生物特征）怎么收、存、删 | 当地隐私法规（欧洲 GDPR 等），隐私政策同样写清楚声纹 |

## 一台服务器上装好（两边一样）

1. 装 Python 3.11+，把 `brain/` 放到 `/opt/eve/brain`，`python3 -m venv /opt/eve/venv && /opt/eve/venv/bin/pip install -r requirements.txt`。
2. 声纹模型下到 `/opt/eve/models/`（地址见 `brain/README.md`「声纹」）。
3. 复制 `cn.env`（或 `intl.env`）为 `deploy/active.env`，把空着的密钥填上。
4. `eve-brain.service` 装成系统服务（开机自己起、挂了自己重启），大脑只听本机 8100 端口。
5. 装 Caddy，用 `Caddyfile`（换成你的域名）：外面只能走 HTTPS 进来。
6. 同一台机器上装小智服务端，按 `brain/README.md`「接上小智服务端」配：大模型地址填 `http://127.0.0.1:8100/v1/u/<用户编号>`。
   中国那套用小智默认的语音识别和合成就行；海外那套如果用户说英文，要在小智里换成支持英文的识别和合成。
7. 每天看一眼 `python -m eve.report`。

## 设备和 App 连哪一套

- **球和挂坠**：连哪个小智服务端，是固件里的升级地址（小智的 `CONFIG_OTA_URL`）决定的。**不改的话默认连的是小智官方的云（api.tenclass.net），不是我们的服务器**。
  出正式固件前，在 `firmware/sphere/xiaozhi-board/eve-sphere/config.json` 和挂坠的 `config.json` 的 `sdkconfig_append` 里加一行
  `CONFIG_OTA_URL="https://你的小智服务端域名/xiaozhi/ota/"`。卖到国内的固件填国内那套的地址，海外的填海外的；
  设备第一次对话后，小智服务端的插件会把对应的大脑地址交给它（不用另外设）。
- **手机 App**：配对时填大脑地址。国内版、海外版 App 打包时在 `app/app.json` 的 `extra.eveBase` 里各自填好默认地址，用户就不用自己填。

## 要注意

- 伊芙的人设和语气现在是中文写的。海外如果面向不说中文的用户，人设、表情说明、提示语都要出英文版，这是另一件事。
- 两套的总密码（`EVE_TOKEN`）、加密钥匙（`EVE_DATA_KEY`）要不一样，各自保管好。
