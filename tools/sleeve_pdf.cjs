// 底座套裁片 → A4 横向拼贴 PDF（每页 1:1，页和页重叠 10 mm，对着十字拼）
//   node tools/sleeve_pdf.cjs   （需要 playwright；先跑 tools/sleeve_pattern.py 出 SVG）
const fs = require('fs'), path = require('path');
const {chromium} = require('playwright');
const dir = path.join(__dirname, '..', 'model', 'base_sleeve');
const svg = fs.readFileSync(path.join(dir, '底座套裁片_1比1.svg'), 'utf8');
const [pw, ph] = svg.match(/data-pattern="([\d.]+) ([\d.]+)"/).slice(1).map(Number);
const vx = -4, vy = -4, vw = pw + 8, vh = ph + 8;                 // 只拼裁片本身（四周留 4 mm），说明文字放每页上面
const PW = 297, PH = 210, M = 7, OV = 10, UW = PW - 2 * M, UH = PH - 2 * M - 14;
const cols = Math.ceil((vw - OV) / (UW - OV)), rows = Math.ceil((vh - OV) / (UH - OV));
const inner = svg.replace(/<svg[^>]*>/, '').replace('</svg>', '');
let pages = '';
for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
  const ox = vx + c * (UW - OV), oy = vy + r * (UH - OV);
  const cross = (x, y) => `<path d="M${x - 4},${y} h8 M${x},${y - 4} v8" stroke="#e53e3e" stroke-width="0.3"/><circle cx="${x}" cy="${y}" r="2" fill="none" stroke="#e53e3e" stroke-width="0.3"/>`;
  let marks = '';
  for (let k = 1; k < 4; k++) {               // 重叠带上的对位十字（全局坐标，相邻两页同一位置）
    const yy = oy + UH * k / 4, xx = ox + UW * k / 4;
    if (c > 0) marks += cross(ox + OV / 2, yy);
    if (c < cols - 1) marks += cross(ox + UW - OV / 2, yy);
    if (r > 0) marks += cross(xx, oy + OV / 2);
    if (r < rows - 1) marks += cross(xx, oy + UH - OV / 2);
  }
  pages += `<section><div class="lab">伊芙底座套裁片 · 第 ${r * cols + c + 1}/${rows * cols} 页（第 ${r + 1} 行第 ${c + 1} 列）· 按「实际大小 / 100%」打印 · 红十字对齐叠好，重叠 10 mm<br>
<svg width="50mm" height="4mm" viewBox="0 0 50 4" style="display:inline-block;vertical-align:middle"><rect x="0" y="0.5" width="50" height="3" fill="none" stroke="#000" stroke-width="0.25"/>${[...Array(11).keys()].map(k => `<line x1="${k * 5}" y1="0.5" x2="${k * 5}" y2="${k % 2 ? 2 : 3.5}" stroke="#000" stroke-width="0.25"/>`).join('')}</svg>
 ← 打印后量这条：正好 50 mm 才对 · 1 片，净尺寸（上沿、开口包边不加缝份）</div>
<svg xmlns="http://www.w3.org/2000/svg" width="${UW}mm" height="${UH}mm" viewBox="${ox} ${oy} ${UW} ${UH}">${inner}${marks}
<rect x="${ox}" y="${oy}" width="${UW}" height="${UH}" fill="none" stroke="#bbb" stroke-width="0.2"/></svg></section>`;
}
const html = `<!doctype html><meta charset="utf-8"><style>@page{size:${PW}mm ${PH}mm;margin:0}body{margin:0;font-family:sans-serif}
section{width:${PW}mm;height:${PH}mm;padding:${M}mm;box-sizing:border-box;page-break-after:always;overflow:hidden}.lab{font-size:3mm;height:14mm;color:#444;line-height:1.5}
svg{display:block}</style>${pages}`;
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.setContent(html); await p.pdf({path: path.join(dir, '底座套裁片_A4拼贴.pdf'), width: PW + 'mm', height: PH + 'mm', printBackground: true});
  await b.close(); console.log('pages', rows * cols, cols, rows);
})();
