// トラス単元: 節点・部材・支点・荷重を編集し、Pyodide 上の TrussFrame.py（Grading の計算エンジン）で解く。
//
// 座標は mm（x 右・y 上が正）。SVG には y を反転して描く（viewBox も mm）。
// 節点の名前は座標の読み順（x の小さい順、同じ x なら上から）で A, B, C, …（I・O は使わない）。
// TrussFrame.auto_names と同じ規則で、ここで付けた名前を Python に渡す。

const $ = (id) => document.getElementById(id);
const NAMES = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
const MAX_NODES = NAMES.length;
const GRIDS = [10, 25, 50, 100, 200, 250, 500];
const SHOW_KEYS = ['steps', 'force', 'stress', 'strength', 'energy', 'disp'];
const SUPPORT_CYCLE = [null, 'pin', 'ry', 'rx'];
const SUPPORT_FIX = { pin: [1, 1], ry: [0, 1], rx: [1, 0] };
const SUPPORT_LABEL = { pin: 'ピン支点', ry: 'ローラー', rx: 'ローラー' };

const TOOL_HINT = {
  move: '節点を引くと動きます（方眼に吸い付きます）。節点をクリックすると選び、「節点の変位」でその節点の変位の求め方を出します。',
  node: '何もない所をクリックすると節点を置きます。節点は引いて動かせます。',
  member: '節点を2つ順にクリックすると、その間に部材をつなぎます（もうある部材なら外します）。続けてクリックすると次々につながります。何もない所のクリックか Esc でやめます。部材をクリックしても外せます。',
  support: '節点をクリックするたびに、ピン支点 → ローラー（鉛直の反力）→ ローラー（水平の反力）→ なし と変わります。',
  load: '節点をクリックすると荷重（10 kN、下向き）を加えます。大きさと向きは「条件」の一覧で変えます。',
  erase: '節点（つながる部材・支点・荷重ごと）や部材をクリックすると消します。',
};

const PRESETS = [
  {
    label: '壁に取り付けた4部材', g: 100,
    nodes: [[0, 400], [0, 0], [300, 400], [300, 0]],
    members: [[0, 2], [1, 2], [1, 3], [2, 3]],
    supports: { 0: 'pin', 1: 'pin' }, loads: { 3: { P: 10, ang: -90 } },
  },
  {
    label: '三角形（単純支持）', g: 100,
    nodes: [[0, 0], [400, 300], [800, 0]],
    members: [[0, 1], [1, 2], [0, 2]],
    supports: { 0: 'pin', 2: 'ry' }, loads: { 1: { P: 10, ang: -90 } },
  },
  {
    label: 'ワーレントラス', g: 100,
    nodes: [[0, 0], [600, 0], [1200, 0], [300, 400], [900, 400]],
    members: [[0, 1], [1, 2], [3, 4], [0, 3], [3, 1], [1, 4], [4, 2]],
    supports: { 0: 'pin', 2: 'ry' }, loads: { 1: { P: 20, ang: -90 } },
  },
  {
    label: '片持ち（パネル2つ）', g: 100,
    nodes: [[0, 0], [0, 300], [400, 0], [400, 300], [800, 0], [800, 300]],
    members: [[0, 2], [2, 4], [1, 3], [3, 5], [2, 3], [4, 5], [1, 2], [3, 4]],
    supports: { 0: 'pin', 1: 'pin' }, loads: { 4: { P: 10, ang: -90 } },
  },
];

const DEFAULTS = { A: 100, E: 206, strength: 400, sf: 3, sym: 'N' };

const state = {
  nodes: [], members: [], supports: {}, loads: {},
  grid: 100, A: DEFAULTS.A, E: DEFAULTS.E, strength: DEFAULTS.strength, sf: DEFAULTS.sf, sym: DEFAULTS.sym,
  show: Object.fromEntries(SHOW_KEYS.map((k) => [k, false])),
  tool: 'move', pending: null, sel: null, loadSel: null,
};

let view = { x: -100, y: -500, w: 600, h: 600 };   // viewBox（SVG 座標。y は下向き）
let res = null;          // 最後の計算結果（result）
let resError = null;
let ready = false;
let reqId = 0;
let lastHash = '';

// ---------------------------------------------------------------- 数値・TeX

function g(v, sig = 4) {
  v = +v;
  if (!isFinite(v)) return '—';
  if (Math.abs(v) < 1e-12) return '0';
  const e = Math.floor(Math.log10(Math.abs(v)));
  const d = Math.max(0, sig - 1 - e);
  let s = (Math.round(v * 10 ** d) / 10 ** d).toFixed(d);
  if (s.includes('.')) s = s.replace(/0+$/, '').replace(/\.$/, '');
  return s === '-0' ? '0' : s;
}
function texSci(v) {
  if (Math.abs(v) < 1e-12) return '0';
  const e = Math.floor(Math.log10(Math.abs(v)));
  if (e >= -3 && e <= 5) return g(v);
  return `${g(v / 10 ** e)}\\times10^{${e}}`;
}
function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}
function tex(s, display = false) {
  if (typeof katex === 'undefined') return esc(s);
  try { return katex.renderToString(s, { throwOnError: false, displayMode: display }); } catch (e) { return esc(s); }
}
/** 「文 $式$ 文」を HTML に（Python の解説文と同じ書き方）。 */
function mixed(s) {
  return String(s).split(/(\$[^$]+\$)/).map((p) => (p.startsWith('$') && p.endsWith('$') && p.length > 1
    ? tex(p.slice(1, -1)) : esc(p))).join('');
}
function renderTex(root = document) {
  root.querySelectorAll('.tex[data-tex]').forEach((el) => { el.innerHTML = tex(el.dataset.tex); });
}
const unitSym = () => ({ N: 'n', T: 't', P: 'p' }[state.sym]);
const forceTex = (k) => `${state.sym}_{\\mathrm{${memberName(k)}}}`;

// ---------------------------------------------------------------- 形

function autoNames() {
  const order = state.nodes.map((_, i) => i).sort((a, b) => {
    const [xa, ya] = state.nodes[a], [xb, yb] = state.nodes[b];
    const rx = Math.round(xa * 1e6) - Math.round(xb * 1e6);
    if (rx) return rx;
    return Math.round(yb * 1e6) - Math.round(ya * 1e6);
  });
  const names = new Array(state.nodes.length);
  order.forEach((i, k) => { names[i] = NAMES[k]; });
  return names;
}
let names = [];
function memberName(k) {
  // 名前の順（AB であって BA でない）
  const [i, j] = state.members[k];
  return [names[i], names[j]].sort().join('');
}
function loadNames() {
  const idx = Object.keys(state.loads).map(Number).sort((a, b) => (names[a] < names[b] ? -1 : 1));
  const out = {};
  idx.forEach((i, n) => { out[i] = idx.length > 1 ? `P_{${n + 1}}` : 'P'; });
  return out;
}
function findNode(x, y) {
  return state.nodes.findIndex(([a, b]) => Math.abs(a - x) < 1e-6 && Math.abs(b - y) < 1e-6);
}
function hasMember(i, j) {
  return state.members.findIndex(([a, b]) => (a === i && b === j) || (a === j && b === i));
}
function removeNode(i) {
  state.nodes.splice(i, 1);
  state.members = state.members.filter(([a, b]) => a !== i && b !== i).map(([a, b]) => [a > i ? a - 1 : a, b > i ? b - 1 : b]);
  const shift = (obj) => Object.fromEntries(Object.entries(obj).filter(([k]) => +k !== i).map(([k, v]) => [+k > i ? +k - 1 : +k, v]));
  state.supports = shift(state.supports);
  state.loads = shift(state.loads);
  for (const key of ['sel', 'pending', 'loadSel']) {
    if (state[key] === i) state[key] = null;
    else if (state[key] !== null && state[key] > i) state[key] -= 1;
  }
}
function loadVec(L) {
  const a = (L.ang * Math.PI) / 180;
  return [Math.cos(a), Math.sin(a)];
}

// ---------------------------------------------------------------- 計算（Worker）

const worker = new Worker('worker.js', { type: 'module' });
worker.onmessage = (ev) => {
  const m = ev.data;
  if (m.type === 'ready') { ready = true; compute(); return; }
  if (m.type === 'init_error') { setStatus('bad', `計算エンジンを読み込めませんでした: ${esc(m.message)}`); return; }
  if (m.type !== 'result' || m.id !== reqId) return;
  if (m.ok) { res = m.result; resError = null; } else { res = null; resError = m.message; }
  draw(); renderStatus(); renderResults();
};
let computeTimer = 0;
function compute() {
  clearTimeout(computeTimer);
  computeTimer = setTimeout(() => {
    if (!ready) return;
    names = autoNames();
    const supports = Object.fromEntries(Object.entries(state.supports).map(([i, t]) => [i, SUPPORT_FIX[t]]));
    const loads = Object.fromEntries(Object.entries(state.loads).map(([i, L]) => {
      const [c, s] = loadVec(L);
      return [i, [c * L.P * 1e3, s * L.P * 1e3]];
    }));
    reqId += 1;
    worker.postMessage({
      id: reqId,
      config: {
        nodes: state.nodes, members: state.members, supports, loads, names,
        A: state.A, E: state.E * 1e3, strength: state.strength, sf: state.sf, sym: state.sym,
      },
    });
  }, 60);
}

// ---------------------------------------------------------------- 図

const NS = 'http://www.w3.org/2000/svg';
const figHost = $('figure');
const svg = document.createElementNS(NS, 'svg');
const overlay = document.createElement('div');
overlay.className = 'fig-overlay';
figHost.append(svg, overlay);

function el(tag, attrs = {}, parent = svg) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  parent.appendChild(e);
  return e;
}
const sx = (x) => x;
const sy = (y) => -y;

function fitView() {
  fitViewTo(state.nodes.length ? state.nodes : [[0, 0], [400, 300]]);
  // 荷重の矢印とラベル（画面の px で長さが決まる）も入るように、今の縮尺で先端を足して測り直す
  const u = pxu();
  const tips = Object.entries(state.loads).map(([i, L]) => {
    const [c, s] = loadVec(L);
    const [x, y] = state.nodes[+i];
    return [x + c * 100 * u, y + s * 100 * u];
  });
  if (tips.length) fitViewTo([...state.nodes, ...tips]);
}

function fitViewTo(pts) {
  let x0 = Math.min(...pts.map((p) => p[0])), x1 = Math.max(...pts.map((p) => p[0]));
  let y0 = Math.min(...pts.map((p) => p[1])), y1 = Math.max(...pts.map((p) => p[1]));
  const span = Math.max(x1 - x0, y1 - y0, 4 * state.grid);
  const pad = Math.max(1.5 * state.grid, 0.2 * span);
  x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
  let w = x1 - x0, h = y1 - y0;
  if (h < 0.5 * w) { const d = 0.5 * w - h; y0 -= d / 2; h = 0.5 * w; }
  if (h > 0.62 * w) { const d = h / 0.62 - w; x0 -= d / 2; w = h / 0.62; }
  view = { x: x0, y: -(y0 + h), w, h };
}
function inView(x, y) {
  const m = 0.04 * view.w;
  return x > view.x + m && x < view.x + view.w - m && -y > view.y + m && -y < view.y + view.h - m;
}

/** 1 画面 px あたりの mm（線の太さ・記号の大きさを画面に対して一定にする）。 */
function pxu() {
  const w = svg.clientWidth || figHost.clientWidth || 800;
  return view.w / w;
}

function supportDir(i) {
  // 部材の平均の向きと反対の側に描く（ピンは上下左右、ローラーは反力の向きの軸の上で）
  let mx = 0, my = 0;
  state.members.forEach(([a, b]) => {
    if (a !== i && b !== i) return;
    const o = a === i ? b : a;
    const dx = state.nodes[o][0] - state.nodes[i][0], dy = state.nodes[o][1] - state.nodes[i][1];
    const L = Math.hypot(dx, dy) || 1;
    mx += dx / L; my += dy / L;
  });
  const t = state.supports[i];
  if (t === 'pin') {
    // ピン支点が2つ以上、全体の左端（右端）の同じ x に並ぶときは壁。それ以外は床（部材が全部下へ出るときだけ天井）
    const xs = state.nodes.map((p) => p[0]);
    const x = state.nodes[i][0];
    const pinsHere = Object.entries(state.supports).filter(([k, v]) => v === 'pin' && Math.abs(state.nodes[+k][0] - x) < 1e-6).length;
    if (pinsHere >= 2 && Math.abs(x - Math.min(...xs)) < 1e-6) return [-1, 0];
    if (pinsHere >= 2 && Math.abs(x - Math.max(...xs)) < 1e-6) return [1, 0];
    return my < -1e-6 && state.members.every(([a, b]) => {
      if (a !== i && b !== i) return true;
      const o = a === i ? b : a;
      return state.nodes[o][1] < state.nodes[i][1] - 1e-6;
    }) ? [0, 1] : [0, -1];
  }
  const cands = t === 'ry' ? [[0, -1], [0, 1]] : t === 'rx' ? [[-1, 0], [1, 0]] : [[0, -1], [-1, 0], [1, 0], [0, 1]];
  let best = cands[0], bv = Infinity;
  for (const c of cands) {
    const v = c[0] * mx + c[1] * my;
    if (v < bv - 1e-9) { bv = v; best = c; }
  }
  return best;
}

function drawSupport(i, u) {
  const [x, y] = state.nodes[i];
  const t = state.supports[i];
  const [dx, dy] = supportDir(i);       // 世界座標（y 上）で、節点から支点の台への向き
  const s = 20 * u;
  const px = -dy, py = dx;              // 台に沿う向き
  const P = (a, b) => `${sx(x + dx * a + px * b)},${sy(y + dy * a + py * b)}`;
  const grp = el('g', { class: 'support' });
  el('polygon', { points: `${P(0, 0)} ${P(s, -0.62 * s)} ${P(s, 0.62 * s)}`, fill: '#fffdf8', stroke: '#1d2932', 'stroke-width': 1.6 * u }, grp);
  let base = s;
  if (t !== 'pin') {
    const r = 0.17 * s;
    for (const b of [-0.36 * s, 0.36 * s]) {
      const c = P(s + r, b).split(',');
      el('circle', { cx: c[0], cy: c[1], r, fill: '#fffdf8', stroke: '#1d2932', 'stroke-width': 1.3 * u }, grp);
    }
    base = s + 2 * r;
  }
  const a = P(base, -0.95 * s).split(','), b = P(base, 0.95 * s).split(',');
  el('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: '#1d2932', 'stroke-width': 1.8 * u }, grp);
  for (let k = -3; k <= 3; k++) {
    const p = P(base, k * 0.28 * s).split(','), q = P(base + 0.32 * s, k * 0.28 * s - 0.32 * s).split(',');
    el('line', { x1: p[0], y1: p[1], x2: q[0], y2: q[1], stroke: '#1d2932', 'stroke-width': 1 * u }, grp);
  }
}

function arrow(x0, y0, x1, y1, u, color, width = 2.4) {
  // (x0,y0)→(x1,y1)（世界座標）の矢印
  const dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy) || 1;
  const ux = dx / L, uy = dy / L, h = 10 * u, w = 4.6 * u;
  el('line', { x1: sx(x0), y1: sy(y0), x2: sx(x1 - ux * h * 0.8), y2: sy(y1 - uy * h * 0.8), stroke: color, 'stroke-width': width * u });
  const bx = x1 - ux * h, by = y1 - uy * h;
  el('polygon', {
    points: `${sx(x1)},${sy(y1)} ${sx(bx - uy * w)},${sy(by + ux * w)} ${sx(bx + uy * w)},${sy(by - ux * w)}`, fill: color,
  });
}

function labelAt(x, y, html, cls = '', color = '') {
  const d = document.createElement('div');
  d.className = 'fig-label ' + cls;
  d.style.left = `${((sx(x) - view.x) / view.w) * 100}%`;
  d.style.top = `${((sy(y) - view.y) / view.h) * 100}%`;
  if (color) d.style.color = color;
  d.innerHTML = html;
  overlay.appendChild(d);
}

function nodeLabelDir(i) {
  // 部材・支点・荷重から一番離れた向き（8方向）に名前を置く
  const vs = [];
  state.members.forEach(([a, b]) => {
    if (a !== i && b !== i) return;
    const o = a === i ? b : a;
    vs.push([state.nodes[o][0] - state.nodes[i][0], state.nodes[o][1] - state.nodes[i][1]]);
  });
  if (state.supports[i]) vs.push(supportDir(i));
  if (state.loads[i]) vs.push(loadVec(state.loads[i]));
  let best = [-0.71, 0.71], bv = -Infinity;
  for (let k = 0; k < 8; k++) {
    const a = (k * Math.PI) / 4 + Math.PI / 4;
    const c = [Math.cos(a), Math.sin(a)];
    let worst = Math.PI;
    for (const v of vs) {
      const L = Math.hypot(v[0], v[1]) || 1;
      worst = Math.min(worst, Math.acos(Math.max(-1, Math.min(1, (c[0] * v[0] + c[1] * v[1]) / L))));
    }
    if (worst > bv + 1e-6) { bv = worst; best = c; }
  }
  return best;
}

function forceColor(k) {
  if (!res || res.status !== 'determinate' || !(state.show.force || state.show.stress)) return '#1d2932';
  const t = res.forces[k];
  return Math.abs(t) < 1e-9 ? '#8a969c' : t > 0 ? '#bd442c' : '#245b8d';
}

function draw() {
  names = autoNames();
  const u = pxu();
  svg.replaceChildren();
  overlay.replaceChildren();
  svg.setAttribute('viewBox', `${view.x} ${view.y} ${view.w} ${view.h}`);
  figHost.dataset.tool = state.tool;

  // 方眼
  const gs = state.grid;
  const gx0 = Math.ceil(view.x / gs) * gs, gy0 = Math.ceil(view.y / gs) * gs;
  const gp = el('g', { class: 'grid' });
  if ((view.w / gs) < 120) {
    for (let x = gx0; x <= view.x + view.w; x += gs) {
      el('line', { x1: x, y1: view.y, x2: x, y2: view.y + view.h, stroke: Math.abs(x) < 1e-6 ? '#1d293233' : '#1d293214', 'stroke-width': u }, gp);
    }
    for (let y = gy0; y <= view.y + view.h; y += gs) {
      el('line', { x1: view.x, y1: y, x2: view.x + view.w, y2: y, stroke: Math.abs(y) < 1e-6 ? '#1d293233' : '#1d293214', 'stroke-width': u }, gp);
    }
  }
  // 目盛りの説明
  labelAt(view.x + 0.012 * view.w, -(view.y + 0.035 * view.h), `<span class="muted-note">方眼 ${state.grid} mm</span>`, 'small');
  overlay.lastChild.style.transform = 'translate(0, -50%)';

  const solved = res && res.status === 'determinate' && res.names && res.names.length === state.nodes.length;

  // 部材（白抜きの帯）
  state.members.forEach(([i, j], k) => {
    const [x0, y0] = state.nodes[i], [x1, y1] = state.nodes[j];
    const col = solved ? forceColor(k) : '#1d2932';
    el('line', { x1: sx(x0), y1: sy(y0), x2: sx(x1), y2: sy(y1), stroke: col, 'stroke-width': 9 * u, 'stroke-linecap': 'round' });
    el('line', { x1: sx(x0), y1: sy(y0), x2: sx(x1), y2: sy(y1), stroke: '#fffdf8', 'stroke-width': 5.6 * u, 'stroke-linecap': 'round' });
  });

  // 変形（誇張）
  if (solved && state.show.disp && res.disp) {
    const span = Math.max(1, ...state.nodes.map((p) => Math.abs(p[0] - state.nodes[0][0]) + Math.abs(p[1] - state.nodes[0][1])));
    const dmax = Math.max(...res.disp.map((d) => Math.hypot(d.x, d.y)));
    if (dmax > 1e-12) {
      const raw = (0.08 * Math.max(view.w, view.h)) / dmax;
      const e = 10 ** Math.floor(Math.log10(raw));
      const scale = [1, 2, 5].map((m) => m * e).filter((v) => v <= raw).pop() || e;
      const D = (i) => [state.nodes[i][0] + res.disp[i].x * scale, state.nodes[i][1] + res.disp[i].y * scale];
      state.members.forEach(([i, j]) => {
        const [x0, y0] = D(i), [x1, y1] = D(j);
        el('line', { x1: sx(x0), y1: sy(y0), x2: sx(x1), y2: sy(y1), stroke: '#2f8f6f', 'stroke-width': 2.2 * u, 'stroke-dasharray': `${7 * u} ${4 * u}` });
      });
      state.nodes.forEach((_, i) => { const [x, y] = D(i); el('circle', { cx: sx(x), cy: sy(y), r: 2.6 * u, fill: '#2f8f6f' }); });
      labelAt(view.x + view.w - 0.012 * view.w, -(view.y + 0.035 * view.h),
        `<span class="muted-note" style="color:#2f8f6f">破線: 変形を ${g(scale, 3)} 倍に拡大</span>`, 'small');
      overlay.lastChild.style.transform = 'translate(-100%, -50%)';
    }
  }

  // 支点
  Object.keys(state.supports).forEach((i) => drawSupport(+i, u));

  // 荷重
  const ln = loadNames();
  Object.entries(state.loads).forEach(([i, L]) => {
    const [x, y] = state.nodes[+i];
    const [c, s] = loadVec(L);
    const len = 58 * u, gap = 7 * u;
    const sel = state.loadSel === +i;
    // 節点から荷重の向きへ引く矢印（節点に向かう矢印は部材と重なりやすい）
    arrow(x + c * gap, y + s * gap, x + c * (len + gap), y + s * (len + gap), u, sel ? '#bd442c' : '#ef6a4b', 2.8);
    labelAt(x + c * (len + gap + 16 * u), y + s * (len + gap + 16 * u), tex(`${ln[i]}=${g(L.P)}\\,\\mathrm{kN}`), 'small', '#bd442c');
  });

  // 軸力・応力のラベル
  if (solved && (state.show.force || state.show.stress)) {
    state.members.forEach(([i, j], k) => {
      const x = (state.nodes[i][0] + state.nodes[j][0]) / 2, y = (state.nodes[i][1] + state.nodes[j][1]) / 2;
      const parts = [];
      if (state.show.force) parts.push(`${forceTex(k)}=${g(res.forces[k] / 1e3)}\\,\\mathrm{kN}`);
      if (state.show.stress) parts.push(`\\sigma_{\\mathrm{${memberName(k)}}}=${g(res.stress[k])}\\,\\mathrm{MPa}`);
      labelAt(x, y, parts.map((p) => tex(p)).join('<br>'), 'small', forceColor(k));
    });
  }

  if (solved && (state.show.force || state.show.stress)) {
    labelAt(view.x + 0.012 * view.w, -(view.y + view.h - 0.035 * view.h),
      '<span class="muted-note"><span class="tension">赤: 引張</span>　<span class="compression">青: 圧縮</span></span>', 'small');
    overlay.lastChild.style.transform = 'translate(0, -50%)';
  }

  // 部材の当たり判定（帯より太い透明線）
  state.members.forEach(([i, j], k) => {
    const [x0, y0] = state.nodes[i], [x1, y1] = state.nodes[j];
    el('line', { class: 'hit', 'data-member': k, x1: sx(x0), y1: sy(y0), x2: sx(x1), y2: sy(y1), 'stroke-width': 16 * u });
  });

  // 節点（ピン）
  state.nodes.forEach(([x, y], i) => {
    const cls = ['node'];
    if (state.pending === i) cls.push('pending');
    if (state.sel === i) cls.push('selected');
    const grp = el('g', { class: cls.join(' '), 'data-node': i });
    el('circle', { cx: sx(x), cy: sy(y), r: 13 * u, fill: 'transparent' }, grp);
    el('circle', { cx: sx(x), cy: sy(y), r: 4.6 * u, fill: '#fffdf8', stroke: '#1d2932', 'stroke-width': 1.8 * u }, grp);
    const [dx, dy] = nodeLabelDir(i);
    labelAt(x + dx * 17 * u, y + dy * 17 * u, tex(`\\mathrm{${names[i]}}`));
  });
}

// ---------------------------------------------------------------- 操作

function toWorld(ev) {
  const pt = svg.createSVGPoint();
  pt.x = ev.clientX; pt.y = ev.clientY;
  const p = pt.matrixTransform(svg.getScreenCTM().inverse());
  return [p.x, -p.y];
}
function snap(v) { return Math.round(v / state.grid) * state.grid; }

let drag = null;
svg.addEventListener('pointerdown', (ev) => {
  const nodeEl = ev.target.closest('[data-node]');
  const memEl = ev.target.closest('[data-member]');
  const ni = nodeEl ? +nodeEl.dataset.node : null;
  const mk = memEl ? +memEl.dataset.member : null;
  const t = state.tool;
  if (ni !== null && (t === 'move' || t === 'node')) {
    drag = { i: ni, moved: false, id: ev.pointerId };
    svg.setPointerCapture(ev.pointerId);
    ev.preventDefault();
    return;
  }
  if (t === 'node' && ni === null) {
    if (state.nodes.length >= MAX_NODES) { flash(`節点は ${MAX_NODES} 個までです。`); return; }
    const [x, y] = toWorld(ev);
    const p = [snap(x), snap(y)];
    if (findNode(...p) < 0) {
      state.nodes.push(p);
      changed(true);
    }
    return;
  }
  if (t === 'member') {
    if (ni !== null) {
      if (state.pending === null) state.pending = ni;
      else if (state.pending === ni) state.pending = null;
      else {
        const k = hasMember(state.pending, ni);
        if (k >= 0) state.members.splice(k, 1); else state.members.push([state.pending, ni]);
        state.pending = ni;   // 続けて次の節点へつなげる
        changed();
        return;
      }
      draw();
      return;
    }
    if (mk !== null) { state.members.splice(mk, 1); changed(); return; }
    state.pending = null; draw();
    return;
  }
  if (t === 'support' && ni !== null) {
    const cur = state.supports[ni] || null;
    const next = SUPPORT_CYCLE[(SUPPORT_CYCLE.indexOf(cur) + 1) % SUPPORT_CYCLE.length];
    if (next) state.supports[ni] = next; else delete state.supports[ni];
    changed();
    return;
  }
  if (t === 'load' && ni !== null) {
    if (!state.loads[ni]) state.loads[ni] = { P: 10, ang: -90 };
    state.loadSel = ni;
    changed();
    return;
  }
  if (t === 'erase') {
    if (ni !== null) { removeNode(ni); changed(true); return; }
    if (mk !== null) { state.members.splice(mk, 1); changed(); return; }
  }
  if (t === 'move' && ni === null) { state.sel = null; draw(); renderResults(); }
});
svg.addEventListener('pointermove', (ev) => {
  if (!drag || ev.pointerId !== drag.id) return;
  const [x, y] = toWorld(ev);
  const p = [snap(x), snap(y)];
  const cur = state.nodes[drag.i];
  if (p[0] === cur[0] && p[1] === cur[1]) return;
  const o = findNode(...p);
  if (o >= 0 && o !== drag.i) return;
  // 番号は変えずに座標だけ動かす（名前は読み順で付け直る）
  state.nodes[drag.i] = p;
  drag.moved = true;
  draw();
  compute();
  syncHash();
});
function endDrag(ev) {
  if (!drag || ev.pointerId !== drag.id) return;
  const { i, moved } = drag;
  drag = null;
  if (!moved && state.tool === 'move') {
    state.sel = state.sel === i ? null : i;
    draw(); renderResults();
    return;
  }
  if (moved) {
    const [x, y] = state.nodes[i];
    if (!inView(x, y)) fitView();
    changed();
  }
}
svg.addEventListener('pointerup', endDrag);
window.addEventListener('keydown', (ev) => {
  if (ev.key === 'Escape' && state.pending !== null) { state.pending = null; draw(); }
});
svg.addEventListener('pointercancel', endDrag);

function changed(refit = false) {
  if (refit && state.nodes.some(([x, y]) => !inView(x, y))) fitView();
  draw();
  buildLoadList();
  compute();
  syncHash();
}

let flashTimer = 0;
function flash(msg) {
  $('tool-hint').textContent = msg;
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => { $('tool-hint').textContent = TOOL_HINT[state.tool]; }, 2500);
}

function setTool(t) {
  state.tool = t;
  state.pending = null;
  document.querySelectorAll('#tools .tool').forEach((b) => {
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', b.dataset.tool === t ? 'true' : 'false');
  });
  $('tool-hint').textContent = TOOL_HINT[t];
  draw();
}
document.querySelectorAll('#tools .tool').forEach((b) => b.addEventListener('click', () => setTool(b.dataset.tool)));
$('fit').addEventListener('click', () => { fitView(); draw(); });

// ---------------------------------------------------------------- 条件の欄

function buildPresets() {
  const host = $('presets');
  host.replaceChildren();
  PRESETS.forEach((p) => {
    const b = document.createElement('button');
    b.className = 'btn'; b.type = 'button'; b.textContent = p.label;
    b.addEventListener('click', () => loadPreset(p));
    host.appendChild(b);
  });
  const clr = document.createElement('button');
  clr.className = 'btn'; clr.type = 'button'; clr.textContent = '全部消す';
  clr.addEventListener('click', () => {
    Object.assign(state, { nodes: [], members: [], supports: {}, loads: {}, sel: null, pending: null, loadSel: null });
    fitView(); setTool('node'); changed();
  });
  host.appendChild(clr);
}
function loadPreset(p) {
  state.nodes = p.nodes.map((q) => [...q]);
  state.members = p.members.map((q) => [...q]);
  state.supports = { ...p.supports };
  state.loads = Object.fromEntries(Object.entries(p.loads).map(([k, v]) => [k, { ...v }]));
  state.grid = p.g;
  state.sel = null; state.pending = null; state.loadSel = null;
  syncInputs();
  fitView();
  changed();
}

function buildLoadList() {
  names = autoNames();
  const host = $('load-list');
  host.replaceChildren();
  const ln = loadNames();
  const idx = Object.keys(state.loads).map(Number).sort((a, b) => (names[a] < names[b] ? -1 : 1));
  if (!idx.length) {
    const p = document.createElement('p');
    p.className = 'muted-note';
    p.textContent = '荷重はまだありません（「荷重」を選んで節点をクリック）。';
    host.appendChild(p);
  }
  for (const i of idx) {
    const L = state.loads[i];
    const row = document.createElement('div');
    row.className = 'load-row' + (state.loadSel === i ? ' selected' : '');
    row.style.setProperty('--c', '#ef6a4b');
    row.innerHTML = `<span class="chip">${tex(ln[i])}</span><span class="kind">節点 ${tex(`\\mathrm{${names[i]}}`)}</span>
      <label class="lf">大きさ<input type="number" min="0" step="any" value="${L.P}" data-k="P"><span class="u">kN</span></label>
      <label class="lf">向き<input type="number" step="any" value="${L.ang}" data-k="ang"><span class="u">°</span></label>
      <span class="dir-btns"><button class="btn" type="button" data-ang="-90" title="下向き">↓</button><button class="btn" type="button" data-ang="0" title="右向き">→</button><button class="btn" type="button" data-ang="90" title="上向き">↑</button><button class="btn" type="button" data-ang="180" title="左向き">←</button></span>
      <button class="btn del" type="button" title="この荷重を消す">×</button>`;
    row.querySelectorAll('input').forEach((inp) => inp.addEventListener('input', () => {
      const v = parseFloat(inp.value);
      if (!isFinite(v)) return;
      if (inp.dataset.k === 'P') L.P = Math.max(0, Math.min(10000, v)); else L.ang = v;
      state.loadSel = i;
      draw(); compute(); syncHash();
    }));
    row.querySelectorAll('[data-ang]').forEach((b) => b.addEventListener('click', () => {
      L.ang = +b.dataset.ang; state.loadSel = i; changed();
    }));
    row.querySelector('.del').addEventListener('click', () => {
      delete state.loads[i]; if (state.loadSel === i) state.loadSel = null; changed();
    });
    host.appendChild(row);
  }
  const note = document.createElement('p');
  note.className = 'muted-note';
  note.textContent = '向きは右向きから反時計まわりに測った角度です（下向き −90°、左向き 180°）。';
  host.appendChild(note);
}

function syncInputs() {
  const sel = $('grid');
  if (!sel.options.length) GRIDS.forEach((v) => { const o = document.createElement('option'); o.value = v; o.textContent = v; sel.appendChild(o); });
  if (!GRIDS.includes(state.grid)) {
    const o = document.createElement('option'); o.value = state.grid; o.textContent = state.grid; sel.appendChild(o);
  }
  sel.value = state.grid;
  for (const k of ['A', 'E', 'strength', 'sf']) $(k).value = state[k];
  $('sym').value = state.sym;
  document.querySelectorAll('[data-show]').forEach((c) => { c.checked = !!state.show[c.dataset.show]; });
}
$('grid').addEventListener('change', () => { state.grid = +$('grid').value; draw(); syncHash(); });
for (const k of ['A', 'E', 'strength', 'sf']) {
  $(k).addEventListener('input', () => {
    const v = parseFloat($(k).value);
    if (isFinite(v) && v > 0) { state[k] = v; compute(); syncHash(); }
  });
}
$('sym').addEventListener('change', () => { state.sym = $('sym').value; draw(); compute(); syncHash(); });
document.querySelectorAll('[data-show]').forEach((c) => c.addEventListener('change', () => {
  state.show[c.dataset.show] = c.checked;
  draw(); renderResults(); syncHash();
}));

// ---------------------------------------------------------------- 状態の表示

function setStatus(cls, html) {
  const s = $('status');
  s.className = 'status ' + cls;
  s.innerHTML = html;
}
function renderStatus() {
  if (resError) { setStatus('bad', `計算できませんでした（${esc(resError)}）`); return; }
  if (!res) return;
  const { m, r, j } = res.count;
  const cnt = `部材 ${tex('m')}=${m}，反力 ${tex('r')}=${r}，節点 ${tex('j')}=${j}：${tex(`m+r=${m + r}`)}，${tex(`2j=${2 * j}`)}`;
  if (res.status === 'empty') { setStatus('warn', '節点と部材を置いてください。'); return; }
  if (res.status === 'determinate') {
    const noLoad = Object.keys(state.loads).length ? '' : '（荷重がないので軸力はすべて 0 です）';
    setStatus('ok', `<b>静定トラス</b>：つり合いの式だけで軸力と反力が決まります。${noLoad}<span class="fsum">${cnt}</span>`);
  } else if (res.status === 'indeterminate') {
    setStatus('warn', `<b>不静定トラス</b>：未知の軸力・反力がつり合いの式より多く、つり合いだけでは決まりません。部材か支点を減らすと静定になります。<span class="fsum">${cnt}</span>`);
  } else {
    const why = m + r < 2 * j ? '部材か支点が足りず' : '部材の並び方のせいで';
    setStatus('bad', `<b>不安定</b>：${why}、形を保てずに動いてしまうトラスです。部材か支点を足してください。<span class="fsum">${cnt}</span>`);
  }
}

// ---------------------------------------------------------------- 結果

function table(head, rows) {
  return `<div class="scroll-x"><table class="res"><thead><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${
    rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
const stCls = (t) => (Math.abs(t) < 1e-9 ? 'zero' : t > 0 ? 'tension' : 'compression');
const stWord = (t) => (Math.abs(t) < 1e-9 ? '0' : t > 0 ? '引張' : '圧縮');

function renderResults() {
  const any = SHOW_KEYS.some((k) => state.show[k]);
  $('nothing').hidden = any;
  const ok = res && res.status === 'determinate';
  for (const k of SHOW_KEYS) {
    const sec = $(`sec-${k}`);
    sec.hidden = !state.show[k];
  }
  const na = '<p class="res-note">静定トラスのときだけ求めます（図の下の判定を見てください）。</p>';
  const tgt = { steps: 'steps', force: 'force', stress: 'stress', strength: 'strength-out', energy: 'energy', disp: 'disp' };
  for (const k of SHOW_KEYS) {
    if (!state.show[k]) continue;
    $(tgt[k]).innerHTML = ok ? RENDER[k]() : na;
  }
}

const RENDER = {
  steps() {
    if (!res.steps) {
      return '<p class="res-note">どの節点も未知の軸力が3つ以上あり、節点を1つずつたどって解けない形です。全部の節点のつり合いの式を連立して解いた軸力は「軸力」に出します。</p>';
    }
    return res.steps.map((s) => {
      const cls = s.node === null ? 'step head' : 'step';
      return `<div class="${cls}">${s.lines.map((l) => `<p>${mixed(l)}</p>`).join('')}</div>`;
    }).join('');
  },
  force() {
    const rows = res.forces.map((t, k) => [
      tex(forceTex(k)), `<span class="${stCls(t)}">${g(t / 1e3)}</span>`, `<span class="${stCls(t)}">${stWord(t)}</span>`, g(res.lengths[k]),
    ]);
    let h = table(['部材', '軸力 [kN]', '', '長さ [mm]'], rows);
    if (res.reactions.length) {
      h += `<p class="res-note">反力：${res.reactions.map((r) => `${tex(r.tex)} = ${g(r.value / 1e3)} kN`).join('，')}</p>`;
    }
    return h;
  },
  stress() {
    const rows = res.stress.map((s, k) => [
      tex(`\\sigma_{\\mathrm{${memberName(k)}}}=\\dfrac{${forceTex(k)}}{A}`), `<span class="${stCls(s)}">${g(s)}</span>`,
    ]);
    return `<p class="res-note">${tex('A')} = ${g(state.A)} mm² で割ります。</p>` + table(['部材', '応力 [MPa]'], rows);
  },
  strength() {
    const st = res.strength;
    const sig = res.stress.map(Math.abs);
    const kmax = sig.indexOf(Math.max(...sig));
    const rows = res.stress.map((s, k) => [
      memberName(k), g(Math.abs(s)), st.member_sf[k] === null ? '—' : g(st.member_sf[k], 3),
      Math.abs(s) <= st.allow + 1e-9 ? '<span class="ok">○</span>' : '<span class="ng">×</span>',
    ]);
    let h = `<p class="res-note">許容応力 ${tex(`\\sigma_a=\\dfrac{\\sigma_s}{S}=\\dfrac{${g(state.strength)}}{${g(state.sf)}}=${g(st.allow)}\\,\\mathrm{MPa}`)}</p>`;
    h += table(['部材', '|σ| [MPa]', '部材の安全率 σs/|σ|', '|σ| ≤ σa'], rows);
    h += `<p class="res-note">応力の大きさが最も大きいのは部材${memberName(kmax)}（${g(sig[kmax])} MPa）。${st.ok ? '<span class="ok">すべての部材が許容応力以下です。</span>' : '<span class="ng">許容応力を超える部材があります。</span>'}</p>`;
    if (st.need_A !== null) {
      h += `<p class="res-note">必要な断面積 ${tex(`A\\geq\\dfrac{|${forceTex(kmax)}|}{\\sigma_a}=\\dfrac{${g(Math.abs(res.forces[kmax]))}}{${g(st.allow)}}=${g(st.need_A)}\\,\\mathrm{mm^2}`)}</p>`;
    }
    h += '<p class="muted-note">圧縮の部材の座屈は考えていません。</p>';
    return h;
  },
  energy() {
    const en = res.energy;
    const rows = en.terms.map((t) => [
      tex(forceTex(t.k)), g(res.forces[t.k]), g(res.lengths[t.k]), tex(texSci(t.TL)), g(t.U),
    ]);
    const zero = res.forces.map((t, k) => (Math.abs(t) <= 1e-9 ? memberName(k) : null)).filter(Boolean);
    let h = `<p class="res-note">${tex(`U=\\sum\\dfrac{${state.sym}_i^2L_i}{2AE}`)}（${tex('A')} = ${g(state.A)} mm²，${tex('E')} = ${g(state.E)} GPa = ${g(state.E * 1e3)} MPa）${zero.length ? `。軸力0の部材 ${zero.join('・')} は0` : ''}</p>`;
    h += table(['部材', '軸力 [N]', '長さ [mm]', `${tex(`${state.sym}_i^2L_i`)} [N²·mm]`, `${tex('\\dfrac{' + state.sym + '_i^2L_i}{2AE}')} [N·mm]`], rows);
    h += `<p class="res-note">${tex(`\\sum ${state.sym}_i^2L_i=${en.sum_tex}\\,\\mathrm{N^2\\cdot mm}`)} より ${tex(`U=\\dfrac{${en.sum_tex}}{2\\times${g(state.A)}\\times${texSci(state.E * 1e3)}}=${g(en.U)}\\,\\mathrm{N\\cdot mm}=${g(en.U / 1e3)}\\,\\mathrm{J}`)}</p>`;
    const li = Object.keys(state.loads);
    if (li.length === 1) {
      const i = +li[0];
      const P = state.loads[i].P * 1e3;
      const d = (2 * en.U) / P;
      h += `<p class="res-note">荷重が1つなので、カスティリアーノの定理から荷重の向きの節点${names[i]}の変位は ${tex(`\\delta=\\dfrac{\\partial U}{\\partial P}=\\dfrac{2U}{P}=\\dfrac{2\\times${g(en.U)}}{${g(P)}}=${g(d)}\\,\\mathrm{mm}`)}（すべての軸力が ${tex('P')} に比例するので ${tex('U\\propto P^2')}）。</p>`;
    }
    return h;
  },
  disp() {
    const order = res.disp.map((_, i) => i).sort((a, b) => (names[a] < names[b] ? -1 : 1));
    const rows = order.map((i) => res.disp[i]).map((d) => [d, d.node]).map(([d, i]) => [
      tex(`\\mathrm{${names[i]}}`) + (state.supports[i] ? `<span class="muted-note">（${SUPPORT_LABEL[state.supports[i]]}）</span>` : ''),
      d.tx === null ? '0' : g(d.x), d.ty === null ? '0' : g(d.y),
    ]);
    let h = table(['節点', '水平 δx [mm]', '鉛直 δy [mm]'], rows);
    const i = state.sel;
    if (i === null || i >= res.disp.length) {
      h += '<p class="res-note">「移動・選択」で節点をクリックすると、その節点の変位の求め方を出します。</p>';
      return h;
    }
    const d = res.disp[i];
    const us = unitSym();
    const AE = state.A * state.E * 1e3;
    h += `<p class="res-note"><b>節点${names[i]}</b>：求めたい向きに単位荷重 1 を加えたときの軸力を ${tex(`${us}_i`)} とすると ${tex(`\\delta=\\sum\\dfrac{${state.sym}_i\\,${us}_i\\,L_i}{AE}`)}（単位荷重法。カスティリアーノの定理で、加えた仮想荷重で偏微分するのと同じ）。</p>`;
    for (const [key, word] of [['x', '水平（右向き）'], ['y', '鉛直（上向き）']]) {
      const t = d['t' + key];
      if (t === null) { h += `<p class="res-note">${word}：支点が拘束するので 0。</p>`; continue; }
      const rws = res.forces.map((T, k) => [memberName(k), g(T), g(t[k]), g(res.lengths[k]), g(T * t[k] * res.lengths[k])]);
      const S = res.forces.reduce((a, T, k) => a + T * t[k] * res.lengths[k], 0);
      h += `<p class="res-note">${word}の単位荷重：</p>` + table(['部材', `${tex(state.sym + '_i')} [N]`, tex(`${us}_i`), `${tex('L_i')} [mm]`, `${tex(`${state.sym}_i\\,${us}_i\\,L_i`)} [N·mm]`], rws);
      h += `<p class="res-note">${tex(`\\delta_${key}=\\dfrac{${texSci(S)}}{${g(state.A)}\\times${texSci(state.E * 1e3)}}=${g(S / AE)}\\,\\mathrm{mm}`)}</p>`;
    }
    return h;
  },
};

// ---------------------------------------------------------------- URL ハッシュ
//
// 例: #n=0,400;0,0;300,400;300,0&b=0-2;1-2;1-3;2-3&s=0p;1p&l=3,10,-90&g=100&A=100&E=206&S=400&f=3&sym=N&v=force,disp
//   n 節点の座標 [mm]（並びが番号）／ b 部材（番号-番号）／ s 支点（番号＋p=ピン・r=ローラー鉛直・w=ローラー水平）
//   l 荷重（番号,大きさ kN,向き°）／ g 方眼 ／ A 断面積 mm² ／ E 縦弾性係数 GPa ／ S 基準強さ MPa ／ f 安全率
//   sym 軸力の記号（N・T・P）／ v 表示する項目（steps,force,stress,strength,energy,disp。既定は全部隠す）

const SUP_KEY = { pin: 'p', ry: 'r', rx: 'w' };
const KEY_SUP = { p: 'pin', r: 'ry', w: 'rx' };

function buildHash() {
  const parts = [
    `n=${state.nodes.map((p) => p.map((v) => g(v, 8)).join(',')).join(';') || '-'}`,
    `b=${state.members.map((m) => m.join('-')).join(';') || '-'}`,
    `s=${Object.entries(state.supports).map(([i, t]) => i + SUP_KEY[t]).join(';') || '-'}`,
    `l=${Object.entries(state.loads).map(([i, L]) => [i, g(L.P, 6), g(L.ang, 6)].join(',')).join(';') || '-'}`,
    `g=${state.grid}`,
  ];
  for (const [k, key] of [['A', 'A'], ['E', 'E'], ['strength', 'S'], ['sf', 'f']]) {
    if (state[k] !== DEFAULTS[k]) parts.push(`${key}=${g(state[k], 6)}`);
  }
  if (state.sym !== DEFAULTS.sym) parts.push(`sym=${state.sym}`);
  const v = SHOW_KEYS.filter((k) => state.show[k]);
  if (v.length) parts.push(`v=${v.join(',')}`);
  return parts.join('&');
}

function applyHash(h) {
  const q = new URLSearchParams(h);
  const p = PRESETS[0];
  const num = (s) => { const v = parseFloat(s); return isFinite(v) ? v : null; };
  if (q.get('n') === null) {
    loadPresetState(p);
  } else {
    const n = q.get('n');
    state.nodes = n === '-' ? [] : n.split(';').map((s) => s.split(',').map(num)).filter((a) => a.length === 2 && a.every((v) => v !== null)).slice(0, MAX_NODES);
    const N = state.nodes.length;
    const ok = (i) => Number.isInteger(i) && i >= 0 && i < N;
    const b = q.get('b') || '-';
    state.members = [];
    if (b !== '-') {
      for (const s of b.split(';')) {
        const [i, j] = s.split('-').map(Number);
        if (ok(i) && ok(j) && i !== j && hasMember(i, j) < 0) state.members.push([i, j]);
      }
    }
    state.supports = {};
    for (const s of (q.get('s') || '-').split(';')) {
      const m = /^(\d+)([prw])$/.exec(s);
      if (m && ok(+m[1])) state.supports[+m[1]] = KEY_SUP[m[2]];
    }
    state.loads = {};
    for (const s of (q.get('l') || '-').split(';')) {
      const f = s.split(',').map(num);
      if (f.length === 3 && f.every((v) => v !== null) && ok(f[0])) state.loads[f[0]] = { P: Math.max(0, Math.min(10000, f[1])), ang: f[2] };
    }
    const gg = num(q.get('g'));
    state.grid = gg && gg > 0 ? gg : 100;
  }
  const A = num(q.get('A')), E = num(q.get('E')), S = num(q.get('S')), f = num(q.get('f'));
  state.A = A && A > 0 ? A : DEFAULTS.A;
  state.E = E && E > 0 ? E : DEFAULTS.E;
  state.strength = S && S > 0 ? S : DEFAULTS.strength;
  state.sf = f && f > 0 ? f : DEFAULTS.sf;
  state.sym = ['N', 'T', 'P'].includes(q.get('sym')) ? q.get('sym') : DEFAULTS.sym;
  const v = (q.get('v') || '').split(',');
  for (const k of SHOW_KEYS) state.show[k] = v.includes(k);
  state.sel = null; state.pending = null; state.loadSel = null;
}
function loadPresetState(p) {
  state.nodes = p.nodes.map((q) => [...q]);
  state.members = p.members.map((q) => [...q]);
  state.supports = { ...p.supports };
  state.loads = Object.fromEntries(Object.entries(p.loads).map(([k, v]) => [k, { ...v }]));
  state.grid = p.g;
}

let hashTimer = 0;
function syncHash() {
  clearTimeout(hashTimer);
  hashTimer = window.setTimeout(() => {
    const h = buildHash();
    if (h === lastHash) return;
    lastHash = h;
    try { history.replaceState(null, '', '#' + h); } catch (e) { /* file:// など */ }
    if (!$('share-body').hidden) renderShare();
  }, 350);
}
window.addEventListener('hashchange', () => {
  const h = location.hash.replace(/^#/, '');
  if (!h || h === lastHash) return;
  lastHash = h;
  applyHash(h);
  syncInputs(); fitView(); draw(); buildLoadList(); compute(); renderResults();
});

// ---------------------------------------------------------------- 共有（URL / QR）。equilibrium/ と同じ実装

function shareUrl() { return location.origin + location.pathname + '#' + buildHash(); }
const QR_PX = 224;
const QR_SCALE = 3;
function svgToPngDataUrl(svgText, px) {
  return new Promise((resolve, reject) => {
    const im = new Image();
    im.onload = () => {
      const cv = document.createElement('canvas');
      cv.width = px; cv.height = px;
      const c = cv.getContext('2d');
      c.fillStyle = '#ffffff'; c.fillRect(0, 0, px, px);
      c.imageSmoothingEnabled = false;
      c.drawImage(im, 0, 0, px, px);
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
  const s = new QRCode({ content: url, padding: 4, width: QR_PX, height: QR_PX, color: '#000000', background: '#ffffff', ecl: 'M', join: true }).svg();
  try {
    const src = await svgToPngDataUrl(s, QR_PX * QR_SCALE);
    const img = document.createElement('img');
    img.src = src; img.width = QR_PX; img.height = QR_PX;
    img.alt = 'この設定を開く QR コード';
    img.title = '右クリック（スマホは長押し）でコピー・保存できます';
    host.replaceChildren(img);
  } catch (e) { host.innerHTML = s; }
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
  const h = location.hash.replace(/^#/, '');
  lastHash = h;
  applyHash(h);
  renderTex();
  buildPresets();
  syncInputs();
  fitView();
  setTool('move');
  buildLoadList();
  renderResults();
  compute();
  window.addEventListener('resize', () => draw());
}

window.__truss = { state, get res() { return res; }, draw, compute };

if (document.readyState === 'loading') window.addEventListener('DOMContentLoaded', boot);
else boot();
