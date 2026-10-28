// 把 promo.html 一帧一帧画出来交给 ffmpeg，再配上网页里合成的配乐。用法：node render_promo.js promo.html 临时目录 输出.mp4
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

(async () => {
  const [html, tmp, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1200 } });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file://' + path.resolve(html));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  // 配乐
  const b64 = await page.evaluate(async () => {
    const buf = await window.PROMO.soundtrack(44100);
    const bytes = new Uint8Array(window.PROMO.wav(buf));
    let s = '';
    for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(s);
  });
  const wavPath = path.join(tmp, 'soundtrack.wav');
  fs.writeFileSync(wavPath, Buffer.from(b64, 'base64'));
  // 画面
  const { FPS, DUR } = await page.evaluate(() => ({ FPS: window.PROMO.FPS, DUR: window.PROMO.DUR }));
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-i', wavPath, '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
    '-movflags', '+faststart', '-shortest', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const total = Math.round(FPS * DUR);
  for (let i = 0; i < total; i++) {
    const url = await page.evaluate(t => window.PROMO.frame(t).toDataURL('image/jpeg', 0.94), i / FPS);
    const buf = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 150 === 0) process.stdout.write(`  ${(i / FPS).toFixed(0)} s\n`);
  }
  ff.stdin.end();
  await new Promise((res, rej) => ff.on('close', c => (c ? rej(new Error('ffmpeg ' + c)) : res())));
  if (errors.length) console.log('页面错误：', errors);
  await browser.close();
})();
