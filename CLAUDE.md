# CLAUDE.md

`sm-lab` は、材料力学（`C:\Users\Yusaku\Documents\GitHub\Grading` の採点システム）の記号計算エンジン（`packages/quiz/Beam.py` 他）を
ブラウザ（Pyodide）で動かす学生向けの学習ツール集。単元（`beam/`・`mohr/`・`equilibrium/`・`sfd-bmd/`・`bending/`・`tensor/`・`airy/`・`drill/`）ごとに
サブフォルダを持つ**静的サイト1つ**（単元が増えてもリポジトリは分けない）。ビルドツールは使わない（plain HTML/JS、CDN 読み込みのみ）。
公開: `https://github.com/yusaku-m/sm-lab`（Public）の `master` を GitHub Pages で配信 → `https://yusaku-m.github.io/sm-lab/`。

## この CLAUDE.md の書き方（2026-12-13）

このファイルは毎リクエスト読み込まれる。**ここには常に守る規則と、どこを読めばよいかの案内だけを書く。**
- 仕組み・落とし穴は `docs/*.md`（自動では読み込まれない）へ書く。いつ何があったかの経緯は書かない（コミット履歴に残る）。
- **コードを変える前に、下の表で該当する `docs/` の節を読む。** コード中の「CLAUDE.md の「…」」は、いまは `docs/` のどれかを指す（`grep` で節名を探す）。
- 上限は 20KB（ユーザー全体の SessionStart フックが超えると警告する）。

## どこを読むか

| 対象 | 読むもの |
|---|---|
| Grading から写したファイル（`py/quiz_web/`）・再同期の手順・sm-lab だけの修正 | `docs/Gradingとの関係.md` |
| 全体の構成・`worker.js`・`beam/bridge.py`・`Figure.py`・`beam/app.js`・`common/style.css` | `docs/構成.md` |
| `mohr/`（モールの応力円・薄肉殻・微小平板） | `docs/mohr.md` |
| `equilibrium/`・`sfd-bmd/` | `docs/equilibrium_sfd-bmd.md` |
| `bending/`（曲げ応力。sfd-bmd/ の部品を使う） | `docs/bending.md` |
| `tensor/`・`airy/` | `docs/tensor_airy.md` |
| `truss/`（トラスの自由編集。TrussFrame.py を Pyodide で動かす・URL ハッシュ） | `docs/truss.md` |
| `drill/`（一問一答・予習復習のバー・報告フォーム・スキルの関連図） | `docs/drill.md` |
| 今のスコープと今後の拡張 | `docs/スコープと今後.md` |
| デバッグ（CPython で確かめる・Pyodide・Playwright での確認）・GitHub Pages のキャッシュ | `docs/デバッグの勘所.md` |

## 守ること

**公開リポジトリなので、試験の問題を入れない。** Grading の週次問題バンク（`weekN.py` の出題・正答生成）は持ってこない。写すのは汎用の力学エンジンだけ。

**画面にテキストの演習名・番号を出さない**（誰でも見られ、テキストを見たことのない人も使うため。2026-12-18 ユーザー指示）。
- 表示する文（lede・ヒント・解説・ボタン・トップページのカード）に「演習3.3.1」「テキストの 1.1 に対応」「式3.18」「3.4 節」「図1.2」のような
  テキストの演習・節・式・図の番号や、「テキストの…」「4 年の材料力学」のような授業を前提にした言い方を書かない。内容そのものの名前（「片持ち梁の先端荷重」）で書く。
- テキストとの対応は URL ハッシュでつなぐ（テキスト側からハッシュでリンクする）。コードのコメントと `docs/` には書いてよい。

**Grading から写したファイルの扱い**
- `py/quiz_web/` の `Beam.py`・`BeamLibrary.py`・`Action.py`・`Material.py`・`SafetyFactor.py`・`CrossSection.py`・`TrussFrame.py` は Grading の無改造コピー
  （`CrossSection.py` は matplotlib の import だけ削除）。ただし **`Beam.py` には sm-lab だけの修正が15箇所ある**（`sp.latex()` で包む修正）ので、
  Grading から `cp` し直すときは差分を見て再適用する（`docs/Gradingとの関係.md`）。`Figure.py` は別実装。
- **`py/drill/` は Grading の `packages/drill/` の写し。ここで直さない**（Grading で `python -m packages.drill.sync_sm_lab` を実行して写す）。

**コミット・プッシュ（毎回やること）**
- ひとまとまりの作業が終わったら、その都度 `git commit` して `git push origin master` する（頼まれるのを待たない。push がそのまま公開内容になる）。
- ブランチは `master` だけ。コミットメッセージは日本語で、`beam: ...` / `mohr: ...` のように単元名を接頭辞に付ける（単元をまたぐ・文書だけなら無しでよい）。
- **動作確認が済んでいない・壊れているコードは push しない**（コミットだけして、直してから push）。
- push 後の反映は1〜2分。静的ファイルは `max-age=600` なので、公開版で直っているのに見た目が古いときはキャッシュを疑う（Ctrl+Shift+R）。
- 見た目の確認は、最後に必ずスクリーンショットを撮って `Read` で目視する（DOM のクラス名だけで判断しない）。

**公開・配信**
- リポジトリ直下の `.nojekyll` は必須（消さない）。
- 新しい GitHub リポジトリの作成・公開設定は、毎回ユーザーに確認してから行う。
- `drill/` の `app.js`・`map.js`・`worker.js` を直したら、読み込む側の `?v=日付`（`index.html`・`map.html`・`app.js` の `new Worker`）を上げる。
- `drill/` はトップページ（`index.html`）に載せない。結果・報告に氏名・学籍番号を送らない。
