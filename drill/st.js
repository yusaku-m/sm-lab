// 状態（st。py/drill/estimate.py の encode_state）の新しさの比較。一問一答（app.js）と内容のつながり（map.js）で使う。
// 新しさ = 最後に解いた時刻（分。古いリンクは日）、同じなら回答の量（正解+不正解。版3は安定度の和）。

function stAgePacked(st) {
  // 新しい形（py/drill/estimate.py の encode_state）: base64url のバイト列。版・基準の分・[番号, 正解, 不正解, 基準からの分(, 安定度)]…（varint）
  // 版 1 はスキルごとに4つ、版 2（2026-12-04〜、安定度つき）は5つ。
  // 版 3（2026-12-09〜、忘却曲線だけ）は [番号, 基準からの分, 安定度×10×2＋苦手]（3つ）。量は安定度の和で比べる。
  let bytes;
  try {
    const b64 = st.replace(/-/g, "+").replace(/_/g, "/");
    bytes = Array.from(atob(b64 + "=".repeat((4 - b64.length % 4) % 4)), (c) => c.charCodeAt(0));
  } catch (e) { return [-1, 0]; }
  const v = [];
  let n = 0, mul = 1, open = false;
  for (const b of bytes) {
    n += (b & 0x7f) * mul; mul *= 128; open = true;
    if (!(b & 0x80)) { v.push(n); n = 0; mul = 1; open = false; }
  }
  const k = { 1: 4, 2: 5, 3: 3 }[v[0]];
  if (open || v.length < 2 || !k || (v.length - 2) % k) return [-1, 0];
  let minute = -1, total = 0;
  for (let i = 2; i < v.length; i += k) {
    if (k === 3) { minute = Math.max(minute, v[1] + v[i + 1]); total += v[i + 2]; continue; }
    minute = Math.max(minute, v[1] + v[i + 3]);
    total += v[i + 1] + v[i + 2];
  }
  return [minute, total];
}
function stAge(st) {
  st = (st || "").trim();
  if (st && !/[.,]/.test(st)) return stAgePacked(st);
  let day = -1, n = 0;
  for (const part of st.split(",")) {
    const p = part.split(".");
    if (p.length !== 4 || !p.slice(1).every((x) => /^\d+$/.test(x))) continue;
    const t = Number(p[3]);
    day = Math.max(day, t < 1000000 ? t * 1440 : t);   // 古い形の時刻は UNIX 分（2026-12-04 の昼までのリンクは UNIX 日）
    n += Number(p[1]) + Number(p[2]);
  }
  return [day, n];
}
export function newerSt(a, b) {
  const [da, na] = stAge(a), [db, nb] = stAge(b);
  return (db > da || (db === da && nb > na)) ? b : a;
}
