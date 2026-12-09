// スキルの関連図。../py/drill/skills.json（Grading の packages/drill/sync_sm_lab.py が書く）を読み、
// 前提 → それを使うスキル の向きで上から下へ段に並べる（段の数・1段の幅は表示領域の縦横比に合わせて決める）。
// URL: map.html#c=<科目>&w=<通年の週>&hl=<スキル,…>&done=<スキル,…>&lv=<スキル.0〜4,…>
//      （c・w は ../py/drill/weeks.json の科目・週。その週で使うスキルと土台だけを出す。
//       t・st があれば練習のリンクと「一問一答へ」に付ける＝記録が続く）（一問一答の結果から開くと色が付き、
//      lv があれば項目の下に今のレベルを4つの四角で出す。lv が無くても t があれば、st とこの端末に覚えた状態の新しい方から
//      一問一答と同じ計算（worker.js の Pyodide）でレベルを出す）
// 右下の「項目追加の提案」「繋がり変更の提案」（2026-12-08 ユーザー指示）: 押すと記入欄と「送信」が出て、一問一答のフィードバックと
//   同じフローへ {op: "report", cat: "map_add"|"map_edge", skill: 選んでいた項目, c, w, t, text} を送る（drill・seed は無い）。
//   先生側は Grading の packages/drill/reports.py（MAP_CATS。文が必須で、未対応の一覧・作業の初めのフックに出る）。
// 週の選択の準備の目安（2026-12-09 ユーザー指示）: レベルが分かるとき（lv か t＋st）、科目・週の選択肢（自前の一覧 picker）に
//   一問一答の「準備の目安」と同じ割合（estimate.readiness。bridge.py の readiness_weeks）をバーと % で右に揃えて出す。
//   科目の割合は全週の内容をまとめて数えたもの。

import { newerSt } from "./st.js?v=20261209";
import { FLOW_URL, clientInfo } from "./flow.js?v=20261208b";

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

let pcts = null;           // 準備の目安（キー "科目:週"、科目のすべての週は "科目:"）。レベルが分かるまで null
const pctKey = (c, w) => `${c.id}:${w ? w.w : ""}`;
const pctOf = (k) => (pcts && k in pcts ? pcts[k] : null);

// 科目・週の選択（2026-12-09 ユーザー指示「バーは右揃えに」）: ふつうの select は選択肢の中にバーを描けず、文字で書くと
// 名前の長さで位置がずれるので、select は値の入れ物として隠し、名前を左・バーと % を右の列に揃えた一覧を自前で出す。
// 選んだら select の値を変えて change を送る（絞り込みの処理は select の onchange のまま）。
function picker(sel, what) {
  const wrap = document.createElement("div");
  wrap.className = "pick";
  const btn = document.createElement("button");
  btn.type = "button"; btn.className = "pick-btn"; btn.setAttribute("aria-haspopup", "listbox");
  btn.setAttribute("aria-label", what);
  const list = document.createElement("div");
  list.className = "pick-list"; list.setAttribute("role", "listbox"); list.hidden = true;
  wrap.append(btn, list);
  sel.hidden = true;
  sel.after(wrap);
  const rowHtml = (o) => {
    const p = o.dataset.pct === undefined ? null : Number(o.dataset.pct);
    return `<span class="pick-label">${escHtml(o.textContent)}</span>`
      + (p === null ? "" : `<span class="pick-pct"><span class="prep-bar${p >= 100 ? " done" : ""}"><i style="width:${p}%"></i></span><b>${p}%</b></span>`);
  };
  const close = () => { list.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  function refresh() {
    const cur = sel.options[sel.selectedIndex];
    btn.innerHTML = (cur ? rowHtml(cur) : "") + '<span class="pick-caret">▾</span>';
    btn.disabled = sel.disabled;
    list.innerHTML = "";
    for (const o of sel.options) {
      const r = document.createElement("button");
      r.type = "button"; r.className = "pick-row" + (o.value === sel.value ? " on" : "");
      r.setAttribute("role", "option"); r.setAttribute("aria-selected", o.value === sel.value ? "true" : "false");
      r.innerHTML = rowHtml(o);
      r.onclick = () => {
        close();
        if (sel.value !== o.value) { sel.value = o.value; sel.dispatchEvent(new Event("change")); }
        refresh(); btn.focus();
      };
      list.appendChild(r);
    }
  }
  btn.onclick = () => {
    if (!list.hidden) { close(); return; }
    list.hidden = false; btn.setAttribute("aria-expanded", "true");
    const on = list.querySelector(".on") || list.firstChild;
    if (on) { on.scrollIntoView({ block: "nearest" }); on.focus(); }
  };
  list.addEventListener("keydown", (e) => {
    const rows = [...list.children], i = rows.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const n = rows[Math.max(0, Math.min(rows.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)))];
      if (n) n.focus();
    } else if (e.key === "Escape") { close(); btn.focus(); }
  });
  document.addEventListener("pointerdown", (e) => { if (!wrap.contains(e.target)) close(); });
  return { refresh };
}
let pickC = null, pickW = null;

function fillWeeks() {
  fw.innerHTML = "";
  const add = (value, label, p) => {
    const o = document.createElement("option");
    o.value = value; o.textContent = label;
    if (p !== null) o.dataset.pct = String(p);
    fw.appendChild(o);
  };
  add("", course ? "すべての週" : "（科目を選ぶ）", course ? pctOf(pctKey(course, null)) : null);
  for (const w of course ? course.weeks : []) add(String(w.w), w.label, pctOf(pctKey(course, w)));
  fw.value = week ? String(week.w) : "";
  fw.disabled = !course;
  if (pickW) pickW.refresh();
}
function fillCourses() {
  for (const o of fc.options) {
    const c = courses.find((x) => x.id === o.value), p = c ? pctOf(pctKey(c, null)) : null;
    if (p !== null) o.dataset.pct = String(p); else delete o.dataset.pct;
  }
  if (pickC) pickC.refresh();
}
if (courses.length) {
  document.getElementById("filters").hidden = false;
  for (const c of courses) { const o = document.createElement("option"); o.value = c.id; o.textContent = c.name; fc.appendChild(o); }
  fc.value = course ? course.id : "";
  pickC = picker(fc, "科目");
  pickW = picker(fw, "週");
  fillCourses();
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
  // ---- 段の割り振り（2026-12-05 ユーザー指示「表示領域の縦横を無駄にしない配置に」）
  // 1段の幅の上限を変えながら段に詰め（前提より下の段に置く・下の段を長く使うものを先に）、表示領域にいちばん大きく
  // 収まる上限を選ぶ。横長の画面なら段を少なく横に広く、縦長なら段を多く。
  const layers = bestLayers(list.map((s) => s.id), vis);
  // 交差を減らす: 前提（下へ）・使う内容（上へ）の位置の平均で並べ替え
  const pos = new Map();
  layers.forEach((L) => L.forEach((id, i) => pos.set(id, i / Math.max(1, L.length - 1))));
  const bary = (ids, fallback) => (ids.length ? ids.reduce((a, q) => a + pos.get(q), 0) / ids.length : fallback);
  for (let it = 0; it < 6; it++) {
    const down = it % 2 === 0;
    const order = down ? layers.map((_, k) => k).slice(1) : layers.map((_, k) => k).reverse().slice(1);
    for (const k of order) {
      const L = layers[k];
      const key = new Map(L.map((id) => [id, bary(down ? S.get(id).pre.filter((q) => vis.has(q)) : users.get(id) || [], pos.get(id))]));
      L.sort((a, b) => key.get(a) - key.get(b));
      L.forEach((id, i) => pos.set(id, i / Math.max(1, L.length - 1)));
    }
  }
  // ---- 配置: どの段も全体の幅に広げる（余りを項目の間に均等に）
  const box = new Map();
  const rowW = layers.map((L) => L.reduce((w, id) => w + width(id), 0) + GAP_X * (L.length - 1));
  const maxW = Math.max(120, ...rowW);
  layers.forEach((L, k) => {
    const gap = (maxW - rowW[k]) / (L.length + 1);
    let x = PAD + gap;
    for (const id of L) { const w = width(id); box.set(id, { x, y: PAD + k * (NODE_H + GAP_Y), w, h: NODE_H }); x += w + GAP_X + gap; }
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

// 段に詰める: 前提がすべて上の段にある項目のうち、下に長く続くもの（使う内容をたどった最長の段数）から順に、
// 段の幅が limit を超えない分だけ置く。最後に、使う内容の直前の段へ空きがあれば下ろす（矢印を短く）。
function schedule(ids, vis, limit, below) {
  const pre = (id) => S.get(id).pre.filter((p) => vis.has(p));
  const layerOf = new Map(), layers = [], rowW = [], left = new Set(ids);
  for (let k = 0; left.size; k++) {
    const ready = [...left].filter((id) => pre(id).every((p) => layerOf.has(p) && layerOf.get(p) < k));
    ready.sort((a, b) => below.get(b) - below.get(a));
    const row = [];
    let w = 0;
    for (const id of ready) {
      const add = width(id) + (row.length ? GAP_X : 0);
      if (row.length && w + add > limit) continue;
      row.push(id); w += add;
    }
    row.forEach((id) => { layerOf.set(id, k); left.delete(id); });
    layers.push(row); rowW.push(w);
  }
  for (let k = layers.length - 2; k >= 0; k--) {
    for (const id of [...layers[k]]) {
      const us = users.get(id) || [];
      if (!us.length) continue;
      const latest = Math.min(...us.map((u) => layerOf.get(u))) - 1;
      for (let t = latest; t > k; t--) {
        if (rowW[t] + GAP_X + width(id) <= limit) {
          layers[k].splice(layers[k].indexOf(id), 1); rowW[k] -= width(id) + GAP_X;
          layers[t].push(id); rowW[t] += width(id) + GAP_X; layerOf.set(id, t);
          break;
        }
      }
    }
  }
  return layers.filter((L) => L.length);
}
function bestLayers(ids, vis) {
  const below = new Map();
  const h = (id) => {
    if (!below.has(id)) { const u = users.get(id) || []; below.set(id, u.length ? 1 + Math.max(...u.map(h)) : 0); }
    return below.get(id);
  };
  ids.forEach(h);
  const { w: rw, h: rh } = area();
  const widest = Math.max(120, ...ids.map(width));
  const sum = ids.reduce((a, id) => a + width(id) + GAP_X, 0);
  let best = null;
  for (let i = 0; i <= 60; i++) {
    const limit = widest + (sum - widest) * (i / 60) ** 2;
    const layers = schedule(ids, vis, limit, below);
    const W = PAD * 2 + Math.max(...layers.map((L) => L.reduce((w, id) => w + width(id), 0) + GAP_X * (L.length - 1)));
    const H = PAD * 2 + layers.length * NODE_H + (layers.length - 1) * GAP_Y;
    const k = Math.min(rw / W, rh / H);
    if (!best || k > best.k * 1.0001) best = { k, layers };
  }
  return best.layers;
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
let selected = null;
function select(id) {
  selected = id;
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
  selected = null;
  for (const g of nodes.values()) g.classList.remove("dim", "sel");
  for (const e of edges) e.e.classList.remove("dim", "on");
  clearInfo();
}

// ---- 拡大縮小・移動（ホイール・ドラッグ・ピンチ）
let tf = { k: 1, x: 0, y: 0 };
const apply = () => view.setAttribute("transform", `translate(${tf.x},${tf.y}) scale(${tf.k})`);
// 図を収める範囲: 画面全体から、上に浮かせた見出し（科目・週）と下の説明の欄の分を除く（項目が隠れないように）
function area() {
  const r = svg.getBoundingClientRect();
  const head = document.querySelector(".float-head"), info = document.querySelector(".float-info");
  let top = head ? head.getBoundingClientRect().bottom - r.top + 8 : 0;
  let bottom = info ? r.bottom - info.getBoundingClientRect().top + 8 : 0;
  // 右下の提案の欄（狭い画面では下の説明の欄の上に積む）も避ける。記入欄を開いている間は大きくなるが、閉じた大きさで決める
  const fb = document.getElementById("mfb");
  if (fb && document.getElementById("mfb-form").hidden) bottom = Math.max(bottom, r.bottom - fb.getBoundingClientRect().top + 8);
  return { x: 0, y: top, w: r.width || 1000, h: Math.max(200, (r.height || 600) - top - bottom) };
}
function fit() {
  const a = area();
  const k = Math.min(a.w / total.w, a.h / total.h, 1.6);
  tf = { k, x: a.x + (a.w - total.w * k) / 2, y: a.y + (a.h - total.h * k) / 2 };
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
// 画面の縦横が変わったら並べ直す（縦横比に合わせた配置のため）
let resizeTimer = 0;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => { const keep = selected; render(); fit(); if (keep && nodes.has(keep)) select(keep); }, 150);
});
// 同じページのまま #c=…&w=… が変わったとき（リンクを押し直した等）
addEventListener("hashchange", () => {
  const h = new URLSearchParams(location.hash.slice(1));
  for (const k of ["c", "w"]) { if (h.get(k)) hash.set(k, h.get(k)); else hash.delete(k); }
  course = courses.find((c) => c.id === hash.get("c")) || null;
  week = course ? course.weeks.find((w) => String(w.w) === hash.get("w")) || null : null;
  if (courses.length) { fc.value = course ? course.id : ""; fillCourses(); fillWeeks(); }
  render(); fit();
});
render();
fit();
const first = [...weak][0];
if (first && nodes.has(first)) select(first);

// 個人のリンク（t）で開いて lv が無いとき（先生用の週ごとの一覧・まとめPDFのリンクなど）: 今のレベルを計算して四角を足す
// （2026-12-05 ユーザー指示）。状態はリンクの st と、この端末で一問一答を解いて覚えた状態（app.js の drill_st_{t}）の新しい方。
// あわせて科目・週ごとの準備の目安を数える（lv だけのリンクでも。2026-12-09）。
// Pyodide の読み込みに数秒かかるので、図は先に出しておき、計算できたら描き直す（拡大・移動・選択はそのまま）。
{
  let st = token ? stParam : "";
  if (token) {
    try { st = newerSt(st, localStorage.getItem("drill_st_" + token) || ""); } catch (e) { /* 使えない端末ではリンクの st だけ */ }
  }
  const hadLevels = Object.keys(levels).length > 0;
  if (st || hadLevels) {
    const groups = courses.flatMap((c) => [
      { key: pctKey(c, null), skills: [...new Set(c.weeks.flatMap((w) => w.skills))] },
      ...c.weeks.map((w) => ({ key: pctKey(c, w), skills: w.skills }))]);
    const w = new Worker("worker.js?v=20261209", { type: "module" });
    w.onmessage = (ev) => {
      const m = ev.data;
      if (m.type === "ready") {
        w.postMessage({ id: 1, cmd: "readiness_weeks",
          arg: { st, now: Date.now() / 1000, levels: hadLevels ? { ...levels } : {}, groups } });
      } else if (m.type === "init_error" || m.type === "result") {
        w.terminate();
        if (m.type !== "result" || !m.ok) return;
        if (courses.length && m.pcts) {
          pcts = m.pcts;
          fillCourses();
          fillWeeks();
        }
        if (hadLevels) return;   // lv のリンクはそのレベルのまま
        for (const [k, v] of Object.entries(m.levels || {})) if (S.has(k)) levels[k] = v;
        if (!Object.keys(levels).length) return;
        document.querySelectorAll(".lv-legend").forEach((e) => { e.hidden = false; });
        const keep = selected;
        render();
        if (keep && nodes.has(keep)) select(keep);
      }
    };
  }
}

// ---- 右下の提案（2026-12-08）
const MFB_HINT = {
  map_add: ["足してほしい内容（項目）と、どの項目の土台・どの項目で使うかを書いてください。", "例: 「〇〇」を「△△」の土台に足してほしい"],
  map_edge: ["どの矢印を足す・消す・向きを変えるとよいか、その理由も書いてください。", "例: 「〇〇」は「△△」を使わなくてもできる"],
};
const mfbSession = crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random();
let mfbCat = "";
// 狭い画面（760px 以下）では、左下の説明の欄と横に並ばないので、そのすぐ上に置く
const mfbNarrow = matchMedia("(max-width: 760px)");
function placeFb() {
  const fb = document.getElementById("mfb"), info = document.querySelector(".float-info");
  fb.style.bottom = mfbNarrow.matches && info ? `${innerHeight - info.getBoundingClientRect().top + 8}px` : "";
}
placeFb();
if (mfbNarrow.matches) fit();   // 最初の fit は欄を動かす前だったので収め直す
if (window.ResizeObserver) new ResizeObserver(placeFb).observe(document.querySelector(".float-info"));
addEventListener("resize", placeFb);
const $m = (id) => document.getElementById(id);
const mfbButtons = document.querySelectorAll("#mfb .fb-cats .btn");
function mfbClose() {
  mfbCat = "";
  $m("mfb-form").hidden = true;
  $m("mfb-text").value = "";
  $m("mfb-send").disabled = false;
  for (const b of mfbButtons) b.classList.remove("active");
}
function mfbOpen(cat) {
  if (mfbCat === cat) { mfbClose(); return; }
  mfbCat = cat;
  for (const b of mfbButtons) b.classList.toggle("active", b.dataset.cat === cat);
  const sel = selected && S.has(selected) ? `（今選んでいる「${S.get(selected).name.replace(/\$/g, "")}」も一緒に送ります）` : "";
  $m("mfb-hint").textContent = MFB_HINT[cat][0] + sel;
  $m("mfb-text").placeholder = MFB_HINT[cat][1];
  $m("mfb-status").textContent = "";
  $m("mfb-form").hidden = false;
  $m("mfb-text").focus();
}
for (const b of mfbButtons) b.onclick = () => mfbOpen(b.dataset.cat);
$m("mfb-cancel").onclick = () => { mfbClose(); $m("mfb-status").textContent = ""; };
$m("mfb-send").onclick = async () => {
  if (!mfbCat) return;
  const text = $m("mfb-text").value.trim().slice(0, 400);
  if (!text) { $m("mfb-status").textContent = "内容を書いてください。"; return; }
  const body = JSON.stringify({ v: 1, op: "report", cat: mfbCat, t: token, c: course ? course.id : "", w: week ? String(week.w) : "",
    session: mfbSession, drill: "", seed: null, skill: selected && S.has(selected) ? selected : "", answered: false, text, env: clientInfo() });
  $m("mfb-send").disabled = true;
  let err = "";
  try {
    const resp = await fetch(FLOW_URL, { method: "POST", headers: { "Content-Type": "text/plain;charset=UTF-8" }, body });
    if (!resp.ok) err = `送れませんでした（${resp.status}）。`;
  } catch (e) {
    err = "送れませんでした（通信エラー）。";
  }
  if (err) { $m("mfb-status").textContent = err; $m("mfb-send").disabled = false; return; }
  mfbClose();
  $m("mfb-status").textContent = "送りました。ありがとうございます。";
};
