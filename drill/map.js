// スキルの関連図。../py/drill/skills.json（Grading の packages/drill/sync_sm_lab.py が書く）を読み、
// 前提 → それを使うスキル の向きで上から下へ層に並べる（層 = 前提をたどった最長の段数）。
// URL: map.html#c=<科目>&w=<通年の週>&hl=<スキル,…>&done=<スキル,…>&lv=<スキル.0〜4,…>
//      （c・w は ../py/drill/weeks.json の科目・週。その週で使うスキルと土台だけを出す。
//       t・st があれば練習のリンクと「一問一答へ」に付ける＝記録が続く）（一問一答の結果から開くと色が付き、
//      lv があれば項目の下に今のレベルを4つの四角で出す）

const NODE_H = 46, GAP_X = 28, GAP_Y = 70, PAD = 40, FONT = 14;
const svg = document.getElementById("map");
const view = document.getElementById("view");
const NS = "http://www.w3.org/2000/svg";
const hash = new URLSearchParams(location.hash.slice(1));
// 一問一答から開いたときのトークン・状態（練習のリンクに付けて、記録が続くようにする）
const TOKEN_RE = /^[A-Za-z0-9_-]{16,64}$/;
const token = TOKEN_RE.test(hash.get("t") || "") ? hash.get("t") : "";
const stParam = token ? hash.get("st") || "" : "";
function practiceUrl(skills, withWeek) {
  const q = {};
  if (token) { q.t = token; if (stParam) q.st = stParam; }
  if (withWeek && course && week) { q.c = course.id; q.w = String(week.w); }
  q.k = skills.join(",");
  return "index.html#" + new URLSearchParams(q).toString().replace(/%2C/g, ",");
}
{
  const home = document.querySelector(".home-link");
  if (home && token) home.href = "index.html#" + new URLSearchParams(stParam ? { t: token, st: stParam } : { t: token });
}
const weak = new Set((hash.get("hl") || "").split(",").filter(Boolean));
const done = new Set((hash.get("done") || "").split(",").filter(Boolean));
const levels = {};
for (const pair of (hash.get("lv") || "").split(",")) {
  const m = /^([a-z_0-9]+)\.([0-4])$/.exec(pair.trim());
  if (m) levels[m[1]] = Number(m[2]);
}
// 理解度の言葉（app.js と同じ）。lv があれば凡例を出す
const LEVEL_WORDS = { 0: "まだ分からない", 1: "怪しい（苦手）", 2: "半々", 3: "だいたいできる", 4: "ほぼ確実" };
if (Object.keys(levels).length) document.querySelectorAll(".lv-legend").forEach((e) => { e.hidden = false; });

const data = await (await fetch("../py/drill/skills.json", { cache: "no-cache" })).json();
const S = new Map(data.skills.map((s) => [s.id, s]));
// 科目・週（../py/drill/weeks.json。週の小テストの小問 → キーワード → スキル。無ければ絞り込みを出さない）
let courses = [];
try { courses = (await (await fetch("../py/drill/weeks.json", { cache: "no-cache" })).json()).courses || []; } catch (e) { courses = []; }

const el = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; };
function closure(id, next) {
  const out = new Set([id]), stack = [id];
  while (stack.length) for (const n of next(stack.pop())) if (!out.has(n)) { out.add(n); stack.push(n); }
  return out;
}
// スキル名の式（$…$）は KaTeX で描く（2026-12-05）。項目は foreignObject の HTML、幅は描いたものを測る
const escHtml = (t) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
function nameHtml(name) {
  return name.split("$").map((part, i) => (i % 2 && window.katex
    ? katex.renderToString(part, { throwOnError: false }) : escHtml(part))).join("");
}
const meas = document.createElement("div");
meas.className = "node-label measure";
document.body.appendChild(meas);
const widths = new Map();
function width(id) {
  if (!widths.has(id)) {
    meas.innerHTML = nameHtml(S.get(id).name);
    widths.set(id, Math.max(120, Math.ceil(meas.getBoundingClientRect().width) + 32));
  }
  return widths.get(id);
}

// ---- 絞り込み: 選んだ週（科目だけなら科目の全週）のスキルと、その土台（上）だけを出す
const fc = document.getElementById("fc"), fw = document.getElementById("fw");
let course = courses.find((c) => c.id === hash.get("c")) || null;
let week = course ? course.weeks.find((w) => String(w.w) === hash.get("w")) || null : null;
let focus = new Set();     // 週で使うスキル（太枠）
let users = new Map(), nodes = new Map(), edges = [], total = { w: 1, h: 1 };

function fillWeeks() {
  fw.innerHTML = "";
  const all = document.createElement("option");
  all.value = ""; all.textContent = course ? "すべての週" : "（科目を選ぶ）";
  fw.appendChild(all);
  for (const w of course ? course.weeks : []) {
    const o = document.createElement("option");
    o.value = String(w.w); o.textContent = w.label;
    fw.appendChild(o);
  }
  fw.value = week ? String(week.w) : "";
  fw.disabled = !course;
}
if (courses.length) {
  document.getElementById("filters").hidden = false;
  for (const c of courses) { const o = document.createElement("option"); o.value = c.id; o.textContent = c.name; fc.appendChild(o); }
  fc.value = course ? course.id : "";
  fillWeeks();
  fc.onchange = () => { course = courses.find((c) => c.id === fc.value) || null; week = null; fillWeeks(); update(); };
  fw.onchange = () => { week = course ? course.weeks.find((w) => String(w.w) === fw.value) || null : null; update(); };
}
function update() {
  // URL にも残す（戻る・共有で同じ絞り込み）
  if (course) hash.set("c", course.id); else hash.delete("c");
  if (week) hash.set("w", String(week.w)); else hash.delete("w");
  history.replaceState(null, "", "#" + hash.toString());
  render();
  fit();
}

function visibleSkills() {
  const shown = course ? (week ? [week] : course.weeks) : null;
  focus = new Set(shown ? shown.flatMap((w) => w.skills).filter((id) => S.has(id)) : []);
  if (!shown) return new Set(S.keys());
  const vis = new Set();
  for (const id of focus) for (const x of closure(id, (y) => S.get(y).pre)) vis.add(x);
  return vis;
}

function render() {
  view.innerHTML = "";
  const vis = visibleSkills();
  clearInfo();
  const list = data.skills.filter((s) => vis.has(s.id));
  users = new Map(list.map((s) => [s.id, []]));
  for (const s of list) for (const p of s.pre) if (users.has(p)) users.get(p).push(s.id);
  // ---- 層（前提をたどった最長の段数）
  const level = new Map();
  const lv = (id) => {
    if (level.has(id)) return level.get(id);
    const pre = S.get(id).pre.filter((p) => vis.has(p));
    const v = pre.length ? 1 + Math.max(...pre.map(lv)) : 0;
    level.set(id, v);
    return v;
  };
  list.forEach((s) => lv(s.id));
  const layers = [];
  for (const s of list) (layers[level.get(s.id)] ||= []).push(s.id);
  // 交差を減らす: 前提の位置の平均で並べ替え（上から数回）
  const pos = new Map();
  layers.forEach((L) => L.forEach((id, i) => pos.set(id, i)));
  for (let it = 0; it < 4; it++) {
    for (let k = 1; k < layers.length; k++) {
      const key = (id) => { const p = S.get(id).pre.filter((q) => vis.has(q)); return p.length ? p.reduce((a, q) => a + pos.get(q), 0) / p.length : pos.get(id); };
      layers[k].sort((a, b) => key(a) - key(b));
      layers[k].forEach((id, i) => pos.set(id, i));
    }
  }
  // ---- 配置
  const box = new Map();
  const rowW = layers.map((L) => L.reduce((w, id) => w + width(id), 0) + GAP_X * (L.length - 1));
  const maxW = Math.max(120, ...rowW);
  layers.forEach((L, k) => {
    let x = PAD + (maxW - rowW[k]) / 2;
    for (const id of L) { const w = width(id); box.set(id, { x, y: PAD + k * (NODE_H + GAP_Y), w, h: NODE_H }); x += w + GAP_X; }
  });
  total = { w: maxW + PAD * 2, h: PAD * 2 + layers.length * NODE_H + Math.max(0, layers.length - 1) * GAP_Y };
  // ---- 描画
  edges = []; nodes = new Map();
  const gEdges = el("g", {}, view), gNodes = el("g", {}, view);
  for (const s of list) {
    for (const p of s.pre) {
      if (!vis.has(p)) continue;
      const a = box.get(p), b = box.get(s.id);
      const x1 = a.x + a.w / 2, y1 = a.y + a.h, x2 = b.x + b.w / 2, y2 = b.y, my = (y1 + y2) / 2;
      edges.push({ from: p, to: s.id, e: el("path", { class: "edge", d: `M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}` }, gEdges) });
    }
  }
  for (const s of list) {
    const b = box.get(s.id);
    const cls = "node" + (weak.has(s.id) ? " weak" : done.has(s.id) ? " done" : "") + (focus.has(s.id) ? " focus" : "");
    const g = el("g", { class: cls, tabindex: 0, role: "button" }, gNodes);
    el("rect", { x: b.x, y: b.y, width: b.w, height: b.h, rx: 10 }, g);
    const fo = el("foreignObject", { x: b.x, y: b.y, width: b.w, height: s.id in levels ? b.h - 12 : b.h }, g);
    const label = document.createElementNS("http://www.w3.org/1999/xhtml", "div");
    label.className = "node-label";
    label.innerHTML = `<span>${nameHtml(s.name)}</span>`;   // 1つの span に（flex の子に分かれると式の前後の空白が消える）
    fo.appendChild(label);
    if (s.id in levels) {
      for (let k = 0; k < 4; k++) {
        el("rect", { x: b.x + b.w / 2 - 26 + k * 14, y: b.y + b.h - 13, width: 10, height: 6, rx: 1.5,
          fill: k < levels[s.id] ? "#2f8f6f" : "#fff", stroke: k < levels[s.id] ? "#2f8f6f" : "#ddd7ca" }, g);
      }
    }
    g.addEventListener("click", (ev) => { ev.stopPropagation(); if (!moved) select(s.id); });
    g.addEventListener("keydown", (ev) => { if (ev.key === "Enter") select(s.id); });
    nodes.set(s.id, g);
  }
}

function clearInfo() {
  const info = document.getElementById("info");
  if (week || course) {
    const what = week ? `${course.name} ${week.label}` : `${course.name}（すべての週）`;
    const ks = [...focus].join(",");
    info.innerHTML = `<p class="sub">${what}の小テストで使う内容（太枠）と、その土台だけを出しています。項目を押すと説明が出ます。</p>`
      + (ks ? `<p><a class="btn btn-accent" href="${practiceUrl([...focus], true)}">${week ? "この週" : "この科目"}の内容を練習する</a></p>` : "");
  } else {
    info.innerHTML = `<p class="sub">項目を押すと説明が出ます。</p>`;
  }
}
function select(id) {
  const up = closure(id, (x) => S.get(x).pre.filter((p) => nodes.has(p))), down = closure(id, (x) => users.get(x) || []);
  const on = new Set([...up, ...down]);
  for (const [k, g] of nodes) { g.classList.toggle("dim", !on.has(k)); g.classList.toggle("sel", k === id); }
  for (const e of edges) {
    const lit = (up.has(e.from) && up.has(e.to)) || (down.has(e.from) && down.has(e.to));
    e.e.classList.toggle("dim", !lit); e.e.classList.toggle("on", lit);
  }
  const s = S.get(id);
  const names = (ids) => ids.map((x) => nameHtml(S.get(x).name)).join("・") || "なし";
  document.getElementById("info").innerHTML =
    `<h2>${nameHtml(s.name)}</h2><p class="sub">${id in levels ? `今のレベル: ${levels[id]} / 4（${LEVEL_WORDS[levels[id]]}）<br>` : ""}土台: ${names(s.pre)}<br>これを使う内容: ${names(users.get(id) || [])}</p>`
    + `<p><a class="btn btn-accent" href="${practiceUrl([id], false)}">この内容を練習する</a></p>`;
}
function clearSel() {
  for (const g of nodes.values()) g.classList.remove("dim", "sel");
  for (const e of edges) e.e.classList.remove("dim", "on");
  clearInfo();
}

// ---- 拡大縮小・移動（ホイール・ドラッグ・ピンチ）
let tf = { k: 1, x: 0, y: 0 };
const apply = () => view.setAttribute("transform", `translate(${tf.x},${tf.y}) scale(${tf.k})`);
function fit() {
  const r = svg.getBoundingClientRect();
  const k = Math.min(r.width / total.w, r.height / total.h, 1.6);
  tf = { k, x: (r.width - total.w * k) / 2, y: (r.height - total.h * k) / 2 };
  apply();
}
function zoomAt(px, py, f) {
  const k = Math.min(6, Math.max(0.2, tf.k * f));
  f = k / tf.k;
  tf = { k, x: px - (px - tf.x) * f, y: py - (py - tf.y) * f };
  apply();
}
const local = (ev) => { const r = svg.getBoundingClientRect(); return [ev.clientX - r.left, ev.clientY - r.top]; };
svg.addEventListener("wheel", (ev) => { ev.preventDefault(); const [x, y] = local(ev); zoomAt(x, y, Math.exp(-ev.deltaY * 0.0015)); }, { passive: false });

const pts = new Map();
let moved = false, pinch = null;
svg.addEventListener("pointerdown", (ev) => {
  pts.set(ev.pointerId, local(ev)); moved = false;
  if (pts.size === 2) {
    const [a, b] = [...pts.values()];
    pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), k: tf.k };
  }
});
svg.addEventListener("pointermove", (ev) => {
  if (!pts.has(ev.pointerId)) return;
  const prev = pts.get(ev.pointerId), cur = local(ev);
  pts.set(ev.pointerId, cur);
  if (pts.size === 1) {
    const dx = cur[0] - prev[0], dy = cur[1] - prev[1];
    if (!moved && Math.hypot(dx, dy) < 2) return;
    if (!moved) svg.setPointerCapture(ev.pointerId);
    moved = true; svg.classList.add("dragging");
    tf.x += dx; tf.y += dy; apply();
  } else if (pts.size === 2 && pinch) {
    moved = true;
    const [a, b] = [...pts.values()];
    const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
    zoomAt((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (pinch.k * d / pinch.d) / tf.k);
  }
});
const up = (ev) => { pts.delete(ev.pointerId); if (pts.size < 2) pinch = null; if (!pts.size) svg.classList.remove("dragging"); };
svg.addEventListener("pointerup", up);
svg.addEventListener("pointercancel", up);
svg.addEventListener("click", () => { if (!moved) clearSel(); });
document.getElementById("zin").onclick = () => { const r = svg.getBoundingClientRect(); zoomAt(r.width / 2, r.height / 2, 1.25); };
document.getElementById("zout").onclick = () => { const r = svg.getBoundingClientRect(); zoomAt(r.width / 2, r.height / 2, 0.8); };
document.getElementById("zfit").onclick = fit;
addEventListener("resize", fit);
// 同じページのまま #c=…&w=… が変わったとき（リンクを押し直した等）
addEventListener("hashchange", () => {
  const h = new URLSearchParams(location.hash.slice(1));
  for (const k of ["c", "w"]) { if (h.get(k)) hash.set(k, h.get(k)); else hash.delete(k); }
  course = courses.find((c) => c.id === hash.get("c")) || null;
  week = course ? course.weeks.find((w) => String(w.w) === hash.get("w")) || null : null;
  if (courses.length) { fc.value = course ? course.id : ""; fillWeeks(); }
  render(); fit();
});
render();
fit();
const first = [...weak][0];
if (first && nodes.has(first)) select(first);
