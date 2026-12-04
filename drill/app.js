// 一問一答のページ。出題・答え合わせは Worker 内の Python（py/drill/）が行い、ここは表示と記録の送信だけ。
//
// URL: index.html#t=<トークン>&w=<週>&s=<シード>&k=<スキル,スキル>
//   t … 教員が学生ごとに発行するランダムなトークン（氏名・学籍番号は入らない）。無ければ練習モード（送らない）。
//   k … 確かめるスキル（py/drill/skills.py の id）。無ければ選ぶ画面を出す。
// 記録は Power Automate の HTTP トリガーへ text/plain で送る（プリフライトを避ける）。
// 送るのはトークン・週・スキルごとの正誤と誤りの種類だけ。

const FLOW_URL =
  "https://default72fe835d5e9545128ae0a7b38af25f.c8.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/23/workflows/6927966a6d95406987b4ecc7655b15eb/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=qMtX3_WWPd6rc_A4u1fgQ9ly1JDJVEoB8kD5DjJIE0M";
const TOKEN_RE = /^[A-Za-z0-9_-]{16,64}$/;

const ERR_TEXT = {
  blank: "答えが空欄です。",
  parse: "数として読めませんでした（例: 仮数 -1.2，指数 3）。",
  sign: "符号が逆です。向き・正負の約束を確かめましょう。",
  power10: "数字は合っていますが 10 の累乗がずれています。単位の換算を確かめましょう。",
  rounding: "近いですが2桁目が違います。途中の値を丸めすぎていないか確かめましょう。",
  wrong: "",
  inverted: "分母と分子が入れ替わっています。",
  multiplied: "割るところで掛けていませんか。",
  swapped: "x と y が入れ替わっています。",
  added: "力を足していませんか。それぞれの力の向きを確かめましょう。",
  diameter_as_radius: "直径をそのまま半径として使っていませんか（A = πd²/4）。",
  area_half: "断面積は πd²/4 です。",
  series_parallel: "並べ方（並列か直列か）を取り違えています。",
  force_equal: "軸力が等しいとは限りません。変形の条件を考えましょう。",
  equilibrium: "それはつり合いの式です。適合条件は変形（伸び）についての条件です。",
};

const $ = (id) => document.getElementById(id);
addEventListener("hashchange", () => location.reload());
const params = new URLSearchParams(location.hash.slice(1));
const token = TOKEN_RE.test(params.get("t") || "") ? params.get("t") : "";
const week = params.get("w") || "";
let seed = parseInt(params.get("s") || "", 10);
if (!Number.isFinite(seed)) seed = Math.floor(Math.random() * 1e6);
let targets = (params.get("k") || "").split(",").map((x) => x.trim()).filter(Boolean);

const sessionId = crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random();
let records = [];
let sentCount = -1;      // 送った records の件数
let finished = false;

// ---------------------------------------------------------------- Worker
const worker = new Worker("worker.js", { type: "module" });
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

function onReady(skills) {
  setStatus(token ? "" : "練習モード（記録は送りません）");
  if (targets.length) { start(); return; }
  const box = $("skill-pick");
  box.innerHTML = "";
  for (const s of skills) {
    const lab = document.createElement("label");
    lab.className = "check";
    lab.innerHTML = `<input type="checkbox" value="${s.id}"> <span>${s.name}</span>`;
    box.appendChild(lab);
  }
  show("pick-card");
}
$("pick-start").onclick = () => {
  targets = [...$("skill-pick").querySelectorAll("input:checked")].map((x) => x.value);
  if (targets.length) start();
};

async function start() {
  records = []; sentCount = -1; finished = false;
  const r = await call("start", { targets, seed, max: 10 });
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
  $("q-via").hidden = !item.via;
  $("q-via").textContent = item.via ? `「${item.via}」の土台を確かめます` : "";
  $("q-prompt").textContent = item.prompt;
  tex($("q-prompt"));
  $("feedback").hidden = true;
  if (item.type === "numeric") {
    $("num-form").hidden = false; $("choices").hidden = true;
    $("mant").value = ""; $("expo").value = "";
    $("q-unit").textContent = item.unit ? `$\\mathrm{${item.unit}}$` : "";
    tex($("q-unit"));
    for (const el of $("num-form").elements) el.disabled = false;
    $("mant").focus();
  } else {
    $("num-form").hidden = true; $("choices").hidden = false;
    const box = $("choices");
    box.innerHTML = "";
    for (const c of item.choices) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "btn"; b.dataset.key = c.key;
      b.textContent = `(${c.key}) ` + c.text;
      b.onclick = () => submit(c.key, b);
      box.appendChild(b);
    }
    tex(box);
  }
}

$("num-form").onsubmit = (ev) => {
  ev.preventDefault();
  submit({ mantissa: $("mant").value, exponent: $("expo").value });
};

async function submit(response, button) {
  if (!current || !$("feedback").hidden) return;
  const res = await call("answer", response);
  if (!res.ok) { setStatus("エラー: " + res.message); return; }
  const r = res.result;
  records = r.records;
  for (const el of $("num-form").elements) el.disabled = true;
  if (button) {
    for (const b of $("choices").children) b.disabled = true;
  }
  const good = r.err === "";
  if (button) button.classList.add(good ? "right" : "wrong");
  $("verdict").textContent = good ? "正解" : "もう少し";
  $("verdict").className = "verdict " + (good ? "ok" : "ng");
  $("correct").textContent = (good ? "" : (ERR_TEXT[r.err] ? ERR_TEXT[r.err] + " " : "")) + "答え: " + r.correct;
  const exp = $("explanation");
  exp.innerHTML = "";
  for (const line of r.explanation) {
    const p = document.createElement("p"); p.textContent = line; exp.appendChild(p);
  }
  tex($("correct")); tex(exp);
  $("feedback").hidden = false;
  $("next").focus();
  const nxt = r.next, summary = r.summary;
  $("next").textContent = nxt ? "次へ" : "結果を見る";
  $("next").onclick = () => (nxt ? renderItem(nxt) : finish(summary));
  sendRecords(false);
}

function finish(summary) {
  finished = true;
  show("done-card");
  const ul = $("summary");
  ul.innerHTML = "";
  const weak = [];
  for (const s of summary) {
    const li = document.createElement("li");
    const ok = s.last_ok;
    if (!ok) weak.push(s.skill);
    li.innerHTML = `<span class="mark ${ok ? "ok" : "ng"}">${ok ? "○" : "△"}</span>${s.name}`
      + `<span class="sub">（${s.ok}/${s.n} 問正解）</span>`;
    ul.appendChild(li);
  }
  $("map-link").href = "map.html#" + new URLSearchParams({ hl: weak.join(","), done: summary.filter((s) => s.last_ok).map((s) => s.skill).join(",") });
  sendRecords(true);
}
$("again").onclick = () => { seed += 1; start(); };

// ---------------------------------------------------------------- 記録の送信
function payload(final) {
  return JSON.stringify({ v: 1, t: token, w: week, s: seed, session: sessionId, final,
    items: records.map((r) => ({ skill: r.skill, drill: r.drill, seed: r.seed, ok: r.ok, err: r.err, retry: r.retry })) });
}
async function sendRecords(final) {
  if (!token || !records.length) { if (final && !token) $("send-status").textContent = "練習モードなので記録は送っていません。"; return; }
  if (!final) return;                     // 途中は送らない（ページを閉じたときだけ下の sendBeacon で送る）
  try {
    const resp = await fetch(FLOW_URL, { method: "POST", headers: { "Content-Type": "text/plain;charset=UTF-8" }, body: payload(true) });
    sentCount = records.length;
    $("send-status").textContent = resp.ok ? "結果を記録しました（名前は送っていません）。" : `記録できませんでした（${resp.status}）。`;
  } catch (e) {
    $("send-status").textContent = "記録できませんでした（通信エラー）。";
  }
}
// 途中で閉じたときは、そこまでの記録を送る（同じ session の最後のものが使われる）
addEventListener("pagehide", () => {
  if (!token || !records.length || records.length === sentCount) return;
  navigator.sendBeacon(FLOW_URL, new Blob([payload(finished)], { type: "text/plain;charset=UTF-8" }));
  sentCount = records.length;
});
