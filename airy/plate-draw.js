// 長方形の板の応力のコンターと、縁に作用する外力の矢印（poly.html・bc.html で共用）。
// 板の範囲 rg = [x0, x1, y0, y1]、y は上向き。応力 a = poly-model.analyze() の結果。
import * as P from './poly-model.js';

export const VW = 1000;
const MAXW = 640, MAXH = 300, MT = 70;

const K = () => window.katex;
const tx = (tex) => (K() ? K().renderToString(tex, { displayMode: false, throwOnError: false }) : tex);
export const fmt = (v, d = 3) => {
  if (!Number.isFinite(v)) return '—';
  if (Math.abs(v) < 0.5 * 10 ** -d) return '0';
  return (+v.toFixed(d)).toString().replace('-', '−');
};

// viewBox は板の縦横比に合わせる
export function geom(rg) {
  const [x0, x1, y0, y1] = rg;
  const s = Math.min(MAXW / (x1 - x0), MAXH / (y1 - y0));
  const w = (x1 - x0) * s, h = (y1 - y0) * s;
  const VH = Math.round(h + 2 * MT);
  const left = (VW - w) / 2, top = MT;
  return { x0, x1, y0, y1, s, w, h, VH, left, top, px: (x) => left + (x - x0) * s, py: (y) => top + (y1 - y) * s };
}

const C_NEG = [36, 91, 141], C_MID = [255, 255, 255], C_POS = [200, 30, 30];
function color(v) {
  const t = Math.max(-1, Math.min(1, v)), a = Math.abs(t), c = t >= 0 ? C_POS : C_NEG;
  return [C_MID[0] + (c[0] - C_MID[0]) * a, C_MID[1] + (c[1] - C_MID[1]) * a, C_MID[2] + (c[2] - C_MID[2]) * a];
}

const NX = 240, NY = 120;
const off = document.createElement('canvas'); off.width = NX; off.height = NY;
function drawContour(p, g, els) {
  const vals = new Float64Array(NX * NY);
  let mx = 0;
  for (let j = 0; j < NY; j++) {
    const y = g.y1 - ((j + 0.5) / NY) * (g.y1 - g.y0);
    for (let i = 0; i < NX; i++) {
      const x = g.x0 + ((i + 0.5) / NX) * (g.x1 - g.x0);
      const v = P.evalAt(p, x, y);
      vals[j * NX + i] = v; mx = Math.max(mx, Math.abs(v));
    }
  }
  const cmax = mx > 1e-12 ? mx : 1;
  const ctx = off.getContext('2d'), img = ctx.createImageData(NX, NY);
  for (let k = 0; k < vals.length; k++) {
    const [r, gg, b] = color(vals[k] / cmax);
    img.data[4 * k] = r; img.data[4 * k + 1] = gg; img.data[4 * k + 2] = b; img.data[4 * k + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  const cv = els.cv, wrap = els.wrap, dpr = window.devicePixelRatio || 1;
  const w = wrap.clientWidth, h = wrap.clientHeight;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
  const c2 = cv.getContext('2d'), k = cv.width / VW;
  c2.clearRect(0, 0, cv.width, cv.height);
  c2.imageSmoothingEnabled = true;
  c2.drawImage(off, g.left * k, g.top * k, g.w * k, g.h * k);
  return cmax;
}
function drawColorbar(cmax, els) {
  const cv = els.cbar, c = cv.getContext('2d');
  for (let i = 0; i < cv.width; i++) {
    const [r, gg, b] = color(-1 + (2 * i) / (cv.width - 1));
    c.fillStyle = `rgb(${r | 0},${gg | 0},${b | 0})`; c.fillRect(i, 0, 1, cv.height);
  }
  els.cbarTicks.innerHTML = [-1, -0.5, 0, 0.5, 1].map((t) => `<span>${fmt(t * cmax, 2)}</span>`).join('');
}

export const arrowSvg = (x1, y1, x2, y2, c, w = 2, head = 9, extra = '') => {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
  if (L < 2) return '';
  const hl = Math.min(head, L * 0.6), ux = dx / L, uy = dy / L, bx = x2 - ux * hl, by = y2 - uy * hl, hw = hl * 0.45;
  return `<line x1="${x1}" y1="${y1}" x2="${bx}" y2="${by}" stroke="${c}" stroke-width="${w}"${extra}/>` +
    `<polygon points="${x2},${y2} ${bx - uy * hw},${by + ux * hw} ${bx + uy * hw},${by - ux * hw}" fill="${c}"/>`;
};

// 4 辺：外向きの法線が x 軸となす角 α
export const EDGES = [
  { key: 'r', name: '右の縁', alpha: 0, pts: (g, t) => [g.x1, g.y0 + t * (g.y1 - g.y0)] },
  { key: 't', name: '上の縁', alpha: 90, pts: (g, t) => [g.x0 + t * (g.x1 - g.x0), g.y1] },
  { key: 'l', name: '左の縁', alpha: 180, pts: (g, t) => [g.x0, g.y0 + t * (g.y1 - g.y0)] },
  { key: 'b', name: '下の縁', alpha: 270, pts: (g, t) => [g.x0 + t * (g.x1 - g.x0), g.y0] },
];

// 板を描く。opts = { els: {wrap, cv, svg, lbl, cbar, cbarTicks}, rg, a, comp, bc, probe, extraSvg(g), extraLabels(g), edgeStyle(key), tickDy }
// edgeStyle(key) が { dash: true } を返す縁は、外力の矢印を破線で描く（合力だけ合わせた縁など）
export function drawPlate(opts) {
  const { els, rg, a, comp, bc, probe } = opts;
  const g = geom(rg);
  els.wrap.style.aspectRatio = `${VW} / ${g.VH}`;
  const cmax = drawContour([a.sxx, a.syy, a.sxy][comp], g, els);
  const INK = '#1d2932', LC = '#bd442c';
  let s = `<rect x="${g.left}" y="${g.top}" width="${g.w}" height="${g.h}" fill="none" stroke="${INK}" stroke-width="2"/>`;
  const labels = [];
  // 座標軸（原点が範囲内なら原点から、外なら左下の外に小さく）
  const inX = g.x0 <= 0 && 0 <= g.x1, inY = g.y0 <= 0 && 0 <= g.y1;
  const ox = inX ? g.px(0) : g.left - 50, oy = inY ? g.py(0) : g.top + g.h + 40;
  s += arrowSvg(ox, oy, ox + 60, oy, INK, 1.3, 8) + arrowSvg(ox, oy, ox, oy - 60, INK, 1.3, 8);
  s += `<circle cx="${ox}" cy="${oy}" r="3" fill="${INK}"/>`;
  labels.push([ox + 70, oy, tx('x')], [ox, oy - 70, tx('y')], [ox - 12, oy + 12, tx('O')]);
  // 目盛り（範囲の端）
  const TD = opts.tickDy || 16;
  labels.push([g.left, g.top + g.h + TD, `<small>${fmt(g.x0, 2)}</small>`], [g.left + g.w, g.top + g.h + TD, `<small>${fmt(g.x1, 2)}</small>`]);
  labels.push([g.left - 22, g.top + g.h, `<small>${fmt(g.y0, 2)}</small>`], [g.left - 22, g.top, `<small>${fmt(g.y1, 2)}</small>`]);
  if (opts.extraSvg) s += opts.extraSvg(g);
  // 境界の外力
  if (bc) {
    // 垂直応力とせん断応力を別の矢印で描く。
    // 垂直: 根元を縁に置き、引張は外へ・圧縮は物体の中へ（先端を結ぶ線で分布の形も見せる）。
    // せん断: 縁に沿った矢印を、縁から少し離して描く（垂直の矢印が出る側の反対側。無ければ外側）。
    const M = 9, NE = 24, GAP = 11;
    // 外向きの法線 n と、縁に沿った向き t（ともに数学座標）。外力 F を n 成分・t 成分に分ける
    const compOf = (e, tt) => {
      const [x, y] = e.pts(g, tt), f = P.traction(a, x, y, e.alpha);
      const r = (e.alpha * Math.PI) / 180, n = [Math.cos(r), Math.sin(r)], tv = [-n[1], n[0]];
      return { x, y, n, tv, fn: f[0] * n[0] + f[1] * n[1], ft: f[0] * tv[0] + f[1] * tv[1] };
    };
    let nmax = 0, tmax = 0;
    const per = EDGES.map((e) => {
      const arr = [], env = [];
      for (let k = 0; k < M; k++) arr.push(compOf(e, (k + 0.5) / M));
      for (let k = 0; k <= NE; k++) env.push(compOf(e, k / NE));
      for (const c of env) { nmax = Math.max(nmax, Math.abs(c.fn)); tmax = Math.max(tmax, Math.abs(c.ft)); }
      return { e, arr, env };
    });
    // 長さは成分ごとに、その成分の最大値で正規化する（向きと分布の形を見せる）
    const fmax = Math.max(nmax, tmax);
    if (fmax > 1e-12) {
      const LN = nmax > fmax * 1e-6 ? 54 / nmax : 0, LT = tmax > fmax * 1e-6 ? 40 / tmax : 0;
      const NC = LC, SC = '#2f8f6f', tiny = fmax * 1e-6;
      for (const { e, arr, env } of per) {
        const st = (opts.edgeStyle && opts.edgeStyle(e.key)) || {};
        const dash = st.dash ? ' stroke-dasharray="4 3"' : '';
        const hasN = env.some((c) => Math.abs(c.fn) > tiny);
        // 垂直応力
        if (hasN) {
          s += `<polyline points="${env.map((c) => `${g.px(c.x) + c.n[0] * c.fn * LN},${g.py(c.y) - c.n[1] * c.fn * LN}`).join(' ')}" fill="none" stroke="${NC}" stroke-width="1" opacity="0.7"${dash}/>`;
          for (const c of arr) {
            if (Math.abs(c.fn) <= tiny) continue;
            const X = g.px(c.x), Y = g.py(c.y);
            s += arrowSvg(X, Y, X + c.n[0] * c.fn * LN, Y - c.n[1] * c.fn * LN, NC, 1.6, 7, dash);
          }
        }
        // せん断応力（垂直の矢印がある縁は板の内側に、無い縁は外側に）
        const side = hasN ? -1 : 1;
        for (const c of arr) {
          if (Math.abs(c.ft) <= tiny) continue;
          const X = g.px(c.x) + side * GAP * c.n[0], Y = g.py(c.y) - side * GAP * c.n[1];
          const dx = c.tv[0] * c.ft * LT, dy = -c.tv[1] * c.ft * LT;
          s += arrowSvg(X - dx / 2, Y - dy / 2, X + dx / 2, Y + dy / 2, SC, 1.6, 7, dash);
        }
      }
    }
  }
  if (opts.extraLabels) labels.push(...opts.extraLabels(g));
  // 探触点
  if (probe) s += `<circle cx="${g.px(probe[0])}" cy="${g.py(probe[1])}" r="5" fill="none" stroke="#7d5ba6" stroke-width="2.2"/>`;
  els.svg.setAttribute('viewBox', `0 0 ${VW} ${g.VH}`);
  els.svg.innerHTML = s;
  els.lbl.innerHTML = labels.map(([x, y, h]) => `<span style="left:${(x / VW) * 100}%;top:${(y / g.VH) * 100}%">${h}</span>`).join('');
  drawColorbar(cmax, els);
  return g;
}

// 図の上の点 → 板の座標（範囲外なら null）
export function pointerToXY(e, wrap, rg) {
  const g = geom(rg), r = wrap.getBoundingClientRect(), k = r.width / VW;
  const X = (e.clientX - r.left) / k, Y = (e.clientY - r.top) / k;
  const x = g.x0 + (X - g.left) / g.s, y = g.y1 - (Y - g.top) / g.s;
  return (x >= g.x0 && x <= g.x1 && y >= g.y0 && y <= g.y1) ? [x, y] : null;
}
