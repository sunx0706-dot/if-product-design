"""生成产品介绍样片：网页动画 → 逐帧截图 → MP4（不需要 Blender）。

用法：python3 tools/build_video.py            # 生成 video/sample.html 并渲染 video/伊芙IF_样片.mp4
      python3 tools/build_video.py --html     # 只生成网页（浏览器里打开能直接播放预览）

镜头和文案在下面的 SHOTS / TITLES 里；时间单位是秒。
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_base_options import P, body_path  # noqa: E402
from glow_faces import C, render_layers  # noqa: E402
from mini_faces import svg_paths  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'video'
FPS = 30
DURATION = 16.0
W, H = 1920, 1080

TOP_R, C1, C2, BOTTOM, FOOT = 8.3, (8.75, 4.3), (7.7, 1.6), (6.0, 0.7), (5.0, 0.7)
CZ, OPENING = 8.2, 7.9
FACES = ['calm', 'blink', 'happy', 'curious', 'talk_a', 'talk_b', 'talk_c', 'joy']

# 标题：文字, 出现, 消失, 样式（big / small / end）
TITLES = [
    ('伊芙。', 0.3, 2.3, 'big'),
    ('会转身，看着你。', 3.6, 6.3, 'small'),
    ('一双会说话的眼睛。', 6.9, 9.9, 'small'),
    ('出门，它跟着你。', 10.4, 13.2, 'bottom'),
    ('伊芙 IF', 13.9, 16.0, 'end'),
    ('一个代理，两个身体。', 14.3, 16.0, 'endsub'),
]


def face_group(name):
    col = C.get(name, C['calm']) if name not in ('talk_a', 'talk_b', 'talk_c', 'blink') else C['calm']
    layers = render_layers(name)
    glow = ''.join(f'<path d="{d}" fill="{col}" opacity="{op * .75:.2f}"></path>' for op, d in layers)
    sharp = ''.join(f'<path d="{d}" fill="{col}" opacity="{op:.2f}"></path>' for op, d in layers)
    return f'<g id="f-{name}" opacity="0"><g filter="url(#glow)">{glow}</g>{sharp}</g>'


def unit_svg():
    ry = TOP_R * 20 * 0.147
    clip_y = (CZ - 6.2) * 20
    fr, fz = FOOT
    faces = ''.join(face_group(f) for f in FACES)
    return f'''<svg id="unit" viewBox="-400 -330 800 660" width="1280" height="1056" style="position:absolute;left:320px;top:32px">
<defs>
<radialGradient id="shell" cx="36%" cy="26%" r="78%"><stop offset="0" stop-color="#262B35"></stop><stop offset=".55" stop-color="#0A0C10"></stop><stop offset="1" stop-color="#020203"></stop></radialGradient>
<radialGradient id="rimShade" cx="50%" cy="50%" r="50%"><stop offset=".78" stop-color="#000" stop-opacity="0"></stop><stop offset="1" stop-color="#000" stop-opacity=".6"></stop></radialGradient>
<linearGradient id="bowl" x1="0" x2="1"><stop offset="0" stop-color="#8F897F"></stop><stop offset=".3" stop-color="#F3EEE6"></stop><stop offset=".62" stop-color="#DCD5CA"></stop><stop offset="1" stop-color="#7D776E"></stop></linearGradient>
<linearGradient id="rimTop" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#F7F3ED"></stop><stop offset="1" stop-color="#CFC8BD"></stop></linearGradient>
<radialGradient id="pw" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="pd" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<radialGradient id="footGlow" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#56DEFF" stop-opacity=".55"></stop><stop offset="1" stop-color="#56DEFF" stop-opacity="0"></stop></radialGradient>
<filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="7"></feGaussianBlur></filter>
<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="14"></feGaussianBlur></filter>
<clipPath id="above"><path d="M-300 -300H300V{clip_y:.1f}H{OPENING * 20:.1f}A{OPENING * 20:.1f} {OPENING * 20 * 0.147:.1f} 0 0 1 {-OPENING * 20:.1f} {clip_y:.1f}H-300Z"></path></clipPath>
<clipPath id="ballClip"><circle r="152"></circle></clipPath>
</defs>
<ellipse id="foot-glow" cx="0" cy="{CZ * 20:.0f}" rx="190" ry="30" fill="url(#footGlow)" opacity="0"></ellipse>
<ellipse cx="0" cy="{CZ * 20 + 4:.0f}" rx="150" ry="12" fill="#000" opacity=".8" filter="url(#soft)"></ellipse>
<rect x="{-fr * 20:.1f}" y="{(CZ - fz) * 20:.1f}" width="{fr * 40:.1f}" height="{fz * 20:.1f}" rx="4" fill="#111318"></rect>
<path d="{body_path(TOP_R, 6.2, C1, C2, BOTTOM)}" fill="url(#bowl)"></path>
<ellipse cx="0" cy="{clip_y:.1f}" rx="{TOP_R * 20:.1f}" ry="{ry:.1f}" fill="url(#rimTop)"></ellipse>
<ellipse cx="0" cy="{clip_y:.1f}" rx="{OPENING * 20:.1f}" ry="{OPENING * 20 * 0.147:.1f}" fill="#020304"></ellipse>
<g clip-path="url(#above)">
<circle r="160" fill="url(#shell)"></circle>
<g clip-path="url(#ballClip)"><g id="faces">{faces}</g></g>
<ellipse cx="-70" cy="-108" rx="54" ry="20" transform="rotate(-32 -70 -108)" fill="#fff" opacity=".14"></ellipse>
<circle r="160" fill="url(#rimShade)"></circle>
</g>
<path id="rim-light" d="M{P(-TOP_R, 6.2)}A{TOP_R * 20:.1f} {ry:.1f} 0 0 0 {TOP_R * 20:.1f} {clip_y:.1f}" fill="none" stroke="#56DEFF" stroke-width="2.5" opacity="0"></path>
<path d="M-43 106A43 43 0 0 1 43 106A46 52 0 0 0 -43 106Z" fill="#B9B2A6"></path>
<circle cx="0" cy="106" r="43" fill="#0E1117"></circle>
<g id="pocket-pendant" transform="translate(0 106) scale(.38)">
<circle r="100" fill="url(#pw)"></circle><circle r="80" fill="none" stroke="#3A4252" stroke-width="7"></circle>
<circle r="74" fill="url(#pd)"></circle>
<g id="pocket-charging" opacity="0">{svg_paths('charging', 0, 0, 74)}</g>
<ellipse cx="-24" cy="-30" rx="24" ry="10" transform="rotate(-30 -24 -30)" fill="#fff" opacity=".2"></ellipse>
</g>
</svg>'''


def pendant_svg():
    lug = ''.join(f'<circle cx="{x}" cy="-80" r="9" fill="#E6E0D6"></circle><circle cx="{x}" cy="-80" r="3.5" fill="#000"></circle>' for x in (-64, 64))
    return f'''<svg id="pendant" viewBox="-270 -270 540 540" width="1080" height="1080" style="position:absolute;left:420px;top:-60px;opacity:0">
<defs>
<radialGradient id="pw2" cx="40%" cy="32%" r="80%"><stop offset="0" stop-color="#FBF8F3"></stop><stop offset=".7" stop-color="#E6E0D6"></stop><stop offset="1" stop-color="#BDB6AB"></stop></radialGradient>
<radialGradient id="pd2" cx="38%" cy="30%" r="75%"><stop offset="0" stop-color="#2E3440"></stop><stop offset=".5" stop-color="#0C0E13"></stop><stop offset="1" stop-color="#020304"></stop></radialGradient>
<filter id="g2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"></feGaussianBlur></filter>
</defs>
<g id="swing" transform="translate(0 40)">
<path d="M-64 -80C-90 -150 -115 -230 -140 -400M64 -80C90 -150 115 -230 140 -400" stroke="#3E4656" stroke-width="5" fill="none" stroke-linecap="round"></path>
{lug}
<circle r="100" fill="url(#pw2)"></circle>
<circle id="p-ring-glow" r="79" fill="#56DEFF" opacity="0" filter="url(#g2)"></circle>
<circle id="p-ring" r="77" fill="none" stroke="#56DEFF" stroke-width="4" opacity="0"></circle>
<circle r="74" fill="url(#pd2)"></circle>
<g id="p-eyes" opacity="0">{svg_paths('calm', 0, 0, 74, 'g2')}</g>
<ellipse cx="-26" cy="-32" rx="26" ry="11" transform="rotate(-30 -26 -32)" fill="#fff" opacity=".18"></ellipse>
</g>
</svg>'''


SCRIPT = r'''
const TITLES = __TITLES__;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const ease = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
const ramp = (t, a, b) => ease(clamp((t - a) / (b - a), 0, 1));
const fade = (t, a, b, d = .6) => Math.min(ramp(t, a, a + d), 1 - ramp(t, b - d, b));
const $ = id => document.getElementById(id);
const FACES = __FACES__;

function faceAt(t) {
  if (t < 3.4) return null;
  if (t < 5.1) return (t > 4.55 && t < 4.7) ? 'blink' : 'calm';
  if (t < 7.2) return 'calm';
  if (t < 8.0) return 'happy';
  if (t < 8.8) return 'curious';
  if (t < 9.9) { const k = Math.floor(t * 8) % 4; return ['talk_b', 'talk_c', 'talk_a', 'talk_c'][k]; }
  if (t < 13.6) return 'calm';
  if (t < 14.6) return 'joy';
  return 'calm';
}

window.render = function (t) {
  // 整体亮起：从全黑慢慢亮
  $('stage').style.opacity = ramp(t, 1.8, 3.4);

  // 镜头：家庭版先慢推，再在结尾拉远
  const unitVisible = t < 10.1 || t > 13.4;
  $('unit').style.opacity = unitVisible ? (t < 10.1 ? 1 - ramp(t, 9.8, 10.1) : ramp(t, 13.4, 13.9)) : 0;
  let s = .96 + .12 * ramp(t, 1.8, 9.8), y = 20 - 20 * ramp(t, 1.8, 9.8);
  if (t > 13.4) { s = 1.04 - .26 * ramp(t, 13.4, 15.4); y = -150 * ramp(t, 13.4, 15.4); }
  $('unit').style.transform = `translateY(${y}px) scale(${s})`;

  // 眼睛：从侧面转过来（横向平移 + 压扁 → 正脸），再切换表情
  const turn = ramp(t, 3.3, 4.4);
  $('faces').setAttribute('transform', `translate(${(1 - turn) * 120} 0) scale(${.45 + .55 * turn} 1)`);
  const f = faceAt(t);
  const on = ramp(t, 3.2, 3.6);
  for (const k of FACES) $('f-' + k).setAttribute('opacity', k === f ? on : 0);

  // 底部呼吸光、碗沿光、挂坠充电
  $('foot-glow').setAttribute('opacity', .25 + .35 * (.5 + .5 * Math.sin(t * 2.2)));
  $('rim-light').setAttribute('opacity', t > 8.8 && t < 9.9 ? .9 : 0);
  $('pocket-charging').setAttribute('opacity', t > 13.6 ? .5 + .5 * (.5 + .5 * Math.sin(t * 4)) : 0);
  $('pocket-pendant').style.opacity = (t < 10 || t > 13.4) ? 1 : 0;

  // 挂坠镜头：轻轻摆动，睁眼，灯圈亮
  const pv = fade(t, 10.0, 13.5, .5);
  $('pendant').style.opacity = pv;
  $('pendant').style.transform = `scale(${1.04 - .04 * ramp(t, 10, 13.5)})`;
  $('swing').setAttribute('transform', `translate(0 40) rotate(${3 * Math.sin((t - 10) * 1.6)} 0 -400)`);
  const pe = ramp(t, 10.9, 11.3);
  $('p-eyes').setAttribute('opacity', pe);
  $('p-ring').setAttribute('opacity', pe);
  $('p-ring-glow').setAttribute('opacity', pe * .55);

  // 标题
  TITLES.forEach(([text, a, b, kind], i) => {
    const el = $('t' + i), v = fade(t, a, b, .7);
    el.style.opacity = v;
    el.style.transform = `translateY(${(1 - ramp(t, a, a + .9)) * 18}px)`;
    el.style.filter = `blur(${(1 - v) * 6}px)`;
  });
};
window.addEventListener('load', () => {
  if (location.hash === '#capture') return;
  const t0 = performance.now();
  const loop = () => { window.render(((performance.now() - t0) / 1000) % __DUR__); requestAnimationFrame(loop); };
  loop();
});
'''


def html():
    titles = ''
    styles = {
        'big': 'top:450px;font-size:128px;font-weight:600;letter-spacing:.02em',
        'bottom': 'top:900px;font-size:60px;font-weight:600;letter-spacing:.02em',
        'small': 'top:96px;font-size:60px;font-weight:600;letter-spacing:.02em',
        'end': 'top:740px;font-size:96px;font-weight:600;letter-spacing:.04em',
        'endsub': 'top:872px;font-size:38px;font-weight:400;color:#A1A1A6;letter-spacing:.08em',
    }
    for i, (text, a, b, kind) in enumerate(TITLES):
        grad = ('background:linear-gradient(180deg,#FFFFFF 30%,#B8C4D6);-webkit-background-clip:text;background-clip:text;color:transparent;'
                if kind in ('big', 'end') else '')
        titles += f'<div id="t{i}" class="t" style="{styles[kind]};{grad}">{text}</div>\n'
    script = (SCRIPT.replace('__TITLES__', json.dumps(TITLES, ensure_ascii=False))
              .replace('__FACES__', json.dumps(FACES)).replace('__DUR__', str(DURATION)))
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>伊芙 IF 样片</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;600&amp;display=swap">
<style>
html,body{{margin:0;background:#000;overflow:hidden}}
#frame{{position:relative;width:{W}px;height:{H}px;background:#000;overflow:hidden;font-family:"Noto Sans SC",system-ui,sans-serif}}
#stage{{position:absolute;inset:0;opacity:0}}
#unit,#pendant{{transform-origin:50% 50%}}
.t{{position:absolute;left:0;right:0;text-align:center;color:#F5F5F7;opacity:0}}
#vignette{{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,rgba(0,0,0,0) 45%,rgba(0,0,0,.75) 100%);pointer-events:none}}
</style></head>
<body><div id="frame">
<div id="stage">{unit_svg()}{pendant_svg()}</div>
<div id="vignette"></div>
{titles}</div>
<script>{script}</script>
</body></html>
'''


CAPTURE_JS = r'''
const {chromium} = require('playwright');
(async () => {
  const [page_url, out_dir, fps, dur, w, h] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: +w, height: +h}});
  await p.goto(page_url + '#capture');
  await p.waitForTimeout(1500);
  const n = Math.round(+fps * +dur);
  for (let i = 0; i < n; i++) {
    await p.evaluate(t => window.render(t), i / +fps);
    await p.screenshot({path: `${out_dir}/f${String(i).padStart(5, '0')}.png`});
  }
  await b.close();
})();
'''


def main():
    OUT.mkdir(exist_ok=True)
    page = OUT / 'sample.html'
    page.write_text(html(), encoding='utf-8')
    print('built', page.relative_to(ROOT))
    if '--html' in sys.argv:
        return
    with tempfile.TemporaryDirectory() as tmp:
        js = pathlib.Path(tmp) / 'capture.js'
        js.write_text(CAPTURE_JS)
        frames = pathlib.Path(tmp) / 'frames'
        frames.mkdir()
        subprocess.run(['node', str(js), page.as_uri(), str(frames), str(FPS), str(DURATION), str(W), str(H)], check=True)
        out = OUT / '伊芙IF_样片.mp4'
        subprocess.run([shutil.which('ffmpeg'), '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(frames / 'f%05d.png'),
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'slow', '-movflags', '+faststart', str(out)], check=True)
        print('built', out.relative_to(ROOT))


if __name__ == '__main__':
    main()
