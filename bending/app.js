// 曲げ応力 — 状態と配線
//
// 梁・支点・荷重・曲げモーメント図は sfd-bmd/ の部品（model.js・figure.js）をそのまま使う（URL の書式も同じ）。
// この単元で足したのは、仮想断面の位置 x の断面（形は選べる）と、その上の曲げ応力 σ = M y / I_z の分布。
// 断面の図の上を上下にドラッグすると、調べる点の高さ y が動く。

import { solveReactions, forceItems, sectionAt, diagram, loadNames, fmt, posTex } from '../sfd-bmd/model.js';
import { BeamFigure, DiagramPlot, P_MAX, C_MAX, W_MAX, M_COLOR, COLORS } from '../sfd-bmd/figure.js';
import { toRational, DIST_SHAPES } from '../equilibrium/model.js';
import { SHAPES, defaultDims, buildSection, SectionFigure, num, T_COLOR, C_COLOR } from './section.js';

const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- 状態

const PRESETS = [
  {
    label: '片持ち・先端に集中荷重',
    make: () => ({ supports: [{ type: 'fixed', t: 0 }], loads: [{ type: 'point', t: 1, P: 2, up: false }], xs: 0 }),
  },
  {
    label: '単純支持・集中荷重',
    make: () => ({ supports: [{ type: 'pin', t: 0 }, { type: 'roller', t: 1 }], loads: [{ type: 'point', t: 1 / 2, P: 5, up: false }], xs: 1 / 2 }),
  },
  {
    label: '単純支持・等分布荷重',
    make: () => ({ supports: [{ type: 'pin', t: 0 }, { type: 'roller', t: 1 }], loads: [{ type: 'dist', t1: 0, t2: 1, w: 4, shape: 'u', up: false }], xs: 1 / 2 }),
  },
  {
    label: '突き出し梁',
    make: () => ({
      supports: [{ type: 'pin', t: 0 }, { type: 'roller', t: 3 / 4 }],
      loads: [{ type: 'point', t: 1 / 4, P: 6, up: false }, { type: 'point', t: 1, P: 3, up: false }], xs: 1 / 4,
    }),
  },
];

const SHAPE_KEYS = Object.keys(SHAPES);

const DEFAULT = () => ({
  Lmm: 2000,
  ...PRESETS[1].make(),
  shape: 'rect',
  dims: Object.fromEntries(SHAPE_KEYS.map((k) => [k, defaultDims(k)])),
  yp: null, // null なら最下面
  showValues: true,
});

// URL の略号（applyHash() が起動直後に使うのでここで宣言する。sfd-bmd/app.js と同じ）
const SUP_KEY = { pin: 'p', roller: 'r', fixed: 'f' };
const KEY_SUP = { p: 'pin', r: 'roller', f: 'fixed' };
const LOAD_KEY = { point: 'p', moment: 'c', dist: 'd' };
const KEY_LOAD = { p: 'point', c: 'moment', d: 'dist' };
const MAX_LOADS = COLORS.length;

let state = DEFAULT();
state.sel = { kind: 'load', k: 0 };
let ctx = null;   // { sol, items, dia, names, sec }
let sec = null;   // buildSection() の結果
let hashTimer = 0;
let lastHash = '';

applyHash(location.hash.replace(/^#/, ''));

const beam = new BeamFigure($('beam'), {
  onChange: (ch) => {
    if (!ch) { draw(); return; }
    if (ch.load) state.loads[ch.load.k] = ch.load.value;
    if (ch.support) state.supports[ch.support.k] = ch.support.value;
    update();
  },
  onSelect: (sel) => { state.sel = sel; draw(); },
  onCut: (t) => setCut(t),
});
const bmd = new DiagramPlot($('bmd'), {
  key: 'M', color: M_COLOR, unit: 'kN\\cdot m', title: '曲げモーメント図',
  onCut: (t) => { if (t !== null) setCut(t); },
});
// 調べる点の高さ y での曲げ応力 σ(x) = M(x) y / I_z（応力線図）
const sigPlot = new DiagramPlot($('sigd'), {
  key: 'S', sym: '\\sigma', color: T_COLOR, negColor: C_COLOR, unit: 'MPa', valUnit: '\\,\\mathrm{MPa}', num, title: '応力線図',
  onCut: (t) => { if (t !== null) setCut(t); },
});
const secFig = new SectionFigure($('section'), {
  onProbe: (y) => { if (y === null) { syncHash(); return; } state.yp = y; drawSection(); },
});

// ---------------------------------------------------------------- 更新

const Lm = () => state.Lmm / 1000;
const modelState = () => ({ supports: state.supports, loads: state.loads, Lm: Lm() });

/** 梁（支点・荷重・長さ）が変わったとき */
function update() {
  const ms = modelState();
  const sol = solveReactions(ms);
  const items = forceItems(ms, sol);
  const dia = diagram(ms, items);
  ctx = { sol, items, dia, names: loadNames(state.loads) };
  draw();
  syncHash();
}

/** 断面の形・寸法が変わったとき */
function updateSection() {
  const s = buildSection(state.shape, state.dims[state.shape]);
  $('dim-err').textContent = s.error || '';
  $('dim-err').hidden = !s.error;
  if (s.error) return false;
  sec = s;
  if (state.yp === null || !isFinite(state.yp)) state.yp = sec.bottom;
  state.yp = Math.min(sec.bottom, Math.max(sec.top, state.yp));
  return true;
}

const solved = () => ctx && ctx.sol.status === 'solved';

/** 梁全体の |σ| の最大 [MPa]（断面の図の目盛り・色の基準。x を動かすと分布が伸び縮みする） */
function sigmaRef() {
  let mAbs = 0;
  for (const p of ctx.dia.pts) mAbs = Math.max(mAbs, Math.abs(p.M));
  for (const e of [ctx.dia.extremes.Mmax, ctx.dia.extremes.Mmin]) if (e) mAbs = Math.max(mAbs, Math.abs(e.v));
  return (mAbs * 1e6 * Math.max(sec.y1, sec.y2)) / sec.I;
}
const Mcur = () => (ctx && ctx.sec ? ctx.sec.M : 0);

function draw() {
  if (!ctx) return;
  const ok = solved();
  // 両端ちょうどでは梁の内側の極限をとる（固定端 x = 0 で M = 0 にならないように。sectionAt は t < x だけを数える）
  const xin = Math.min(1 - 1e-9, Math.max(1e-9, state.xs));
  ctx.sec = ok ? sectionAt(ctx.items, xin, Lm()) : null;
  beam.render({ ...state, showCut: ok }, ctx);
  const opt = { ghost: true, showCut: ok, showValues: true, full: true };
  if (ok) bmd.render(ctx.dia, state.xs, ctx.sec, opt);
  else bmd.render({ pts: [{ x: 0, V: 0, M: 0 }, { x: 1, V: 0, M: 0 }], extremes: {}, bps: [0, 1] }, 0, null, opt);
  $('bmd').classList.toggle('dim', !ok);
  setIfIdle($('xs'), String(state.xs));
  $('cut-pos').innerHTML = tex(`x = ${posShort(state.xs)}`) + `（${fmt(state.xs * state.Lmm, 0)} mm）`;
  setIfIdle($('Lmm'), String(state.Lmm));
  drawSection();
  renderMax();
}

/** 断面の図・調べる点・式（断面の位置 x・y が変わるたびに） */
function drawSection() {
  if (!sec) return;
  const ok = solved();
  secFig.render(sec, Mcur(), state.yp, { ok, showValues: true, sRef: ok ? sigmaRef() : 0 });
  const yr = $('yp');
  yr.min = String(sec.top); yr.max = String(sec.bottom);
  setIfIdle(yr, String(state.yp));
  drawStressDiagram();
  renderStatus();
  renderFormulas();
}

/** 応力線図: BMD を y / I_z 倍したもの。縦の目盛りは断面の図と同じく梁全体の |σ| の最大が基準（y を動かすと伸び縮みする） */
function drawStressDiagram() {
  const ok = solved();
  const opt = { showCut: ok, showValues: true, full: true };
  $('sigd').classList.toggle('dim', !ok);
  $('sigd-y').innerHTML = tex(`y = ${num(state.yp)}\\ \\mathrm{mm}`);
  if (!ok) { sigPlot.render({ pts: [{ x: 0, S: 0 }, { x: 1, S: 0 }], extremes: {}, bps: [0, 1] }, 0, null, opt); return; }
  const S = (M) => sigma(M, state.yp) + 0; // + 0 で −0 を 0 に
  const { Mmax, Mmin } = ctx.dia.extremes;
  const ext = (e) => (e ? { x: e.x, v: S(e.v) } : null);
  const [hi, lo] = state.yp >= 0 ? [Mmax, Mmin] : [Mmin, Mmax]; // 上側（y < 0）では符号が逆になる
  sigPlot.render({
    pts: ctx.dia.pts.map((p) => ({ x: p.x, S: S(p.M) })),
    extremes: { Smax: ext(hi), Smin: ext(lo) },
    bps: ctx.dia.bps,
  }, state.xs, { S: S(Mcur()) }, { ...opt, vref: sigmaRef() });
}

/**
 * 特徴的な断面の位置（両端・支点・荷重の位置と分布荷重の両端・M の最大と最小・M = 0 の点）。
 * ドラッグやスライダーで近づくと、そこで少し止まる。
 */
const SNAP_TOL = 0.02; // 梁の長さに対する割合
function cutMarks() {
  if (!ctx) return [0, 1];
  const ms = [...ctx.dia.bps];
  for (const e of [ctx.dia.extremes.Mmax, ctx.dia.extremes.Mmin]) if (e) ms.push(e.x);
  const pts = ctx.dia.pts;
  for (let i = 1; i + 2 < pts.length; i++) {
    const p = pts[i], q = pts[i + 1];
    if (q.x - p.x < 1e-12 || Math.abs(p.M) < 1e-9 || Math.abs(q.M) < 1e-9 || p.M * q.M > 0) continue;
    ms.push(p.x + ((q.x - p.x) * p.M) / (p.M - q.M));
  }
  return ms;
}
function snapCut(t) {
  let best = t, bd = SNAP_TOL;
  for (const m of cutMarks()) {
    const d = Math.abs(m - t);
    if (d < bd) { bd = d; best = m; }
  }
  return best;
}

function setCut(t) {
  state.xs = snapCut(Math.min(1, Math.max(0, t)));
  draw();
  syncHash();
}

function posShort(t) {
  const r = toRational(t, 60);
  if (r && r[1] <= 12) return posTex(t, 'L');
  return `${fmt(t, 2)}L`;
}

function setIfIdle(el, v) {
  if (el && document.activeElement !== el && el.value !== v) el.value = v;
}

// ---------------------------------------------------------------- 式

function tex(s) {
  if (typeof katex === 'undefined') return s;
  return katex.renderToString(s, { throwOnError: false, displayMode: false });
}
function texD(s) {
  if (typeof katex === 'undefined') return `<div class="eq">${s}</div>`;
  return `<div class="eq">${katex.renderToString(s, { throwOnError: false, displayMode: true })}</div>`;
}
function renderTex(root = document) {
  if (typeof katex === 'undefined') return;
  for (const el of root.querySelectorAll('.tex[data-tex]')) katex.render(el.dataset.tex, el, { throwOnError: false });
}

const sigma = (M, y) => (M * 1e6 * y) / sec.I; // M [kN·m], y [mm] → MPa
const kind = (v) => (Math.abs(v) < 1e-9 ? '' : v > 0 ? '（引張）' : '（圧縮）');
const cls = (v) => (v > 1e-9 ? 'val-t' : v < -1e-9 ? 'val-c' : '');

function statusMessage() {
  const st = ctx.sol.status;
  if (st === 'none') return '支点がありません。「＋ ピン」「＋ ローラー」「＋ 固定」で支点を置いてください。';
  if (st === 'under') return '反力が決まりません（不静定梁か、支点の組み合わせが足りない）。静定梁だけを扱います。';
  if (st === 'inconsistent') return 'この支え方では梁がつり合えません（不安定）。支点を足すか、種類を変えてください。';
  return '';
}

function renderStatus() {
  const st = $('sec-status');
  if (!solved()) { st.innerHTML = `<span class="sense">${statusMessage()}</span>`; return; }
  const M = Mcur(), v = sigma(M, state.yp);
  st.innerHTML = `<span class="val-m">${tex(`M = ${num(M)}\\ \\mathrm{kN\\cdot m}`)}</span>`
    + `<span class="val-y">${tex(`y = ${num(state.yp)}\\ \\mathrm{mm}`)}</span>`
    + `<span class="${cls(v)}">${tex(`\\sigma = \\frac{My}{I_z} = ${num(v)}\\ \\mathrm{MPa}`)}${kind(v)}</span>`;
}

function renderFormulas() {
  const sh = SHAPES[state.shape], p = state.dims[state.shape];
  // ---- 断面の性質
  const dims = sh.params.map(([k, sym]) => `${sym}=${num(p[k])}`).join(',\\ ');
  const yT = sh.yTex;
  const yLine = yT
    ? `y_1=${yT[0]}=${num(sec.y1)},\\quad y_2=${yT[1]}=${num(sec.y2)}`
    : `y_1=H-y_G=${num(sec.y1)},\\quad y_2=y_G=${num(sec.y2)}`;
  $('prop-box').innerHTML = `<div class="cap">${sh.label}の断面（寸法は mm。${tex('z')} 軸は図心 G を通る）</div>`
    + texD(dims)
    // 単位は最後の行（I_z の値）にだけ付ける
    + sh.iLines(p, sec).map((l, i, all) => texD(i === all.length - 1 ? `${l}\\ \\mathrm{mm^4}` : l)).join('')
    + (sh.note ? `<p class="why">${sh.note}</p>` : '')
    + '<p class="why">図心 G から最下面・最上面までの距離：</p>'
    + texD(`${yLine}\\ \\mathrm{mm}`)
    + '<p class="why">断面係数（最上面は負）：</p>'
    + texD(`Z_1=\\frac{I_z}{y_1}=\\frac{${num(sec.I)}}{${num(sec.y1)}}=${num(sec.Z1)}\\ \\mathrm{mm^3}`)
    + texD(`Z_2=-\\frac{I_z}{y_2}=-\\frac{${num(sec.I)}}{${num(sec.y2)}}=${num(sec.Z2)}\\ \\mathrm{mm^3}`)
    + (sh.zNote ? `<p class="why">（この形は ${tex(sh.zNote)}）</p>` : '');
  renderTex($('prop-box'));

  // ---- 断面 x の応力
  const box = $('stress-box');
  if (!solved()) { box.innerHTML = `<p class="why ng">${statusMessage()}</p>`; return; }
  const M = Mcur(), Mn = M * 1e6;
  const v = sigma(M, state.yp);
  box.innerHTML = `<div class="cap">仮想断面 ${tex(`x = ${posShort(state.xs)}`)}（${fmt(state.xs * state.Lmm, 0)} mm）の曲げ応力</div>`
    + texD(`M=${num(M)}\\ \\mathrm{kN\\cdot m}=${num(Mn)}\\ \\mathrm{N\\cdot mm}`)
    + '<p class="why">高さ <span class="tex-i">y</span> の点（黒い横線）：</p>'
    + texD(`\\sigma=\\frac{My}{I_z}=\\frac{${num(Mn)}\\times${num(state.yp)}}{${num(sec.I)}}=${num(v)}\\ \\mathrm{MPa}`)
    + '<p class="why">最下面・最上面（断面係数で）：</p>'
    + texD(`\\sigma_{\\mathrm{bottom}}=\\frac{M}{Z_1}=\\frac{${num(Mn)}}{${num(sec.Z1)}}=${num(Mn / sec.Z1)}\\ \\mathrm{MPa}`)
    + texD(`\\sigma_{\\mathrm{top}}=\\frac{M}{Z_2}=\\frac{${num(Mn)}}{${num(sec.Z2)}}=${num(Mn / sec.Z2)}\\ \\mathrm{MPa}`)
    + `<p class="why">${tex('\\sigma')} は ${tex('y')} に比例し、中立軸（${tex('y=0')}、図心 G を通る ${tex('z')} 軸）で 0。${tex('M>0')}（下に凸）なら下側が引張、${tex('M<0')} なら上側が引張。</p>`;
  for (const el of box.querySelectorAll('.tex-i')) el.innerHTML = tex(el.textContent);
}

/** 梁全体の最大の引張応力・圧縮応力（M の正の最大・負の最小の断面の上下の面を比べる。week11 の問8 と同じ） */
function renderMax() {
  const box = $('max-box');
  if (!solved() || !sec) { box.hidden = true; return; }
  box.hidden = false;
  const e = ctx.dia.extremes;
  const cands = [];
  const rows = [];
  for (const [ek, name] of [['Mmax', 'M_{\\max}'], ['Mmin', 'M_{\\min}']]) {
    const x = e[ek];
    if (!x || Math.abs(x.v) < 1e-9 || (ek === 'Mmax' ? x.v < 0 : x.v > 0)) continue;
    rows.push(`<div class="max-row">${tex(`${name}=${num(x.v)}\\ \\mathrm{kN\\cdot m}\\quad (x=${posShort(x.x)})`)}`
      + `<button class="btn go" type="button" data-x="${x.x}">この断面へ</button></div>`);
    const Mn = x.v * 1e6;
    cands.push({ v: Mn / sec.Z1, x: x.x, where: `${name}\\ \\text{の断面の最下面}`, t: `\\frac{${name}}{Z_1}` });
    cands.push({ v: Mn / sec.Z2, x: x.x, where: `${name}\\ \\text{の断面の最上面}`, t: `\\frac{${name}}{Z_2}` });
  }
  if (!cands.length) { box.innerHTML = '<div class="cap">梁全体の最大</div><p class="why">曲げモーメントが 0 です。</p>'; return; }
  const st = cands.reduce((a, b) => (b.v > a.v ? b : a));
  const sc = cands.reduce((a, b) => (b.v < a.v ? b : a));
  box.innerHTML = '<div class="cap">梁全体の最大（正の最大・負の最小の断面の、上下の面を比べる）</div>'
    + rows.join('')
    + (st.v > 1e-9 ? `<div class="max-row val-t">${tex(`\\displaystyle\\sigma_t=${st.t}=${num(st.v)}\\ \\mathrm{MPa}`)}<span class="where">${tex(st.where)}</span></div>` : '')
    + (sc.v < -1e-9 ? `<div class="max-row val-c">${tex(`\\displaystyle\\sigma_c=\\left|${sc.t}\\right|=${num(-sc.v)}\\ \\mathrm{MPa}`)}<span class="where">${tex(sc.where)}</span></div>` : '')
    + (cands.length > 2 && !sec_symmetric() ? '<p class="why">上下非対称な断面では、|M| が最大でない断面で最大の応力が生じることがある。</p>' : '');
  for (const b of box.querySelectorAll('.go')) {
    b.addEventListener('click', () => {
      setCut(+b.dataset.x);
      const ex = e.Mmax && Math.abs(e.Mmax.x - +b.dataset.x) < 1e-9 ? e.Mmax : e.Mmin;
      // 引張側の面へ（M > 0 なら最下面、M < 0 なら最上面）
      state.yp = ex.v >= 0 ? sec.bottom : sec.top;
      drawSection();
      syncHash();
    });
  }
}
const sec_symmetric = () => Math.abs(sec.y1 - sec.y2) < 1e-9 * Math.max(sec.y1, 1);

// ---------------------------------------------------------------- 断面の形・寸法の入力

function buildShapeUI() {
  const sel = $('shape');
  sel.innerHTML = SHAPE_KEYS.map((k) => `<option value="${k}">${SHAPES[k].label}</option>`).join('');
  sel.value = state.shape;
  sel.addEventListener('change', () => {
    state.shape = sel.value;
    state.yp = null;
    buildDims();
    if (updateSection()) { drawSection(); renderMax(); }
    syncHash();
  });
  buildDims();
}

function buildDims() {
  const host = $('dims');
  const sh = SHAPES[state.shape], p = state.dims[state.shape];
  host.innerHTML = sh.params.map(([k, sym, label]) => `<label class="lf" title="${label}"><span>${label} <span class="tex" data-tex="${sym}"></span></span>
    <input data-k="${k}" type="number" min="0.1" step="any" value="${p[k]}"><span class="u">mm</span></label>`).join('');
  renderTex(host);
  for (const inp of host.querySelectorAll('input')) {
    inp.addEventListener('input', () => {
      const v = parseFloat(inp.value);
      if (!isFinite(v) || v <= 0) return;
      const old = state.dims[state.shape][inp.dataset.k];
      state.dims[state.shape][inp.dataset.k] = v;
      const frac = sec ? (state.yp - sec.top) / (sec.bottom - sec.top) : 1;
      if (updateSection()) {
        state.yp = sec.top + frac * (sec.bottom - sec.top); // 寸法を変えても、調べる点の高さの割合は保つ
        drawSection(); renderMax(); syncHash();
      } else {
        state.dims[state.shape][inp.dataset.k] = old;
        $('dim-err').hidden = false;
      }
    });
    inp.addEventListener('change', () => { inp.value = String(state.dims[state.shape][inp.dataset.k]); $('dim-err').hidden = true; });
  }
}

// ---------------------------------------------------------------- 梁の操作

function addLoad(type) {
  if (state.loads.length >= MAX_LOADS) return;
  const free = (c) => !state.loads.some((a) => Math.abs((a.t ?? -1) - c) < 1e-6);
  const t = [1 / 2, 1 / 4, 3 / 4, 1 / 3, 2 / 3, 1].find(free) ?? 0.5;
  if (type === 'point') state.loads.push({ type, t, P: 5, up: false });
  if (type === 'moment') state.loads.push({ type, t, C: 4 });
  if (type === 'dist') state.loads.push({ type, t1: 0, t2: 1, w: 4, shape: 'u', up: false });
  state.sel = { kind: 'load', k: state.loads.length - 1 };
}

function addSupport(type) {
  if (state.supports.length >= 4) return;
  const used = (t) => state.supports.some((s) => Math.abs(s.t - t) < 1e-6);
  const t = type === 'fixed' ? (used(0) ? 1 : 0) : ([0, 1, 1 / 2, 3 / 4, 1 / 4].find((c) => !used(c)) ?? 0.5);
  state.supports.push({ type, t });
  state.sel = { kind: 'support', k: state.supports.length - 1 };
}

for (const b of document.querySelectorAll('.add-load')) b.addEventListener('click', () => { addLoad(b.dataset.type); update(); });
for (const b of document.querySelectorAll('.add-sup')) b.addEventListener('click', () => { addSupport(b.dataset.type); update(); });
$('clear').addEventListener('click', () => { state.supports = []; state.loads = []; update(); });

document.addEventListener('keydown', (e) => {
  if (e.key !== 'Delete' && e.key !== 'Backspace') return;
  if (e.target.closest && e.target.closest('input, select, textarea, [contenteditable]')) return;
  const { kind: kd, k } = state.sel || {};
  const list = kd === 'support' ? state.supports : kd === 'load' ? state.loads : null;
  if (!list || k < 0 || k >= list.length) return;
  e.preventDefault();
  list.splice(k, 1);
  state.sel = { kind: kd, k: Math.min(k, list.length - 1) };
  update();
});

$('xs').addEventListener('input', (e) => setCut(parseFloat(e.target.value)));
$('yp').addEventListener('input', (e) => { state.yp = parseFloat(e.target.value); drawSection(); syncHash(); });
$('Lmm').addEventListener('change', (e) => {
  const v = parseFloat(e.target.value);
  if (isFinite(v) && v > 0) state.Lmm = Math.min(100000, v);
  e.target.value = String(state.Lmm);
  update();
});
for (const p of PRESETS) {
  const b = document.createElement('button');
  b.className = 'btn';
  b.type = 'button';
  b.textContent = p.label;
  b.addEventListener('click', () => { Object.assign(state, p.make()); state.sel = { kind: 'load', k: 0 }; update(); });
  $('presets').append(b);
}
window.addEventListener('resize', () => draw());

// ---------------------------------------------------------------- URL ハッシュ
//
// 例: #L=2000&s=p,0;r,1&a=p,0.5,5,-1&x=0.5&sec=rect,40,60&y=30
//   L・s・a・x は sfd-bmd/ と同じ書式（s 支点 p|r|f,位置、a 荷重 p,t,P,±1 / c,t,C / d,t1,t2,w,u|r|l,±1）
//   sec … 断面の形と寸法（section.js の SHAPES のキーと params の順。mm）
//   y   … 調べる点の高さ（図心 G から下向き、mm。省略すると最下面）

function beamHash() {
  const s = state.supports.map((x) => `${SUP_KEY[x.type]},${fmt(x.t, 6)}`).join(';');
  const a = state.loads.map((x) => {
    const k = LOAD_KEY[x.type];
    if (x.type === 'point') return [k, fmt(x.t, 6), fmt(x.P, 6), x.up ? 1 : -1].join(',');
    if (x.type === 'moment') return [k, fmt(x.t, 6), fmt(x.C, 6)].join(',');
    return [k, fmt(x.t1, 6), fmt(x.t2, 6), fmt(x.w, 6), x.shape, x.up ? 1 : -1].join(',');
  }).join(';');
  return [`L=${fmt(state.Lmm, 6)}`, `s=${s || '-'}`, `a=${a || '-'}`, `x=${fmt(state.xs, 4)}`];
}

function buildHash() {
  const p = state.dims[state.shape];
  const secStr = [state.shape, ...SHAPES[state.shape].params.map(([k]) => fmt(p[k], 4))].join(',');
  return [...beamHash(), `sec=${secStr}`, `y=${fmt(state.yp ?? 0, 3)}`].join('&');
}

function exactFrac(t) {
  for (let d = 1; d <= 60; d++) {
    const n = Math.round(t * d);
    if (Math.abs(t - n / d) < 2e-6) return n / d;
  }
  return t;
}

function applyHash(h) {
  const d = DEFAULT();
  const q = new URLSearchParams(h);
  const c01 = (v) => exactFrac(Math.min(1, Math.max(0, +v || 0)));
  const L = parseFloat(q.get('L'));
  state.Lmm = isFinite(L) && L > 0 ? Math.min(100000, L) : d.Lmm;
  const xs = parseFloat(q.get('x'));
  state.xs = isFinite(xs) ? Math.min(1, Math.max(0, xs)) : d.xs;
  const s = q.get('s');
  if (s === null) state.supports = d.supports;
  else if (s === '-' || s === '') state.supports = [];
  else {
    state.supports = s.split(';').map((e) => {
      const f = e.split(',');
      const type = KEY_SUP[f[0]];
      if (!type) return null;
      const t = c01(f[1]);
      return { type, t: type === 'fixed' ? (t < 0.5 ? 0 : 1) : t };
    }).filter(Boolean).slice(0, 4);
  }
  const a = q.get('a');
  if (a === null) state.loads = s === null ? d.loads : [];
  else if (a === '-' || a === '') state.loads = [];
  else {
    state.loads = a.split(';').map((e) => {
      const f = e.split(',');
      const type = KEY_LOAD[f[0]];
      if (type === 'point') return { type, t: c01(f[1]), P: Math.min(P_MAX, Math.max(0, +f[2] || 0)), up: +f[3] > 0 };
      if (type === 'moment') return { type, t: c01(f[1]), C: Math.max(-C_MAX, Math.min(C_MAX, +f[2] || 0)) };
      if (type === 'dist') {
        const t1 = c01(f[1]), t2 = c01(f[2]);
        return {
          type, t1: Math.min(t1, t2), t2: Math.max(t1, t2), w: Math.min(W_MAX, Math.max(0, +f[3] || 0)),
          shape: DIST_SHAPES[f[4]] ? f[4] : 'u', up: +f[5] > 0,
        };
      }
      return null;
    }).filter(Boolean).slice(0, MAX_LOADS);
  }
  state.dims = d.dims;
  state.shape = d.shape;
  const sc = q.get('sec');
  if (sc) {
    const f = sc.split(',');
    if (SHAPES[f[0]]) {
      state.shape = f[0];
      SHAPES[f[0]].params.forEach(([k], i) => {
        const v = parseFloat(f[i + 1]);
        if (isFinite(v) && v > 0) state.dims[f[0]][k] = Math.min(10000, v);
      });
      if (buildSection(state.shape, state.dims[state.shape]).error) state.dims[state.shape] = defaultDims(state.shape);
    }
  }
  const y = parseFloat(q.get('y'));
  state.yp = isFinite(y) ? y : null;
  state.sel = { kind: 'load', k: 0 };
}

function syncHash() {
  clearTimeout(hashTimer);
  hashTimer = window.setTimeout(() => {
    const h = buildHash();
    $('to-sfd').href = `../sfd-bmd/index.html#${beamHash().join('&')}`;
    if (h === lastHash) return;
    lastHash = h;
    try { history.replaceState(null, '', '#' + h); } catch (e) { /* file:// など */ }
    if (!$('share-body').hidden) renderShare();
  }, 300);
}

window.addEventListener('hashchange', () => {
  const h = location.hash.replace(/^#/, '');
  if (!h || h === lastHash) return;
  lastHash = h;
  applyHash(h);
  $('shape').value = state.shape;
  buildDims();
  updateSection();
  update();
});

// ---------------------------------------------------------------- 共有（URL / QR）。sfd-bmd/ と同じ実装

function shareUrl() { return location.origin + location.pathname + '#' + buildHash(); }
const QR_PX = 224;
const QR_SCALE = 3;

function svgToPngDataUrl(svgText, px) {
  return new Promise((resolve, reject) => {
    const im = new Image();
    im.onload = () => {
      const cv = document.createElement('canvas');
      cv.width = px; cv.height = px;
      const g = cv.getContext('2d');
      g.fillStyle = '#ffffff';
      g.fillRect(0, 0, px, px);
      g.imageSmoothingEnabled = false;
      g.drawImage(im, 0, 0, px, px);
      resolve(cv.toDataURL('image/png'));
    };
    im.onerror = () => reject(new Error('SVG を画像として読めませんでした'));
    im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgText);
  });
}

async function renderShare() {
  const url = shareUrl();
  $('share-url').value = url;
  const host = $('share-qr');
  if (typeof QRCode === 'undefined') { host.textContent = 'QR コードを生成できませんでした（ライブラリの読み込み失敗）'; return; }
  const svg = new QRCode({ content: url, padding: 4, width: QR_PX, height: QR_PX, color: '#000000', background: '#ffffff', ecl: 'M', join: true }).svg();
  try {
    const img = document.createElement('img');
    img.src = await svgToPngDataUrl(svg, QR_PX * QR_SCALE);
    img.width = QR_PX; img.height = QR_PX;
    img.alt = 'この設定を開く QR コード';
    img.title = '右クリック（スマホは長押し）でコピー・保存できます';
    host.replaceChildren(img);
  } catch (e) {
    host.innerHTML = svg;
  }
}

$('share-toggle').addEventListener('click', () => {
  const body = $('share-body');
  body.hidden = !body.hidden;
  $('share-toggle').setAttribute('aria-expanded', body.hidden ? 'false' : 'true');
  if (!body.hidden) { renderShare(); body.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
});

$('share-copy').addEventListener('click', async () => {
  const url = shareUrl();
  let ok = true;
  try { await navigator.clipboard.writeText(url); } catch (e) {
    try { $('share-url').select(); ok = document.execCommand('copy'); } catch (e2) { ok = false; }
  }
  const b = $('share-copy');
  b.textContent = ok ? 'コピーしました' : '選択してコピーしてください';
  window.setTimeout(() => { b.textContent = 'コピー'; }, 1600);
});

// ---------------------------------------------------------------- 起動

function boot() {
  renderTex();
  buildShapeUI();
  updateSection();
  update();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => draw());
}

window.__bending = { state, update, get ctx() { return ctx; }, get sec() { return sec; }, beam, bmd, sigPlot, secFig };

if (document.readyState === 'loading') window.addEventListener('DOMContentLoaded', boot);
else boot();
