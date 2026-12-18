# Grading リポジトリとの関係

（元は CLAUDE.md にあった説明。毎リクエスト読み込まれないよう、2026-12-13 にここへ移した）

## Grading リポジトリとの関係

**このリポジトリは Grading リポジトリの一部を意図的にコピーして作った別リポジトリ**（Gitの
共有履歴・submodule等は無い、単純な `cp`）。理由: `Grading` には週次問題バンク（`weekN.py` の
出題・正答生成ロジック）が含まれ、これを公開すると試験の公平性に関わるため、公開してよい
「汎用の力学エンジン部分」だけをこちらへ切り出した。

**vendoring している元ファイル**（`py/quiz_web/` 配下、`Grading/packages/quiz/` から）:
`Beam.py`, `BeamLibrary.py`, `Action.py`, `Material.py`, `SafetyFactor.py`, `CrossSection.py`
は **無改造でコピー**（`CrossSection.py` のみ冒頭の未使用 `import matplotlib.pyplot as plt` を削除）。

**例外（sm-lab側のみのローカルパッチ、Grading側には無い変更）**: `Beam.py` の
`_add_equilibrium_explanation`・`_add_reaction_results_explanation`（反力の解説）と
断面力V/M計算ループ（断面力の解説、`explanation_sectional_forces`）内の計7箇所で、
sympy式を `sp.latex()` でラップせず素のf-stringに埋め込んでいたバグ（`str()`が使われ
数式が`PL/4`や`L*P`のような一行・`*`表記になり、ブラウザのKaTeXで正しいTeX表示
（$\frac{}{}$・$\cdot$）にならなかった）を2026-07-17に修正済み（同ファイル内の他の
正しい箇所と同じ`sp.latex(sp.nsimplify(...))`パターンに揃えた）。
**同日、さらに追加で計8箇所を修正**: `_add_reaction_results_explanation`の
`reaction[0]`（支点反力シンボル自体）と、不静定梁（固定端2つ・3支点以上等）を
重ね合わせ法で解く分岐（`_add_reaction_results_explanation`内、`C_fixed_fixed`/
`S_fixed_fixed`/redundant-force法の3パターン）で使われる`R1`・`M1`・`M2`・`R_r_sym`
という**sympy Symbolオブジェクト自体**を、`sp.latex()`を通さずf-stringへ直接埋め込んで
いた箇所（`str(Symbol("M_R1"))`は`"M_R1"`になり、TeXとして`M_{R1}`ではなく`M`の
下付き文字`R`の直後に文字`1`が続く形に誤解釈される——単純支持・片持ち梁の検証時は
反力記号が`R_1`のような1文字下付きだったため`str()`と`sp.latex()`の出力が偶然一致し
見つからなかった。固定端2つ（fixed-fixed）や3支点連続梁など不静定梁で`M_R1`のような
2文字以上の下付き文字を持つ記号を使ったときにだけ表面化するバグだった）。
**Gradingから`Beam.py`を`cp`し直して再同期する際は、これら計15箇所の修正が上書きで
失われるため、修正前後の差分を見比べて再適用すること**（あるいはGrading側の
`Beam.py`にも同じ修正を先に取り込んでおくとよい）。
`TrussFrame.py`（2026-12-18、truss/ 用）も無改造コピー。図を描く部分（`Truss.py`・matplotlib）は使う関数の中でだけ import するので、sm-lab では計算と式の文だけを使う。
`Figure.py` だけは**別実装**（後述）。今後 引張圧縮・ねじり用に `Rod.py` 等を追加するときも同じ方針
（無改造コピー、必要なら未使用import等の削除のみ）で `py/quiz_web/` に足していく。

**Grading側を更新した後にこちらへ再同期する場合**、上記ファイルを Grading から `cp` し直すだけでよい
（`CrossSection.py` は matplotlib import の削除を再度行うこと）。`Figure.py` は独自実装なので
Grading側の変更を追う必要はない（Grading の `Figure.py`/`Equation.py` はPDF出力専用でこちらでは使わない）。

Grading側の設計知識（`Beam`/`CrossSection`/`Action`/`Material` の単位系・プロパティの型など）は
`Grading/packages/quiz/CLAUDE.md` と `Grading/packages/CLAUDE.md` に詳しい。挙動に疑問があれば
まずそちらを参照する（例: `reaction_forces` の単位はN/Nm、`ConcentratedLoad.magnitude`はkN等）。

## なぜ単元ごとにリポジトリを分けないか

`CrossSection.py`/`Material.py`/`Action.py`/`SafetyFactor.py` は梁だけでなく引張圧縮・ねじりでも
共通のエンジンなので、リポジトリを分けるとGrading側からの再同期をN回繰り返す羽目になる。
Pyodide起動（module worker）・KaTeX数式オーバーレイ・デバウンス入力等のJS側の骨組みも単元間で
使い回せる。GitHub Pagesは1リポジトリ内でサブフォルダごとに複数ページを持てるので、学生に配る
URLも1つで済む（2026-07-17、ユーザーと相談の上この方針に決定。リポジトリ名を `beam-lab` から
`sm-lab` へ変更）。
