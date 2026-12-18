# truss/（トラスの自由編集）

節点・部材・支点・荷重を画面で置き、Grading の `packages/quiz/TrussFrame.py`（`py/quiz_web/TrussFrame.py` に無改造コピー）を
Pyodide で動かして解く。構成は beam/ と同じ4点セット（`index.html`・`app.js`・`worker.js`・`bridge.py`）＋`style.css`
（テーマは `../equilibrium/style.css` を読む）。

## 計算（bridge.py）

- `compute_truss(json)` → `{"ok", "result"}`。単位は座標 mm・力 N・A mm²・E MPa（画面は kN・GPa）。
- 静定かどうかは `TrussFrame.status()`（つり合いの係数行列の大きさと階数）。不静定・不安定のときは軸力を返さず、
  画面は判定と m+r・2j だけを出す（不静定を変位の適合条件で解くことはしない）。
- 節点法の手順の文は `TrussFrame.joint_method_paragraphs`（材料力学Ⅱ 11週の解説と同じ文）。軸力の記号は TrussFrame が
  `T_{AB}` で書くので、bridge で `N`・`P` に置き換える（画面の「軸力の記号」）。
- 荷重が2つ以上なら名前は $P_1, P_2, …$（節点の名前の順）。斜めの荷重はつり合いの式に分力の係数が付く。
- 変位は自由な向きごとに単位荷重の軸力 $n_i$ も返し、画面で $\delta=\sum N_in_iL_i/(AE)$ の表を作る。

## 画面（app.js）

- 節点の名前は `autoNames()`（TrussFrame.auto_names と同じ規則）で付けて Python に渡す。番号（配列の並び）はハッシュの中だけで使う。
- 操作は「移動・選択／＋節点／部材をつなぐ／支点／荷重／削除」。座標は方眼に吸い付く。部材は続けてクリックするとつながり続ける（Esc でやめる）。
- 支点は節点のクリックで ピン → ローラー（鉛直の反力）→ ローラー（水平の反力）→ なし。ピンが2つ以上、全体の左端（右端）の同じ x に並ぶときは壁に描く。
- 表示（節点法の手順・軸力・応力・強度計算・ひずみエネルギー・節点の変位）は既定で全部隠す。
- 図の範囲は節点と荷重の矢印から決め、ドラッグ中は変えない（外へ出たら離したときに収め直す）。

## URL ハッシュ

`#n=0,400;0,0;300,400;300,0&b=0-2;1-2;1-3;2-3&s=0p;1p&l=3,10,-90&g=100&A=100&E=206&S=400&f=3&sym=T&v=steps,force,disp`

- n 節点 [mm]（並びが番号）、b 部材、s 支点（p ピン・r ローラー鉛直・w ローラー水平）、l 荷重（番号,kN,右から反時計まわりの角°）、
  g 方眼、A mm²、E GPa、S 基準強さ MPa、f 安全率、sym 軸力の記号、v 表示する項目。
- Grading 側は `TrussFrame.sm_lab_url(tf, A=, E_mpa=, sym=, show=)` で作る（材料力学Ⅱ 11週の演習の解説のQR）。書式を変えたら両方を直す。
