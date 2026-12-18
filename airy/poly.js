// エアリーの応力関数（多項式）— 弾性力学テキスト 3.3・3.4。状態・UI・描画・式。
// 計算は poly-model.js（多項式の微分・適合条件・境界の外力）。
// ページは airy/index.html#k=poly&… からも開ける（index.html が k=poly ならここへ移る）。
import * as P from './poly-model.js';
import * as PD from './plate-draw.js';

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
  else $('phi-msg').innerHTML = `係数は数で入力します（${tx('\\alpha')} などの文字は 1 などの数を入れて試す）。<code>x^2 y^3</code>・<code>-1/5 y^5</code>・<code>3x*y^2</code> のように書けます。`;
}
$('comp').addEventListener('change', () => { state.comp = +$('comp').value; render(); });
$('bc').addEventListener('change', () => { state.bc = $('bc').checked; render(); });
['x0', 'x1', 'y0', 'y1'].forEach((id, i) => $(id).addEventListener('change', () => {
  const v = +$(id).value;
  if (!Number.isFinite(v)) return;
  const r = state.rg.slice(); r[i] = v;
  if (r[1] - r[0] > 0.05 && r[3] - r[2] > 0.05) { state.rg = r; render(); } else syncInputs();
}));

// ---------------------------------------------------------------- 図（plate-draw.js）
const ELS = { wrap: $('poly-wrap'), cv: $('poly-cv'), svg: $('poly-svg'), lbl: $('poly-lbl'), cbar: $('cbar'), cbarTicks: $('cbar-ticks') };
const renderPlate = (a) => PD.drawPlate({ els: ELS, rg: state.rg, a, comp: state.comp, bc: state.bc, probe });

// 探触
{
  const wrap = $('poly-wrap');
  const setFrom = (e) => { probe = PD.pointerToXY(e, wrap, state.rg); render({ light: true }); };
  wrap.addEventListener('pointermove', setFrom);
  wrap.addEventListener('pointerdown', setFrom);
}

// ---------------------------------------------------------------- 式
function renderFormulas(a) {
  const D = (t) => `<div class="eq">${tx(t, true)}</div>`;
  let h = `<p>入力した応力関数:</p>` + D(`\\phi=${P.toTex(state.phi)}`);
  h += `<p class="step">STEP 1　適合条件</p>`;
  h += D(`\\frac{\\partial^4\\phi}{\\partial x^4}+2\\frac{\\partial^4\\phi}{\\partial x^2\\partial y^2}+\\frac{\\partial^4\\phi}{\\partial y^4}=${wrapTerm(a.t1)}+${wrapTerm(a.t2)}+${wrapTerm(a.t3)}=${P.toTex(a.bih)}`);
  h += a.ok
    ? `<p class="verdict ok">すべての点で 0 になるので、適合条件を満たします（体積力が無い場合の現実の応力分布に対応しうる）。</p>`
    : `<p class="verdict ng">${tx(P.toTex(a.bih))} はすべての点では 0 にならないので、適合条件を満たしません（現実の応力分布に対応しない）。` +
      `係数を調整して 0 になるようにできれば、その条件のもとで対応します。</p>`;
  $('f-check').innerHTML = h;

  let s = `<p class="step">STEP 2　応力</p>`;
  s += D(`\\begin{aligned}\\sigma_{xx}&=\\frac{\\partial^2\\phi}{\\partial y^2}=${P.toTex(a.sxx)}\\\\ \\sigma_{yy}&=\\frac{\\partial^2\\phi}{\\partial x^2}=${P.toTex(a.syy)}\\\\ \\sigma_{xy}&=-\\frac{\\partial^2\\phi}{\\partial x\\partial y}=${P.toTex(a.sxy)}\\end{aligned}`);
  s += `<p class="note">応力関数から求めた応力は、${tx('\\phi')} が何であっても釣合い方程式を満たします。図の色は ${tx(COMP_TEX[state.comp])} です（目盛りは範囲内の最大値で正規化）。</p>`;
  if (!a.ok) s += `<p class="note">適合条件を満たさないので、この応力を生じさせる変形はありません（参考に描いています）。</p>`;
  $('f-stress').innerHTML = s;

  const g = PD.geom(state.rg);
  let b = `<p>縁の外向きの法線が ${tx('x')} 軸となす角を ${tx('\\alpha')} とすると、縁に作用している単位面積あたりの外力は</p>`;
  b += D('F_x=\\sigma_{xx}\\cos\\alpha+\\sigma_{xy}\\sin\\alpha,\\qquad F_y=\\sigma_{yy}\\sin\\alpha+\\sigma_{xy}\\cos\\alpha');
  b += `<p>長方形の 4 つの縁では次のようになります。図では縁に垂直な成分（垂直応力、赤）と縁に沿った成分（せん断応力、緑）を分けて描いています（引張は外へ、圧縮は板の中へ。矢印の長さは成分ごとに、その最大値で正規化しています）。逆に、縁の外力を指定して応力関数を求めるページは<a href="bc.html">こちら</a>です。</p>`;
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
  b += `<p class="note">外力が 0 の縁（${tx('F_x=F_y=0')}）が自由な縁です。例えば ${tx('\\phi=\\alpha xy^3')} を ${tx('0\\le x\\le L')}、${tx('-h\\le y\\le h')} の板にあてはめると、上下の縁には ${tx('\\sigma_{xy}=-3\\alpha h^2')} のせん断力がかかります。上下を自由にするには、一様なせん断の項（${tx('xy')} の項）を足して打ち消します（先端に荷重を受ける片持ち梁の解）。</p>`;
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
