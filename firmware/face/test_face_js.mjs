// 检查网页版表情引擎（face_engine.js）和固件 C 版（face_engine.c）算出来的一样：node test_face_js.mjs
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
require('./face_engine.js');
const data = JSON.parse(readFileSync(new URL('./face_data.json', import.meta.url)));
const lines = execFileSync('./face_dump').toString().trim().split('\n');
const want = Object.fromEntries(lines.map(l => { const p = l.split(' '); const n = l.startsWith('face') ? 2 : 1; return [p.slice(0, n).join(' '), p.slice(n).map(Number)]; }));

let bad = 0;
function check(tag, got) {
  const w = want[tag];
  let worst = 0;
  for (let i = 0; i < w.length; i++) worst = Math.max(worst, Math.abs(w[i] - got[i]));
  if (worst > 2) { console.log(`${tag}：最大差 ${worst}`); bad++; }
}

for (const f of data.faces) {
  const e = EveFace.create(data);
  e.state.blinkIn = 100000;
  e.set(f.name);
  for (let i = 0; i < 40; i++) e.tick(10);
  check(`face ${f.name}`, e.render());
}
const e = EveFace.create(data);
e.state.blinkIn = 100000;
e.set('happy');
for (let i = 0; i < 14; i++) e.tick(10);
check('morph_calm_happy', e.render());
e.set('love');
for (let i = 0; i < 10; i++) e.tick(10);
check('morph_happy_love', e.render());
for (let i = 0; i < 30; i++) e.tick(10);
e.set('calm');
for (let i = 0; i < 30; i++) e.tick(10);
e.talk(200);
for (let i = 0; i < 12; i++) e.tick(10);
check('talk', e.render());
e.talk(0);
for (let i = 0; i < 100; i++) e.tick(10);
e.gazeTo(-2, 1);
for (let i = 0; i < 9; i++) e.tick(10);
check('gaze', e.render());
e.set('kiss');
e.talk(230);
for (let i = 0; i < 40; i++) e.tick(10);
check('kiss_talk', e.render());
e.talk(0);
e.set('calm');
for (let i = 0; i < 100; i++) e.tick(10);
e.state.blinkIn = 5;
e.tick(10);
e.tick(50);
check('blink', e.render());

if (bad) { console.log(`${bad} 处不一样`); process.exit(1); }
console.log(`网页版和固件一致：${data.faces.length} 个表情 + 变形 / 说话 / 看人 / 眨眼`);
