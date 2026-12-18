// 境界条件 → 多項式の応力関数（逆問題）。長方形の板 0 ≤ x ≤ L、−h ≤ y ≤ h。
// 未知数は φ の係数 c_ij（x^i y^j、2 ≤ i+j ≤ N。定数・1 次の項は応力に効かないので外す）。
// 条件はどれも係数について 1 次式なので、連立方程式を立てて解く:
//   - 適合条件 ∇⁴φ = 0（∇⁴φ の各係数 = 0）
//   - 厳密な条件: 縁の外力（垂直・せん断）が、指定した分布と縁の上のすべての点で一致（縁の座標の多項式として係数を比べる）
//   - 合力だけの条件（サンブナンの原理）: 垂直の合力・せん断の合力・縁の中点まわりのモーメントだけを合わせる
// 指定の無い縁は外力 0（自由な縁）。厳密な条件で解けないときは、縁を少ない順に「合力だけ」に緩めて解き直す。
// 次数 N は 2 から順に上げ、解ける最小の次数を使う。解が 1 つに決まらないときは、次数の高い項ほど重く数えた最小ノルムの解を選ぶ。
import * as P from './poly-model.js';

export const N_MAX = 9;
export const EDGE_KEYS = ['t', 'b', 'l', 'r']; // 上・下・左・右
export const EDGE_NAME = { t: '上の縁', b: '下の縁', l: '左の縁', r: '右の縁' };
export const SHAPES = ['0', 'u', 'ti', 'td', 'p', 'lin', 'c'];
const TOL = 1e-9;

// 縁の幾何。v = 縁に沿った座標の変数名、[t0, t1] = その範囲、fix = 縁の上で一定の座標
export function edgeGeom(e, L, h) {
  if (e === 't') return { v: 'x', t0: 0, t1: L, fixVar: 'y', fix: h };
  if (e === 'b') return { v: 'x', t0: 0, t1: L, fixVar: 'y', fix: -h };
  if (e === 'l') return { v: 'y', t0: -h, t1: h, fixVar: 'x', fix: 0 };
  return { v: 'y', t0: -h, t1: h, fixVar: 'x', fix: L };
}

// 縁の外力を、縁に垂直な成分 fn（引張が正）と、縁に沿った成分 ft（上下の縁は +x 向き、左右の縁は +y 向きが正）に分ける。
// 外向きの法線 n で F = σ·n なので
//   上 (n = +y): fn = σyy, ft = Fx = σxy      下 (n = −y): fn = σyy, ft = Fx = −σxy
//   右 (n = +x): fn = σxx, ft = Fy = σxy      左 (n = −x): fn = σxx, ft = Fy = −σxy
export function edgeStressPolys(a, e) {
  const fn = e === 't' || e === 'b' ? a.syy : a.sxx;
  const ft = e === 't' || e === 'r' ? a.sxy : P.scale(a.sxy, -1);
  return { fn, ft };
}

// 多項式 p(x, y) を縁の上に制限して、縁の座標の 1 変数多項式（係数の配列、添字 = 次数）にする
function restrict(p, g) {
  const out = [];
  for (const [k, c] of p) {
    const [i, j] = k.split(',').map(Number);
    const pw = g.v === 'x' ? i : j, fixPw = g.v === 'x' ? j : i;
    out[pw] = (out[pw] || 0) + c * g.fix ** fixPw;
  }
  for (let k = 0; k < out.length; k++) out[k] = out[k] || 0;
  return out;
}
// ∫_{t0}^{t1} f dt と ∫ f (t − tc) dt（tc = 縁の中点）
function moments(arr, g) {
  const tc = (g.t0 + g.t1) / 2;
  let F = 0, M = 0;
  arr.forEach((c, k) => {
    if (!c) return;
    F += c * (g.t1 ** (k + 1) - g.t0 ** (k + 1)) / (k + 1);
    M += c * ((g.t1 ** (k + 2) - g.t0 ** (k + 2)) / (k + 2) - tc * (g.t1 ** (k + 1) - g.t0 ** (k + 1)) / (k + 1));
  });
  return [F, M];
}

// 分布の形 → 縁の座標の多項式（係数の配列）。q は最大値（集中は合力 P）
//  u: 一様 q   ti: 三角形（t1 側で q、t0 側で 0）   td: 三角形（t0 側で q）
//  p: 放物線（中点で q、両端で 0）   lin: 直線（中点で 0、t1 側で +q、t0 側で −q。曲げ）
export function shapePoly(shape, q, g) {
  const { t0, t1 } = g, w = t1 - t0, tc = (t0 + t1) / 2;
  if (shape === 'u') return [q];
  if (shape === 'ti') return [-q * t0 / w, q / w];
  if (shape === 'td') return [q * t1 / w, -q / w];
  if (shape === 'p') return [-4 * q * t0 * t1 / w ** 2, 4 * q * (t0 + t1) / w ** 2, -4 * q / w ** 2];
  if (shape === 'lin') return [-2 * q * tc / w, 2 * q / w];
  return [0];
}
export const evalArr = (arr, t) => arr.reduce((s, c, k) => s + c * t ** k, 0);

// 指定した分布の合力とモーメント（集中は中点に P）
function targetMoments(spec, g) {
  if (spec.shape === 'c') return [spec.q, 0];
  if (spec.shape === '0') return [0, 0];
  return moments(shapePoly(spec.shape, spec.q, g), g);
}

// 単項式 x^i y^j の応力（キャッシュ）
const basisCache = new Map();
function basisAnalysis(i, j) {
  const k = `${i},${j}`;
  if (!basisCache.has(k)) basisCache.set(k, P.analyze(new Map([[k, 1]])));
  return basisCache.get(k);
}
function basisList(N) {
  const B = [];
  for (let d = 2; d <= N; d++) for (let i = d; i >= 0; i--) B.push([i, d - i]);
  return B;
}

// ---------------------------------------------------------------- 線形代数
// 行の簡約化（部分ピボット）。返り値: { piv: ピボットの列, R: 簡約化した拡大行列, rank, consistent }
function rref(A, b) {
  const m = A.length, n = A[0].length;
  const R = A.map((row, r) => [...row, b[r]]);
  // 行を最大値で正規化（尺度の違う条件を混ぜるため）
  for (const row of R) {
    const s = Math.max(...row.slice(0, n).map(Math.abs));
    if (s > 0) for (let k = 0; k <= n; k++) row[k] /= s;
    else if (Math.abs(row[n]) > 0) { /* 0 = 非0：矛盾。そのまま残す */ }
  }
  const piv = [];
  let r = 0;
  for (let c = 0; c < n && r < m; c++) {
    let best = r;
    for (let k = r + 1; k < m; k++) if (Math.abs(R[k][c]) > Math.abs(R[best][c])) best = k;
    if (Math.abs(R[best][c]) < TOL) continue;
    [R[r], R[best]] = [R[best], R[r]];
    const pv = R[r][c];
    for (let k = c; k <= n; k++) R[r][k] /= pv;
    for (let k = 0; k < m; k++) {
      if (k === r) continue;
      const f = R[k][c];
      if (f) for (let l = c; l <= n; l++) R[k][l] -= f * R[r][l];
    }
    piv.push(c); r++;
  }
  let consistent = true;
  for (let k = r; k < m; k++) if (Math.abs(R[k][n]) > 1e-7) consistent = false;
  return { piv, R, rank: r, consistent };
}

// A x = b の解のうち ‖x‖ 最小のもの（解ければ）。nullity も返す
function minNormSolve(A, b) {
  const n = A[0].length;
  const { piv, R, rank, consistent } = rref(A, b);
  if (!consistent) return null;
  const free = [];
  for (let c = 0; c < n; c++) if (!piv.includes(c)) free.push(c);
  const xp = new Array(n).fill(0);
  piv.forEach((c, r) => { xp[c] = R[r][n]; });
  if (!free.length) return { x: xp, nullity: 0 };
  // 零空間の基底 Z（列ごと）
  const Z = free.map((f) => {
    const z = new Array(n).fill(0);
    z[f] = 1;
    piv.forEach((c, r) => { z[c] = -R[r][f]; });
    return z;
  });
  // x = xp − Z (ZᵀZ)⁻¹ Zᵀ xp
  const k = Z.length;
  const G = Z.map((zi) => Z.map((zj) => zi.reduce((s, v, t) => s + v * zj[t], 0)));
  const rhs = Z.map((zi) => zi.reduce((s, v, t) => s + v * xp[t], 0));
  const sol = solveSquare(G, rhs);
  const x = xp.slice();
  for (let i = 0; i < k; i++) for (let t = 0; t < n; t++) x[t] -= sol[i] * Z[i][t];
  return { x, nullity: k, rank };
}
function solveSquare(G, b) {
  const n = G.length, M = G.map((r, i) => [...r, b[i]]);
  for (let c = 0; c < n; c++) {
    let best = c;
    for (let k = c + 1; k < n; k++) if (Math.abs(M[k][c]) > Math.abs(M[best][c])) best = k;
    [M[c], M[best]] = [M[best], M[c]];
    const pv = M[c][c] || 1e-300;
    for (let k = c; k <= n; k++) M[c][k] /= pv;
    for (let r = 0; r < n; r++) if (r !== c) { const f = M[r][c]; if (f) for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k]; }
  }
  return M.map((r) => r[n]);
}

// ---------------------------------------------------------------- 問題を解く
// prob = { L, h, edges: { t|b|l|r: { kind: 'f'(荷重・自由) | 'c'(固定) | 's'(単純支持), n: {shape, q}, t: {shape, q} } } }
// 縁の条件の種類: 'strong'（各点）・'weak'（合力だけ）・'fixed'（条件なし＝反力）・'simple'（垂直の合力 0・モーメント 0、せん断の合力は反力）
export function edgeMode(prob, e, relaxed) {
  const ed = prob.edges[e];
  if (ed.kind === 'c') return 'fixed';
  if (ed.kind === 's') return 'simple';
  if (ed.n.shape === 'c' || ed.t.shape === 'c') return 'weak';
  return relaxed.has(e) ? 'weak' : 'strong';
}

function buildSystem(prob, N, relaxed) {
  const B = basisList(N);
  const rows = [], rhs = [], tags = [];
  // 適合条件
  const bihRows = new Map();
  B.forEach(([i, j], col) => {
    for (const [k, c] of basisAnalysis(i, j).bih) {
      if (!bihRows.has(k)) bihRows.set(k, new Array(B.length).fill(0));
      bihRows.get(k)[col] += c;
    }
  });
  for (const r of bihRows.values()) { rows.push(r); rhs.push(0); tags.push('bih'); }
  for (const e of EDGE_KEYS) {
    const mode = edgeMode(prob, e, relaxed);
    if (mode === 'fixed') continue;
    const g = edgeGeom(e, prob.L, prob.h), ed = prob.edges[e];
    const per = B.map(([i, j]) => {
      const { fn, ft } = edgeStressPolys(basisAnalysis(i, j), e);
      return { fn: restrict(fn, g), ft: restrict(ft, g) };
    });
    for (const comp of ['fn', 'ft']) {
      const spec = comp === 'fn' ? ed.n : ed.t;
      if (mode === 'strong') {
        const target = shapePoly(spec.shape, spec.q, g);
        const deg = Math.max(N, target.length);
        for (let k = 0; k < deg; k++) {
          rows.push(per.map((p) => p[comp][k] || 0)); rhs.push(target[k] || 0); tags.push(`${e}:${comp}:${k}`);
        }
      } else {
        const ms = per.map((p) => moments(p[comp], g));
        if (mode === 'simple') {
          if (comp === 'ft') continue; // せん断の合力は支点の反力
          rows.push(ms.map((m) => m[0])); rhs.push(0); tags.push(`${e}:${comp}:F`);
          rows.push(ms.map((m) => m[1])); rhs.push(0); tags.push(`${e}:${comp}:M`);
          continue;
        }
        const [F, M] = targetMoments(spec, g);
        rows.push(ms.map((m) => m[0])); rhs.push(F); tags.push(`${e}:${comp}:F`);
        if (comp === 'fn') { rows.push(ms.map((m) => m[1])); rhs.push(M); tags.push(`${e}:${comp}:M`); }
      }
    }
  }
  return { B, rows, rhs, tags };
}

function trySolve(prob, N, relaxed) {
  const { B, rows, rhs } = buildSystem(prob, N, relaxed);
  // 次数の高い項ほど重く数える: c = W⁻¹ y、W = diag(2^(i+j))、‖y‖ を最小に
  const w = B.map(([i, j]) => 2 ** (i + j));
  const A = rows.map((r) => r.map((v, c) => v / w[c]));
  const s = minNormSolve(A, rhs);
  if (!s) return null;
  const c = s.x.map((y, k) => y / w[k]);
  // 解き直した結果で残差を確かめる（数値の誤差で矛盾を見逃さないため）
  const scale = Math.max(1, ...rhs.map(Math.abs));
  for (let r = 0; r < rows.length; r++) {
    const v = rows[r].reduce((acc, a, k) => acc + a * c[k], 0);
    const rs = Math.max(1, ...rows[r].map(Math.abs));
    if (Math.abs(v - rhs[r]) > 1e-7 * scale * rs) return null;
  }
  const phi = new Map();
  B.forEach(([i, j], k) => { if (Math.abs(c[k]) > 1e-10) phi.set(`${i},${j}`, roundNice(c[k])); });
  return { phi: P.clean(phi), N, nullity: s.nullity };
}
// 浮動小数の誤差を落とす（分母 1〜720 のきれいな分数に近ければそれに寄せる）
function roundNice(v) {
  for (const d of [1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 20, 24, 25, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 120, 144, 240, 360, 720]) {
    const n = Math.round(v * d);
    if (Math.abs(v * d - n) < 1e-8 * Math.max(1, Math.abs(v * d))) return n / d;
  }
  return v;
}

// 緩める縁の組（少ない順。同じ数なら左右の縁＝端面を先に）
function relaxOrders(prob) {
  const cand = EDGE_KEYS.filter((e) => edgeMode(prob, e, new Set()) === 'strong');
  const subsets = [[]];
  for (const e of cand) for (const s of subsets.slice()) subsets.push([...s, e]);
  const hz = (s) => s.filter((e) => e === 't' || e === 'b').length;
  const order = { r: 0, l: 1, t: 2, b: 3 };
  return subsets.sort((a, b) => a.length - b.length || hz(a) - hz(b) || a.map((e) => order[e]).join('').localeCompare(b.map((e) => order[e]).join('')));
}

// 外から加えた荷重の合力（支点の反力は含まない）。原点まわりのモーメント（反時計回りが正）
export function appliedResultant(prob) {
  let Fx = 0, Fy = 0, Mz = 0;
  for (const e of EDGE_KEYS) {
    const ed = prob.edges[e];
    if (ed.kind !== 'f') continue;
    const g = edgeGeom(e, prob.L, prob.h), tc = (g.t0 + g.t1) / 2;
    const [Fn, Mn] = targetMoments(ed.n, g), [Ft] = targetMoments(ed.t, g);
    // 縁の外向きの法線 n と、ft の向き（上下 +x、左右 +y）
    const n = { t: [0, 1], b: [0, -1], l: [-1, 0], r: [1, 0] }[e];
    const tv = e === 't' || e === 'b' ? [1, 0] : [0, 1];
    const fx = Fn * n[0] + Ft * tv[0], fy = Fn * n[1] + Ft * tv[1];
    // 合力の作用点: 縁の中点 + 垂直成分のモーメントのぶんずらす（Mn = ∫ fn (t − tc) dt）
    const px = g.v === 'x' ? tc : g.fix, py = g.v === 'y' ? tc : g.fix;
    Fx += fx; Fy += fy;
    Mz += px * fy - py * fx;
    // 垂直成分の分布が縁に沿って偏ると、そのモーメント（∫ fn (t − tc) dt）が加わる
    // 縁に沿う向き tv の位置 t で、法線方向 n の力 → モーメント = (tv × n)·Mn
    Mz += (tv[0] * n[1] - tv[1] * n[0]) * Mn;
  }
  return { Fx, Fy, Mz };
}

export function solve(prob) {
  const supports = EDGE_KEYS.filter((e) => prob.edges[e].kind !== 'f');
  const R = appliedResultant(prob);
  const big = Math.max(1e-12, ...EDGE_KEYS.map((e) => Math.abs(prob.edges[e].n.q) + Math.abs(prob.edges[e].t.q)));
  const unbalanced = Math.hypot(R.Fx, R.Fy, R.Mz / Math.max(prob.L, prob.h)) > 1e-9 * big;
  for (const subset of relaxOrders(prob)) {
    const relaxed = new Set(subset);
    for (let N = 2; N <= N_MAX; N++) {
      const r = trySolve(prob, N, relaxed);
      if (r) return { ok: true, ...r, relaxed: subset, modes: Object.fromEntries(EDGE_KEYS.map((e) => [e, edgeMode(prob, e, relaxed)])) };
    }
  }
  return { ok: false, unbalanced: unbalanced && !supports.length, R, supports };
}

// 解の、縁の外力の合力（垂直 Fn・せん断 Ft）と縁の中点まわりのモーメント Mn（= ∫ fn (t − tc) dt）
export function edgeResultants(a, e, L, h) {
  const g = edgeGeom(e, L, h), { fn, ft } = edgeStressPolys(a, e);
  const [Fn, Mn] = moments(restrict(fn, g), g), [Ft] = moments(restrict(ft, g), g);
  return { Fn, Mn, Ft };
}
// 縁の上の 1 変数多項式（係数の配列）→ poly-model の Map（TeX にするため）
export function arrToPoly(arr, v) {
  const p = new Map();
  arr.forEach((c, k) => { if (Math.abs(c) > 1e-12) p.set(v === 'x' ? `${k},0` : `0,${k}`, c); });
  return p;
}
export const restrictToEdge = (p, e, L, h) => restrict(p, edgeGeom(e, L, h));
