// 極座標・軸対称の応力関数 φ(r) = a ln r + b r² ln r + c r² + d（弾性力学テキスト 3.5）。
// σrr = a/r² + b(1 + 2 ln r) + 2c、σθθ = −a/r² + b(3 + 2 ln r) + 2c、σrθ = 0（式3.xx）。
// 円環 ri ≤ r ≤ ro（ri = 0 は中実の円板、ro = ∞ は無限板）の内周・外周に、応力と釣り合う外力を描く。

const PRESETS = [
  { name: '演習3.5.1　a ln r（a=1）', a: 1, b: 0, c: 0, ri: 0.5, ro: 1.5, inf: false },
  { name: '演習3.5.2　b r² ln r（b=1）', a: 0, b: 1, c: 0, ri: 0.5, ro: 1.5, inf: false },
  { name: '演習3.5.3　c r²（c=1）', a: 0, b: 0, c: 1, ri: 0, ro: 1, inf: false },
  { name: '演習3.5.5　円板の外圧（p=1：c=−1/2）', a: 0, b: 0, c: -0.5, ri: 0, ro: 1, inf: false },
  { name: '演習3.5.6　円孔の内圧（p=1, rᵢ=0.5：a=−0.25）', a: -0.25, b: 0, c: 0, ri: 0.5, ro: 2, inf: true },
  { name: '演習3.5.7　中空円板の外圧（p=1, rᵢ=0.5, rₒ=1）', a: 1 / 3, b: 0, c: -2 / 3, ri: 0.5, ro: 1, inf: false },
  { name: '演習3.5.8　中空円板の内圧（p=1, rᵢ=0.5, rₒ=1）', a: -1 / 3, b: 0, c: 1 / 6, ri: 0.5, ro: 1, inf: false },
];

const state = { a: 1, b: 0, c: 0, ri: 0.5, ro: 1.5, inf: false };
const $ = (id) => document.getElementById(id);
const tx = (t, d = false) => (window.katex ? window.katex.renderToString(t, { displayMode: d, throwOnError: false }) : t);
const fmt = (v, d = 3) => {
  if (!Number.isFinite(v)) return '∞';
  if (Math.abs(v) < 0.5 * 10 ** -d) return '0';
  return (+v.toFixed(d)).toString();
};
const num = (v) => (Math.abs(v - Math.round(v)) < 1e-9 ? String(Math.round(v)) : fmt(v, 4));

const srr = (r) => state.a / r ** 2 + state.b * (1 + 2 * Math.log(r)) + 2 * state.c;
const stt = (r) => -state.a / r ** 2 + state.b * (3 + 2 * Math.log(r)) + 2 * state.c;

function rOuter() { return state.inf ? Math.max(4 * state.ri, 1) : state.ro; }

// ---------------------------------------------------------------- 円環
function drawRing() {
  const C = 150, R = 105;
  const ro = rOuter();
  const k = R / ro;
  const ri = state.ri * k;
  let s = '';
  if (state.inf) {
    s += `<circle cx="${C}" cy="${C}" r="${R + 30}" fill="#e8eef5"/>`;
  } else {
    s += `<circle cx="${C}" cy="${C}" r="${R}" fill="#e8eef5" stroke="#333" stroke-width="1.5"/>`;
  }
  if (ri > 0) s += `<circle cx="${C}" cy="${C}" r="${ri}" fill="#fff" stroke="#333" stroke-width="1.5"/>`;
  // 外力の矢印（r 方向。外向きを正）。内周の外向き法線は −r なので F_r = −σrr(ri)
  const arrows = [];
  if (!state.inf) arrows.push({ r: R, F: srr(state.ro) });
  if (state.ri > 0) arrows.push({ r: ri, F: -srr(state.ri), inner: true });
  const Fmax = Math.max(1e-9, ...arrows.map((q) => Math.abs(q.F)));
  for (const q of arrows) {
    if (Math.abs(q.F) < 1e-9) continue;
    const len = 22 * Math.abs(q.F) / Fmax;
    for (let i = 0; i < 12; i++) {
      const t = (i / 12) * 2 * Math.PI, ux = Math.cos(t), uy = Math.sin(t);
      // 外力 F_r e_r：正なら r の正の向き
      const dir = Math.sign(q.F);
      const gap = q.inner ? -3 : 3;            // 縁から少し離す（内周は穴の側、外周は外側）
      const base = q.r + gap;
      let x1, y1, x2, y2;
      if ((dir > 0) === !q.inner) { // 縁から離れる向き（引張）
        x1 = C + ux * base; y1 = C + uy * base;
        x2 = C + ux * (base + (q.inner ? -len : len)); y2 = C + uy * (base + (q.inner ? -len : len));
      } else {                        // 縁を押す向き（圧縮）
        x2 = C + ux * base; y2 = C + uy * base;
        x1 = C + ux * (base + (q.inner ? -len : len)); y1 = C + uy * (base + (q.inner ? -len : len));
      }
      s += arrow(x1, y1, x2, y2);
    }
  }
  s += `<circle cx="${C}" cy="${C}" r="2" fill="#333"/>`;
  $('ring').innerHTML = s;
}
function arrow(x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
  if (L < 2) return '';
  const ux = dx / L, uy = dy / L, hw = 3.5, hl = 7;
  const bx = x2 - ux * hl, by = y2 - uy * hl;
  return `<line x1="${x1}" y1="${y1}" x2="${bx}" y2="${by}" stroke="#c0392b" stroke-width="1.8"/>` +
    `<polygon points="${x2},${y2} ${bx - uy * hw},${by + ux * hw} ${bx + uy * hw},${by - ux * hw}" fill="#c0392b"/>`;
}

// ---------------------------------------------------------------- 分布のグラフ
function drawPlot() {
  const W = 360, H = 260, ml = 46, mr = 12, mt = 14, mb = 34;
  const r0 = state.ri > 0 ? state.ri : 0.02 * rOuter(), r1 = rOuter();
  const n = 200, rs = [], A = [], B = [];
  for (let i = 0; i <= n; i++) { const r = r0 + (r1 - r0) * i / n; rs.push(r); A.push(srr(r)); B.push(stt(r)); }
  const vals = A.concat(B).filter(Number.isFinite);
  let lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
  const lim = 10 * Math.max(Math.abs(srr(r1)), Math.abs(stt(r1)), 1);   // 中心付近の発散は切る
  lo = Math.max(lo, -lim); hi = Math.min(hi, lim);
  if (hi - lo < 1e-9) { hi += 1; lo -= 1; }
  const X = (r) => ml + (r - (state.ri > 0 ? state.ri : 0)) / (r1 - (state.ri > 0 ? state.ri : 0)) * (W - ml - mr);
  const Y = (v) => mt + (hi - Math.max(lo, Math.min(hi, v))) / (hi - lo) * (H - mt - mb);
  let s = `<line x1="${ml}" y1="${Y(0)}" x2="${W - mr}" y2="${Y(0)}" stroke="#999"/>`;
  s += `<line x1="${ml}" y1="${mt}" x2="${ml}" y2="${H - mb}" stroke="#999"/>`;
  const line = (arr, c, dash) => `<polyline points="${rs.map((r, i) => `${X(r).toFixed(1)},${Y(arr[i]).toFixed(1)}`).join(' ')}" fill="none" stroke="${c}" stroke-width="2"${dash ? ' stroke-dasharray="6,3"' : ''}/>`;
  s += line(A, '#245b8d', false) + line(B, '#c0392b', true);
  s += `<text x="${W - mr}" y="${H - 8}" text-anchor="end" font-size="12">r${state.inf ? '（右端は 4rᵢ まで）' : ''}</text>`;
  if (Math.abs(Y(hi) - Y(0)) > 12) s += `<text x="${ml - 4}" y="${Y(hi) + 4}" text-anchor="end" font-size="11">${fmt(hi, 2)}</text>`;
  if (Math.abs(Y(lo) - Y(0)) > 12) s += `<text x="${ml - 4}" y="${Y(lo) + 4}" text-anchor="end" font-size="11">${fmt(lo, 2)}</text>`;
  s += `<text x="${ml - 4}" y="${Y(0) + 4}" text-anchor="end" font-size="11">0</text>`;
  s += `<text x="${X(r0)}" y="${H - 18}" text-anchor="middle" font-size="11">${fmt(state.ri, 2)}</text>`;
  s += `<text x="${X(r1)}" y="${H - 18}" text-anchor="middle" font-size="11">${fmt(r1, 2)}</text>`;
  s += `<line x1="${ml + 150}" y1="${mt + 6}" x2="${ml + 172}" y2="${mt + 6}" stroke="#245b8d" stroke-width="2"/><text x="${ml + 176}" y="${mt + 10}" font-size="12">σrr</text>`;
  s += `<line x1="${ml + 210}" y1="${mt + 6}" x2="${ml + 232}" y2="${mt + 6}" stroke="#c0392b" stroke-width="2" stroke-dasharray="6,3"/><text x="${ml + 236}" y="${mt + 10}" font-size="12">σθθ</text>`;
  $('plot').innerHTML = s;
}

// ---------------------------------------------------------------- 式
function term(c, body, first) {
  if (Math.abs(c) < 1e-12) return '';
  const sg = c < 0 ? '-' : (first ? '' : '+');
  const m = Math.abs(c);
  return `${sg}${Math.abs(m - 1) < 1e-12 && body ? '' : num(m)}${body}`;
}
function sum(parts) {
  let out = '', first = true;
  for (const [c, body] of parts) { const t = term(c, body, first); if (t) { out += t; first = false; } }
  return out || '0';
}
function render() {
  const { a, b, c } = state;
  const phi = sum([[a, '\\ln r'], [b, 'r^2\\ln r'], [c, 'r^2']]);
  const rr = sum([[a, '\\frac{1}{r^2}'], [b, '(1+2\\ln r)'], [2 * c, '']]);
  const tt = sum([[-a, '\\frac{1}{r^2}'], [b, '(3+2\\ln r)'], [2 * c, '']]);
  $('f-stress').innerHTML = tx(`\\phi=${phi}`, true) + tx(`\\sigma_{rr}=\\frac{1}{r}\\frac{\\mathrm{d}\\phi}{\\mathrm{d}r}=${rr}`, true) +
    tx(`\\sigma_{\\theta\\theta}=\\frac{\\mathrm{d}^2\\phi}{\\mathrm{d}r^2}=${tt}`, true) + tx('\\sigma_{r\\theta}=0', true);
  let bc = '';
  if (state.ri > 0) bc += tx(`r=r_i=${num(state.ri)}:\\ \\sigma_{rr}=${fmt(srr(state.ri))}`, true) +
    `<p class="hint">内周の外力（穴の側から押す圧力を正とすると）${tx(`p_i=-\\sigma_{rr}(r_i)=${fmt(-srr(state.ri))}`)}</p>`;
  else bc += `<p class="hint">中実の円板。中心で有限であるには ${tx('a=b=0')}${(Math.abs(a) > 1e-12 || Math.abs(b) > 1e-12) ? '（いまは満たしていない）' : '（満たしている）'}。</p>`;
  if (state.inf) {
    const far = 2 * c;
    bc += `<p class="hint">無限遠で ${tx(`\\sigma_{rr}\\to${Math.abs(b) > 1e-12 ? '\\infty' : fmt(far)}`)}（無限遠で応力が0なら ${tx('b=c=0')}）。</p>`;
  } else {
    bc += tx(`r=r_o=${num(state.ro)}:\\ \\sigma_{rr}=${fmt(srr(state.ro))}`, true) +
      `<p class="hint">外周の外力（外から押す圧力を正とすると）${tx(`p_o=-\\sigma_{rr}(r_o)=${fmt(-srr(state.ro))}`)}</p>`;
  }
  $('f-bc').innerHTML = bc;
  drawRing(); drawPlot(); syncHash();
}

// ---------------------------------------------------------------- UI・URL
function syncInputs() {
  $('ca').value = +state.a.toFixed(6); $('cb').value = +state.b.toFixed(6); $('cc').value = +state.c.toFixed(6);
  $('ri').value = state.ri; $('ro').value = state.ro; $('inf').checked = state.inf; $('ro').disabled = state.inf;
  const i = PRESETS.findIndex((p) => ['a', 'b', 'c', 'ri', 'ro', 'inf'].every((k) => Math.abs(+p[k] - +state[k]) < 1e-9 || (k === 'ro' && state.inf && p.inf)));
  $('preset').value = i >= 0 ? String(i) : '';
}
function syncHash() {
  const p = new URLSearchParams();
  p.set('k', 'axi');
  for (const k of ['a', 'b', 'c', 'ri', 'ro']) p.set(k, String(+(+state[k]).toPrecision(8)));
  if (state.inf) p.set('inf', '1');
  const h = '#' + p.toString();
  if (location.hash !== h) history.replaceState(null, '', h);
  $('share-url').value = location.href;
}
function applyHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  for (const k of ['a', 'b', 'c', 'ri', 'ro']) if (p.has(k) && Number.isFinite(+p.get(k))) state[k] = +p.get(k);
  state.inf = p.get('inf') === '1';
  if (p.has('p') && PRESETS[+p.get('p')]) Object.assign(state, PRESETS[+p.get('p')]);
}

$('preset').add(new Option('（自由に入力）', ''));
PRESETS.forEach((p, i) => $('preset').add(new Option(p.name, String(i))));
$('preset').addEventListener('change', () => {
  const p = PRESETS[+$('preset').value];
  if (p) { Object.assign(state, p); syncInputs(); render(); }
});
for (const [id, k] of [['ca', 'a'], ['cb', 'b'], ['cc', 'c']]) {
  $(id).addEventListener('input', () => { const v = +$(id).value; if (Number.isFinite(v)) { state[k] = v; syncInputs(); render(); } });
}
for (const k of ['ri', 'ro']) {
  $(k).addEventListener('change', () => {
    const v = +$(k).value;
    if (Number.isFinite(v) && v >= 0) state[k] = v;
    if (!state.inf && state.ro <= state.ri) state.ro = state.ri + 0.5;
    syncInputs(); render();
  });
}
$('inf').addEventListener('change', () => { state.inf = $('inf').checked; if (state.inf && state.ri <= 0) state.ri = 0.5; syncInputs(); render(); });
$('share-copy').addEventListener('click', () => navigator.clipboard && navigator.clipboard.writeText($('share-url').value));

function boot() {
  applyHash(); syncInputs(); render();
  document.querySelectorAll('.tex').forEach((el) => { el.innerHTML = tx(el.dataset.tex); });
}
if (window.katex) boot(); else window.addEventListener('load', boot);
