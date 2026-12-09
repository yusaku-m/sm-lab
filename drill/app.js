// 一問一答のページ（全部4択）。出題・答え合わせは Worker 内の Python（py/drill/）が行い、ここは表示と記録の送信だけ。
//
// URL: index.html#t=<トークン>[&st=<状態>][&k=<スキル,スキル>][&w=<週>][&s=<シード>][&lv=<スキル.レベル,…>]
//   t  … 教員が学生ごとに発行するランダムなトークン（氏名・学籍番号は入らない）。無ければ練習モード（送らない）。
//   st … これまでの結果（スキルごとの最後の回答の時刻・安定度・苦手の印。py/drill/estimate.py の encode_state）。ここからレベルと確かめるスキルを決める。
//        解き終わった状態はこの端末（localStorage）に覚え、次に開いたときはリンクの st と新しい方を使う。結果はフローへ送り、先生側で記録する
//        （2026-12-04 から Teams で次回用のリンクは送らない）。
//   k  … 確かめるスキル（py/drill/skills.py の id）。無ければ、t があればおすすめ、無ければ選ぶ画面。
//   lv … 練習モードで使うレベル（0〜4。例 lv=unit_conv.4,hooke.1）。t があれば st から決めるので使わない。
//   c・w … 科目（sm1・sm2）と通年の週。../py/drill/weeks.json からその週で使うスキルを引き、「準備の目安」のバーを出す
//        （2026-12-04。週で使うスキルはレベル4・その土台はレベル3が目標。py/drill/estimate.py の readiness）。
//        週のスキルが分かるときは、毎回まだ目標に届いていないスキルから3つを出す（k はその週のスキルの代わりに使う）。
//        間違えて前提へ下りるのも、目安に入っていて目標に届いていないスキルだけ（2026-12-07。目安が上がらない問題は出さない）。
// フィードバック（2026-12-07。それまでの「この問題でおかしな点を知らせる」と「分からなかったところ」を1つに）:
//   問題の下の「この解説が分からない」（解いた後だけ。解説の行をタップして選ぶ）・「図や文章の誤植等」（cat: "typo"）・「その他」（cat: "other"）。
//   押すと記入欄と「送信」が出る。{op: "report"} を結果と同じフローへ送る。練習モードでも送る。
//   解説の行は1行につき1件（cat: "stuck"、line: 解説の何行目か・line_text: その行。書いた文は最初の1件にだけ付ける）、
//   行を選ばなければ cat: "explain"。先生側は packages/drill/reports.py（stuck・explain は問題・行ごとに数え、文があれば一覧にも出す）。
// 記録は Power Automate の HTTP トリガーへ text/plain で送る（プリフライトを避ける）。
// 送るのはトークン・週・スキルごとの正誤と誤りの種類・状態（スキルごとの数）だけ。

import { newerSt } from "./st.js?v=20261209";
import { FLOW_URL, clientInfo } from "./flow.js?v=20261208b";
const TOKEN_RE = /^[A-Za-z0-9_-]{16,64}$/;

// 誤りの種類（py/drill の code）→ 一言。無いものは何も足さない。
// 同じ code を別の問題でも使うので、共通の文はどの問題でも通じる言い方にし、問題に固有の言い方は
// 「問題のクラス:code」に書く（先に引く。2026-12-07: 面積の一言が力・エネルギーの問題にも出ていた）。code は記録に残るので変えない。
const ERR_TEXT_BY_DRILL = {
  "Area:half": "長方形の面積に 1/2 は付きません（1/2 は三角形）。",
  "Area:no_half": "三角形は、同じ底辺・高さの長方形の半分です。",
  "Area:third": "1/3 は錐（すい）の体積の係数です。",
  "StressDefinition:half": "長方形の断面積は bh です（1/2 は付きません）。",
  "CentroidShape:half": "図心が高さの真ん中にあるのは、上下対称な形だけです。",
  "CentroidShape:third": "1/3 は三角形の図心の位置です。",
  "MomentBalance:half": "反力は荷重の半分ずつとは限りません。支点まわりのモーメントのつり合いで求めましょう。",
  "AxialForceBalance:added": "荷重を全部足していませんか。切った断面の片側だけのつり合いを考えましょう。",
  "LinearSystem:swapped": "x と y が入れ替わっています。",
  "DoubleIntegral:swapped": "x と y が入れ替わっています。",
};
function errText(drill, code) {
  return ERR_TEXT_BY_DRILL[`${drill}:${code}`] || ERR_TEXT[code] || "";
}
const ERR_TEXT = {
  sign: "符号が逆です。向き・正負の約束を確かめましょう。",
  power10: "数字は合っていますが 10 の累乗がずれています。単位の換算を確かめましょう。",
  inverted: "分母と分子が入れ替わっています。",
  multiplied: "割るところで掛けていませんか。",
  divided: "掛けるところで割っていませんか。",
  subtracted: "掛け算・割り算を引き算にしていませんか。",
  added: "足し算にしていませんか。どの量をどう組み合わせるか確かめましょう。",
  swapped: "取り違えている量があります。どれとどれが入れ替わっているか確かめましょう。",
  diameter_as_radius: "直径をそのまま半径として使っていませんか（A = πd²/4）。",
  area_half: "円の面積は πd²/4 です。",
  radius_as_diameter: "半径が分かっているなら A = πr² です。",
  perimeter: "それは周の長さです。",
  half: "半分にしていませんか。余分な 1/2 が付いていないか確かめましょう。",
  no_half: "2 で割り忘れていませんか（1/2 の付け忘れ）。",
  third: "係数（1/3）を確かめましょう。",
  series_parallel: "並べ方（並列か直列か）を取り違えています。",
  force_equal: "軸力が等しいとは限りません。変形の条件を考えましょう。",
  equilibrium: "それはつり合いの式です。適合条件は変形（伸び）についての条件です。",
  slope_sign: "傾きの符号（右上がりか右下がりか）を確かめましょう。",
  intercept_sign: "x = 0 のときの y（切片）を確かめましょう。",
  concavity: "x² の係数の符号で、上に凸か下に凸かが決まります。",
  vertex_side: "頂点の x 座標（左右）を確かめましょう。",
  vertex_height: "頂点の y 座標（高さ）を確かめましょう。",
  mirror: "左右（向き）が逆です。",
  roots: "y = 0 になる x（x 軸との交点）を確かめましょう。",
  average: "それは両端の平均です。x の位置で決まる値を求めましょう。",
  from_zero: "片方の端を 0 として計算していませんか。",
  max: "それは最大の値です。",
  slope_only: "端の値を足し忘れていませんか。",
};

const $ = (id) => document.getElementById(id);
addEventListener("hashchange", () => location.reload());
const params = new URLSearchParams(location.hash.slice(1));
const token = TOKEN_RE.test(params.get("t") || "") ? params.get("t") : "";
const week = params.get("w") || "";
let seed = parseInt(params.get("s") || "", 10);
if (!Number.isFinite(seed)) seed = Math.floor(Math.random() * 1e6);
let targets = (params.get("k") || "").split(",").map((x) => x.trim()).filter(Boolean);
let levels = {};
const urlLevels = {};
for (const pair of (params.get("lv") || "").split(",")) {
  const m = /^([a-z_0-9]+)\.([0-4])$/.exec(pair.trim());
  if (m) urlLevels[m[1]] = Number(m[2]);
}
if (!token) levels = urlLevels;
let latestSt = params.get("st") || "";   // ここまでの回答を足した状態（URL の形）
// 端末に覚えておいた状態と、リンクの状態のうち新しい方を使う（まとめPDFの古いリンクから開いても、
// 同じ端末なら解いた直後の状態から始まる）。新しさ = 最後に解いた時刻（分。古いリンクは日）、同じなら回答の量（正解+不正解）。
// 練習モード（トークンなし）でもこの端末に覚える（準備の目安のバーが続きから出るように。送りはしない）
const ST_KEY = token ? "drill_st_" + token : "drill_st_practice";
function rememberSt(st) {
  try { if (ST_KEY && st) localStorage.setItem(ST_KEY, st); } catch (e) { /* 使えない端末では覚えない */ }
}
if (ST_KEY) {
  let saved = "";
  try { saved = localStorage.getItem(ST_KEY) || ""; } catch (e) { saved = ""; }
  latestSt = newerSt(latestSt, saved);
}
let recommended = [];      // 状態から決めたおすすめのスキル
const course = params.get("c") || "";
const fixedK = [...targets];  // リンクの k（その週のスキルの代わり）
let weekSkills = [];       // 準備の目安の対象（週のスキル。無ければ k・選んだスキル）
let weekLabel = "";
let lastReady = null;      // readiness の結果
const ROUND_TARGETS = 10;  // 1回に確かめる、目標に届いていないスキルの数（2026-12-07 まで3。全問正解だと3問で終わり目安がほとんど進まなかった）
const nowSec = () => Date.now() / 1000;
// 理解度の言葉（index.html・map.html の凡例と同じ）
const LEVEL_WORDS = { 0: "まだ分からない", 1: "怪しい（苦手）", 2: "半々", 3: "だいたいできる", 4: "ほぼ確実" };
function showLevelLegend() {
  const on = Object.keys(levels).length > 0;
  document.querySelectorAll(".lv-legend").forEach((e) => { e.hidden = !on; });
}
function levelPips(id) {
  showLevelLegend();
  if (!(id in levels)) return "";
  const pips = [1, 2, 3, 4].map((k) => `<i class="${k <= levels[id] ? "on" : ""}"></i>`).join("");
  return `<span class="levels" title="今のレベル ${levels[id]}/4：${LEVEL_WORDS[levels[id]]}">${pips}</span>`;
}

const newSessionId = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random());
let sessionId = newSessionId();
let records = [];
let sentCount = -1;      // 送った records の件数
let finished = false;

// ---------------------------------------------------------------- Worker
const worker = new Worker("worker.js?v=20261205", { type: "module" });   // ?v= は JS を直したら上げる（Pages は JS を10分キャッシュする）
let reqId = 0;
const pending = new Map();
function call(cmd, arg) {
  return new Promise((resolve) => {
    const id = ++reqId;
    pending.set(id, resolve);
    worker.postMessage({ id, cmd, arg });
  });
}
worker.onmessage = (ev) => {
  const m = ev.data;
  if (m.type === "ready") onReady(m.skills);
  else if (m.type === "init_error") setStatus("読み込みに失敗しました: " + m.message);
  else if (m.type === "result" && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
};

// ---------------------------------------------------------------- 表示
function setStatus(text) { $("status").textContent = text; $("status").hidden = !text; }
function tex(el) {
  if (window.renderMathInElement) {
    renderMathInElement(el, { delimiters: [{ left: "$", right: "$", display: false }], throwOnError: false });
  }
}
function show(id) { for (const c of ["pick-card", "q-card", "done-card"]) $(c).hidden = c !== id; }

// ---------------------------------------------------------------- 準備の目安
async function loadWeekSkills() {
  if (course && week) {
    try {
      const resp = await fetch("../py/drill/weeks.json", { cache: "no-cache" });
      const data = await resp.json();
      const c = (data.courses || []).find((x) => x.id === course);
      const w = c && c.weeks.find((x) => String(x.w) === String(week));
      if (w) { weekLabel = `${c.name} ${w.label}`; return w.skills; }
    } catch (e) { /* 読めなければ k を使う */ }
  }
  return fixedK;
}
async function updatePrep() {
  if (!weekSkills.length) { $("prep").hidden = true; return; }
  const r = await call("readiness", { st: latestSt, now: nowSec(), skills: weekSkills, levels: token ? {} : urlLevels });
  if (!r.ok) return;
  lastReady = r;
  $("prep").hidden = false;
  $("prep-title").textContent = weekLabel ? `${weekLabel} の準備の目安` : "選んだ内容の準備の目安";
  $("prep-fill").style.width = r.pct + "%";
  $("prep-bar").setAttribute("aria-valuenow", r.pct);
  $("prep-bar").classList.toggle("done", r.pct >= 100);
  $("prep-pct").textContent = r.pct >= 100 ? "100%　十分です。予習・復習はばっちり" : `${r.pct}%`;
  const short = r.skills.filter((x) => x.level < x.goal).slice(0, 3).map((x) => x.name);
  // 間違えた内容は同じ日に何回正解してもレベル4になりにくい（忘却曲線）ので、そのことを名前を挙げて出す（2026-12-08 ユーザー決定）
  const later = r.skills.filter((x) => x.level < x.goal && x.retry_later).map((x) => x.name);
  $("prep-short").textContent = (short.length ? "次に確かめる: " + short.join("・") : "")
    + (later.length ? `${short.length ? "\n" : ""}間違えた内容（${later.slice(0, 3).join("・")}${later.length > 3 ? " など" : ""}）は，時間をおいて（明日以降に）もう一度正解すると上がります。` : "");
  tex($("prep-short"));
}
function weekTargets() {
  const short = lastReady ? lastReady.skills.filter((x) => x.level < x.goal).map((x) => x.id) : [];
  return short.length ? short.slice(0, ROUND_TARGETS) : (fixedK.length ? fixedK : weekSkills.slice(0, ROUND_TARGETS));
}

async function onReady(skills) {
  setStatus(token ? "" : "練習モード（記録は送りません。この端末には覚えます）");
  const r = await call("set_state", { st: latestSt, now: nowSec() });
  if (r.ok) {
    recommended = r.targets;
    if (token || !Object.keys(urlLevels).length) levels = r.levels;
  }
  weekSkills = await loadWeekSkills();
  if (weekSkills.length) { await updatePrep(); targets = weekTargets(); }
  else if (token && !targets.length) targets = recommended;
  if (targets.length) { start(); return; }
  const box = $("skill-pick");
  box.innerHTML = "";
  for (const s of skills) {
    const lab = document.createElement("label");
    lab.className = "check";
    const inp = document.createElement("input");
    inp.type = "checkbox"; inp.value = s.id;
    const name = document.createElement("span");
    name.textContent = s.name;
    lab.append(inp, " ", name);
    tex(name);
    lab.insertAdjacentHTML("beforeend", levelPips(s.id));
    box.appendChild(lab);
  }
  show("pick-card");
}
$("pick-start").onclick = async () => {
  targets = [...$("skill-pick").querySelectorAll("input:checked")].map((x) => x.value);
  if (!targets.length) return;
  weekSkills = [...targets];
  await updatePrep();
  start();
};

async function start() {
  records = []; sentCount = -1; finished = false;
  // 準備の目安があるときは、その目標（週のスキル 4・土台 3）に届いていない前提へだけ下りる（目安が上がる問題だけ出す。2026-12-07）
  const goals = weekSkills.length && lastReady ? Object.fromEntries(lastReady.skills.map((x) => [x.id, x.goal])) : null;
  const r = await call("start", { targets, seed, max: 10, levels, goals, now: nowSec() });
  if (!r.ok) { setStatus("始められませんでした: " + r.message); return; }
  renderItem(r.item);
}

let current = null;
function renderItem(item) {
  current = item;
  if (!item) return;
  show("q-card");
  $("q-kicker").textContent = `Q${item.index}` + (item.retry ? "（数値を変えてもう一度）" : "");
  $("q-skill").textContent = item.skill_name;
  tex($("q-skill"));
  $("q-skill").insertAdjacentHTML("beforeend", levelPips(item.skill));
  $("q-via").hidden = !item.via;
  $("q-via").textContent = item.via ? `「${item.via}」の土台を確かめます` : "";
  tex($("q-via"));
  $("q-prompt").textContent = item.prompt;
  tex($("q-prompt"));
  $("feedback").hidden = true;
  resetReport();
  // 図は py/drill が数値から作る SVG（学生の入力・URL の値は入らない）
  $("q-figure").hidden = !item.figure;
  $("q-figure").innerHTML = item.figure || "";
  const box = $("choices");
  box.innerHTML = "";
  box.classList.toggle("graphs", item.choices.some((c) => c.svg));
  for (const c of item.choices) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "btn"; b.dataset.key = c.key;
    const lab = document.createElement("span");
    lab.textContent = `(${c.key}) ` + c.text;
    b.appendChild(lab);
    if (c.svg) b.insertAdjacentHTML("beforeend", c.svg);
    b.onclick = () => submit(c.key, b);
    box.appendChild(b);
  }
  tex(box);
}

async function submit(key, button) {
  if (!current || !$("feedback").hidden) return;
  const res = await call("answer", key);
  if (!res.ok) { setStatus("エラー: " + res.message); return; }
  const r = res.result;
  records = r.records;
  latestSt = r.st;
  rememberSt(latestSt);
  const good = r.err === "";
  for (const b of $("choices").children) {
    b.disabled = true;
    if (b.dataset.key === r.correct_key) b.classList.add("right");
  }
  if (!good) button.classList.add("wrong");
  $("verdict").textContent = good ? "正解" : "もう少し";
  $("verdict").className = "verdict " + (good ? "ok" : "ng");
  const answer = r.correct && !r.correct.startsWith("(") ? `(${r.correct_key}) ${r.correct}` : `(${r.correct_key})`;
  $("correct").textContent = (good ? "" : (errText(current.drill, r.err) ? errText(current.drill, r.err) + " " : "")) + "答え: " + answer;
  const exp = $("explanation");
  exp.innerHTML = "";
  explLines = r.explanation.slice();
  r.explanation.forEach((line, i) => {
    const p = document.createElement("p"); p.textContent = line;
    p.onclick = () => pickLine(i, p);
    p.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickLine(i, p); } };
    exp.appendChild(p);
  });
  tex($("correct")); tex(exp);
  $("feedback").hidden = false;
  $("fb-stuck").hidden = false;   // 「この解説が分からない」は解説が出てから
  $("next").focus();
  updatePrep();
  const nxt = r.next, summary = r.summary;
  $("next").textContent = nxt ? "次へ" : "結果を見る";
  $("next").onclick = () => (nxt ? renderItem(nxt) : finish(summary));
}

async function finish(summary) {
  finished = true;
  sendRecords();
  const fr = await call("finish_session", { st: latestSt, now: nowSec() });
  if (fr.ok) { if (token || !Object.keys(urlLevels).length) levels = fr.levels; recommended = fr.targets; }
  await updatePrep();
  show("done-card");
  const ul = $("summary");
  ul.innerHTML = "";
  const weak = [];
  for (const s of summary) {
    const li = document.createElement("li");
    const ok = s.last_ok;
    if (!ok) weak.push(s.skill);
    const mark = document.createElement("span");
    mark.className = "mark " + (ok ? "ok" : "ng");
    mark.textContent = ok ? "○" : "△";
    const note = document.createElement("span");
    note.className = "sub";
    note.textContent = `（${s.ok}/${s.n} 問正解）`;
    li.append(mark, s.name, note);
    tex(li);
    if (token) li.insertAdjacentHTML("beforeend", levelPips(s.skill));
    ul.appendChild(li);
  }
  $("map-link").href = mapUrl({
    hl: weak.join(","), done: summary.filter((s) => s.last_ok).map((s) => s.skill).join(",") });
}
// 関連図へ: トークン・状態・科目と週も渡す（関連図の「練習する」から戻っても記録が続くように。2026-12-04）
function mapUrl(extra) {
  const q = {};
  if (token) { q.t = token; if (latestSt) q.st = latestSt; }
  if (params.get("c") && week) { q.c = params.get("c"); q.w = week; }
  Object.assign(q, extra);
  const lv = Object.entries(levels).map(([k, v]) => `${k}.${v}`).join(",");
  if (lv) q.lv = lv;
  return "map.html#" + new URLSearchParams(q);
}
$("pick-map").addEventListener("click", (ev) => { ev.currentTarget.href = mapUrl({}); });
// 上の「一問一答トップへ」も関連図（つながり画面）へ。トークン・状態・科目と週を付ける（2026-12-07 ユーザー指示。それまでは sm-lab のトップ）
$("home-map").addEventListener("click", (ev) => { ev.currentTarget.href = mapUrl({}); });
$("again").onclick = () => {
  seed += 1;
  if (weekSkills.length) targets = weekTargets();          // まだ目標に届いていないスキルから
  else if (token && !params.get("k")) targets = recommended;   // 今の結果でおすすめを選び直す
  sessionId = newSessionId();
  start();
};

// ---------------------------------------------------------------- 記録の送信
function payload(final) {
  return JSON.stringify({ v: 1, op: "save", t: token, w: week, s: seed, session: sessionId, final,
    items: records.map((r) => ({ skill: r.skill, drill: r.drill, seed: r.seed, ok: r.ok, err: r.err, retry: r.retry })),
    st: final ? latestSt : "" });
}
async function sendRecords() {
  if (!token) { $("send-status").textContent = "練習モードなので記録は送っていません。"; return; }
  if (!records.length) return;
  try {
    const resp = await fetch(FLOW_URL, { method: "POST", headers: { "Content-Type": "text/plain;charset=UTF-8" }, body: payload(true) });
    sentCount = records.length;
    $("send-status").textContent = resp.ok
      ? "結果を記録しました。この端末で次に開けば続きから始まります（ほかの端末では、次の成績まとめPDFのリンクから）。"
      : `記録できませんでした（${resp.status}）。`;
  } catch (e) {
    $("send-status").textContent = "記録できませんでした（通信エラー）。";
  }
}
// 途中で閉じたときは、そこまでの記録を送る（同じ session の多い方が使われる）
addEventListener("pagehide", () => {
  if (!token || !records.length || records.length === sentCount) return;
  navigator.sendBeacon(FLOW_URL, new Blob([payload(finished)], { type: "text/plain;charset=UTF-8" }));
  sentCount = records.length;
});

// ---------------------------------------------------------------- フィードバック（2026-12-07）
// 送るのは問題の id・シード・種類・書いた文（・解説の行）だけ（トークンは記録と同じく仮名。練習モードは空）。
let reportCat = "";          // 開いている記入欄の種類（stuck / typo / other）。"" は閉じている
let explLines = [];
const pickedLines = new Set();
const REPORT_HINT = {
  stuck: ["上の解説で、分からない行をタップしてください（何行でも。もう一度タップで外せます）。どこが分からないか書き足すこともできます。",
          "例: 2行目から3行目への式の変形が分からない"],
  typo: ["どこが、どうなっているかを書いてください（名前は書かないでください）。", "例: 図の数値が線と重なって読めない"],
  other: ["気づいたことを書いてください（名前は書かないでください）。", ""],
};
function stopPicking() {
  pickedLines.clear();
  const exp = $("explanation");
  exp.classList.remove("picking");
  for (const p of exp.children) { p.classList.remove("picked"); p.removeAttribute("role"); p.tabIndex = -1; }
}
function closeReport() {
  reportCat = "";
  stopPicking();
  $("report-form").hidden = true;
  $("report-text").value = "";
  $("report-send").disabled = false;
  for (const b of document.querySelectorAll("#report .report-cats .btn")) b.classList.remove("active");
}
function resetReport() {
  closeReport();
  explLines = [];
  $("fb-stuck").hidden = true;
  $("report-status").textContent = "";
}
function openReport(cat) {
  if (!current) return;
  if (reportCat === cat) { closeReport(); return; }
  closeReport();
  reportCat = cat;
  for (const b of document.querySelectorAll("#report .report-cats .btn")) b.classList.toggle("active", b.dataset.cat === cat);
  $("report-hint").textContent = REPORT_HINT[cat][0];
  $("report-text").placeholder = REPORT_HINT[cat][1];
  $("report-status").textContent = "";
  $("report-form").hidden = false;
  if (cat === "stuck") {
    const exp = $("explanation");
    exp.classList.add("picking");
    for (const p of exp.children) { p.tabIndex = 0; p.setAttribute("role", "button"); }
    exp.scrollIntoView({ block: "nearest", behavior: "smooth" });
  } else {
    $("report-text").focus();
  }
}
for (const b of document.querySelectorAll("#report .report-cats .btn")) b.onclick = () => openReport(b.dataset.cat);
$("report-cancel").onclick = () => { closeReport(); $("report-status").textContent = ""; };
function pickLine(i, p) {
  if (reportCat !== "stuck") return;
  if (pickedLines.has(i)) { pickedLines.delete(i); p.classList.remove("picked"); }
  else { pickedLines.add(i); p.classList.add("picked"); }
}
// 報告を1件送る。うまく行けば ""、だめならその理由（画面に出す文）を返す
async function sendReport(extra) {
  const item = current;
  const body = JSON.stringify({ v: 1, op: "report", t: token, c: course, w: week, session: sessionId,
    drill: item.drill, seed: item.seed, skill: item.skill, answered: !$("feedback").hidden, text: "", env: clientInfo(), ...extra });
  try {
    const resp = await fetch(FLOW_URL, { method: "POST", headers: { "Content-Type": "text/plain;charset=UTF-8" }, body });
    return resp.ok ? "" : `送れませんでした（${resp.status}）。`;
  } catch (e) {
    return "送れませんでした（通信エラー）。";
  }
}
$("report-send").onclick = async () => {
  if (!current || !reportCat) return;
  const text = $("report-text").value.trim().slice(0, 400);
  let sends;
  if (reportCat === "stuck") {
    const lines = [...pickedLines].sort((a, b) => a - b);
    sends = lines.length
      ? lines.map((i, k) => ({ cat: "stuck", line: i, line_text: (explLines[i] || "").slice(0, 200), text: k ? "" : text }))
      : [{ cat: "explain", text }];
  } else {
    if (!text) { $("report-status").textContent = "内容を書いてください。"; return; }
    sends = [{ cat: reportCat, text }];
  }
  $("report-send").disabled = true;
  let err = "";
  for (const s of sends) { err = await sendReport(s); if (err) break; }
  if (err) { $("report-status").textContent = err; $("report-send").disabled = false; return; }
  closeReport();
  $("report-status").textContent = "送りました。ありがとうございます。";
};

