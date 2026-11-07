// 网页预览用的表情引擎：和 face_engine.c 一行一行对应（同样的参数、同样的变形、同样的画法）。
// 用 node test_face_js.mjs 检查它和 C 版算出来的一模一样。
(function (root) {
  const MORPH_MS = 180, BLINK_MS = 170, TALK_LIFT = 2.2, GAZE_MAX = 3.0, GAZE_UP = 3.5, GAZE_DOWN = 2.5;

  function create(data) {
    const G = data.grid, SS = data.ss, EYE = data.eye_fields, MOUTH = data.mouth_fields;
    const faces = data.faces;
    const byName = Object.fromEntries(faces.map((f, i) => [f.name, i]));
    const ease = t => t * t * (3 - 2 * t);
    const follow = (v, target, dt, tau) => v + (target - v) * (1 - Math.exp(-dt / tau));
    const target = id => ({ l: faces[id].l.slice(), r: faces[id].r.slice(), m: faces[id].m.slice(), rgb: faces[id].rgb.slice() });
    const lerp = (a, b, t) => { for (let i = 0; i < a.length; i++) a[i] += (b[i] - a[i]) * t; };
    const E = Object.fromEntries(EYE.map((k, i) => [k, i]));
    const M = Object.fromEntries(MOUTH.map((k, i) => [k, i]));
    const f32 = Math.fround;

    const st = {
      current: byName.calm, previous: byName.calm, from: target(byName.calm), morphLeft: 0,
      blinkIn: 3000, blinkLeft: 0, talkLevel: 0, talkOpen: 0, talking: 0, gaze: [0, 0], look: [0, 0], rng: 12345,
    };
    const rand = () => { let x = st.rng; x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; return (st.rng = x); };
    const scheduleBlink = () => { st.blinkIn = 2500 + rand() % 3501; };
    const morphT = () => (st.morphLeft ? ease(1 - st.morphLeft / MORPH_MS) : 1);

    function basePose() {
      const p = target(st.current);
      if (!st.morphLeft) return p;
      const a = { l: st.from.l.slice(), r: st.from.r.slice(), m: st.from.m.slice(), rgb: st.from.rgb.slice() };
      const t = morphT();
      lerp(a.l, p.l, t); lerp(a.r, p.r, t); lerp(a.m, p.m, t); lerp(a.rgb, p.rgb, t);
      return a;
    }

    function set(name) {
      const id = typeof name === 'number' ? name : byName[name];
      if (id === undefined || id === st.current) return;
      st.from = basePose();
      st.previous = st.current;
      st.current = id;
      st.blinkLeft = 0;
      st.morphLeft = faces[id].safety || faces[st.previous].safety ? 0 : MORPH_MS;
    }

    const blinkable = () => {
      const f = faces[st.current];
      return !f.safety && f.l[E.rx] > 0.5 && f.r[E.rx] > 0.5 && f.l[E.ry] > 1.5 && f.r[E.ry] > 1.5;
    };

    function tick(dt) {
      st.morphLeft = dt >= st.morphLeft ? 0 : st.morphLeft - dt;
      st.talkOpen = follow(st.talkOpen, st.talkLevel / 255, dt, 45);
      st.talking = follow(st.talking, st.talkLevel ? 1 : 0, dt, st.talkLevel ? 90 : 300);
      st.look[0] = follow(st.look[0], st.gaze[0], dt, 120);
      st.look[1] = follow(st.look[1], st.gaze[1], dt, 120);
      if (st.blinkLeft) {
        st.blinkLeft = dt >= st.blinkLeft ? 0 : st.blinkLeft - dt;
        if (!st.blinkLeft) scheduleBlink();
        return;
      }
      if (dt >= st.blinkIn) {
        if (blinkable() && !st.morphLeft) st.blinkLeft = BLINK_MS; else scheduleBlink();
      } else st.blinkIn -= dt;
    }

    function pose() {
      const p = basePose();
      if (faces[st.current].safety) return p;
      const hasMouth = faces[st.current].m[M.ry] > 0.05;
      if (st.talking > 0.001) {
        const lift = hasMouth ? 0 : TALK_LIFT * st.talking;
        p.l[E.cy] -= lift; p.r[E.cy] -= lift;
        if (!hasMouth) lerp(p.m, [data.mouth[0], data.mouth[1], 1.6, 0.25 + 1.1 * st.talkOpen, -9, 0, 0, 0], st.talking);
        else p.m[M.ry] *= 1 + (0.6 * st.talkOpen - 0.2) * st.talking;
      }
      if (st.blinkLeft) {
        const t = 1 - st.blinkLeft / BLINK_MS;
        const b = t < 0.4 ? ease(t / 0.4) : 1 - ease((t - 0.4) / 0.6);
        for (const e of [p.l, p.r]) {
          e[E.cy] += 0.5 * b * e[E.ry] / 3.6;
          e[E.ry] *= 1 - 0.85 * b;
          e[E.glow] *= 1 - b;
        }
      }
      p.l[E.cx] += st.look[0]; p.r[E.cx] += st.look[0];
      p.l[E.cy] += st.look[1]; p.r[E.cy] += st.look[1];
      return p;
    }

    function eyeInside(e, x, y, ca, sa) {
      if (e[E.rx] < 0.05 || e[E.ry] < 0.05) return false;
      const dx = x - e[E.cx], dy = y - e[E.cy];
      const u = dx * ca + dy * sa, v = -dx * sa + dy * ca;
      if (Math.abs(u / e[E.rx]) ** e[E.n] + Math.abs(v / e[E.ry]) ** e[E.n] > 1) return false;
      if (dy < e[E.top_off] + e[E.top_slope] * dx || dy > e[E.bot_off] + e[E.bot_slope] * dx) return false;
      let a = dx / e[E.lo_rx], b = (dy - e[E.lo_dy]) / e[E.lo_ry];
      if (a * a + b * b <= 1) return false;
      a = dx / e[E.hi_rx]; b = (dy - e[E.hi_dy]) / e[E.hi_ry];
      if (a * a + b * b <= 1) return false;
      if (e[E.hole_rx] > 0.05) {
        a = (dx - e[E.hole_dx]) / e[E.hole_rx]; b = (dy - e[E.hole_dy]) / e[E.hole_ry];
        if (a * a + b * b <= 1) return false;
      }
      return true;
    }
    const glowInside = (e, x, y) => {
      const gx = e[E.cx] + e[E.glow_dx];
      return e[E.glow] > 0 && e[E.rx] >= 0.05 && x >= gx - 0.5 && x < gx + 0.5 && y >= e[E.cy] - 1.5 && y < e[E.cy] + 1.5;
    };
    function mouthInside(m, x, y) {
      if (m[M.rx] < 0.05 || m[M.ry] < 0.05) return false;
      const dx = (x - m[M.cx]) / m[M.rx], dy = (y - m[M.cy]) / m[M.ry];
      if (dx * dx + dy * dy > 1 || y - m[M.cy] < m[M.top_off]) return false;
      if (m[M.notch] > 0.01) {
        const a = (x - m[M.cx] + m[M.rx]) / (m[M.rx] * 0.95 * m[M.notch]), b = (y - m[M.cy]) / (m[M.ry] * 0.3 * m[M.notch]);
        if (a * a + b * b <= 1) return false;
      }
      if (m[M.hole_rx] > 0.05) {
        const a = (x - m[M.cx]) / m[M.hole_rx], b = (y - m[M.cy]) / m[M.hole_ry];
        if (a * a + b * b <= 1) return false;
      }
      return true;
    }

    // 画到 32×32 网格：返回 Uint8Array(32*32*3)，亮度 0–255（不算整体亮度和功耗上限）
    function render(out) {
      out = out || new Uint8Array(G * G * 3);
      const acc = new Float32Array(G * G * 3);
      const p = pose();
      const rot = [p.l, p.r].map(e => { const a = e[E.rot] * Math.PI / 180; return [Math.cos(a), Math.sin(a)]; });
      let c0 = G, c1 = -1, r0 = G, r1 = -1;
      const grow = (x0, x1, y0, y1) => {
        c0 = Math.min(c0, Math.floor(x0)); c1 = Math.max(c1, Math.ceil(x1)); r0 = Math.min(r0, Math.floor(y0)); r1 = Math.max(r1, Math.ceil(y1));
      };
      for (const e of [p.l, p.r]) {
        if (e[E.rx] < 0.05) continue;
        const rr = Math.max(e[E.rx], e[E.ry]) * 1.42 + 0.5;
        grow(e[E.cx] - rr, e[E.cx] + rr, e[E.cy] - rr, e[E.cy] + rr);
        if (e[E.glow] > 0) grow(e[E.cx] + e[E.glow_dx] - 1, e[E.cx] + e[E.glow_dx] + 1, e[E.cy] - 2, e[E.cy] + 2);
      }
      const m = p.m;
      if (m[M.rx] >= 0.05) grow(m[M.cx] - m[M.rx] - 0.5, m[M.cx] + m[M.rx] + 0.5, m[M.cy] - m[M.ry] - 0.5, m[M.cy] + m[M.ry] + 0.5);
      c0 = Math.max(c0, 0); r0 = Math.max(r0, 0); c1 = Math.min(c1, G - 1); r1 = Math.min(r1, G - 1);
      const glow = Math.max(p.l[E.glow], p.r[E.glow]);
      for (let r = r0; r <= r1; r++)
        for (let c = c0; c <= c1; c++) {
          let hit = 0, ghit = 0;
          for (let j = 0; j < SS; j++)
            for (let i = 0; i < SS; i++) {
              const x = f32(c - 0.5 + (i + 0.5) / SS), y = f32(r - 0.5 + (j + 0.5) / SS);
              if (eyeInside(p.l, x, y, rot[0][0], rot[0][1]) || eyeInside(p.r, x, y, rot[1][0], rot[1][1]) || mouthInside(m, x, y)) hit++;
              if (glowInside(p.l, x, y) || glowInside(p.r, x, y)) ghit++;
            }
          const k = hit / (SS * SS) + glow * ghit / (SS * SS);
          const o = (r * G + c) * 3;
          acc[o] += k * p.rgb[0]; acc[o + 1] += k * p.rgb[1]; acc[o + 2] += k * p.rgb[2];
        }
      const t = morphT();
      const addPx = (id, alpha) => {
        for (const [c, r, lv, R, Gg, B] of faces[id].px) {
          const k = alpha * lv / 255, o = (r * G + c) * 3;
          acc[o] += k * R; acc[o + 1] += k * Gg; acc[o + 2] += k * B;
        }
      };
      if (st.morphLeft) addPx(st.previous, 1 - t);
      addPx(st.current, t);
      for (let i = 0; i < acc.length; i++) out[i] = Math.min(255, Math.floor(acc[i] + 0.5));
      return out;
    }

    // 按别的分辨率画：同一张脸画到 N×N（N = 32 就是现在的球）。现在没有地方在用，留着以后换灯珠密度时用。
    // 眼睛、嘴按形状重新采样；爱心、星星这些小符号是 32×32 的像素图，按最近的格子放大
    function renderAt(N) {
      const k = N / G, S = 3, out = new Uint8Array(N * N * 3), acc = new Float32Array(N * N * 3);
      const p = pose();
      const rot = [p.l, p.r].map(e => { const a = e[E.rot] * Math.PI / 180; return [Math.cos(a), Math.sin(a)]; });
      const glow = Math.max(p.l[E.glow], p.r[E.glow]), m = p.m;
      for (let r = 0; r < N; r++)
        for (let c = 0; c < N; c++) {
          let hit = 0, ghit = 0;
          for (let j = 0; j < S; j++)
            for (let i = 0; i < S; i++) {
              const x = (c + (i + 0.5) / S) / k - 0.5, y = (r + (j + 0.5) / S) / k - 0.5;
              if (eyeInside(p.l, x, y, rot[0][0], rot[0][1]) || eyeInside(p.r, x, y, rot[1][0], rot[1][1]) || mouthInside(m, x, y)) hit++;
              if (glowInside(p.l, x, y) || glowInside(p.r, x, y)) ghit++;
            }
          const v = hit / (S * S) + glow * ghit / (S * S), o = (r * N + c) * 3;
          acc[o] += v * p.rgb[0]; acc[o + 1] += v * p.rgb[1]; acc[o + 2] += v * p.rgb[2];
        }
      const t = morphT(), sprite = new Float32Array(G * G * 3);
      const addPx = (id, alpha) => {
        for (const [c, r, lv, R, Gg, B] of faces[id].px) {
          const kk = alpha * lv / 255, o = (r * G + c) * 3;
          sprite[o] += kk * R; sprite[o + 1] += kk * Gg; sprite[o + 2] += kk * B;
        }
      };
      if (st.morphLeft) addPx(st.previous, 1 - t);
      addPx(st.current, t);
      for (let r = 0; r < N; r++)
        for (let c = 0; c < N; c++) {
          const o = (r * N + c) * 3, so = (Math.min(G - 1, Math.floor((r + 0.5) / k)) * G + Math.min(G - 1, Math.floor((c + 0.5) / k))) * 3;
          for (let q = 0; q < 3; q++) out[o + q] = Math.min(255, Math.floor(acc[o + q] + sprite[so + q] + 0.5));
        }
      return out;
    }

    return {
      state: st, faces, set, tick, render, renderAt, pose,
      talk: lv => { st.talkLevel = lv; },
      gazeTo: (dx, dy) => { st.gaze = [Math.max(-GAZE_MAX, Math.min(GAZE_MAX, dx)), Math.max(-GAZE_UP, Math.min(GAZE_DOWN, dy))]; },
      blink: () => { if (blinkable() && !st.morphLeft) st.blinkLeft = BLINK_MS; },
    };
  }
  root.EveFace = { create };
})(typeof window !== 'undefined' ? window : globalThis);
