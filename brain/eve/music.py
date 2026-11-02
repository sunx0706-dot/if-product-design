"""放歌：从哪儿找歌（可以接好几个「曲库」），把专辑封面缩成球上用的 24×24 小图。

曲库（都实现 search / cover / stream 三件事，按顺序找，先找到先用）：
  - LocalSource：一个文件夹里的歌（mp3 / m4a / flac / wav），封面用同名图片或文件夹里的 cover.jpg
  - SubsonicSource：自己架的 Navidrome / Subsonic 曲库（开放接口，手机 App 也能听同一个曲库）
  - 以后：QQ 音乐、网易云音乐要拿到它们的开放平台授权才能接（没有公开的播放接口），接口留好了，写一个新的 Source 就行

放歌这件事分两半：
  - 大脑这边（这个文件 + tools.py 的 music_play / music_control）：找到歌、记下正在放什么、算好封面小图，
    交给设备命令队列（store.add_device_cmd）；
  - 小智服务端那边（xiaozhi-server/eve_device.py）：把歌的声音推给球，把封面小图交给球（self.light.cover），
    球就铺满封面颜色的海、封面浮在上面慢慢转（firmware/face/globe.c 的 GLOBE_COVER）。
"""
import base64
import hashlib
import io
import json
import os
import pathlib
import random
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass

COVER_N = 24                     # 和固件 GLOBE_COVER_N 一样
AUDIO_EXT = {'.mp3', '.m4a', '.flac', '.wav', '.ogg', '.aac'}


@dataclass
class Track:
    id: str                      # 「曲库名:曲库里的编号」，全局唯一
    title: str
    artist: str = ''
    album: str = ''
    duration_s: int = 0
    album_id: str = ''           # 曲库里的专辑编号（拿专辑封面用；本地曲库不用）
    cover_id: str = ''           # 这首歌自己的封面编号（单曲封面）

    def label(self):
        return f'《{self.title}》' + (f' - {self.artist}' if self.artist else '')

    def to_dict(self):
        return asdict(self)


class Source:
    name = 'base'

    def search(self, query, limit=5):
        raise NotImplementedError

    def random(self, limit=10):
        return []

    def cover(self, track):
        """封面图片的原始字节（jpg / png）：先找专辑封面，没有就用单曲封面；都没有返回 None"""
        return None

    def lyrics(self, track):
        """歌词：[(开始的毫秒, 这一句)]，按时间排好；没有就 []"""
        return []

    def stream_url(self, track):
        """放这首歌的地址（http(s):// 或 file://）"""
        raise NotImplementedError


def _match(query, *fields):
    q = query.lower().replace(' ', '')
    text = ''.join(f or '' for f in fields).lower().replace(' ', '')
    if not q:
        return 1.0
    if q in text:
        return 2.0 + len(q) / max(1, len(text))
    hits = sum(1 for ch in set(q) if ch in text)
    return hits / len(set(q))


class LocalSource(Source):
    """一个文件夹里的歌。文件名「歌手 - 歌名.mp3」或「歌名.mp3」都行；封面：同名 .jpg/.png，或同一文件夹里的 cover.jpg / folder.jpg"""
    name = 'local'

    def __init__(self, folder):
        self.folder = pathlib.Path(folder)

    def _tracks(self):
        if not self.folder.is_dir():
            return []
        out = []
        for p in sorted(self.folder.rglob('*')):
            if p.suffix.lower() not in AUDIO_EXT:
                continue
            stem = p.stem
            artist, title = (stem.split(' - ', 1) if ' - ' in stem else ('', stem))
            album = p.parent.name if p.parent != self.folder else ''
            out.append(Track(f'local:{p.relative_to(self.folder).as_posix()}', title.strip(), artist.strip(), album))
        return out

    def search(self, query, limit=5):
        scored = [(_match(query, t.title, t.artist, t.album), t) for t in self._tracks()]
        scored = [s for s in scored if s[0] >= 0.6]
        scored.sort(key=lambda s: -s[0])
        return [t for _, t in scored[:limit]]

    def random(self, limit=10):
        ts = self._tracks()
        random.shuffle(ts)
        return ts[:limit]

    def _path(self, track):
        return self.folder / track.id.split(':', 1)[1]

    def cover(self, track):
        p = self._path(track)
        album = [p.parent / n for n in ('cover.jpg', 'cover.png', 'folder.jpg', 'folder.png')] if p.parent != self.folder else []
        single = [p.with_suffix(e) for e in ('.jpg', '.jpeg', '.png')]
        for c in album + single:                            # 先专辑封面（专辑文件夹里的 cover.jpg），再单曲封面（同名图片）
            if c.is_file():
                return c.read_bytes()
        return _embedded_cover(p)                            # 再看歌曲文件里自带的封面

    def lyrics(self, track):
        lrc = self._path(track).with_suffix('.lrc')
        if lrc.is_file():
            return parse_lrc(lrc.read_text(encoding='utf-8', errors='replace'), track.duration_s)
        return []

    def stream_url(self, track):
        return self._path(track).resolve().as_uri()


class SubsonicSource(Source):
    """Subsonic 开放接口（Navidrome、Airsonic、Gonic 都支持）：search3 找歌、getCoverArt 拿封面、stream 放歌"""
    name = 'subsonic'

    def __init__(self, base_url, user, password, http=None):
        self.base_url, self.user, self.password = base_url.rstrip('/'), user, password
        self.http = http or (lambda url: urllib.request.urlopen(url, timeout=10).read())

    def _url(self, method, **params):
        salt = os.urandom(6).hex()
        token = hashlib.md5((self.password + salt).encode()).hexdigest()
        q = {'u': self.user, 't': token, 's': salt, 'v': '1.16.1', 'c': 'eve', 'f': 'json', **params}
        return f'{self.base_url}/rest/{method}.view?' + urllib.parse.urlencode(q)

    def _get(self, method, **params):
        r = json.loads(self.http(self._url(method, **params)))['subsonic-response']
        if r.get('status') != 'ok':
            raise RuntimeError((r.get('error') or {}).get('message', '曲库出错'))
        return r

    @staticmethod
    def _track(s):
        return Track(f'subsonic:{s["id"]}', s.get('title', ''), s.get('artist', ''), s.get('album', ''), int(s.get('duration') or 0),
                     s.get('albumId', ''), s.get('coverArt', ''))

    def search(self, query, limit=5):
        r = self._get('search3', query=query, songCount=limit, artistCount=0, albumCount=0)
        return [self._track(s) for s in (r.get('searchResult3') or {}).get('song', [])]

    def random(self, limit=10):
        r = self._get('getRandomSongs', size=limit)
        return [self._track(s) for s in (r.get('randomSongs') or {}).get('song', [])]

    def cover(self, track):
        """先专辑封面（getAlbum 拿专辑的封面编号），没有就用这首歌自己的封面（单曲）"""
        ids = []
        if track.album_id:
            try:
                ids.append(self._get('getAlbum', id=track.album_id)['album'].get('coverArt', ''))
            except Exception:
                pass
        ids += [track.cover_id, track.id.split(':', 1)[1]]
        for cid in [i for i in ids if i]:
            try:
                raw = self.http(self._url('getCoverArt', id=cid, size=300))
                if raw and not raw.lstrip().startswith(b'{'):       # 出错时回的是 JSON
                    return raw
            except Exception:
                continue
        return None

    def lyrics(self, track):
        """先要带时间的歌词（OpenSubsonic 的 getLyricsBySongId），没有就要纯文字的（getLyrics），平均分到整首歌"""
        try:
            r = self._get('getLyricsBySongId', id=track.id.split(':', 1)[1])
            for block in (r.get('lyricsList') or {}).get('structuredLyrics', []):
                lines = [(int(l.get('start', 0)), l.get('value', '')) for l in block.get('line', [])]
                if block.get('synced') and lines:
                    return [(t, x.strip()) for t, x in sorted(lines) if x.strip()]
                if lines:
                    return spread([x for _, x in lines], track.duration_s)
        except Exception:
            pass
        try:
            r = self._get('getLyrics', artist=track.artist, title=track.title)
            text = (r.get('lyrics') or {}).get('value', '')
            return spread([x for x in text.splitlines() if x.strip()], track.duration_s) if text else []
        except Exception:
            return []

    def stream_url(self, track):
        return self._url('stream', id=track.id.split(':', 1)[1], format='mp3', maxBitRate=128)


SOURCES = []


def configure(settings):
    """按设置接上曲库（环境变量见 config.py）"""
    SOURCES.clear()
    if settings.music_dir:
        SOURCES.append(LocalSource(settings.music_dir))
    if settings.subsonic_url:
        SOURCES.append(SubsonicSource(settings.subsonic_url, settings.subsonic_user, settings.subsonic_password))


def source_of(track_id):
    name = track_id.split(':', 1)[0]
    return next((s for s in SOURCES if s.name == name), None)


def search(query, limit=5):
    """所有曲库里找；query 为空就随便放几首"""
    out = []
    for s in SOURCES:
        try:
            out += s.search(query, limit) if query else s.random(limit)
        except Exception:
            continue                                        # 一个曲库连不上，不影响别的
    return out[:limit] if query else out


# ---------- 歌词 ----------

def _ms(m):
    mm, ss = m.split(':', 1)
    return int(round((int(mm) * 60 + float(ss)) * 1000))


def parse_lrc(text, duration_s=0):
    """LRC 歌词（[01:02.50]这一句，一行可以有好几个时间）→ [(毫秒, 这一句)]；没有时间的纯文字就平均分到整首歌"""
    import re
    out, plain = [], []
    for line in text.splitlines():
        tags = re.findall(r'\[(\d+:\d+(?:\.\d+)?)\]', line)
        words = re.sub(r'\[[^\]]*\]', '', line).strip()
        if tags:
            out += [(_ms(t), words) for t in tags if words]
        elif words and not re.match(r'^\[?[a-z]+:', line):
            plain.append(words)
    return sorted(out) if out else spread(plain, duration_s)


def spread(lines, duration_s):
    """没有时间的歌词：平均分到整首歌（前后各留 8%）"""
    if not lines:
        return []
    total = (duration_s or 240) * 1000
    step = total * 0.84 / len(lines)
    return [(int(total * 0.08 + i * step), x.strip()) for i, x in enumerate(lines)]


LYRIC_H = 8                       # 球上歌词那一条有 8 行灯（第 18–25 圈，一列一列对齐）
# 缝合像素 8 px（Fusion Pixel，OFL 开源可商用，字体和许可在 brain/eve/fonts/）：汉字 7 点高，逗号句号往下多 1 行
LYRIC_FONT = (str(pathlib.Path(__file__).resolve().parent / 'fonts' / 'fusion-pixel-8px-sc.otf'), 8, 0)
LYRIC_TOP = 3                     # 这款字在 8 px 时，字顶离画的起点 3 行
MAX_LYRIC_LINES, MAX_LYRIC_COLS = 96, 4000


def lyric_bitmap(text):
    """一句歌词 → 一列一列的点阵（每列 8 个点，用 2 字节存，低位是最上面那行）。没装字体 / Pillow 返回 None"""
    try:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype(LYRIC_FONT[0], LYRIC_FONT[1], index=LYRIC_FONT[2])
    except Exception:
        return None
    w = max(1, int(font.getlength(text)) + 1)
    im = Image.new('1', (w, LYRIC_H), 0)
    ImageDraw.Draw(im).text((0, -LYRIC_TOP), text, font=font, fill=1)
    px = im.load()
    cols = bytearray()
    for x in range(w):
        v = sum(1 << y for y in range(LYRIC_H) if px[x, y])
        cols += bytes((v & 0xFF, v >> 8))
    return cols


def lyrics_cmd(lines):
    """给球的歌词命令：[{t 毫秒, w 宽, b 点阵 base64}]，太长的截掉（球上留的地方有限）"""
    out, used = [], 0
    for t, text in lines[:MAX_LYRIC_LINES]:
        cols = lyric_bitmap(text)
        if cols is None:
            return None
        w = len(cols) // 2
        if used + w > MAX_LYRIC_COLS:
            break
        used += w
        out.append({'t': int(t), 'w': w, 'b': base64.b64encode(bytes(cols)).decode()})
    return {'type': 'lyrics', 'lines': out} if out else None


def _embedded_cover(path):
    """歌曲文件里自带的封面（mp3 的 APIC、flac / m4a 的封面）；没装 mutagen 或没有就 None"""
    try:
        import mutagen
        f = mutagen.File(path)
    except Exception:
        return None
    if f is None:
        return None
    try:
        for k in (f.tags or {}).keys():
            if str(k).startswith('APIC'):
                return f.tags[k].data
        if getattr(f, 'pictures', None):
            return f.pictures[0].data
        if 'covr' in (f.tags or {}):
            return bytes(f.tags['covr'][0])
    except Exception:
        pass
    return None


# ---------- 封面 → 球上的小图 ----------

def cover_texture(image_bytes, n=COVER_N):
    """封面图片 → n×n 的 RGB（一行行排，每颗 3 字节）。取中间的正方形，缩小时按面积平均（不会有锯齿），
    颜色稍微提一点饱和度（灯珠透过熏黑球壳，颜色会显得淡）。不认识的图片返回 None。"""
    try:
        from PIL import Image, ImageEnhance
    except ImportError:
        return None
    try:
        im = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    except Exception:
        return None
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    im = im.resize((n, n), Image.BOX)
    im = ImageEnhance.Color(im).enhance(1.25)
    return im.tobytes()


def placeholder_texture(seed, n=COVER_N):
    """没有封面时：按歌名生成一张柔和的两色渐变（每首歌颜色固定）"""
    import colorsys
    h = int(hashlib.md5(seed.encode()).hexdigest()[:6], 16)
    h1, h2 = (h % 360) / 360, ((h // 360) % 360) / 360
    out = bytearray()
    for y in range(n):
        for x in range(n):
            t = (x + y) / (2 * (n - 1))
            hue = h1 + (h2 - h1) * t
            r, g, b = colorsys.hsv_to_rgb(hue % 1, 0.7, 0.55 + 0.35 * (1 - t))
            out += bytes((int(r * 255), int(g * 255), int(b * 255)))
    return bytes(out)


def texture_for(track):
    src = source_of(track.id)
    raw = src.cover(track) if src else None
    tex = cover_texture(raw) if raw else None
    return tex or placeholder_texture(track.title + track.artist)


def b64(tex):
    return base64.b64encode(tex).decode()
