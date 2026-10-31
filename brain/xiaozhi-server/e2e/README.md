# 整条语音链路的测试（不用硬件）

**一台模拟的球 → 真的小智服务端 → 伊芙大脑**，用真的录音走一遍：说话 → 转文字 → 认人（声纹）→ 大脑回答 → 表情和命令回到设备。
大脑用真的代码，只把大模型换成按关键词回答的假模型（`brain_run.py`），所以不花钱、结果固定。

2026-10-31 跑过一次（小智服务端 xiaozhi-esp32-server 当时的最新版），结果：

| 测的 | 结果 |
| --- | --- |
| 第一次对话把大脑地址和设备自己的钥匙交给设备（`self.eve.link`） | ✓ |
| 说「记住我的声音」，跟着念三句，录好声纹（伊芙每句提示下一句，不经过模型） | ✓ |
| 录好以后：主人认得出（【说话人：主人·小林】），定闹钟 → 命令进了球的队列 | ✓ |
| 不认识的声音说同一句：当访客，闹钟不定 | ✓ |
| 每句回答都把表情发到设备（happy / calm…） | ✓（修了一处：走插件的回答原来不发表情） |

顺带发现、已经改掉的：小智的「OpenAI 兼容」大模型不带用户编号，所以大脑地址里带上（`/v1/u/<用户编号>`）。
不用改的：小智在调用插件时给设备发一句「% eve_device」的文字，球和挂坠没有文字屏，不影响。

## 自己跑一遍

要：小智服务端（`git clone https://github.com/xinnan-tech/xiaozhi-esp32-server`，按它的说明装好 Python 环境）、
三个模型（都在 sherpa-onnx 的 GitHub Releases 里）：语音识别 `sherpa-onnx-paraformer-zh-small-2024-03-09`（放进小智的 `models/`）、
声纹 `3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx`、合成测试用的话 `vits-icefall-zh-aishell3`。

```bash
export EVE_VOICEPRINT_MODEL=/path/3dspeaker_….onnx EVE_TTS_MODEL_DIR=/path/vits-icefall-zh-aishell3
python3 gen_lines.py                    # 生成 say/*.wav
python3 tts_server.py &                 # 假的语音合成（回静音），端口 8880
python3 brain_run.py &                  # 大脑，端口 8100；声纹钥匙写在 voice_key.txt
# 小智服务端：把 xiaozhi-config.yaml 拷成它的 data/.config.yaml（填上声纹钥匙），
#   把 ../eve_device.py 拷进 plugins_func/functions/，跑 ../patch_emotions.py，再 python app.py
python3 device_sim.py me_enroll me_e0 me_e1 me_e2 me_alarm other_alarm   # 用小智服务端的 Python 环境跑（要 opuslib、websockets）
cat heard.log                           # 大脑听到的每句话和认出来的人
```

注意：这里的语音识别用的是很小的模型，合成的声音也不太标准，所以会听错几个字（「声音」听成「商业名」）；真设备用小智默认的识别模型会准得多。
