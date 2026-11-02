"""工作页 static-html/X13-Density.html：球上的灯珠加密以后，看起来差多少（4 种方案并排、会动）。

表情用的是固件同一套表情引擎（firmware/face/face_engine.js 的 renderAt），画面用「画给你看」同一套画法（brain/eve/pixels.py 的 JS 版）。
可以调：看什么、离多远看、扩散膜多厚（灯珠的光晕开多少）。
用法：python3 tools/build_density.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'brain'))
from eve import pixels  # noqa: E402

SCENES = {k: pixels.build({'preset': k, 'seconds': s})[0].hex() for k, s in
          (('hourglass', 60), ('countdown', 90), ('rain', 60), ('fireworks', 60), ('heart', 60), ('aquarium', 60))}
FONT = {ch: list(g) for ch, g in zip(pixels.FONT_CH, pixels.FONT)}

CSS = r'''
.dc-root { --bg: #0B0E14; --card: #141821; --line: #262C38; --text: #EEF1F6; --sub: #9AA4B5; --eye: #56DEFF; --amber: #FFC233; }
.dc-root * { box-sizing: border-box; }
.dc-root { margin: 0; background: var(--bg); color: var(--text); font-family: 'Noto Sans SC', system-ui, sans-serif; }
.dc-wrap { max-width: 1500px; margin: 0 auto; padding: 28px max(16px, env(safe-area-inset-left, 0px)) 40px max(16px, env(safe-area-inset-right, 0px)); }
.dc-root h2 { margin: 0 0 6px; font-size: clamp(24px, 4vw, 36px); font-weight: 400; text-wrap: balance; }
.dc-lead { color: var(--sub); font-size: 15px; line-height: 1.7; max-width: 70ch; margin: 0 0 20px; }
.dc-controls { display: flex; flex-wrap: wrap; gap: 14px 28px; align-items: center; padding: 14px 16px; background: var(--card); border: 1px solid var(--line); border-radius: 14px; margin-bottom: 20px; }
.dc-group { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.dc-group > span { color: var(--sub); font-size: 13px; margin-right: 4px; letter-spacing: .06em; }
.dc-root button { background: #1E2430; color: var(--text); border: 1px solid var(--line); border-radius: 999px; padding: 7px 14px; font: inherit; font-size: 14px; cursor: pointer; }
.dc-root button.on { background: var(--eye); color: #04141A; border-color: var(--eye); }
.dc-root input[type=range] { width: 150px; accent-color: var(--eye); }
.dc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }
.dc-cell { background: var(--card); border: 1px solid var(--line); border-radius: 18px; padding: 14px; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.dc-cell canvas { width: 100%; aspect-ratio: 1 / 1.08; display: block; border-radius: 12px; background: #050608; }
.dc-name { font-size: 18px; }
.dc-name b { color: var(--eye); font-weight: 500; }
.dc-meta { color: var(--sub); font-size: 13px; line-height: 1.6; }
.dc-cost { color: var(--amber); }
.dc-note { color: var(--sub); font-size: 13px; line-height: 1.7; margin-top: 18px; max-width: 80ch; }
'''

BODY = r'''<div class="dc-root dc-wrap">
<h2>球上的灯珠加密，看起来差多少</h2>
<p class="dc-lead">四种方案并排，同一个表情、同一个画面。灯是一颗颗画出来的（位置按真实球面算），隔着熏黑球壳和扩散膜。
拉远一点看（或者把「离多远看」调到 1.5–2 米），就是平时在房间里看到它的样子。</p>

<div class="dc-controls">
  <div class="dc-group" id="dc-what"><span>看什么</span></div>
  <div class="dc-group"><span>离多远看</span><input type="range" id="dc-dist" min="0.4" max="2.5" step="0.1" value="1"><b id="dc-distv">1.0 米</b></div>
  <div class="dc-group"><span>扩散膜</span><input type="range" id="dc-blur" min="0" max="1" step="0.05" value="0.45"><b id="dc-blurv">中等</b></div>
</div>

<div class="dc-grid" id="dc-grid"></div>

<p class="dc-note">怎么算的：球直径约 15 厘米。表情画在正面「脸」那一块（约 16 厘米宽，沿球面量，下半截藏在碗沿下面），「画给你看」的画面画在露出来的正面正中约 11 厘米见方的一块（和专辑封面同一块）。四种方案这两块一样大，只是灯的间距不同，所以画的东西大小一样、细不细不同。
灯珠 2020 发光点约 1.6 毫米，1010 约 0.9 毫米。真实效果还取决于扩散膜和灯离球壳多远，要在灯珠测试板上实际看。
多花的钱是量产时每台估的灯珠 + 贴片费；打样时贵得多。</p>
</div>

'''

JS = r'''
const SCENES = __SCENES__;
const FONT = __FONT__;

// ---------- 「画给你看」的画法（和 brain/eve/pixels.py、firmware/face/pixel_scene.c 一样，只是能画任意大小）----------
const PAL = [[255, 90, 90], [255, 209, 102], [86, 222, 255], [124, 255, 138], [255, 140, 240]];
function hash32(x) { x >>>= 0; x ^= x >>> 16; x = Math.imul(x, 0x7feb352d) >>> 0; x ^= x >>> 15; x = Math.imul(x, 0x846ca68b) >>> 0; x ^= x >>> 16; return x >>> 0; }
const unit = h => (h & 0xFFFFFF) / 16777216, frac = v => v - Math.floor(v), clamp = (v, a, b) => v < a ? a : v > b ? b : v;
function decode(hex) {
  const d = hex.match(/../g).map(h => parseInt(h, 16));
  const sc = { bg: d.slice(3, 6), seconds: d[6] | (d[7] << 8), items: [] };
  let at = 9;
  for (let i = 0; i < d[8]; i++) {
    const per = (d[at + 5] | (d[at + 6] << 8)) * 10, s8 = v => v > 127 ? v - 256 : v, np = d[at + 9];
    sc.items.push({ kind: d[at], rgb: d.slice(at + 1, at + 4), anim: d[at + 4], per: Math.min(65535, per) || 1000, dx: s8(d[at + 7]) / 100, dy: s8(d[at + 8]) / 100, p: d.slice(at + 10, at + 10 + np) });
    at += 10 + np;
  }
  return sc;
}
function seg(px, py, ax, ay, bx, by) {
  const vx = bx - ax, vy = by - ay, wx = px - ax, wy = py - ay, l2 = vx * vx + vy * vy;
  const t = l2 > 0 ? clamp((wx * vx + wy * vy) / l2, 0, 1) : 0;
  return Math.hypot(wx - t * vx, wy - t * vy);
}
const edge = (ax, ay, bx, by, px, py) => (bx - ax) * (py - ay) - (by - ay) * (px - ax);
function inside(it, P, px, py, ang, level, n) {
  switch (it.kind) {
    case 1: return P(0) <= px && px < P(0) + P(2) && P(1) <= py && py < P(1) + P(3);
    case 2: return (px - P(0)) ** 2 + (py - P(1)) ** 2 <= P(2) ** 2;
    case 3: return Math.abs(Math.hypot(px - P(0), py - P(1)) - P(2)) <= 0.6 / n;
    case 4: {
      let [ax, ay, bx, by] = [P(0), P(1), P(2), P(3)];
      if (ang) { const c = Math.cos(ang), s = Math.sin(ang), vx = bx - ax, vy = by - ay; bx = ax + vx * c - vy * s; by = ay + vx * s + vy * c; }
      return seg(px, py, ax, ay, bx, by) <= 0.6 / n;
    }
    case 5: {
      const x = [P(0), P(2), P(4)], y = [P(1), P(3), P(5)];
      if (ang) { const cx = (x[0] + x[1] + x[2]) / 3, cy = (y[0] + y[1] + y[2]) / 3, c = Math.cos(ang), s = Math.sin(ang);
        for (let i = 0; i < 3; i++) { const vx = x[i] - cx, vy = y[i] - cy; x[i] = cx + vx * c - vy * s; y[i] = cy + vx * s + vy * c; } }
      const e0 = edge(x[0], y[0], x[1], y[1], px, py), e1 = edge(x[1], y[1], x[2], y[2], px, py), e2 = edge(x[2], y[2], x[0], y[0], px, py);
      return (e0 >= 0 && e1 >= 0 && e2 >= 0) || (e0 <= 0 && e1 <= 0 && e2 <= 0);
    }
    case 6: {
      const x = P(0), y = P(1), w = P(2), h = P(3);
      if (!(x <= px && px < x + w && y <= py && py < y + h)) return false;
      const d = it.p[4];
      return d === 0 ? py >= y + h * (1 - level) : d === 1 ? py < y + h * level : d === 2 ? px < x + w * level : px >= x + w * (1 - level);
    }
  }
  return false;
}
function renderScene(sc, t, n) {
  const buf = new Float32Array(n * n * 3);
  for (let i = 0; i < n * n; i++) for (let q = 0; q < 3; q++) buf[i * 3 + q] = sc.bg[q] / 255;
  const blend = (c, r, rgb, a) => {
    if (c < 0 || r < 0 || c >= n || r >= n || a <= 0) return;
    a = Math.min(a, 1); const o = (r * n + c) * 3;
    for (let q = 0; q < 3; q++) buf[o + q] += (rgb[q] - buf[o + q]) * a;
  };
  const point = (x, y, rgb, a) => blend(Math.floor(x * n), Math.floor(y * n), rgb, a);
  const total = sc.seconds * 1000, progress = clamp(t / total, 0, 1), ts = t / 1000, S = n >= 40 ? 3 : 2;
  sc.items.forEach((it, idx) => {
    const P = i => it.p[i] / 250, rgb = it.rgb.map(v => v / 255), ph = frac(t / it.per);
    let a = 1, ox = 0, oy = 0, ang = 0;
    if (it.anim === 1) a = ph < 0.5 ? 1 : 0;
    else if (it.anim === 2) a = 0.35 + 0.65 * (0.5 - 0.5 * Math.cos(2 * Math.PI * ph));
    else if (it.anim === 3) { const k = 0.5 - 0.5 * Math.cos(2 * Math.PI * ph); ox = it.dx * k; oy = it.dy * k; }
    else if (it.anim === 4) { ox = it.dx * ph; oy = it.dy * ph; }
    else if (it.anim === 5) ang = 2 * Math.PI * ph;
    else if (it.anim === 6) a = clamp(t / it.per, 0, 1);
    if (a <= 0) return;
    if (it.kind === 7) {
      const p = it.p, kind = p[0], cnt = Math.min(48, p[1]), ax = p[2] / 250, ay = p[3] / 250, aw = p[4] / 250, ah = p[5] / 250;
      // 粒子大小跟着密度变：同样大的雨点，灯密的时候占好几颗
      const dot = (x, y, col, al) => { const k = Math.max(1, Math.round(n / 32)); for (let j = 0; j < k; j++) for (let i = 0; i < k; i++) blend(Math.floor(x * n) + i, Math.floor(y * n) + j, col, al); };
      for (let i = 0; i < cnt; i++) {
        const h1 = hash32(idx * 7919 + i * 104729 + 1), h2 = hash32(h1), h3 = hash32(h2), u1 = unit(h1), u2 = unit(h2), u3 = unit(h3);
        let col = rgb;
        if (kind === 0) { const y = ay + ah * frac(u3 + ts * (0.9 + 0.5 * u2)), x = ax + aw * u1; dot(x, y, col, a); dot(x, y - 1 / 32, col, a * 0.45); }
        else if (kind === 4) { col = PAL[i % 5].map(v => v / 255); dot(ax + aw * frac(u1 + 0.04 * Math.sin(ts * 2.2 + u2 * 6.28)), ay + ah * frac(u3 + ts * (0.3 + 0.3 * u2)), col, a); }
        else if (kind === 3) { const life = frac(u3 + ts * (0.2 + 0.2 * u2)); dot(ax + aw * frac(u1 + 0.02 * Math.sin(ts * 3 + u2 * 6.28)), ay + ah * (1 - life), col, a * (life < 0.9 ? 0.8 : (1 - life) * 8)); }
        else if (kind === 7) {
          const b = i % 3, phb = ts / 1.8 + b / 3, cyc = Math.floor(phb) >>> 0, hb = hash32(idx * 31 + b * 977 + cyc * 7777), f = frac(phb);
          const cx = ax + aw * (0.2 + 0.6 * unit(hb)), cy = ay + ah * (0.2 + 0.45 * unit(hash32(hb)));
          col = PAL[hb % 5].map(v => v / 255);
          const an = 2 * Math.PI * Math.floor(i / 3) / Math.floor((cnt + 2) / 3) + unit(hb) * 6.28, r = 0.28 * aw * (1 - (1 - f) * (1 - f));
          // 密的时候烟花拖一点尾巴
          for (let k = 0; k < Math.max(1, Math.round(n / 24)); k++) {
            const rr = r * (1 - k * 0.12);
            point(cx + rr * Math.cos(an), cy + rr * Math.sin(an) + 0.08 * ah * f * f, col, a * (1 - f) * (1 - k * 0.3));
          }
        }
      }
      return;
    }
    if (it.kind === 8 || it.kind === 9) {
      let txt;
      if (it.kind === 8) { const left = Math.max(0, Math.ceil((total - t) / 1000)); txt = left >= 600 ? String(Math.ceil(left / 60)).padStart(2, '0') : `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`; }
      else txt = it.p.slice(2).map(c => String.fromCharCode(c)).join('');
      const scale = Math.max(1, Math.round(n / 16));
      let col = Math.round((P(0) + ox) * n); const row = Math.round((P(1) + oy) * n);
      for (const ch of txt) {
        const g = FONT[ch.toUpperCase()];
        if (g) for (let r = 0; r < 5; r++) for (let k = 0; k < 3; k++) if (g[r] & (4 >> k))
          for (let sy = 0; sy < scale; sy++) for (let sx = 0; sx < scale; sx++) blend(col + k * scale + sx, row + r * scale + sy, rgb, a);
        col += (ch === ':' ? 2 : 4) * scale;
      }
      return;
    }
    const level = it.kind === 6 ? P(5) + (P(6) - P(5)) * progress : 0;
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
      let hit = 0;
      for (let j = 0; j < S; j++) for (let i = 0; i < S; i++)
        hit += inside(it, P, (c + (i + 0.5) / S) / n - ox, (r + (j + 0.5) / S) / n - oy, ang, level, n) ? 1 : 0;
      if (hit) blend(c, r, rgb, a * hit / (S * S));
    }
  });
  const out = new Uint8Array(n * n * 3);
  for (let i = 0; i < out.length; i++) out[i] = Math.round(clamp(buf[i], 0, 1) * 255);
  return out;
}

// ---------- 四种方案 ----------
const R = 76.4, WIN = 160, DEG = Math.PI / 180;            // 球半径、正面「脸」那一块的宽（沿球面，mm）
const PLANS = [
  { key: 'A', n: 32, name: '现在', pitch: 5, led: 1.6, total: '约 1830 颗', how: '整球 5 毫米，2020 灯珠', cost: '不多花' },
  { key: 'B', n: 48, name: '正面加密', pitch: 3.33, led: 1.6, total: '约 3100 颗', how: '正面 3.3 毫米，其他地方 5 毫米，2020 灯珠', cost: '每台约 +130 元' },
  { key: 'C', n: 64, name: '正面加密更多', pitch: 2.5, led: 0.9, total: '约 4900 颗', how: '正面 2.5 毫米，其他地方 5 毫米，1010 小灯珠', cost: '每台约 +300 元' },
  { key: 'D', n: 46, name: '整球加密', pitch: 3.5, led: 1.6, total: '约 3700 颗', how: '整球 3.5 毫米，2020 灯珠', cost: '每台约 +200 元' },
];
const WHAT = [
  ['平静', 'face', 'calm'], ['开心', 'face', 'happy'], ['爱心眼', 'face', 'love'], ['惊讶', 'face', 'surprised'], ['说话', 'talk', 'calm'],
  ['沙漏', 'scene', 'hourglass'], ['倒计时', 'scene', 'countdown'], ['下雨', 'scene', 'rain'], ['烟花', 'scene', 'fireworks'], ['爱心', 'scene', 'heart'], ['鱼缸', 'scene', 'aquarium'],
];
let mode = WHAT[0];
const eng = EveFace.create(window.FACE_DATA);
const scenes = Object.fromEntries(Object.entries(SCENES).map(([k, h]) => [k, decode(h)]));
window.EveDensity = { renderScene, scenes };          // 演示页上面的大球也用（切灯珠密度、画给你看）

const whatEl = document.getElementById('dc-what');
WHAT.forEach((w, i) => {
  const b = document.createElement('button');
  b.textContent = w[0];
  if (!i) b.className = 'on';
  b.onclick = () => { whatEl.querySelectorAll('button').forEach(x => x.className = ''); b.className = 'on'; mode = w; if (w[1] !== 'scene') eng.set(w[2]); t0 = performance.now(); };
  whatEl.appendChild(b);
});
const dist = document.getElementById('dc-dist'), blur = document.getElementById('dc-blur');
const updLabels = () => {
  document.getElementById('dc-distv').textContent = (+dist.value).toFixed(1) + ' 米';
  const b = +blur.value;
  document.getElementById('dc-blurv').textContent = b < 0.15 ? '没有' : b < 0.4 ? '薄' : b < 0.7 ? '中等' : '厚';
};
dist.oninput = blur.oninput = updLabels;
updLabels();

const grid = document.getElementById('dc-grid');
const cells = PLANS.map(p => {
  const d = document.createElement('div');
  d.className = 'dc-cell';
  d.innerHTML = `<canvas></canvas><div class="dc-name"><b>${p.key}</b> · ${p.name}</div>
    <div class="dc-meta">${p.how}<br>正面 ${p.n}×${p.n} 颗 · 整球${p.total} · <span class="dc-cost">${p.cost}</span></div>`;
  grid.appendChild(d);
  const cv = d.querySelector('canvas');
  const put = (list, i, polar, az) => {
    const x = R * Math.sin(polar) * Math.sin(az), y = R * Math.cos(polar), z = R * Math.sin(polar) * Math.cos(az);
    if (z > 0 && polar < 102 * DEG) list.push([i, x, y, z / R]);      // 碗沿（约 102°）以下藏在底座里
  };
  // 表情：和固件一样，表情网格第 0 行在第 9 圈（一格 = 一颗灯）
  const leds = [], step = WIN / p.n;
  for (let r = 0; r < p.n; r++) for (let c = 0; c < p.n; c++)
    put(leds, r * p.n + c, (9 * 5 + (r + 0.5) * step) / R, (c + 0.5 - p.n / 2) * step / R);
  // 画给你看：和固件一样放在露出来的正面正中（极角 58° ± 40°，和专辑封面同一块），这一块里有几颗灯就画几格
  const ns = Math.round(80 * DEG * R / p.pitch), sleds = [];
  for (let r = 0; r < ns; r++) for (let c = 0; c < ns; c++) {
    const polar = (18 + (r + 0.5) * 80 / ns) * DEG;
    const az = ((c + 0.5) / ns - 0.5) * 80 * DEG * Math.sin(58 * DEG) / Math.max(0.2, Math.sin(polar));
    put(sleds, r * ns + c, polar, az);
  }
  d.querySelector('.dc-meta').innerHTML += `<br>画面那一块（约 11 厘米见方）：${ns}×${ns} 颗`;
  const off = document.createElement('canvas');
  return { p, cv, leds, sleds, ns, off };
});

let t0 = performance.now(), last = t0, talkPh = 0;
function frame(now) {
  if (!dcVisible) { last = now; requestAnimationFrame(frame); return; }
  const dt = Math.min(100, now - last); last = now;
  if (mode[1] === 'talk') { talkPh += dt; eng.talk(Math.round(128 + 110 * Math.sin(talkPh / 90) * Math.sin(talkPh / 370))); } else eng.talk(0);
  eng.tick(dt);
  const t = now - t0, D = +dist.value, B = +blur.value;
  for (const cell of cells) {
    const { p, cv, off } = cell;
    let leds = cell.leds;
    const W = cv.clientWidth, H = Math.round(W * 1.08), dpr = Math.min(2, window.devicePixelRatio || 1);
    if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); off.width = cv.width; off.height = cv.height; }
    const ctx = cv.getContext('2d'), o = off.getContext('2d');
    const pxmm = (W * dpr) * 0.44 / R / D;           // 1 米外：球大约占画面 88% 宽
    const cx = cv.width / 2, cy = cv.height * 0.47;
    let px;
    if (mode[1] === 'scene') {
      const sc = scenes[mode[2]];
      const tt = mode[2] === 'hourglass' || mode[2] === 'countdown' ? (t * 6) % (sc.seconds * 1000) : t % (sc.seconds * 1000);   // 计时的快进看
      px = renderScene(sc, tt, cell.ns);
      leds = cell.sleds;
    } else px = eng.renderAt(p.n);
    // 灯：每颗一个发光点
    o.clearRect(0, 0, off.width, off.height);
    o.globalCompositeOperation = 'lighter';
    const rad = Math.max(0.6, p.led / 2 * pxmm);
    for (const [i, x, y, k] of leds) {
      const r = px[i * 3], g = px[i * 3 + 1], b = px[i * 3 + 2];
      if (r + g + b < 6) continue;
      const kk = Math.min(1.6, 0.55 + k) * 1.35;          // 灯透过熏黑壳还是很亮：提一点
      o.fillStyle = `rgb(${Math.min(255, r * kk) | 0},${Math.min(255, g * kk) | 0},${Math.min(255, b * kk) | 0})`;
      o.beginPath();
      o.arc(cx + x * pxmm, cy - y * pxmm, rad * Math.sqrt(k), 0, Math.PI * 2);
      o.fill();
    }
    o.globalCompositeOperation = 'source-over';
    // 球
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = '#050608';
    ctx.fillRect(0, 0, cv.width, cv.height);
    const SR = R * pxmm;
    const g0 = ctx.createRadialGradient(cx - SR * 0.35, cy - SR * 0.4, SR * 0.1, cx, cy, SR);
    g0.addColorStop(0, '#1b1d22'); g0.addColorStop(0.7, '#0c0d10'); g0.addColorStop(1, '#060608');
    ctx.fillStyle = g0;
    ctx.beginPath(); ctx.arc(cx, cy, SR, 0, Math.PI * 2); ctx.fill();
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, SR, 0, Math.PI * 2); ctx.clip();
    // 隔着扩散膜：一层晕开的光 + 一层清楚的点（扩散膜越厚，清楚的越少）
    const bl = B * p.pitch * pxmm * 0.9;
    ctx.globalCompositeOperation = 'lighter';
    if (bl > 0.3) { ctx.filter = `blur(${bl}px)`; ctx.globalAlpha = 0.55 + 0.9 * B; ctx.drawImage(off, 0, 0); ctx.filter = 'none'; }
    ctx.globalAlpha = Math.max(0.15, 1 - B * 0.85);
    ctx.drawImage(off, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    // 亮面球壳的高光
    const hl = ctx.createRadialGradient(cx - SR * 0.42, cy - SR * 0.55, 0, cx - SR * 0.42, cy - SR * 0.55, SR * 0.5);
    hl.addColorStop(0, 'rgba(255,255,255,0.10)'); hl.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = hl; ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.restore();
    ctx.strokeStyle = 'rgba(255,255,255,0.10)';                     // 球的轮廓（黑球放在黑背景上，不描一下看不出边）
    ctx.lineWidth = Math.max(1, dpr);
    ctx.beginPath(); ctx.arc(cx, cy, SR, 0, Math.PI * 2); ctx.stroke();
    // 白色底座（碗口在球的最宽处往下约 2 厘米）
    const by = cy + 20 * pxmm, bw = 83 * pxmm;
    ctx.fillStyle = '#E9E7E2';
    ctx.beginPath();
    ctx.moveTo(cx - bw, by);
    ctx.quadraticCurveTo(cx - bw * 0.98, by + 45 * pxmm, cx - bw * 0.62, by + 62 * pxmm);
    ctx.lineTo(cx + bw * 0.62, by + 62 * pxmm);
    ctx.quadraticCurveTo(cx + bw * 0.98, by + 45 * pxmm, cx + bw, by);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#d7d4cd';
    ctx.fillRect(cx - bw, by - 1, bw * 2, Math.max(1, 1.2 * pxmm));
  }
  requestAnimationFrame(frame);
}
let dcVisible = true;
if ('IntersectionObserver' in window) new IntersectionObserver(es => { dcVisible = es[0].isIntersecting; }).observe(grid);
requestAnimationFrame(frame);
'''



def parts():
    """(样式, 内容, 脚本)：嵌进别的网页用（firmware/face/make_preview.py 把它放进球面演示页）。脚本要求页面里已经有 EveFace 和 window.FACE_DATA"""
    js = JS.replace('__SCENES__', json.dumps(SCENES)).replace('__FONT__', json.dumps(FONT, ensure_ascii=False))
    return CSS, BODY, '(() => {\n' + js + '\n})();\n'          # 包一层：和页面里别的脚本的变量名不打架


def main():
    css, body, js = parts()
    engine = (ROOT / 'firmware' / 'face' / 'face_engine.js').read_text(encoding='utf-8')
    data = json.dumps(json.loads((ROOT / 'firmware' / 'face' / 'face_data.json').read_text(encoding='utf-8')), separators=(',', ':'), ensure_ascii=False)
    html = ('<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>灯珠密度对比</title>\n<style>\nbody { margin: 0; background: #0B0E14; }\n' + css + '</style>\n</head>\n<body>\n' + body
            + '<script>\n' + engine + '\nwindow.FACE_DATA = ' + data + ';\n' + js + '</script>\n</body>\n</html>\n')
    (ROOT / 'static-html' / 'X13-Density.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
