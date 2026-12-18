// エアリーの応力関数（境界条件から求める）。状態・UI・描画・式。
// 解くのは bc-model.js、板の描画は plate-draw.js（poly.html と共用）。
// ページは airy/index.html#k=bc&… からも開ける（index.html が k=bc ならここへ移る）。
import * as P from './poly-model.js';
import * as M from './bc-model.js';
import * as D from './plate-draw.js';

const COMP_TEX = ['\\sigma_{xx}', '\\sigma_{yy}', '\\sigma_{xy}'];
const COMP_KEY = ['xx', 'yy', 'xy'];
const Z = () => ({ shape: '0', q: 0 });
const freeEdge = () => ({ kind: 'f', n: Z(), t: Z() });
const allFree = () => ({ t: freeEdge(), b: freeEdge(), l: freeEdge(), r: freeEdge() });

// 演習ごとの選択肢は持たない。各問は URL ハッシュだけで再現する（tensor/・poly.html と同じ）。
// 入力の手がかり（代表的な形）。押すと縁の条件を入れる。
const EX = (name, set, L = 2, h = 0.5) => ({ name, L, h, edges: (() => { const e = allFree(); set(e); return e; })() });
const EXAMPLES = [
  EX('片持ち梁（先端の集中荷重）', (e) => { e.l.t = { shape: 'c', q: -1 }; e.r.kind = 'c'; }),
  EX('片持ち梁（先端に放物線分布のせん断）', (e) => { e.l.t = { shape: 'p', q: -1 }; e.r.kind = 'c'; }),
  EX('片持ち梁（等分布荷重）', (e) => { e.t.n = { shape: 'u', q: -1 }; e.r.kind = 'c'; }),
  EX('単純支持梁（等分布荷重）', (e) => { e.t.n = { shape: 'u', q: -1 }; e.l.kind = 's'; e.r.kind = 's'; }),
  EX('単純支持梁（三角形分布荷重）', (e) => { e.t.n = { shape: 'ti', q: -1 }; e.l.kind = 's'; e.r.kind = 's'; }),
  EX('一様な引張', (e) => { e.l.n = { shape: 'u', q: 1 }; e.r.n = { shape: 'u', q: 1 }; }),
  EX('純粋曲げ', (e) => { e.l.n = { shape: 'lin', q: 1 }; e.r.n = { shape: 'lin', q: 1 }; }),
];

const defaultState = () => ({ L: 2, h: 0.5, edges: structuredClone(EXAMPLES[3].edges), comp: 0, bc: true });
const state = defaultState();
let hashTimer = 0, lastHash = '', probe = null, sol = null;

const $ = (id) => document.getElementById(id);
const K = () => window.katex;
const tx = (tex, display = false) => (K() ? K().renderToString(tex, { displayMode: display, throwOnError: false }) : tex);
const fmt = D.fmt;
const prob = () => ({ L: state.L, h: state.h, edges: state.edges });

// ---------------------------------------------------------------- 縁の入力欄
const HORIZ = (e) => e === 't' || e === 'b';
function shapeLabels(e) {
  const hi = HORIZ(e) ? ['右', '左'] : ['上', '下'];
  return [
    ['0', 'なし'], ['u', '一様'], ['ti', `三角形（${hi[0]}で最大）`], ['td', `三角形（${hi[1]}で最大）`],
    ['p', '放物線（中央で最大）'], ['lin', '直線（中央で 0、曲げ）'], ['c', '集中（中央、合力だけ）'],
  ];
}
const ORDER = ['t', 'b', 'l', 'r'];
function buildEdgeUI() {
  const grid = $('bc-grid');
  for (const e of ORDER) {
    const box = document.createElement('div');
    box.className = 'bc-edge'; box.id = `edge-${e}`;
    const kindSel = HORIZ(e) ? '' :
      `<select data-k="kind"><option value="f">荷重（無ければ自由）</option><option value="c">固定</option><option value="s">単純支持</option></select>`;
    const opts = shapeLabels(e).map(([v, l]) => `<option value="${v}">${l}</option>`).join('');
    box.innerHTML = `<h3>${M.EDGE_NAME[e]}（${tx(e === 't' ? 'y=h' : e === 'b' ? 'y=-h' : e === 'l' ? 'x=0' : 'x=L')}）${kindSel}<span class="mode" data-k="mode"></span></h3>` +
      `<div class="row" data-row="n"><span>垂直</span><select data-k="ns">${opts}</select><input data-k="nq" type="number" step="0.5"></div>` +
      `<div class="row" data-row="t"><span>せん断</span><select data-k="ts">${opts}</select><input data-k="tq" type="number" step="0.5"></div>`;
    box.addEventListener('change', (ev) => {
      const k = ev.target.dataset.k, ed = state.edges[e];
      if (k === 'kind') { ed.kind = ev.target.value; if (ed.kind !== 'f') { ed.n = Z(); ed.t = Z(); } }
      if (k === 'ns' || k === 'ts') {
        const sp = k === 'ns' ? ed.n : ed.t;
        sp.shape = ev.target.value;
        if (sp.shape === '0') sp.q = 0; else if (!sp.q) sp.q = -1;
      }
      if (k === 'nq' || k === 'tq') { const v = +ev.target.value; if (Number.isFinite(v)) (k === 'nq' ? ed.n : ed.t).q = v; }
      render();
    });
    grid.appendChild(box);
  }
}
function syncInputs() {
  for (const e of ORDER) {
    const box = $(`edge-${e}`), ed = state.edges[e], q = (k) => box.querySelector(`[data-k="${k}"]`);
    if (q('kind')) q('kind').value = ed.kind;
    for (const c of ['n', 't']) {
      const sp = ed[c], row = box.querySelector(`[data-row="${c}"]`);
      row.classList.toggle('off', ed.kind !== 'f');
      q(c + 's').disabled = ed.kind !== 'f';
      q(c + 'q').disabled = ed.kind !== 'f' || sp.shape === '0';
      q(c + 's').value = sp.shape;
      if (document.activeElement !== q(c + 'q')) q(c + 'q').value = sp.shape === '0' ? '' : sp.q;
      q(c + 'q').title = sp.shape === 'c' ? '合力' : '最大値';
    }
    const mode = sol && sol.ok ? sol.modes[e] : null, mEl = q('mode');
    mEl.className = 'mode' + (mode === 'weak' ? ' weak' : '');
    mEl.textContent = !mode ? '' : { strong: '各点で一致', weak: '合力だけ一致', fixed: '反力', simple: '反力（モーメント 0）' }[mode];
  }
  $('comp').value = String(state.comp);
  $('bc').checked = state.bc;
  if (document.activeElement !== $('L')) $('L').value = state.L;
  if (document.activeElement !== $('h')) $('h').value = state.h;
}
for (const ex of EXAMPLES) {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn ex-btn'; b.textContent = ex.name;
  b.addEventListener('click', () => { state.edges = structuredClone(ex.edges); state.L = ex.L; state.h = ex.h; render(); });
  $('ex-row').appendChild(b);
}
$('comp').addEventListener('change', () => { state.comp = +$('comp').value; render(); });
$('bc').addEventListener('change', () => { state.bc = $('bc').checked; render({ light: true }); });
for (const id of ['L', 'h']) $(id).addEventListener('change', () => {
  const v = +$(id).value;
  if (Number.isFinite(v) && v >= 0.1 && v <= 20) { state[id] = v; render(); } else syncInputs();
});

// ---------------------------------------------------------------- 図
const ELS = { wrap: $('poly-wrap'), cv: $('poly-cv'), svg: $('poly-svg'), lbl: $('poly-lbl'), cbar: $('cbar'), cbarTicks: $('cbar-ticks') };
const INK = '#1d2932', GREY = '#7b858c';

// 支点（固定は壁のハッチ、単純支持は下の角の三角形）
function supportSvg(g) {
  let s = '';
  for (const e of ['l', 'r']) {
    const kind = state.edges[e].kind;
    const X = e === 'l' ? g.left : g.left + g.w, dir = e === 'l' ? -1 : 1;
    if (kind === 'c') {
      const W = 16, X2 = X + dir * W;
      s += `<line x1="${X}" y1="${g.top - 14}" x2="${X}" y2="${g.top + g.h + 14}" stroke="${INK}" stroke-width="2.4"/>`;
      for (let y = g.top - 10; y <= g.top + g.h + 14; y += 10) s += `<line x1="${X}" y1="${y}" x2="${X2}" y2="${y - 9}" stroke="${GREY}" stroke-width="1.2"/>`;
    } else if (kind === 's') {
      const Y = g.top + g.h;
      s += `<polygon points="${X},${Y} ${X - 11},${Y + 19} ${X + 11},${Y + 19}" fill="#fff" stroke="${INK}" stroke-width="1.6"/>` +
        `<line x1="${X - 16}" y1="${Y + 23}" x2="${X + 16}" y2="${Y + 23}" stroke="${INK}" stroke-width="1.6"/>`;
    }
  }
  return s;
}
// 集中荷重（合力だけ合わせる）を縁の外に太い矢印で。指定した分布の荷重は、NG のときは全部、解けたときは
// 合力だけ合わせた縁（distEdges）だけ灰色で、実際の外力の矢印より外に描く
function requestedSvg(g, distEdges, far) {
  let s = '';
  const labels = [];
  for (const e of M.EDGE_KEYS) {
    const ed = state.edges[e];
    if (ed.kind !== 'f') continue;
    const geo = M.edgeGeom(e, state.L, state.h);
    const n = { t: [0, 1], b: [0, -1], l: [-1, 0], r: [1, 0] }[e], tv = HORIZ(e) ? [1, 0] : [0, 1];
    const at = (t) => (geo.v === 'x' ? [g.px(t), g.py(geo.fix)] : [g.px(geo.fix), g.py(t)]);
    for (const c of ['n', 't']) {
      const sp = ed[c];
      if (sp.shape === '0' || !sp.q) continue;
      const dir = c === 'n' ? n : tv, sg = Math.sign(sp.q);
      if (sp.shape === 'c') {
        const [X, Y] = at((geo.t0 + geo.t1) / 2), off = 26, len = 50;
        // 引張（正）は外へ引く、圧縮は縁を押す。せん断は縁の外で縁に沿って
        let x1, y1, x2, y2;
        if (c === 'n') {
          const ux = dir[0] * sg, uy = -dir[1] * sg;
          if (sg > 0) { x1 = X + n[0] * 6; y1 = Y - n[1] * 6; x2 = x1 + ux * len; y2 = y1 + uy * len; }
          else { x2 = X + n[0] * 6; y2 = Y - n[1] * 6; x1 = x2 - ux * len; y1 = y2 - uy * len; }
        } else {
          const ux = dir[0] * sg, uy = -dir[1] * sg, cx = X + n[0] * off, cy = Y - n[1] * off;
          x1 = cx - ux * len / 2; y1 = cy - uy * len / 2; x2 = cx + ux * len / 2; y2 = cy + uy * len / 2;
        }
        s += D.arrowSvg(x1, y1, x2, y2, INK, 3, 12);
        labels.push([x1 + (x2 - x1) * 0.5 + n[0] * 22 + (c === 'n' ? (HORIZ(e) ? 16 : 0) : 0), y1 + (y2 - y1) * 0.5 - n[1] * 22 + (c === 'n' && !HORIZ(e) ? -14 : 0), tx(`P=${fmt(Math.abs(sp.q), 3)}`)]);
      } else if (distEdges.includes(e)) {
        const arr = M.shapePoly(sp.shape, sp.q, geo), mx = Math.max(...Array.from({ length: 21 }, (_, k) => Math.abs(M.evalArr(arr, geo.t0 + (k / 20) * (geo.t1 - geo.t0)))));
        const LEN = c === 'n' ? 50 : 36;
        for (let k = 0; k < 9; k++) {
          const t = geo.t0 + ((k + 0.5) / 9) * (geo.t1 - geo.t0), v = M.evalArr(arr, t) / (mx || 1);
          if (Math.abs(v) < 1e-6) continue;
          const [X, Y] = at(t);
          const o = far ? 72 : 0;
          if (c === 'n') s += D.arrowSvg(X + n[0] * o, Y - n[1] * o, X + n[0] * (o + v * LEN), Y - n[1] * (o + v * LEN), GREY, 1.6, 7);
          else {
            const cx = X + n[0] * (11 + o), cy = Y - n[1] * (11 + o), dx = tv[0] * v * LEN, dy = -tv[1] * v * LEN;
            s += D.arrowSvg(cx - dx / 2, cy - dy / 2, cx + dx / 2, cy + dy / 2, GREY, 1.6, 7);
          }
        }
      }
    }
  }
  return { s, labels };
}

function renderPlate() {
  const a = P.analyze(sol && sol.ok ? sol.phi : new Map());
  const ok = !!(sol && sol.ok);
  let req = null;
  D.drawPlate({
    els: ELS, rg: [0, state.L, -state.h, state.h], a, comp: state.comp, bc: state.bc && ok, probe,
    edgeStyle: (k) => ({ dash: ok && sol.modes[k] === 'weak' }),
    extraSvg: (g) => { req = requestedSvg(g, ok ? sol.relaxed : M.EDGE_KEYS, ok); return supportSvg(g) + req.s; },
    tickDy: 34,
    extraLabels: () => req.labels,
  });
  return a;
}

// 探触
{
  const wrap = $('poly-wrap');
  const setFrom = (e) => { probe = D.pointerToXY(e, wrap, [0, state.L, -state.h, state.h]); render({ light: true }); };
  wrap.addEventListener('pointermove', setFrom);
  wrap.addEventListener('pointerdown', setFrom);
}
function renderProbe(a) {
  if (!probe || !sol || !sol.ok) { $('probe').innerHTML = '図の上を動かす（タップする）と、その点の応力を表示します。'; return; }
  const [x, y] = probe;
  const v = [a.sxx, a.syy, a.sxy].map((p) => P.evalAt(p, x, y));
  $('probe').innerHTML = `点 ${tx(`(x,y)=(${fmt(x, 2)},\\ ${fmt(y, 2)})`)}：` + v.map((val, i) => tx(`${COMP_TEX[i]}=${fmt(val, 3)}`)).join('，');
}

// ---------------------------------------------------------------- 式
const num = (v) => fmt(v, 4).replace('−', '-');
// 縁ごとの記号: 縁の上で一定の座標、変数、積分範囲、fn・ft の式
function edgeTex(e) {
  const L = num(state.L), h = num(state.h), mh = num(-state.h);
  return {
    t: { at: `y=${h}`, v: 'x', lo: '0', hi: L, fn: '\\sigma_{yy}', ft: '\\sigma_{xy}', tc: num(state.L / 2) },
    b: { at: `y=${mh}`, v: 'x', lo: '0', hi: L, fn: '\\sigma_{yy}', ft: '-\\sigma_{xy}', tc: num(state.L / 2) },
    l: { at: 'x=0', v: 'y', lo: mh, hi: h, fn: '\\sigma_{xx}', ft: '-\\sigma_{xy}', tc: '0' },
    r: { at: `x=${L}`, v: 'y', lo: mh, hi: h, fn: '\\sigma_{xx}', ft: '\\sigma_{xy}', tc: '0' },
  }[e];
}
const SHAPE_NAME = { u: '一様', ti: '三角形', td: '三角形', p: '放物線', lin: '直線（曲げ）', c: '集中' };

function renderFormulas(a) {
  const Dq = (t) => `<div class="eq">${tx(t, true)}</div>`;
  const pr = prob();
  let h = '';
  if (!sol.ok) {
    h += `<p class="verdict ng"><b>NG</b>　${ngReason()}</p>`;
    $('f-sol').innerHTML = h;
  } else {
    const weak = sol.relaxed;
    const conc = M.EDGE_KEYS.filter((e) => pr.edges[e].kind === 'f' && (pr.edges[e].n.shape === 'c' || pr.edges[e].t.shape === 'c'));
    if (!weak.length && !conc.length) h += `<p class="verdict ok">指定した境界条件を、縁のすべての点で満たす応力関数が見つかりました（${sol.N} 次の多項式）。</p>`;
    else {
      const parts = [];
      if (conc.length) parts.push(`${conc.map((e) => M.EDGE_NAME[e]).join('・')}は集中荷重なので、合力とモーメントだけを合わせています`);
      if (weak.length) parts.push(`${weak.map((e) => M.EDGE_NAME[e]).join('・')}は、指定した分布のままでは解けない（角で食い違うなど）ので、合力とモーメントだけを合わせました（サンブナンの原理）`);
      h += `<p class="verdict warn">${parts.join('。')}。その縁の実際の外力の分布は図の破線の矢印、指定した分布は外側の灰色の矢印です。縁から離れたところの応力は、指定どおりの分布を与えたときとほぼ同じになります（${sol.N} 次の多項式）。</p>`;
    }
    if (sol.nullity) h += `<p class="note">この条件だけでは応力関数が 1 つに決まりません（自由に選べる係数が ${sol.nullity} 個）。次数の低い項を優先した解を示しています。支点の条件を足すと決まることがあります。</p>`;
    h += Dq(`\\phi=${P.toTex(sol.phi)}`);
    h += `<p class="step">応力</p>`;
    h += Dq(`\\begin{aligned}\\sigma_{xx}&=\\frac{\\partial^2\\phi}{\\partial y^2}=${P.toTex(a.sxx)}\\\\ \\sigma_{yy}&=\\frac{\\partial^2\\phi}{\\partial x^2}=${P.toTex(a.syy)}\\\\ \\sigma_{xy}&=-\\frac{\\partial^2\\phi}{\\partial x\\partial y}=${P.toTex(a.sxy)}\\end{aligned}`);
    h += `<p class="note">適合条件 ${tx(`\\nabla^4\\phi=${P.toTex(a.bih)}`)}。図の色は ${tx(COMP_TEX[state.comp])} です（目盛りは範囲内の最大値で正規化）。</p>`;
    const ph = P.toHash(sol.phi) || '0:0:0';
    h += `<p><a href="poly.html#k=poly&ph=${ph}&rg=0,${state.L},${-state.h},${state.h}">この応力関数を「多項式 → 応力」のページで開く</a></p>`;
    $('f-sol').innerHTML = h;
  }

  // 使った条件
  let c = `<p>${tx('\\phi')} を ${tx('x^iy^j')}（${tx('2\\le i+j\\le N')}）の項の和とし、係数を未知数にします（定数と 1 次の項は応力に効かないので入れません）。` +
    `適合条件 ${tx('\\nabla^4\\phi=0')} と縁の条件は、どれも係数の 1 次式なので、連立方程式として解きます。${tx('N')} は 2 から順に上げ（${M.N_MAX} まで）、解ける最小の次数を使います。</p>`;
  c += `<p>縁の条件は、まず縁のすべての点で一致させます（${tx('x')} または ${tx('y')} の多項式として係数を比べる）。それで解けないときは、縁を少ない順（端面の左右の縁から）に「合力とモーメントだけを合わせる」に緩めます。</p>`;
  c += `<table><tr><th>縁</th><th>条件</th></tr>`;
  for (const e of ['t', 'b', 'l', 'r']) {
    const ed = pr.edges[e], et = edgeTex(e), geo = M.edgeGeom(e, state.L, state.h);
    const mode = sol.ok ? sol.modes[e] : M.edgeMode(pr, e, new Set());
    const intg = (f, w = '') => `\\int_{${et.lo}}^{${et.hi}}${f}${w}\\,d${et.v}`;
    const wv = et.tc === '0' ? et.v : `(${et.v}-${et.tc})`;
    let rows = [];
    if (mode === 'fixed') rows.push('固定：条件なし（外力は反力）');
    else if (mode === 'simple') rows.push(`単純支持：${tx(`${intg(et.fn)}=0,\\ ${intg(et.fn, wv)}=0`)}（せん断の合力は反力）`);
    else for (const comp of ['n', 't']) {
      const sp = ed[comp], f = comp === 'n' ? et.fn : et.ft;
      if (mode === 'strong') {
        const target = P.toTex(M.arrToPoly(M.shapePoly(sp.shape, sp.q, geo), et.v));
        rows.push(tx(`${f}(${et.at})=${target}`) + (sp.shape !== '0' ? `（${SHAPE_NAME[sp.shape]}）` : ''));
      } else {
        const tm = sp.shape === 'c' ? [sp.q, 0] : momentsOf(M.shapePoly(sp.shape, sp.q, geo), geo);
        rows.push(tx(`${intg(f)}=${num(tm[0])}`) + (comp === 'n' ? '，' + tx(`${intg(et.fn, wv)}=${num(tm[1])}`) : '') + (sp.shape !== '0' ? `（${SHAPE_NAME[sp.shape]}の合力${comp === 'n' ? 'とモーメント' : ''}）` : ''));
      }
    }
    c += `<tr><td>${M.EDGE_NAME[e]}（${tx(et.at)}）</td><td>${rows.join('<br>')}</td></tr>`;
  }
  c += `</table>`;
  if (sol.ok) {
    c += `<p class="step">求めた応力の、縁の外力の合力（支点の反力を含む）</p>`;
    c += `<table><tr><th>縁</th><th>垂直の合力</th><th>せん断の合力</th><th>中点まわりのモーメント</th></tr>`;
    for (const e of ['t', 'b', 'l', 'r']) {
      const r = M.edgeResultants(a, e, state.L, state.h);
      c += `<tr><td>${M.EDGE_NAME[e]}</td><td>${fmt(r.Fn, 4)}</td><td>${fmt(r.Ft, 4)}</td><td>${fmt(r.Mn, 4)}</td></tr>`;
    }
    c += `</table><p class="note">垂直は引張が正、せん断は上下の縁で ${tx('+x')}、左右の縁で ${tx('+y')} 向きが正。モーメントは ${tx('\\int f_n\\,(t-t_c)\\,dt')}（${tx('t')} は縁に沿った座標、${tx('t_c')} は縁の中点）。</p>`;
  }
  $('f-cond').innerHTML = c;
}
function momentsOf(arr, geo) {
  const tc = (geo.t0 + geo.t1) / 2;
  let F = 0, Mm = 0;
  arr.forEach((cc, k) => {
    F += cc * (geo.t1 ** (k + 1) - geo.t0 ** (k + 1)) / (k + 1);
    Mm += cc * ((geo.t1 ** (k + 2) - geo.t0 ** (k + 2)) / (k + 2) - tc * (geo.t1 ** (k + 1) - geo.t0 ** (k + 1)) / (k + 1));
  });
  return [F, Mm];
}
function ngReason() {
  if (sol.unbalanced) {
    const R = sol.R, parts = [];
    if (Math.abs(R.Fx) > 1e-9) parts.push(tx(`\\sum F_x=${num(R.Fx)}`));
    if (Math.abs(R.Fy) > 1e-9) parts.push(tx(`\\sum F_y=${num(R.Fy)}`));
    if (Math.abs(R.Mz) > 1e-9) parts.push(tx(`\\sum M_O=${num(R.Mz)}`));
    return `荷重がつり合っていません（${parts.join('，')}）。支点が無いので、つり合わない荷重を受ける応力分布はありません。左右の縁に支点（固定・単純支持）を置くか、荷重を見直してください。`;
  }
  return `${M.N_MAX} 次までの多項式では、指定した条件を満たす応力関数が見つかりませんでした（支点の条件では受け持てない荷重がある、など）。荷重のつり合いと支点の種類を見直してください。`;
}

// ---------------------------------------------------------------- URL ハッシュ
// 例: #k=bc&L=2&h=0.5&et=f,u,-1,0,0&el=s&er=s&c=xy
// 縁ごとのキー et・eb・el・er。値は「種類[,垂直の形,値,せん断の形,値]」。何も無い自由な縁は書かない。
function buildHash() {
  const p = new URLSearchParams();
  p.set('k', 'bc');
  p.set('L', state.L); p.set('h', state.h);
  for (const e of M.EDGE_KEYS) {
    const ed = state.edges[e];
    if (ed.kind !== 'f') p.set('e' + e, ed.kind);
    else if (ed.n.shape !== '0' || ed.t.shape !== '0') p.set('e' + e, ['f', ed.n.shape, +ed.n.q, ed.t.shape, +ed.t.q].join(','));
  }
  if (state.comp) p.set('c', COMP_KEY[state.comp]);
  if (!state.bc) p.set('bc', '0');
  return p.toString().replace(/%2C/g, ',');
}
function applyHash(h) {
  const p = new URLSearchParams(h);
  Object.assign(state, defaultState());
  if (p.get('k') !== 'bc') return; // ハッシュが無ければ既定の例
  state.edges = allFree();
  const L = +p.get('L'), hh = +p.get('h');
  if (L >= 0.1 && L <= 20) state.L = L;
  if (hh >= 0.1 && hh <= 20) state.h = hh;
  for (const e of M.EDGE_KEYS) {
    if (!p.has('e' + e)) continue;
    const v = p.get('e' + e).split(',');
    const kind = HORIZ(e) ? 'f' : v[0];
    if (!['f', 'c', 's'].includes(kind)) continue;
    const ed = state.edges[e];
    ed.kind = kind;
    if (kind === 'f') {
      const sp = (s, q) => (M.SHAPES.includes(s) && s !== '0' && Number.isFinite(+q) ? { shape: s, q: +q } : Z());
      ed.n = sp(v[1], v[2]); ed.t = sp(v[3], v[4]);
    }
  }
  if (COMP_KEY.includes(p.get('c'))) state.comp = COMP_KEY.indexOf(p.get('c'));
  state.bc = p.get('bc') !== '0';
}
function scheduleHash() {
  clearTimeout(hashTimer);
  hashTimer = window.setTimeout(() => {
    const h = buildHash();
    if (h !== lastHash) { lastHash = h; history.replaceState(null, '', '#' + h); }
    $('share-url').value = location.origin + location.pathname.replace(/bc\.html$/, 'index.html') + '#' + h;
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
  if (!opts.light || !sol) sol = M.solve(prob());
  syncInputs();
  const a = renderPlate();
  $('ng-warn').hidden = sol.ok;
  document.querySelector('.cbar-row').style.visibility = sol.ok ? '' : 'hidden';
  if (!sol.ok) $('ng-warn').innerHTML = `<b>NG：条件を満たす応力関数がありません</b><span>${sol.unbalanced ? '荷重がつり合っていません（灰色の矢印が指定した荷重）' : `${M.N_MAX} 次までの多項式では満たせません`}</span>`;
  renderProbe(a);
  if (!opts.light) renderFormulas(a);
  scheduleHash();
}
window.addEventListener('resize', () => render({ light: true }));

function boot() {
  buildEdgeUI();
  applyHash(location.hash.replace(/^#/, ''));
  lastHash = location.hash.replace(/^#/, '');
  for (const el of document.querySelectorAll('.tex[data-tex]')) K().render(el.dataset.tex, el, { throwOnError: false });
  render();
}
if (window.katex) boot(); else window.addEventListener('load', boot);
