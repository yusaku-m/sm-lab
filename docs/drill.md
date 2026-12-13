# drill/（一問一答）

（元は CLAUDE.md にあった説明。毎リクエスト読み込まれないよう、2026-12-13 にここへ移した）

### `drill/`（一問一答。2026-12-04）

次回の再テストに向けた個人別の復習。問題・回の流れは `py/drill/`（**Grading の `packages/drill/` の写し。ここで直さない**。
Grading で `python -m packages.drill.sync_sm_lab` を実行して写す）。Pyodide は追加パッケージなし（numpy・sympy を使わない）。
- **全部4択**。問題の図・グラフの選択肢は py/drill が作る SVG を innerHTML で入れる（学生の入力・URL の値は入らない）。
- `index.html` / `app.js` / `worker.js` / `bridge.py` … `#t=<トークン>&w=<週>&s=<シード>&k=<スキル,…>&lv=<スキル.0〜4,…>`
  （lv は教員側が推定した今のレベル。4 の土台には下りない。見出し・関連図に4つの四角で出す）。
  トークンがあるときだけ、終わったとき（と途中で閉じたとき `sendBeacon`）に結果を Power Automate の HTTP トリガー
  （`app.js` の `FLOW_URL`。text/plain で送りプリフライトを避ける）へ送る。氏名・学籍番号は送らない。
- **予習・復習の目安のバー**（`#prep`。2026-12-04）: `c=`・`w=` があれば `../py/drill/weeks.json` からその週のスキルを、無ければ `k=` を
  「直接使うスキル」として、`bridge.readiness`（= `estimate.readiness`）の割合と足りないスキルを出す。答えるたびに更新、「もう一度」は足りない順に3つ。
  状態は `localStorage` の `drill_st_{トークン}`（練習モードは `drill_st_practice`。練習モードは結果を送らない）。
- **報告フォーム**（`<details id="report">`。2026-12-04）: 「この問題でおかしな点を知らせる」。`{v:1, op:"report", t, c, w, session, drill, seed, skill, cat, text, answered}`
  を結果と同じ `FLOW_URL` へ送る（練習モードからも送る。本文は400字まで、名前を書かないよう案内）。Grading の `packages/drill/reports.py` が読む。
- **分からなかったところ**（`#stuck`。2026-12-07）: 解いた後の解説のすぐ下に「解説が分かりにくい」（`cat:"explain"`）と
  「分からない行をタップ」（押すと解説の各行がボタンになり、タップした行を `cat:"stuck", line（0始まり）, line_text` で送る。何行でも・同じ行は1回。
  Enter・Space でも選べる）。送り方は報告と同じ `sendReport()`。先生側は `pixi run drill reports --stuck` で問題・行ごとに数える（対応待ちにはしない）。
- **`app.js`・`map.js`・`worker.js` を直したら、読み込む側の `?v=日付`（`index.html`・`map.html`・`app.js` の `new Worker`）を上げる**（2026-12-05。GitHub Pages は JS を10分キャッシュし、`skills.json` は毎回読むので、古い JS と新しいデータが組み合わさった。関連図に `$…$` がそのまま出た）。
- **スキル名の式**（`$…$`）は KaTeX で描く（2026-12-05）: `app.js` は名前を入れた要素に `tex()`、`map.js` は項目を foreignObject の HTML（`nameHtml`、幅は描いて測る）にした。
- `map.html` / `map.js` … スキルの関連図（`py/drill/skills.json` を層に並べた SVG。ホイール・ピンチ・ドラッグ・ボタンで拡大縮小と移動）。
- スタイルは `../equilibrium/style.css` ＋ `style.css`。
- **トップページ（`index.html`）には載せない**（2026-12-04 ユーザー指示。配られたリンクから開くもので、トップから入ると練習モードになってややこしいため）。`home.js` の `drill()` サムネイルも消した。
