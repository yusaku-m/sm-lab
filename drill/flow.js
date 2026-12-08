// 記録・フィードバックの送り先（Power Automate の HTTP トリガー。text/plain で送ってプリフライトを避ける）。
// 一問一答（app.js）と内容のつながり（map.js）で共有する。
export const FLOW_URL =
  "https://default72fe835d5e9545128ae0a7b38af25f.c8.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/23/workflows/6927966a6d95406987b4ecc7655b15eb/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=qMtX3_WWPd6rc_A4u1fgQ9ly1JDJVEoB8kD5DjJIE0M";

// フィードバックに添える端末・ブラウザの情報（2026-12-08 ユーザー指示。表示の崩れ・数式が出ないなどの切り分け用）。
// 個人を特定する情報は入れない（UA・画面の大きさ・数式の描画（KaTeX）が読み込めたか・言語だけ）。
export function clientInfo() {
  const n = navigator;
  return {
    ua: String(n.userAgent || "").slice(0, 300),
    platform: String((n.userAgentData && n.userAgentData.platform) || n.platform || "").slice(0, 40),
    mobile: !!(n.userAgentData && n.userAgentData.mobile),
    vw: innerWidth, vh: innerHeight, dpr: Math.round((devicePixelRatio || 1) * 100) / 100,
    touch: (n.maxTouchPoints || 0) > 0,
    katex: !!window.katex, lang: String(n.language || "").slice(0, 20),
  };
}
