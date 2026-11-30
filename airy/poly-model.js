// 多項式の応力関数 φ(x, y) の計算（弾性力学テキスト 3.3・3.4）。
// 多項式は Map（キー "i,j" ＝ x^i y^j、値＝係数）で持つ。係数は数値（α などの記号は 1 などの数を入れて試す）。

const key = (i, j) => `${i},${j}`;
const unkey = (k) => k.split(',').map(Number);
const EPS = 1e-12;

export function clean(p) {
  const q = new Map();
  for (const [k, c] of p) if (Math.abs(c) > EPS) q.set(k, c);
  return q;
}
export function addTerm(p, i, j, c) {
  const k = key(i, j);
  p.set(k, (p.get(k) || 0) + c);
  return p;
}

// 文字列 → 多項式。例 "x^2 y^3 - 0.2y^5"、"3x^2*y - 1/5 y^5"、"x2y3"（^ は省略可）
export function parse(src) {
  let s = String(src).replace(/[−–]/g, '-').replace(/[·×*]/g, '').replace(/\s+/g, '').replace(/²/g, '^2').replace(/³/g, '^3');
  if (!s) throw new Error('式が空です');
  if (s[0] !== '+' && s[0] !== '-') s = '+' + s;
  const p = new Map();
  const termRe = /([+-])([^+-]+)/g;
  let m, used = 0;
  while ((m = termRe.exec(s))) {
    used += m[0].length;
    const sign = m[1] === '-' ? -1 : 1;
    let t = m[2];
    let coef = 1;
    const cm = /^(\d*\.?\d+)(?:\/(\d*\.?\d+))?/.exec(t);
    if (cm) { coef = +cm[1] / (cm[2] ? +cm[2] : 1); t = t.slice(cm[0].length); }
    let i = 0, j = 0;
    const fRe = /^([xy])(?:\^?(\d+))?/;
    while (t.length) {
      const f = fRe.exec(t);
      if (!f) throw new Error(`読めない部分があります: 「${t}」`);
      const n = f[2] ? +f[2] : 1;
      if (f[1] === 'x') i += n; else j += n;
      t = t.slice(f[0].length);
    }
    addTerm(p, i, j, sign * coef);
  }
  if (used !== s.length) throw new Error('式を読めませんでした');
  return clean(p);
}

export function diff(p, v, n = 1) {
  let q = p;
  for (let r = 0; r < n; r++) {
    const o = new Map();
    for (const [k, c] of q) {
      const [i, j] = unkey(k);
      if (v === 'x' && i > 0) addTerm(o, i - 1, j, c * i);
      if (v === 'y' && j > 0) addTerm(o, i, j - 1, c * j);
    }
    q = o;
  }
  return clean(q);
}
export function scale(p, s) {
  const o = new Map();
  for (const [k, c] of p) o.set(k, c * s);
  return clean(o);
}
export function add(...ps) {
  const o = new Map();
  for (const p of ps) for (const [k, c] of p) o.set(k, (o.get(k) || 0) + c);
  return clean(o);
}
export function evalAt(p, x, y) {
  let s = 0;
  for (const [k, c] of p) { const [i, j] = unkey(k); s += c * x ** i * y ** j; }
  return s;
}
export const isZero = (p) => p.size === 0;

// 応力（式3.18）と適合条件の左辺（式3.19b）。各項も返す（解説に使う）
export function analyze(phi) {
  const sxx = diff(phi, 'y', 2);
  const syy = diff(phi, 'x', 2);
  const sxy = scale(diff(diff(phi, 'x'), 'y'), -1);
  const t1 = diff(phi, 'x', 4);
  const t2 = scale(diff(diff(phi, 'x', 2), 'y', 2), 2);
  const t3 = diff(phi, 'y', 4);
  const bih = add(t1, t2, t3);
  return { sxx, syy, sxy, t1, t2, t3, bih, ok: isZero(bih) };
}

// 係数の表示（整数はそのまま、それ以外は分母 2〜12 の分数か小数）
export function coefTex(c) {
  const a = Math.abs(c);
  if (Math.abs(a - Math.round(a)) < 1e-9) return String(Math.round(a));
  for (let d = 2; d <= 12; d++) {
    const n = a * d;
    if (Math.abs(n - Math.round(n)) < 1e-9) return `\\frac{${Math.round(n)}}{${d}}`;
  }
  return String(+a.toPrecision(4));
}
export function toTex(p) {
  if (isZero(p)) return '0';
  const ks = [...p.keys()].map(unkey).sort((a, b) => (b[0] + b[1]) - (a[0] + a[1]) || b[0] - a[0]);
  let s = '';
  ks.forEach(([i, j], idx) => {
    const c = p.get(key(i, j));
    const mono = (i ? (i === 1 ? 'x' : `x^{${i}}`) : '') + (j ? (j === 1 ? 'y' : `y^{${j}}`) : '');
    const ct = coefTex(c);
    const body = mono ? (ct === '1' ? mono : ct + mono) : ct;
    s += (c < 0 ? (idx ? ' - ' : '-') : (idx ? ' + ' : '')) + body;
  });
  return s;
}
// 入力欄に戻すときの文字列（^ 付き）
export function toText(p) {
  if (isZero(p)) return '0';
  const ks = [...p.keys()].map(unkey).sort((a, b) => (b[0] + b[1]) - (a[0] + a[1]) || b[0] - a[0]);
  return ks.map(([i, j], idx) => {
    const c = p.get(key(i, j)), a = Math.abs(c);
    const mono = (i ? (i === 1 ? 'x' : `x^${i}`) : '') + (j ? (j === 1 ? 'y' : `y^${j}`) : '');
    const ct = Math.abs(a - 1) < 1e-12 && mono ? '' : String(+a.toPrecision(6));
    return (c < 0 ? (idx ? ' - ' : '-') : (idx ? ' + ' : '')) + ct + mono;
  }).join('');
}
// URL ハッシュ用（"係数:i:j" をカンマでつなぐ。TeX の \href にそのまま書ける文字だけ）
export function toHash(p) {
  return [...p].map(([k, c]) => { const [i, j] = unkey(k); return `${+c.toPrecision(8)}:${i}:${j}`; }).join(',');
}
export function fromHash(h) {
  const p = new Map();
  for (const t of String(h).split(',')) {
    const [c, i, j] = t.split(':').map(Number);
    if ([c, i, j].every(Number.isFinite) && i >= 0 && j >= 0) addTerm(p, Math.round(i), Math.round(j), c);
  }
  return clean(p);
}

// 縁に作用している外力（境界条件 式3.5）。外向きの法線が x 軸となす角 α の縁で
// F_x = σxx cosα + σxy sinα、F_y = σyy sinα + σxy cosα
export function traction(s, x, y, alphaDeg) {
  const a = (alphaDeg * Math.PI) / 180, c = Math.cos(a), sn = Math.sin(a);
  const xx = evalAt(s.sxx, x, y), yy = evalAt(s.syy, x, y), xy = evalAt(s.sxy, x, y);
  return [xx * c + xy * sn, yy * sn + xy * c];
}
