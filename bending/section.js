// 曲げ応力 — 断面の形・断面の性質（図心・断面二次モーメント・断面係数）と、断面の応力分布の図
//
// 座標は Grading の材料力学Ⅰ 後期9〜11週（week10.py・week11.py）と同じ:
//   z 軸は右向き、y 軸は下向き、原点は図心 G。寸法は mm。
//   曲げ応力 σ = M y / I_z（引張が正）。M > 0（下側が引張）なら y > 0（G より下）が引張。
//   断面係数は最下面 Z1 = I_z / y1、最上面 Z2 = −I_z / y2（σ = M/Z で符号まで決まるよう Z2 は負）。
//   y1・y2 は G から最下面・最上面までの距離（正）。
//
// 形は「計算用の部品」（重ならない長方形・多角形・円・半円。穴は符号 −1）と「描画用の輪郭」を別に持つ。
// I形の「外形の長方形 − 左右の空き」のように、授業の式の分け方と実際の形の分け方が違うものがあるため
// （計算は部品から数値で、式は shape.iLines() が授業の分け方で書く。値が一致することは確かめてある）。

import { LabelLayer, svgPoint } from '../sfd-bmd/figure.js';

const PI = Math.PI;
const INK = '#1d2932';
const MUTED = '#8a959b';
const PAPER = '#fffdf7';
export const T_COLOR = '#bd442c'; // 引張
export const C_COLOR = '#245b8d'; // 圧縮
const PROBE = '#000000'; // 調べる点 y

// ---------------------------------------------------------------- 数の書き方

/** 途中の数値。5 桁以上は 1.667×10^{6} のように有効数字 4 桁（week11.py の _n と同じ）。それ未満は有効数字 4 桁まで */
export function num(v) {
  if (!isFinite(v)) return '—';
  const a = Math.abs(v);
  if (a < 1e-12) return '0';
  if (a >= 1e4) {
    let e = Math.floor(Math.log10(a));
    let m = (v / 10 ** e).toFixed(3);
    if (Math.abs(+m) >= 10) { e += 1; m = (v / 10 ** e).toFixed(3); }
    return `${m}\\times10^{${e}}`;
  }
  const d = Math.max(0, 3 - Math.floor(Math.log10(a)));
  return String(Number(v.toFixed(d)));
}

/** 寸法（入力値）の表記。整数ならそのまま */
const n0 = (v) => String(Number((+v).toFixed(3)));

// ---------------------------------------------------------------- 部品

const rect = (z0, y0, z1, y1, s = 1) => ({ k: 'poly', pts: [[z0, y0], [z1, y0], [z1, y1], [z0, y1]], s });
const poly = (pts, s = 1) => ({ k: 'poly', pts, s });
const circ = (z, y, R, s = 1) => ({ k: 'circ', z, y, R, s });
/** 半円。弦（直径）が y の高さにあり、膨らみは下（+y）へ */
const semi = (z, y, R, s = 1) => ({ k: 'semi', z, y, R, s });

/** 部品 1 つの A・∫y dA・∫y² dA（原点の z 軸まわり）と y の範囲 */
function partProps(p) {
  if (p.k === 'poly') {
    let A = 0, S = 0, I = 0;
    const n = p.pts.length;
    for (let i = 0; i < n; i++) {
      const [z0, y0] = p.pts[i], [z1, y1] = p.pts[(i + 1) % n];
      const c = z0 * y1 - z1 * y0;
      A += c / 2;
      S += ((y0 + y1) * c) / 6;
      I += ((y0 * y0 + y0 * y1 + y1 * y1) * c) / 12;
    }
    const sg = A < 0 ? -1 : 1; // 向き（時計まわり・反時計まわり）によらない
    const ys = p.pts.map((q) => q[1]), zs = p.pts.map((q) => q[0]);
    return { A: sg * A, S: sg * S, I: sg * I, ymin: Math.min(...ys), ymax: Math.max(...ys), zmin: Math.min(...zs), zmax: Math.max(...zs) };
  }
  if (p.k === 'circ') {
    const A = PI * p.R ** 2;
    return { A, S: A * p.y, I: (PI * p.R ** 4) / 4 + A * p.y ** 2, ymin: p.y - p.R, ymax: p.y + p.R, zmin: p.z - p.R, zmax: p.z + p.R };
  }
  // 半円: 直径まわり π R⁴/8、図心は直径から 4R/(3π)
  const A = (PI * p.R ** 2) / 2;
  const Su = A * (4 * p.R) / (3 * PI);
  return { A, S: A * p.y + Su, I: (PI * p.R ** 4) / 8 + 2 * p.y * Su + A * p.y ** 2, ymin: p.y, ymax: p.y + p.R, zmin: p.z - p.R, zmax: p.z + p.R };
}

/**
 * 断面の性質。部品の座標系での図心 yG と、図心まわりの I_z、G から上下の面までの距離 y1（下）・y2（上）。
 * 返り値の yG・zG は部品の座標系での図心（描くときに G を原点へ移す）。
 */
export function sectionProps(parts) {
  let A = 0, S = 0, I0 = 0, Sz = 0;
  let ymin = Infinity, ymax = -Infinity, zmin = Infinity, zmax = -Infinity;
  for (const p of parts) {
    const q = partProps(p);
    A += p.s * q.A; S += p.s * q.S; I0 += p.s * q.I;
    if (p.s > 0) {
      ymin = Math.min(ymin, q.ymin); ymax = Math.max(ymax, q.ymax);
      zmin = Math.min(zmin, q.zmin); zmax = Math.max(zmax, q.zmax);
    }
  }
  const yG = S / A;
  const I = I0 - A * yG * yG;
  const y1 = ymax - yG, y2 = yG - ymin;
  return { A, yG, I, y1, y2, Z1: I / y1, Z2: -I / y2, ymin, ymax, zmin, zmax, zG: 0 };
}

// ---------------------------------------------------------------- 形
//
// params: [キー, 記号の TeX, 説明, 既定値]。check(p) は寸法がおかしいときの説明（よければ ''）。
// parts(p) … 計算用の部品、outline(p) … 描画用の輪郭（{poly}・{circ}・{semi} の並び。evenodd で塗る）、
// iLines(p, P) … I_z の求め方（授業の分け方）の TeX の行。P は sectionProps の結果。
// yTex … [y1, y2] の文字式（書けない形は null）。note … 補足（なくてよい）。

const F12 = (b, h) => `\\frac{${b}\\times${h}^3}{12}`;

export const SHAPES = {
  rect: {
    label: '長方形',
    params: [['B', 'B', '幅', 40], ['H', 'H', '高さ', 60]],
    check: () => '',
    parts: ({ B, H }) => [rect(-B / 2, -H / 2, B / 2, H / 2)],
    outline: ({ B, H }) => [{ poly: rect(-B / 2, -H / 2, B / 2, H / 2).pts }],
    iLines: ({ B, H }, P) => [`I_z=\\frac{BH^3}{12}=${F12(n0(B), n0(H))}=${num(P.I)}`],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
    zNote: 'Z_1=-Z_2=\\frac{BH^2}{6}',
  },
  triu: {
    label: '三角形（頂点が上）',
    params: [['B', 'B', '底辺', 60], ['H', 'H', '高さ', 90]],
    check: () => '',
    parts: ({ B, H }) => [poly([[0, 0], [B / 2, H], [-B / 2, H]])],
    outline: ({ B, H }) => [{ poly: [[0, 0], [B / 2, H], [-B / 2, H]] }],
    iLines: ({ B, H }, P) => [`I_z=\\frac{BH^3}{36}=\\frac{${n0(B)}\\times${n0(H)}^3}{36}=${num(P.I)}`],
    yTex: ['\\frac{H}{3}', '\\frac{2H}{3}'],
    zNote: 'Z_1=\\frac{BH^2}{12},\\ Z_2=-\\frac{BH^2}{24}',
  },
  trid: {
    label: '三角形（頂点が下）',
    params: [['B', 'B', '底辺', 60], ['H', 'H', '高さ', 90]],
    check: () => '',
    parts: ({ B, H }) => [poly([[-B / 2, 0], [B / 2, 0], [0, H]])],
    outline: ({ B, H }) => [{ poly: [[-B / 2, 0], [B / 2, 0], [0, H]] }],
    iLines: ({ B, H }, P) => [`I_z=\\frac{BH^3}{36}=\\frac{${n0(B)}\\times${n0(H)}^3}{36}=${num(P.I)}`],
    yTex: ['\\frac{2H}{3}', '\\frac{H}{3}'],
    zNote: 'Z_1=\\frac{BH^2}{24},\\ Z_2=-\\frac{BH^2}{12}',
  },
  dia: {
    label: 'ひし形',
    params: [['B', 'B', '横の対角線', 60], ['H', 'H', '縦の対角線', 80]],
    check: () => '',
    parts: ({ B, H }) => [poly([[0, -H / 2], [B / 2, 0], [0, H / 2], [-B / 2, 0]])],
    outline: ({ B, H }) => [{ poly: [[0, -H / 2], [B / 2, 0], [0, H / 2], [-B / 2, 0]] }],
    iLines: ({ B, H }, P) => [`I_z=\\frac{BH^3}{48}=\\frac{${n0(B)}\\times${n0(H)}^3}{48}=${num(P.I)}`],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
  },
  circ: {
    label: '円',
    params: [['d', 'd', '直径', 40]],
    check: () => '',
    parts: ({ d }) => [circ(0, 0, d / 2)],
    outline: ({ d }) => [{ circ: [0, 0, d / 2] }],
    iLines: ({ d }, P) => [`I_z=\\frac{\\pi d^4}{64}=\\frac{\\pi\\times${n0(d)}^4}{64}=${num(P.I)}`],
    yTex: ['\\frac{d}{2}', '\\frac{d}{2}'],
    zNote: 'Z_1=-Z_2=\\frac{\\pi d^3}{32}',
  },
  semi: {
    label: '半円（直径が上）',
    params: [['d', 'd', '直径', 60]],
    check: () => '',
    parts: ({ d }) => [semi(0, 0, d / 2)],
    outline: ({ d }) => [{ semi: [0, 0, d / 2] }],
    iLines: ({ d }, P) => {
      const IO = (PI * d ** 4) / 128, e = (2 * d) / (3 * PI);
      return [
        `I_{\\mathrm{O}}=\\frac{\\pi d^4}{128}=\\frac{\\pi\\times${n0(d)}^4}{128}=${num(IO)}\\quad\\text{（直径に沿った軸まわり）}`,
        `e=\\frac{4R}{3\\pi}=\\frac{2d}{3\\pi}=${num(e)},\\quad A=\\frac{\\pi d^2}{8}=${num(P.A)}`,
        `I_z=I_{\\mathrm{O}}-Ae^2=${num(IO)}-${num(P.A)}\\times${num(e)}^2=${num(P.I)}`,
      ];
    },
    yTex: ['\\frac{d}{2}-e', 'e'],
    note: '図心 G は直径から <span class="tex" data-tex="e=\\frac{4R}{3\\pi}"></span> 下。G を通る軸まわりへは平行軸の定理（後期12週）で移す（<span class="tex" data-tex="I_{\\mathrm{O}}=I_z+Ae^2"></span>）。',
  },
  box: {
    label: '中空の長方形',
    params: [['B', 'B', '外形の幅', 60], ['H', 'H', '外形の高さ', 80], ['t', 't', '厚さ', 10]],
    check: ({ B, H, t }) => (2 * t >= Math.min(B, H) ? '厚さ t は幅・高さの半分より小さくしてください' : ''),
    parts: ({ B, H, t }) => [rect(-B / 2, -H / 2, B / 2, H / 2), rect(-B / 2 + t, -H / 2 + t, B / 2 - t, H / 2 - t, -1)],
    outline: ({ B, H, t }) => [{ poly: rect(-B / 2, -H / 2, B / 2, H / 2).pts }, { poly: rect(-B / 2 + t, -H / 2 + t, B / 2 - t, H / 2 - t).pts }],
    iLines: ({ B, H, t }, P) => [
      `b=B-2t=${n0(B - 2 * t)},\\quad h=H-2t=${n0(H - 2 * t)}`,
      `I_z=\\frac{BH^3}{12}-\\frac{bh^3}{12}=${F12(n0(B), n0(H))}-${F12(n0(B - 2 * t), n0(H - 2 * t))}=${num(P.I)}`,
    ],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
  },
  ibeam: {
    label: 'I形',
    params: [['B', 'B', 'フランジの幅', 80], ['H', 'H', '全体の高さ', 100], ['t', 't', 'フランジの厚さ', 10], ['w', 'w', 'ウェブの厚さ', 8]],
    check: ({ B, H, t, w }) => (2 * t >= H ? 'フランジの厚さ t は高さの半分より小さくしてください' : w >= B ? 'ウェブの厚さ w は幅 B より小さくしてください' : ''),
    parts: ({ B, H, t, w }) => [rect(-B / 2, -H / 2, B / 2, -H / 2 + t), rect(-w / 2, -H / 2 + t, w / 2, H / 2 - t), rect(-B / 2, H / 2 - t, B / 2, H / 2)],
    outline: ({ B, H, t, w }) => [{ poly: [[-B / 2, -H / 2], [B / 2, -H / 2], [B / 2, -H / 2 + t], [w / 2, -H / 2 + t], [w / 2, H / 2 - t], [B / 2, H / 2 - t], [B / 2, H / 2], [-B / 2, H / 2], [-B / 2, H / 2 - t], [-w / 2, H / 2 - t], [-w / 2, -H / 2 + t], [-B / 2, -H / 2 + t]] }],
    iLines: ({ B, H, t, w }, P) => [
      '\\text{外形の長方形から，ウェブの左右の空き（まとめて幅}\\ B-w\\text{・高さ}\\ H-2t\\text{）を引く}',
      `I_z=\\frac{BH^3}{12}-\\frac{(B-w)(H-2t)^3}{12}=${F12(n0(B), n0(H))}-${F12(n0(B - w), n0(H - 2 * t))}=${num(P.I)}`,
    ],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
  },
  tee: {
    label: 'T形',
    params: [['B', 'B', 'フランジの幅', 80], ['H', 'H', '全体の高さ', 80], ['t', 't', 'フランジの厚さ', 10], ['w', 'w', 'ウェブの厚さ', 10]],
    check: ({ B, H, t, w }) => (t >= H ? 'フランジの厚さ t は高さ H より小さくしてください' : w >= B ? 'ウェブの厚さ w は幅 B より小さくしてください' : ''),
    parts: ({ B, H, t, w }) => [rect(-B / 2, 0, B / 2, t), rect(-w / 2, t, w / 2, H)],
    outline: ({ B, H, t, w }) => [{ poly: [[-B / 2, 0], [B / 2, 0], [B / 2, t], [w / 2, t], [w / 2, H], [-w / 2, H], [-w / 2, t], [-B / 2, t]] }],
    iLines: ({ B, H, t, w }, P) => {
      const A1 = B * t, A2 = w * (H - t), c1 = t / 2, c2 = t + (H - t) / 2;
      const d1 = P.yG - c1, d2 = c2 - P.yG;
      return [
        `y_G=\\frac{A_1\\frac{t}{2}+A_2\\left(t+\\frac{H-t}{2}\\right)}{A_1+A_2}=\\frac{${num(A1)}\\times${num(c1)}+${num(A2)}\\times${num(c2)}}{${num(A1)}+${num(A2)}}=${num(P.yG)}\\quad\\text{（上端から）}`,
        `I_z=\\frac{Bt^3}{12}+A_1\\left(y_G-\\frac{t}{2}\\right)^2+\\frac{w(H-t)^3}{12}+A_2\\left(t+\\frac{H-t}{2}-y_G\\right)^2`,
        `\\phantom{I_z}=${F12(n0(B), n0(t))}+${num(A1)}\\times${num(d1)}^2+${F12(n0(w), n0(H - t))}+${num(A2)}\\times${num(d2)}^2=${num(P.I)}`,
      ];
    },
    yTex: null,
    note: 'フランジ（<span class="tex" data-tex="A_1=Bt"></span>）とウェブ（<span class="tex" data-tex="A_2=w(H-t)"></span>）の図心が違うので、図心 G を求めてから平行軸の定理（後期12週）で足す。',
  },
  cross: {
    label: '十字形',
    params: [['B', 'B', '横の長方形の幅', 60], ['H', 'H', '縦の長方形の高さ', 80], ['t', 't', '横の長方形の高さ', 10], ['w', 'w', '縦の長方形の幅', 10]],
    check: ({ B, H, t, w }) => (w >= B ? '縦の長方形の幅 w は B より小さくしてください' : t >= H ? '横の長方形の高さ t は H より小さくしてください' : ''),
    parts: ({ B, H, t, w }) => [rect(-w / 2, -H / 2, w / 2, H / 2), rect(-B / 2, -t / 2, -w / 2, t / 2), rect(w / 2, -t / 2, B / 2, t / 2)],
    outline: ({ B, H, t, w }) => [{ poly: [[-w / 2, -H / 2], [w / 2, -H / 2], [w / 2, -t / 2], [B / 2, -t / 2], [B / 2, t / 2], [w / 2, t / 2], [w / 2, H / 2], [-w / 2, H / 2], [-w / 2, t / 2], [-B / 2, t / 2], [-B / 2, -t / 2], [-w / 2, -t / 2]] }],
    iLines: ({ B, H, t, w }, P) => [
      '\\text{縦の長方形に，左右の張り出し（まとめて幅}\\ B-w\\text{・高さ}\\ t\\text{）を足す}',
      `I_z=\\frac{wH^3}{12}+\\frac{(B-w)t^3}{12}=${F12(n0(w), n0(H))}+${F12(n0(B - w), n0(t))}=${num(P.I)}`,
    ],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
  },
  hsec: {
    label: 'H形（横向きのI形）',
    params: [['B', 'B', '全体の幅', 80], ['H', 'H', '左右の板の高さ', 80], ['t', 't', '左右の板の厚さ', 10], ['w', 'w', '中の板の厚さ', 8]],
    check: ({ B, H, t, w }) => (2 * t >= B ? '左右の板の厚さ t は幅の半分より小さくしてください' : w >= H ? '中の板の厚さ w は高さ H より小さくしてください' : ''),
    parts: ({ B, H, t, w }) => [rect(-B / 2, -H / 2, -B / 2 + t, H / 2), rect(B / 2 - t, -H / 2, B / 2, H / 2), rect(-B / 2 + t, -w / 2, B / 2 - t, w / 2)],
    outline: ({ B, H, t, w }) => [{ poly: [[-B / 2, -H / 2], [-B / 2 + t, -H / 2], [-B / 2 + t, -w / 2], [B / 2 - t, -w / 2], [B / 2 - t, -H / 2], [B / 2, -H / 2], [B / 2, H / 2], [B / 2 - t, H / 2], [B / 2 - t, w / 2], [-B / 2 + t, w / 2], [-B / 2 + t, H / 2], [-B / 2, H / 2]] }],
    iLines: ({ B, H, t, w }, P) => [
      '\\text{左右の板（まとめて幅}\\ 2t\\text{・高さ}\\ H\\text{）と，中の板（幅}\\ B-2t\\text{・高さ}\\ w\\text{）を足す}',
      `I_z=\\frac{2tH^3}{12}+\\frac{(B-2t)w^3}{12}=${F12(n0(2 * t), n0(H))}+${F12(n0(B - 2 * t), n0(w))}=${num(P.I)}`,
    ],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
  },
  pipe: {
    label: '中空円（パイプ）',
    params: [['do', 'd_o', '外径', 60], ['di', 'd_i', '内径', 40]],
    check: ({ do: D, di }) => (di >= D ? '内径 d_i は外径 d_o より小さくしてください' : ''),
    parts: ({ do: D, di }) => [circ(0, 0, D / 2), circ(0, 0, di / 2, -1)],
    outline: ({ do: D, di }) => [{ circ: [0, 0, D / 2] }, { circ: [0, 0, di / 2] }],
    iLines: ({ do: D, di }, P) => [`I_z=\\frac{\\pi d_o^4}{64}-\\frac{\\pi d_i^4}{64}=\\frac{\\pi\\times${n0(D)}^4}{64}-\\frac{\\pi\\times${n0(di)}^4}{64}=${num(P.I)}`],
    yTex: ['\\frac{d_o}{2}', '\\frac{d_o}{2}'],
  },
  hole: {
    label: '円の穴のある長方形',
    params: [['B', 'B', '幅', 40], ['H', 'H', '高さ', 80], ['d', 'd', '穴の直径', 20]],
    check: ({ B, H, d }) => (d >= Math.min(B, H) ? '穴の直径 d は幅・高さより小さくしてください' : ''),
    parts: ({ B, H, d }) => [rect(-B / 2, -H / 2, B / 2, H / 2), circ(0, 0, d / 2, -1)],
    outline: ({ B, H, d }) => [{ poly: rect(-B / 2, -H / 2, B / 2, H / 2).pts }, { circ: [0, 0, d / 2] }],
    iLines: ({ B, H, d }, P) => [`I_z=\\frac{BH^3}{12}-\\frac{\\pi d^4}{64}=${F12(n0(B), n0(H))}-\\frac{\\pi\\times${n0(d)}^4}{64}=${num(P.I)}`],
    yTex: ['\\frac{H}{2}', '\\frac{H}{2}'],
  },
};

export function defaultDims(shape) {
  return Object.fromEntries(SHAPES[shape].params.map(([k, , , v]) => [k, v]));
}

/** 形と寸法から、断面の性質と描画用の輪郭（G を原点に移したもの）。寸法がおかしければ { error } */
export function buildSection(shape, p) {
  const sh = SHAPES[shape];
  for (const [k] of sh.params) if (!(p[k] > 0)) return { error: '寸法は正の値にしてください' };
  const err = sh.check(p);
  if (err) return { error: err };
  const P = sectionProps(sh.parts(p));
  const dy = -P.yG;
  const outline = sh.outline(p).map((o) => {
    if (o.poly) return { poly: o.poly.map(([z, y]) => [z, y + dy]) };
    if (o.circ) return { circ: [o.circ[0], o.circ[1] + dy, o.circ[2]] };
    return { semi: [o.semi[0], o.semi[1] + dy, o.semi[2]] };
  });
  return { ...P, outline, top: P.ymin + dy, bottom: P.ymax + dy, shape, p };
}

// ---------------------------------------------------------------- 断面と応力分布の図

const VW = 720;          // viewBox の横幅
const SEC_CX = 215;      // 断面の中心（G）の x（左に y1・y2 の寸法と記号の場所を空ける）
const SEC_HALF = 95;     // 断面の横の最大の半幅 [px]
const SEC_H = 250;       // 断面の縦の最大 [px]
const AX_X = 492;        // 応力の軸（σ = 0）の x
const PLOT_HALF = 122;   // 応力の最大の大きさの横幅 [px]
const PAD_T = 46, PAD_B = 46;

const DEFS = `<defs><marker id="bs-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker></defs>`;

function outlinePath(outline, X, Y, k) {
  const out = [];
  for (const o of outline) {
    if (o.poly) out.push(o.poly.map(([z, y], i) => `${i ? 'L' : 'M'}${X(z)} ${Y(y)}`).join(' ') + ' z');
    else if (o.circ) {
      const [z, y, R] = o.circ, r = R * k;
      out.push(`M${X(z) - r} ${Y(y)} A${r} ${r} 0 1 0 ${X(z) + r} ${Y(y)} A${r} ${r} 0 1 0 ${X(z) - r} ${Y(y)} z`);
    } else {
      const [z, y, R] = o.semi, r = R * k;
      // 弦は上、膨らみは下（画面でも下）
      out.push(`M${X(z) - r} ${Y(y)} L${X(z) + r} ${Y(y)} A${r} ${r} 0 0 1 ${X(z) - r} ${Y(y)} z`);
    }
  }
  return out.join(' ');
}

/** 応力の色（引張は赤、圧縮は青）。a は 0..1 の濃さ */
function stressColor(sig) { return sig >= 0 ? T_COLOR : C_COLOR; }

export class SectionFigure {
  /** onProbe(y [mm], dragging) … 図の上をドラッグしたとき（y は G から下向き） */
  constructor(host, { onProbe }) {
    this.host = host;
    this.onProbe = onProbe;
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.svg.setAttribute('role', 'img');
    this.svg.setAttribute('aria-label', '断面と曲げ応力の分布の図');
    host.classList.add('fig-wrap');
    host.append(this.svg);
    this.labels = new LabelLayer(host);
    this.LO = { left: 0, right: VW, top: 0, bottom: 300 };
    this.map = null;
    let drag = null;
    const pick = (e) => {
      if (!this.map) return;
      const p = svgPoint(this.svg, e);
      this.onProbe(this.map.yOf(p.y), true);
    };
    this.svg.addEventListener('pointerdown', (e) => { drag = e.pointerId; this.svg.setPointerCapture(e.pointerId); pick(e); });
    this.svg.addEventListener('pointermove', (e) => { if (drag === e.pointerId) pick(e); });
    const end = (e) => { if (drag === e.pointerId) { drag = null; this.onProbe(null, false); } };
    this.svg.addEventListener('pointerup', end);
    this.svg.addEventListener('pointercancel', end);
    new ResizeObserver(() => this.labels.fit(this.host, this.LO)).observe(host);
  }

  /**
   * sec … buildSection() の結果、M … 断面の曲げモーメント [kN·m]、yp … 調べる点の y [mm]（G から下向き）
   * opt.ok … 反力が決まっているか（決まらなければ応力は描かない）
   */
  render(sec, M, yp, opt = {}) {
    const ok = opt.ok !== false;
    const hMM = sec.bottom - sec.top;
    const wMM = Math.max(sec.zmax - sec.zmin, 1e-9);
    const k = Math.min(SEC_H / hMM, (2 * SEC_HALF) / wMM);
    const gy = PAD_T + 10 - sec.top * k; // G の画面の y
    const X = (z) => SEC_CX + z * k;
    const Y = (y) => gy + y * k;
    const yTop = Y(sec.top), yBot = Y(sec.bottom);
    const bottom = yBot + PAD_B;
    this.LO = { left: 0, right: VW, top: 0, bottom };
    const LO = this.LO;
    this.svg.setAttribute('viewBox', `0 0 ${VW} ${bottom}`);
    this.labels.fit(this.host, LO);
    // 画面の y → 断面の y（吸着: 上下の面・中立軸に 9px 以内、それ以外は 0.5 mm 刻み）
    this.map = {
      yOf: (sy) => {
        let y = (sy - gy) / k;
        y = Math.min(sec.bottom, Math.max(sec.top, y));
        for (const c of [sec.top, 0, sec.bottom]) if (Math.abs(y - c) * k < 9) return c;
        return Math.round(y * 2) / 2;
      },
    };

    const Mnmm = M * 1e6;
    const sig = (y) => (Mnmm * y) / sec.I; // MPa
    const sTop = sig(sec.top), sBot = sig(sec.bottom);
    // 目盛り・色の基準: 梁全体の |σ| の最大（opt.sRef）。x を動かすと分布と色の濃さが伸び縮みする
    const sLoc = Math.max(Math.abs(sTop), Math.abs(sBot));
    const global = opt.sRef > 1e-12;
    const sMax = Math.max(global ? opt.sRef : sLoc, sLoc, 1e-12);
    const ks = PLOT_HALF / sMax;
    const SX = (s) => AX_X + s * ks;
    const s = [DEFS];
    const labels = [];
    const zero = Math.abs(M) < 1e-9 || !ok;

    // ---- 断面（応力の色のグラデーション。中立軸で白）
    const f0 = Math.min(1, Math.max(0, (0 - sec.top) / hMM));
    const op = (v) => (zero ? 0 : 0.85 * Math.abs(v) / sMax);
    s.push(`<defs><linearGradient id="bs-grad" gradientUnits="userSpaceOnUse" x1="0" y1="${yTop}" x2="0" y2="${yBot}">`
      + `<stop offset="0" stop-color="${stressColor(sTop)}" stop-opacity="${op(sTop)}"/>`
      + `<stop offset="${f0}" stop-color="#ffffff" stop-opacity="0"/>`
      + `<stop offset="1" stop-color="${stressColor(sBot)}" stop-opacity="${op(sBot)}"/>`
      + '</linearGradient></defs>');
    const d = outlinePath(sec.outline, X, Y, k);
    s.push(`<path d="${d}" fill="${PAPER}" fill-rule="evenodd"/>`);
    s.push(`<path d="${d}" fill="url(#bs-grad)" fill-rule="evenodd" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`);

    // ---- 軸: z（中立軸）と y（下向き）
    const zL = X(sec.zmin) - 22, zR = X(sec.zmax) + 30;
    s.push(`<line x1="${zL}" y1="${gy}" x2="${zR}" y2="${gy}" stroke="${INK}" stroke-width="1.2" marker-end="url(#bs-head)"/>`);
    labels.push({ key: 'z', tex: 'z', x: zR + 10, y: gy - 12, small: true });
    s.push(`<line x1="${SEC_CX}" y1="${yTop - 22}" x2="${SEC_CX}" y2="${yBot + 30}" stroke="${INK}" stroke-width="1.2" marker-end="url(#bs-head)"/>`);
    labels.push({ key: 'y', tex: 'y', x: SEC_CX + 14, y: yBot + 30, small: true });
    s.push(`<circle cx="${SEC_CX}" cy="${gy}" r="3.6" fill="${INK}"/>`);
    labels.push({ key: 'G', tex: '\\mathrm{G}', x: SEC_CX - 14, y: gy - 13, small: true });
    // 中立軸を応力の図まで延ばす
    s.push(`<line x1="${zR + 22}" y1="${gy}" x2="${AX_X + PLOT_HALF + 20}" y2="${gy}" stroke="${MUTED}" stroke-width="0.9" stroke-dasharray="5 4"/>`);

    // ---- y1・y2（断面の左に、G から上下の面まで）
    const dx = X(sec.zmin) - 26;
    for (const [ya, yb, nm, val] of [[gy, yBot, 'y_1', sec.y1], [gy, yTop, 'y_2', sec.y2]]) {
      if (Math.abs(yb - ya) < 6) continue;
      s.push(`<line x1="${dx}" y1="${ya}" x2="${dx}" y2="${yb}" stroke="${INK}" stroke-width="0.9" marker-end="url(#bs-head)"/>`);
      labels.push({ key: nm, tex: `${nm}${opt.showValues ? `=${num(val)}` : ''}`, x: dx - 6, y: (ya + yb) / 2, small: true, anchor: 'r' });
    }
    for (const yy of [yTop, yBot]) s.push(`<line x1="${dx - 6}" y1="${yy}" x2="${X(sec.zmin) - 2}" y2="${yy}" stroke="${MUTED}" stroke-width="0.7"/>`);
    s.push(`<line x1="${dx - 6}" y1="${gy}" x2="${SEC_CX}" y2="${gy}" stroke="${MUTED}" stroke-width="0.7"/>`);

    // ---- 応力分布（σ = M y / I_z。右が引張）
    s.push(`<line x1="${AX_X}" y1="${yTop - 18}" x2="${AX_X}" y2="${yBot + 18}" stroke="${INK}" stroke-width="1.2"/>`);
    for (const yy of [yTop, yBot]) s.push(`<line x1="${AX_X - PLOT_HALF - 6}" y1="${yy}" x2="${AX_X + PLOT_HALF + 6}" y2="${yy}" stroke="${MUTED}" stroke-width="0.6" stroke-dasharray="2 4"/>`);
    labels.push({ key: 'ax', tex: '\\sigma\\ [\\mathrm{MPa}]', x: global ? AX_X - 8 : AX_X, y: yTop - 30, small: true, anchor: global ? 'r' : undefined });
    labels.push({ key: 'tens', tex: '\\text{引張}\\ +', x: AX_X + PLOT_HALF - 4, y: yBot + 30, small: true, color: T_COLOR, anchor: 'r' });
    labels.push({ key: 'comp', tex: '-\\ \\text{圧縮}', x: AX_X - PLOT_HALF + 4, y: yBot + 30, small: true, color: C_COLOR, anchor: 'l' });
    if (global) {
      // 梁全体の最大の目盛り（この幅が 1）
      for (const sx of [AX_X - PLOT_HALF, AX_X + PLOT_HALF]) {
        s.push(`<line x1="${sx}" y1="${yTop - 18}" x2="${sx}" y2="${yBot + 18}" stroke="${MUTED}" stroke-width="0.8" stroke-dasharray="3 3"/>`);
      }
      labels.push({ key: 'ref', tex: `|\\sigma|_{\\max}=${num(sMax)}`, x: AX_X + PLOT_HALF, y: yTop - 30, small: true, color: MUTED, anchor: 'r' });
    }
    if (!zero) {
      // 上下の三角形（中立軸で 0）。塗りと、横向きの矢印の列
      for (const [ya, sv] of [[sec.top, sTop], [sec.bottom, sBot]]) {
        const c = stressColor(sv);
        s.push(`<path d="M${AX_X} ${gy} L${SX(sv)} ${Y(ya)} L${AX_X} ${Y(ya)} z" fill="${c}" fill-opacity="0.16" stroke="none"/>`);
      }
      const step = 13;
      const nTop = Math.floor((gy - yTop) / step), nBot = Math.floor((yBot - gy) / step);
      for (let i = 1; i <= nTop + nBot; i++) {
        const yy = i <= nTop ? gy - i * step : gy + (i - nTop) * step;
        const v = sig((yy - gy) / k);
        if (Math.abs(SX(v) - AX_X) < 5) continue;
        s.push(`<line x1="${AX_X}" y1="${yy}" x2="${SX(v)}" y2="${yy}" stroke="${stressColor(v)}" stroke-width="1" opacity="0.65" marker-end="url(#bs-head)"/>`);
      }
      s.push(`<line x1="${SX(sTop)}" y1="${yTop}" x2="${SX(sBot)}" y2="${yBot}" stroke="${INK}" stroke-width="2"/>`);
      for (const [yy, v, key, name] of [[yTop, sTop, 'stop', '\\sigma_{\\mathrm{top}}'], [yBot, sBot, 'sbot', '\\sigma_{\\mathrm{bottom}}']]) {
        s.push(`<circle cx="${SX(v)}" cy="${yy}" r="3.4" fill="${stressColor(v)}"/>`);
        labels.push({
          key, tex: `${name}=${num(v)}`, color: stressColor(v), small: true,
          x: SX(v) + (v >= 0 ? 8 : -8), y: yy + (yy === yTop ? -12 : 12), anchor: v >= 0 ? 'l' : 'r',
        });
      }
    } else {
      s.push(`<line x1="${AX_X}" y1="${yTop}" x2="${AX_X}" y2="${yBot}" stroke="${INK}" stroke-width="2"/>`);
    }

    // ---- 調べる点 y（断面と応力の図をまたぐ横線）
    const py = Y(yp);
    const vp = zero ? 0 : sig(yp);
    s.push(`<line x1="${X(sec.zmin) - 8}" y1="${py}" x2="${AX_X + PLOT_HALF + 12}" y2="${py}" stroke="${PROBE}" stroke-width="2"/>`);
    s.push(`<line x1="${SEC_CX}" y1="${gy}" x2="${SEC_CX}" y2="${py}" stroke="${PROBE}" stroke-width="2.4" ${Math.abs(py - gy) > 10 ? 'marker-end="url(#bs-head)"' : ''}/>`);
    s.push(`<circle cx="${X(sec.zmin) - 8}" cy="${py}" r="6" fill="${PAPER}" stroke="${PROBE}" stroke-width="2.2"/>`);
    s.push(`<circle cx="${SX(vp)}" cy="${py}" r="5.5" fill="${PAPER}" stroke="${PROBE}" stroke-width="2.4"/>`);
    // 値のラベルは、上下の面のラベルと重ならないよう、中立軸に近いときは右の外へ
    labels.push({ key: 'yp', tex: `y=${num(yp)}\\,\\mathrm{mm}`, x: X(sec.zmax) + 8, y: py + (yp >= 0 ? -11 : 11), small: true, color: PROBE, anchor: 'l' });
    // 上下の面ちょうどのときは σ_top・σ_bottom のラベルが同じ値を示すので出さない
    if (zero || Math.min(Math.abs(py - yTop), Math.abs(py - yBot)) > 16) {
      labels.push({ key: 'sp', tex: `\\sigma=${num(vp)}`, x: AX_X + PLOT_HALF + 18, y: py, color: PROBE, anchor: 'l' });
    }

    // 掴み代（図全体）
    s.push(`<rect x="0" y="${yTop - 12}" width="${VW}" height="${yBot - yTop + 24}" fill="transparent" style="cursor: ns-resize"/>`);
    this.svg.innerHTML = s.join('');
    this.labels.set(labels, LO);
  }
}
