"""小智服务端插件：执行伊芙大脑交代给设备的事（现在是放歌；闹钟、计时器、待机画面也走这里）。

装法：
  1. 把这个文件复制到 xiaozhi-esp32-server 的 main/xiaozhi-server/plugins_func/functions/ 里；
  2. 配置里 Intent 用 function_call，functions 里加上 eve_device；把大模型设成伊芙大脑（见 brain/README.md）；
     插件配置：plugins.eve_device.url = 大脑地址（如 http://127.0.0.1:8000），plugins.eve_device.token = EVE_TOKEN。
  3. 服务器上要有 ffmpeg（小智服务端本来就要）。

怎么串起来的：
  大脑（/v1/chat/completions）这一轮要设备做事时，不直接回文字，而是回一个工具调用 eve_device(cmds, say)：
  - say：要念的话（「好，放《晴天》」）；
  - cmds：一串命令，比如 {"type":"music","action":"play","track":{...},"url":"…","cover":"24×24 封面的 base64"}；
    {"type":"link"}：给这台设备领一把自己的钥匙，连同大脑地址交给它（设备以后自己每隔几秒来取闹钟、导航提示这些命令，见 brain/README.md）。
  小智服务端就调到这里：先念 say，再把歌的声音接在后面推给球；同时调用球上的 MCP 工具 self.light.cover 把封面交给球，
  球铺满封面颜色的海、封面浮在上面慢慢转。
  歌放完自动问大脑要下一首（/v1/users/{id}/music/next）。暂停记住放到哪儿，继续时从那儿接着放。
"""
import asyncio
import json
import os
import subprocess
import tempfile
import time
import urllib.parse
from typing import TYPE_CHECKING

import httpx

from core.providers.tts.dto.dto import ContentType, SentenceType, TTSMessageDTO
from core.utils.util import sanitize_tool_name
from plugins_func.register import Action, ActionResponse, ToolType, register_function

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__

eve_device_function_desc = {
    "type": "function",
    "function": {
        "name": "eve_device",
        "description": "伊芙大脑交给设备执行的命令（由大脑自己调用，不要自己编）。",
        "parameters": {
            "type": "object",
            "properties": {
                "cmds": {"type": "array", "items": {"type": "object"}, "description": "命令列表"},
                "say": {"type": "string", "description": "执行前要念的话"},
                "user": {"type": "string", "description": "伊芙大脑里的用户编号"},
            },
            "required": ["cmds"],
        },
    },
}


def _cfg(conn):
    c = conn.config.get("plugins", {}).get("eve_device", {})
    return c.get("url", "http://127.0.0.1:8000").rstrip("/"), c.get("token", "")


def _uid(conn):
    return getattr(conn, "eve_user", "")                    # 大脑每次调 eve_device 都带上用户编号


def _state(conn):
    if not hasattr(conn, "eve_music"):
        conn.eve_music = {"file": None, "track": None, "cover": None, "started": 0.0, "offset": 0.0, "timer": None}
    return conn.eve_music


async def _download(url):
    """歌的地址 → 本地文件（file:// 直接用）"""
    if url.startswith("file://"):
        return urllib.parse.unquote(urllib.parse.urlparse(url).path)
    fd, path = tempfile.mkstemp(suffix=".mp3", prefix="eve_")
    os.close(fd)
    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=5.0), follow_redirects=True) as client:
        async with client.stream("GET", url) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                async for chunk in r.aiter_bytes():
                    f.write(chunk)
    return path


def _duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=10).stdout
        return float(out.strip())
    except Exception:
        return 0.0


def _from(path, offset):
    """从第 offset 秒开始的一段（继续放用）"""
    if offset < 1:
        return path
    fd, out = tempfile.mkstemp(suffix=".mp3", prefix="eve_resume_")
    os.close(fd)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{offset:.1f}", "-i", path, "-c", "copy", out], timeout=30)
    return out


def _speak(conn, text=None, file=None):
    """往念话的队列里放一句话和 / 或一个声音文件（和小智自带的 play_music 一样的放法）"""
    if conn.intent_type == "intent_llm":
        conn.tts.tts_text_queue.put(TTSMessageDTO(sentence_id=conn.sentence_id, sentence_type=SentenceType.FIRST,
                                                  content_type=ContentType.ACTION))
    if text:
        conn.tts.store_tts_text(conn.sentence_id, text)
        conn.tts.tts_text_queue.put(TTSMessageDTO(sentence_id=conn.sentence_id, sentence_type=SentenceType.MIDDLE,
                                                  content_type=ContentType.TEXT, content_detail=text))
    if file:
        conn.tts.tts_text_queue.put(TTSMessageDTO(sentence_id=conn.sentence_id, sentence_type=SentenceType.MIDDLE,
                                                  content_type=ContentType.FILE, content_file=file))
    if conn.intent_type == "intent_llm":
        conn.tts.tts_text_queue.put(TTSMessageDTO(sentence_id=conn.sentence_id, sentence_type=SentenceType.LAST,
                                                  content_type=ContentType.ACTION))


async def _device_tool(conn, name, args):
    """调用球上的 MCP 工具（self.light.cover、self.light.music……）；球不在线就算了"""
    from core.providers.tools.device_mcp.mcp_handler import call_mcp_tool
    try:
        if getattr(conn, "mcp_client", None):
            await call_mcp_tool(conn, conn.mcp_client, sanitize_tool_name(name), json.dumps(args), timeout=5)
    except Exception as e:
        conn.logger.bind(tag=TAG).warning(f"设备工具 {name} 没调成：{e}")


async def _stop_audio(conn):
    from core.handle.abortHandle import handleAbortMessage
    await handleAbortMessage(conn)


def _arm_next(conn, st, seconds):
    """歌放完（加 2 秒余量）还是这首，就问大脑要下一首"""
    if st["timer"]:
        st["timer"].cancel()
    track_id = (st["track"] or {}).get("id")

    async def later():
        await asyncio.sleep(seconds + 2)
        if (st["track"] or {}).get("id") != track_id or st["started"] == 0:
            return
        url, token = _cfg(conn)
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(f"{url}/v1/users/{_uid(conn)}/music/next", headers={"Authorization": f"Bearer {token}"})
                r.raise_for_status()
                await run_cmds(conn, r.json().get("cmds", []))
        except Exception as e:
            conn.logger.bind(tag=TAG).warning(f"下一首没要到：{e}")

    st["timer"] = asyncio.create_task(later())


async def _device_key(conn, url, token):
    """给这台设备领一把自己的钥匙（大脑总密码只留在服务端，不进设备）。没设总密码的大脑不用钥匙。"""
    if not token:
        return ""
    device = getattr(conn, "device_id", None) or conn.headers.get("device-id", "unknown")
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{url}/v1/users/{_uid(conn)}/device_keys", json={"device": device},
                              headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        return r.json()["key"]


async def run_cmds(conn, cmds, say=None):
    st = _state(conn)
    said = False
    if say:
        # 这一轮的回答走的是插件（不是普通的文字回答），小智服务端不会自己发表情：这里照它的做法发一次（say 开头是表情 emoji）
        from core.utils.textUtils import get_emotion
        await get_emotion(conn, say)
    for cmd in cmds:
        if cmd.get("type") == "link":
            # 把大脑地址、密码、用户编号交给设备（存起来），设备以后自己定时来取命令（闹钟、导航提示……）
            url, token = _cfg(conn)
            try:
                key = await _device_key(conn, url, token)
            except Exception as e:
                conn.logger.bind(tag=TAG).warning(f"没领到设备钥匙：{e}")
                continue
            await _device_tool(conn, "self.eve.link", {"url": url, "token": key, "user": _uid(conn)})
            continue
        if cmd.get("type") != "music":
            # 闹钟、计时器、待机画面等：原样交给球（self.eve.cmd），球里的程序自己处理（离线也能响）
            await _device_tool(conn, "self.eve.cmd", {"cmd": json.dumps(cmd, ensure_ascii=False)})
            continue
        action = cmd.get("action")
        if action == "play":
            path = await _download(cmd["url"])
            st.update(file=path, track=cmd.get("track"), cover=cmd.get("cover"), started=time.time(), offset=0.0)
            if st["cover"]:
                await _device_tool(conn, "self.light.cover", {"cover": st["cover"], "title": st["track"].get("title", "")})
            if cmd.get("lyrics"):
                # 歌词（一句一张点阵，带开始时间）：戴着头盔时显示在脸的窗口下面；换封面时球会先清掉上一首的
                await _device_tool(conn, "self.eve.cmd", {"cmd": json.dumps(cmd["lyrics"], ensure_ascii=False)})
            _speak(conn, None if said else say, path)
            said = True
            _arm_next(conn, st, _duration(path) or float(st["track"].get("duration_s") or 0) or 240)
        elif action in ("pause", "stop"):
            if st["started"]:
                st["offset"] += time.time() - st["started"]
            st["started"] = 0.0
            if st["timer"]:
                st["timer"].cancel()
            await _stop_audio(conn)
            await _device_tool(conn, "self.light.music", {"on": False})
            if action == "stop":
                st.update(file=None, track=None, cover=None, offset=0.0)
        elif action == "resume" and st["file"]:
            part = _from(st["file"], st["offset"])
            st["started"] = time.time()
            if st["cover"]:
                await _device_tool(conn, "self.light.cover", {"cover": st["cover"], "title": st["track"].get("title", "")})
            _speak(conn, None if said else say, part)
            said = True
            left = max(5.0, (_duration(st["file"]) or 240) - st["offset"])
            _arm_next(conn, st, left)
    if say and not said:
        _speak(conn, say)


@register_function("eve_device", eve_device_function_desc, ToolType.SYSTEM_CTL)
async def eve_device(conn: "ConnectionHandler", cmds=None, say=None, user=None):
    if user:
        conn.eve_user = user
    try:
        await run_cmds(conn, cmds or [], say)
        return ActionResponse(action=Action.RECORD, result="设备命令已执行", response=say or "")
    except Exception as e:
        conn.logger.bind(tag=TAG).error(f"设备命令出错：{e}")
        return ActionResponse(action=Action.RESPONSE, result=str(e), response="这首歌没放出来，换一首试试？")
