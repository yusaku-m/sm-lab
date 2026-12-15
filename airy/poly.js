// エアリーの応力関数（多項式）— 弾性力学テキスト 3.3・3.4。状態・UI・描画・式。
// 計算は poly-model.js（多項式の微分・適合条件・境界の外力）。
// ページは airy/index.html#k=poly&… からも開ける（index.html が k=poly ならここへ移る）。
import * as P from './poly-model.js';

const COMP_TEX = ['\\sigma_{xx}', '\\sigma_{yy}', '\\sigma_{xy}'];
const COMP_KEY = ['xx', 'yy', 'xy'];

// 演習ごとの選択肢は持たない。各問は URL ハッシュ（ph・rg・c）だけで再現し、テキストからそのハッシュでリンクする（tensor/ と同じ）。

// 入力の手がかり（演習ではなく、応力関数の代表的な形）。押すと φ と板の範囲を入れる。
const EXAMPLES = [
  { name: '一様な引張', ph: '1:0:2' },
  { name: '一様なせん断', ph: '-1:1:1' },
  { name: '純粋曲げ', ph: '1:0:3' },
  { name: '片持ち梁の先端の集中荷重', ph: '-2:1:3,1.5:1:1', rg: [-2, 0, -0.5, 0.5] },
  { name: '単純支持梁の等分布荷重', ph: '-0.75:2:1,1:2:3,-0.2:0:5,-0.9:0:3,-0.25:2:0', rg: [-1, 1, -0.5, 0.5] },
];

const defaultState = () => ({ phi: P.fromHash('1:1:3'), comp: 0, bc: true, rg: [0, 2, -0.5, 0.5] });
const state = defaultState();
let hashTimer = 0, lastHash = '', probe = null;

const $ = (id) => document.getElementById(id);
const K = () => window.katex;
const tx = (tex, display = false) => (K() ? K().renderToString(tex, { displayMode: display, throwOnError: false }) : tex);
const fmt = (v, d = 3) => {
  if (!Number.isFinite(v)) return '—';
  if (Math.abs(v) < 0.5 * 10 ** -d) return '0';
  return (+v.toFixed(d)).toString().replace('-', '−');
};

// ---------------------------------------------------------------- UI

function syncInputs() {
  if (document.activeElement !== $('phi')) $('phi').value = P.toText(state.phi);
  $('comp').value = String(state.comp);
  $('bc').checked = state.bc;
  ['x0', 'x1', 'y0', 'y1'].forEach((id, i) => { if (document.activeElement !== $(id)) $(id).value = state.rg[i]; });
}
for (const ex of EXAMPLES) {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn ex-btn'; b.textContent = ex.name;
  b.addEventListener('click', () => {
    state.phi = P.fromHash(ex.ph); state.rg = (ex.rg || defaultState().rg).slice();
    $('phi').value = P.toText(state.phi); setMsg(''); render();
  });
  $('ex-row').appendChild(b);
}
let phiTimer = 0;
$('phi').addEventListener('input', () => {
  clearTimeout(phiTimer);
  phiTimer = setTimeout(() => {
    try { state.phi = P.parse($('phi').value); setMsg(''); render(); } catch (e) { setMsg(e.message); }
  }, 250);
});
$('phi').addEventListener('blur', () => syncInputs());
function setMsg(m) {
  $('phi-msg').classList.toggle('err', !!m);
  if (m) $('phi-msg').textContent = m;
  else $('phi-msg').innerHTML = `係数は数で入力します（テキストの ${tx('\\alpha')} などは 1 として試す）。<code>x^2 y^3</code>・<code>-1/5 y^5</code>・<code>3x*y^2</code> のように書けます。`;
}
$('comp').addEventListener('change', () => { state.comp = +$('comp').value; render(); });
$('bc').addEventListener('change', () => { state.bc = $('bc').checked; render(); });
['x0', 'x1', 'y0', 'y1'].forEach((id, i) => $(id).addEventListener('change', () => {
  const v = +$(id).value;
  if (!Number.isFinite(v)) return;
  const r = state.rg.slice(); r[i] = v;
  if (r[1] - r[0] > 0.05 && r[3] - r[2] > 0.05) { state.rg = r; render(); } else syncInputs();
}));

// ---------------------------------------------------------------- 図（viewBox は板の縦横比に合わせる）
const VW = 1000, MAXW = 640, MAXH = 300, ML = 180, MT = 70;
function geom() {
  const [x0, x1, y0, y1] = state.rg;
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
const compPoly = (a) => [a.sxx, a.syy, a.sxy][state.comp];

const NX = 240, NY = 120;
const off = document.createElement('canvas'); off.width = NX; off.height = NY;
let cmax = 1;
function drawContour(a, g) {
  const p = compPoly(a), vals = new Float64Array(NX * NY);
  let mx = 0;
  for (let j = 0; j < NY; j++) {
    const y = g.y1 - ((j + 0.5) / NY) * (g.y1 - g.y0);
    for (let i = 0; i < NX; i++) {
      const x = g.x0 + ((i + 0.5) / NX) * (g.x1 - g.x0);
      const v = P.evalAt(p, x, y);
      vals[j * NX + i] = v; mx = Math.max(mx, Math.abs(v));
    }
  }
  cmax = mx > 1e-12 ? mx : 1;
  const ctx = off.getContext('2d'), img = ctx.createImageData(NX, NY);
  for (let k = 0; k < vals.length; k++) {
    const [r, gg, b] = color(vals[k] / cmax);
    img.data[4 * k] = r; img.data[4 * k + 1] = gg; img.data[4 * k + 2] = b; img.data[4 * k + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  const cv = $('poly-cv'), wrap = $('poly-wrap'), dpr = window.devicePixelRatio || 1;
  const w = wrap.clientWidth, h = wrap.clientHeight;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
  const c2 = cv.getContext('2d'), k = cv.width / VW;
  c2.clearRect(0, 0, cv.width, cv.height);
  c2.imageSmoothingEnabled = true;
  c2.drawImage(off, g.left * k, g.top * k, g.w * k, g.h * k);
}
function drawColorbar() {
  const cv = $('cbar'), c = cv.getContext('2d');
  for (let i = 0; i < cv.width; i++) {
    const [r, gg, b] = color(-1 + (2 * i) / (cv.width - 1));
    c.fillStyle = `rgb(${r | 0},${gg | 0},${b | 0})`; c.fillRect(i, 0, 1, cv.height);
  }
  $('cbar-ticks').innerHTML = [-1, -0.5, 0, 0.5, 1].map((t) => `<span>${fmt(t * cmax, 2)}</span>`).join('');
}

const arrowSvg = (x1, y1, x2, y2, c, w = 2, head = 9) => {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
  if (L < 2) return '';
  const hl = Math.min(head, L * 0.6), ux = dx / L, uy = dy / L, bx = x2 - ux * hl, by = y2 - uy * hl, hw = hl * 0.45;
  return `<line x1="${x1}" y1="${y1}" x2="${bx}" y2="${by}" stroke="${c}" stroke-width="${w}"/>` +
    `<polygon points="${x2},${y2} ${bx - uy * hw},${by + ux * hw} ${bx + uy * hw},${by - ux * hw}" fill="${c}"/>`;
};

// 4 辺：外向きの法線が x 軸となす角 α
const EDGES = [
  { name: '右の縁', alpha: 0, pts: (g, t) => [g.x1, g.y0 + t * (g.y1 - g.y0)] },
  { name: '上の縁', alpha: 90, pts: (g, t) => [g.x0 + t * (g.x1 - g.x0), g.y1] },
  { name: '左の縁', alpha: 180, pts: (g, t) => [g.x0, g.y0 + t * (g.y1 - g.y0)] },
  { name: '下の縁', alpha: 270, pts: (g, t) => [g.x0 + t * (g.x1 - g.x0), g.y0] },
];

function renderPlate(a) {
  const g = geom();
  $('poly-wrap').style.aspectRatio = `${VW} / ${g.VH}`;
  drawContour(a, g);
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
  labels.push([g.left, g.top + g.h + 16, `<small>${fmt(g.x0, 2)}</small>`], [g.left + g.w, g.top + g.h + 16, `<small>${fmt(g.x1, 2)}</small>`]);
  labels.push([g.left - 22, g.top + g.h, `<small>${fmt(g.y0, 2)}</small>`], [g.left - 22, g.top, `<small>${fmt(g.y1, 2)}</small>`]);
  // 境界の外力
  if (state.bc) {
    // テキストの図（図1.2・3.5〜3.7）と同じく、垂直応力とせん断応力を別の矢印で描く。
    // 垂直: 根元を縁に置き、引張は外へ・圧縮は物体の中へ（先端を結ぶ線で分布の形も見せる）。
    // せん断: 縁に沿った矢印を、縁から少し離して描く（垂直の矢印が出る側の反対側。無ければ外側）。
    const M = 9, NE = 24, GAP = 11;
    // 外向きの法線 n と、縁に沿った向き t（ともに数学座標）。外力 F を n 成分・t 成分に分ける
    const comp = (e, tt) => {
      const [x, y] = e.pts(g, tt), f = P.traction(a, x, y, e.alpha);
      const r = (e.alpha * Math.PI) / 180, n = [Math.cos(r), Math.sin(r)], tv = [-n[1], n[0]];
      return { x, y, n, tv, fn: f[0] * n[0] + f[1] * n[1], ft: f[0] * tv[0] + f[1] * tv[1] };
    };
    let nmax = 0, tmax = 0;
    const per = EDGES.map((e) => {
      const arr = [], env = [];
      for (let k = 0; k < M; k++) arr.push(comp(e, (k + 0.5) / M));
      for (let k = 0; k <= NE; k++) env.push(comp(e, k / NE));
      for (const c of env) { nmax = Math.max(nmax, Math.abs(c.fn)); tmax = Math.max(tmax, Math.abs(c.ft)); }
      return { arr, env };
    });
    // 長さは成分ごとに、その成分の最大値で正規化する（テキストの図と同じく向きと分布の形を見せる）
    const fmax = Math.max(nmax, tmax);
    if (fmax > 1e-12) {
      const LN = nmax > fmax * 1e-6 ? 54 / nmax : 0, LT = tmax > fmax * 1e-6 ? 40 / tmax : 0;
      const NC = LC, SC = '#2f8f6f', tiny = fmax * 1e-6;
      for (const { arr, env } of per) {
        const hasN = env.some((c) => Math.abs(c.fn) > tiny);
        // 垂直応力
        if (hasN) {
          s += `<polyline points="${env.map((c) => `${g.px(c.x) + c.n[0] * c.fn * LN},${g.py(c.y) - c.n[1] * c.fn * LN}`).join(' ')}" fill="none" stroke="${NC}" stroke-width="1" opacity="0.7"/>`;
          for (const c of arr) {
            if (Math.abs(c.fn) <= tiny) continue;
            const X = g.px(c.x), Y = g.py(c.y);
            s += arrowSvg(X, Y, X + c.n[0] * c.fn * LN, Y - c.n[1] * c.fn * LN, NC, 1.6, 7);
          }
        }
        // せん断応力（垂直の矢印がある縁は板の内側に、無い縁は外側に）
        const side = hasN ? -1 : 1;
        for (const c of arr) {
          if (Math.abs(c.ft) <= tiny) continue;
          const X = g.px(c.x) + side * GAP * c.n[0], Y = g.py(c.y) - side * GAP * c.n[1];
          const dx = c.tv[0] * c.ft * LT, dy = -c.tv[1] * c.ft * LT;
          s += arrowSvg(X - dx / 2, Y - dy / 2, X + dx / 2, Y + dy / 2, SC, 1.6, 7);
        }
      }
    }
  }
  // 探触点
  if (probe) s += `<circle cx="${g.px(probe[0])}" cy="${g.py(probe[1])}" r="5" fill="none" stroke="#7d5ba6" stroke-width="2.2"/>`;
  const svg = $('poly-svg');
  svg.setAttribute('viewBox', `0 0 ${VW} ${g.VH}`);
  svg.innerHTML = s;
  $('poly-lbl').innerHTML = labels.map(([x, y, h]) => `<span style="left:${(x / VW) * 100}%;top:${(y / g.VH) * 100}%">${h}</span>`).join('');
  drawColorbar();
}

// 探触
{
  const wrap = $('poly-wrap');
  const setFrom = (e) => {
    const g = geom(), r = wrap.getBoundingClientRect(), k = r.width / VW;
    const X = (e.clientX - r.left) / k, Y = (e.clientY - r.top) / k;
    const x = g.x0 + (X - g.left) / g.s, y = g.y1 - (Y - g.top) / g.s;
    probe = (x >= g.x0 && x <= g.x1 && y >= g.y0 && y <= g.y1) ? [x, y] : null;
    render({ light: true });
  };
  wrap.addEventListener('pointermove', setFrom);
  wrap.addEventListener('pointerdown', setFrom);
}

// ---------------------------------------------------------------- 式
function renderFormulas(a) {
  const D = (t) => `<div class="eq">${tx(t, true)}</div>`;
  let h = `<p>入力した応力関数:</p>` + D(`\\phi=${P.toTex(state.phi)}`);
  h += `<p class="step">STEP 1　適合条件（式3.19）</p>`;
  h += D(`\\frac{\\partial^4\\phi}{\\partial x^4}+2\\frac{\\partial^4\\phi}{\\partial x^2\\partial y^2}+\\frac{\\partial^4\\phi}{\\partial y^4}=${wrapTerm(a.t1)}+${wrapTerm(a.t2)}+${wrapTerm(a.t3)}=${P.toTex(a.bih)}`);
  h += a.ok
    ? `<p class="verdict ok">すべての点で 0 になるので、適合条件を満たします（体積力が無い場合の現実の応力分布に対応しうる）。</p>`
    : `<p class="verdict ng">${tx(P.toTex(a.bih))} はすべての点では 0 にならないので、適合条件を満たしません（現実の応力分布に対応しない）。` +
      `係数を調整して 0 になるようにできれば、その条件のもとで対応します。</p>`;
  $('f-check').innerHTML = h;

  let s = `<p class="step">STEP 2　応力（式3.18）</p>`;
  s += D(`\\begin{aligned}\\sigma_{xx}&=\\frac{\\partial^2\\phi}{\\partial y^2}=${P.toTex(a.sxx)}\\\\ \\sigma_{yy}&=\\frac{\\partial^2\\phi}{\\partial x^2}=${P.toTex(a.syy)}\\\\ \\sigma_{xy}&=-\\frac{\\partial^2\\phi}{\\partial x\\partial y}=${P.toTex(a.sxy)}\\end{aligned}`);
  s += `<p class="note">応力関数から求めた応力は、${tx('\\phi')} が何であっても釣合い方程式（式3.17a,b）を満たします。図の色は ${tx(COMP_TEX[state.comp])} です（目盛りは範囲内の最大値で正規化）。</p>`;
  if (!a.ok) s += `<p class="note">適合条件を満たさないので、この応力を生じさせる変形はありません（参考に描いています）。</p>`;
  $('f-stress').innerHTML = s;

  const g = geom();
  let b = `<p>縁の外向きの法線が ${tx('x')} 軸となす角を ${tx('\\alpha')} とすると、縁に作用している単位面積あたりの外力は（式3.5）</p>`;
  b += D('F_x=\\sigma_{xx}\\cos\\alpha+\\sigma_{xy}\\sin\\alpha,\\qquad F_y=\\sigma_{yy}\\sin\\alpha+\\sigma_{xy}\\cos\\alpha');
  b += `<p>長方形の 4 つの縁では次のようになります。図では縁に垂直な成分（垂直応力、赤）と縁に沿った成分（せん断応力、緑）を分けて描いています（引張は外へ、圧縮は板の中へ。矢印の長さは成分ごとに、その最大値で正規化しています）。逆に、与えられた外力からこの式で応力関数の係数を決めるのが 3.4 節の問題です。</p>`;
  const sub = (p, v, val) => { const q = new Map(); for (const [k, c] of p) { const [i, j] = k.split(',').map(Number); const kk = v === 'x' ? `0,${j}` : `${i},0`; q.set(kk, (q.get(kk) || 0) + c * val ** (v === 'x' ? i : j)); } return P.clean(q); };
  const rows = [
    ['右の縁', `x=${fmt(g.x1, 2)}`, '0^\\circ', 'F_x=\\sigma_{xx}', 'F_y=\\sigma_{xy}', sub(a.sxx, 'x', g.x1), sub(a.sxy, 'x', g.x1), 1, 1],
    ['上の縁', `y=${fmt(g.y1, 2)}`, '90^\\circ', 'F_x=\\sigma_{xy}', 'F_y=\\sigma_{yy}', sub(a.sxy, 'y', g.y1), sub(a.syy, 'y', g.y1), 1, 1],
    ['左の縁', `x=${fmt(g.x0, 2)}`, '180^\\circ', 'F_x=-\\sigma_{xx}', 'F_y=-\\sigma_{xy}', sub(a.sxx, 'x', g.x0), sub(a.sxy, 'x', g.x0), -1, -1],
    ['下の縁', `y=${fmt(g.y0, 2)}`, '270^\\circ', 'F_x=-\\sigma_{xy}', 'F_y=-\\sigma_{yy}', sub(a.sxy, 'y', g.y0), sub(a.syy, 'y', g.y0), -1, -1],
  ];
  b += `<table><tr><th>縁</th><th>${tx('\\alpha')}</th><th>${tx('F_x')}</th><th>${tx('F_y')}</th></tr>` +
    rows.map(([n, at, al, fx, fy, px, py, sx, sy]) =>
      `<tr><td>${n}（${tx(at.replace('−', '-'))}）</td><td>${tx(al)}</td><td>${tx(`${fx}=${P.toTex(P.scale(px, sx))}`)}</td><td>${tx(`${fy}=${P.toTex(P.scale(py, sy))}`)}</td></tr>`).join('') +
    `</table>`;
  b += `<p class="note">外力が 0 の縁（${tx('F_x=F_y=0')}）が自由な縁です。例えば演習3.3.1(3)（${tx('\\phi=\\alpha xy^3')}）を ${tx('0\\le x\\le L')}、${tx('-h\\le y\\le h')} の板にあてはめると、上下の縁には ${tx('\\sigma_{xy}=-3\\alpha h^2')} のせん断力がかかります。上下を自由にするには、一様なせん断の項（${tx('xy')} の項）を足して打ち消します（3.4 節の片持ち梁）。</p>`;
  $('f-bc').innerHTML = b;
}
const wrapTerm = (p) => { const t = P.toTex(p); return p.size > 1 || t.startsWith('-') ? `(${t})` : t; };

function renderProbe(a) {
  if (!probe) { $('probe').innerHTML = '図の上を動かす（タップする）と、その点の応力を表示します。'; return; }
  const [x, y] = probe;
  const v = [a.sxx, a.syy, a.sxy].map((p) => P.evalAt(p, x, y));
  $('probe').innerHTML = `点 ${tx(`(x,y)=(${fmt(x, 2)},\\ ${fmt(y, 2)})`)}：` +
    v.map((val, i) => tx(`${COMP_TEX[i]}=${fmt(val, 3)}`)).join('，');
}

// ---------------------------------------------------------------- URL ハッシュ
// 例: #k=poly&ph=1:2:3,-0.2:0:5&c=xy&rg=0,2,-0.5,0.5
function buildHash() {
  const p = new URLSearchParams();
  p.set('k', 'poly');
  p.set('ph', P.toHash(state.phi));
  if (state.comp) p.set('c', COMP_KEY[state.comp]);
  if (!state.bc) p.set('bc', '0');
  const d = defaultState().rg;
  if (state.rg.some((v, i) => v !== d[i])) p.set('rg', state.rg.join(','));
  return p.toString().replace(/%3A/g, ':').replace(/%2C/g, ',');
}
function applyHash(h) {
  const p = new URLSearchParams(h);
  Object.assign(state, defaultState());
  if (p.has('ph')) { const q = P.fromHash(p.get('ph')); if (q.size) state.phi = q; }
  if (COMP_KEY.includes(p.get('c'))) state.comp = COMP_KEY.indexOf(p.get('c'));
  state.bc = p.get('bc') !== '0';
  if (p.has('rg')) {
    const r = p.get('rg').split(',').map(Number);
    if (r.length === 4 && r.every(Number.isFinite) && r[1] > r[0] && r[3] > r[2]) state.rg = r;
  }
}
function scheduleHash() {
  clearTimeout(hashTimer);
  hashTimer = window.setTimeout(() => {
    const h = buildHash();
    if (h !== lastHash) { lastHash = h; history.replaceState(null, '', '#' + h); }
    $('share-url').value = location.origin + location.pathname.replace(/poly\.html$/, 'index.html') + '#' + h;
  }, 250);
}
window.addEventListener('hashchange', () => {
  const h = location.hash.replace(/^#/, '');
  if (h === lastHash) return;
  lastHash = h; applyHash(h); render();
});
$('share-copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('share-url').value); $('share-copy').textContent = 'コピーしました'; } catch { $('share-url').select(); }
  setTimeout(() => { $('share-copy').textContent = 'URL をコピー'; }, 1500);
});

// ---------------------------------------------------------------- まとめて描く
function render(opts = {}) {
  syncInputs();
  const a = P.analyze(state.phi);
  renderPlate(a);
  $('compat-warn').hidden = a.ok;
  if (!a.ok) $('compat-warn').innerHTML = `<b>適合条件を満たしません</b><span>${tx(`\\nabla^4\\phi=${P.toTex(a.bih)}\\neq 0`)}　この応力を生じさせる変形はありません（参考に描いています）</span>`;
  renderProbe(a);
  if (!opts.light) renderFormulas(a);
  scheduleHash();
}
window.addEventListener('resize', () => render());

function boot() {
  applyHash(location.hash.replace(/^#/, ''));
  lastHash = location.hash.replace(/^#/, '');
  for (const el of document.querySelectorAll('.tex[data-tex]')) K().render(el.dataset.tex, el, { throwOnError: false });
  render();
}
if (window.katex) boot(); else window.addEventListener('load', boot);
