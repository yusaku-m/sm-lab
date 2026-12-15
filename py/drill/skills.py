"""スキルとそのつながり（前提関係）。

間違えたら前提のスキルへ下りて確かめる（`session.Session`）。小テストの小問のキーワード（`packages/quiz/Keyword.py`）
から、そのキーワードに要るスキルへの対応はここではなく推定の側で持つ（まだ無い。一問一答バックログ）。
id は記録（drill_results の JSON・実力の表）に残るので変えない。
"""
from __future__ import annotations

import re
from typing import Dict, List

SKILLS: Dict[str, dict] = {
    # スキル名に書く式は、小テストで参考資料として配る式（REFERENCE_FORMULAS）だけ（2026-12-05 ユーザー指示。
    # 覚える・導く式を名前に書くとトレーニングにならない）。selftest が確かめる。
    # "any": 前提のうち、問題ごとにどれか1つを使うもの（形・次数）。問題は使ったものを `uses` に持ち、間違えたらそこへ下りる。
    # 数学
    "unit_conv": {"name": "単位の換算（mm↔m・kN↔N・MPa=N/mm²・GPa）", "pre": []},
    "rearrange": {"name": "式の変形（移項・分数式）", "pre": []},
    "fraction_add": {"name": "分数の足し算（通分）", "pre": []},
    "linear_system": {"name": "連立一次方程式", "pre": ["rearrange"]},
    "solve_equation": {"name": "式を整理して解く（両辺に掛けて分母を払う・くくる）",
                       "pre": ["rearrange", "fraction_add", "linear_system"]},
    # 面積・断面二次モーメントは、見た目は1つのスキルのまま、形ごとの項目（FACETS）を内部に持つ（2026-12-05 ユーザー指示）
    "area": {"name": "図形の面積", "pre": []},
    # 関数のグラフは次数ごと（2026-12-04 ユーザー指示。旧 graph_poly を分けた。記録の graph_poly は teacher が問題のクラスで振り分ける）
    "graph_linear": {"name": "1次関数のグラフ", "pre": []},
    "graph_quadratic": {"name": "2次関数のグラフ（平方完成・因数分解）", "pre": ["graph_linear"]},
    "graph_cubic": {"name": "3次関数のグラフ（$x$ でくくって因数分解）", "pre": ["graph_quadratic"]},
    # 力学
    "force_balance": {"name": "力のつり合い（軸力）", "pre": ["rearrange"]},
    "dist_load": {"name": "分布荷重の大きさ $w(x)$", "pre": ["graph_linear"]},
    # 2026-12-05 グラフの次数ごとの上の問題（荷重を積分するたびに次数が上がる）
    "moment_shape": {"name": "荷重の種類と曲げモーメントの分布の形（1次・2次・3次）",
                     "pre": ["dist_load", "graph_linear", "graph_quadratic", "graph_cubic"],
                     "any": ["graph_linear", "graph_quadratic", "graph_cubic"]},
    # 材料力学（引張・圧縮）
    "stress_def": {"name": r"応力の定義 $\sigma=\frac{P}{A}$", "pre": ["unit_conv", "rearrange", "area"]},
    "strain_def": {"name": r"ひずみの定義 $\varepsilon=\frac{\delta}{L}$", "pre": ["unit_conv", "rearrange"]},
    "poisson_ratio": {"name": r"ポアソン比 $\nu=-\frac{\varepsilon'}{\varepsilon}$", "pre": ["strain_def"]},
    "hooke": {"name": r"フックの法則 $\sigma=E\varepsilon$", "pre": ["stress_def", "strain_def"]},
    "axial_deformation": {"name": "棒の伸び", "pre": ["hooke", "force_balance"]},
    # 適合条件は部材のつながり（一方が伸びた分だけ他方が縮む・同じだけ縮む）だけで決まり、伸びの式は要らない（2026-12-04 ユーザー指摘）。
    # 伸びの式は、適合条件に入れて解く不静定の棒の前提にする。
    "compatibility": {"name": "適合条件（変形のつながり）", "pre": []},
    "indeterminate_bar": {"name": "不静定の棒を解く（つり合い＋適合条件）",
                          "pre": ["compatibility", "axial_deformation", "solve_equation"]},
    # 2026-12-04 追加（3ME 後期9週 図心・4ME 後期7〜8週 ひずみエネルギー・トラス）
    "trig_ratio": {"name": "三角比（sin・cos・tan と辺の長さ）", "pre": []},
    "force_components": {"name": "力の分解（分力）", "pre": ["trig_ratio"]},
    # 2026-12-15 ユーザー指示: 式を立てる（joint_balance）と解いて軸力を出す（joint_equilibrium）に分けた
    # 2026-12-15 ユーザー指示: 式の前に、節点に働く力（軸力は部材に沿う）を正しく描けるか
    "truss_member_force": {"name": "節点に働く力の図（トラスの軸力は部材に沿う）", "pre": []},
    "joint_balance": {"name": "節点の力のつり合いの式（水平・鉛直）", "pre": ["truss_member_force", "force_components"]},
    "joint_equilibrium": {"name": "トラスの部材の軸力（節点のつり合いを解く）", "pre": ["joint_balance", "linear_system"]},
    "integral_poly": {"name": "多項式の定積分", "pre": ["fraction_add"]},
    "width_function": {"name": "直線的に変わる幅 $b(y)$ の式", "pre": ["graph_linear"]},
    "centroid_shape": {"name": "基本の図形の図心の位置", "pre": []},
    "centroid_composite": {"name": "組み合わせた図形の図心", "pre": ["area", "centroid_shape"]},
    "centroid_integral": {"name": "積分で図心を求める（横の帯に分ける）",
                          "pre": ["integral_poly", "width_function", "centroid_composite"]},
    "shear_stress_def": {"name": r"せん断応力の定義 $\tau=\frac{P}{A}$（せん断面）",
                         "pre": ["unit_conv", "rearrange", "area"]},
    "shear_hooke": {"name": r"せん断ひずみと横弾性係数 $\tau=G\gamma$", "pre": ["shear_stress_def", "strain_def"]},
    "strain_energy": {"name": "ひずみエネルギー（荷重と変形の線図）", "pre": ["area"]},
    "strain_energy_axial": {"name": r"棒のひずみエネルギー $U=\frac{P^2L}{2AE}$", "pre": ["strain_energy", "axial_deformation"]},
    "strain_energy_shear": {"name": r"せん断のひずみエネルギー $U=\frac{P^2L}{2AG}$", "pre": ["strain_energy", "shear_hooke"]},
    "impact_energy": {"name": "衝撃のエネルギーの保存（落下・衝突）",
                      "pre": ["strain_energy", "potential_energy", "kinetic_energy"]},
    # 2026-12-04 夜に追加（衝撃荷重に要るエネルギー・回転、モーメント・曲げ・ねじり）
    "potential_energy": {"name": "位置エネルギー", "pre": ["unit_conv"]},
    "kinetic_energy": {"name": "運動エネルギー", "pre": ["unit_conv"]},
    "angular_velocity": {"name": "回転数と角速度", "pre": ["unit_conv"]},
    "rotational_energy": {"name": "回転体の運動エネルギー", "pre": ["kinetic_energy", "angular_velocity"]},
    "power_torque": {"name": r"動力 $H=T\omega$", "pre": ["angular_velocity"]},
    "spring_constant_bar": {"name": "棒のばね定数", "pre": ["axial_deformation"]},
    "impact_factor": {"name": "落下による最大の伸び（衝撃係数）", "pre": ["impact_energy", "solve_equation"]},
    "moment_of_force": {"name": "力のモーメント（向きと符号）", "pre": ["unit_conv"]},
    "moment_balance": {"name": "モーメントのつり合い（はりの反力）", "pre": ["moment_of_force", "force_balance", "support_types"]},
    # 断面二次モーメント: 形ごとの項目は FACETS（図心が同じ図形の足し引きまで＝3ME 後期10週）。
    # 図心のずれた図形の組み合わせ（T形）は平行軸の定理（12週）を使うので別のスキル（2026-12-09 ユーザー指示。
    # それまでは形の項目 moment_of_inertia/t で、10週の一問一答に予習の T形が出ていた）
    "moment_of_inertia": {"name": r"断面二次モーメント $I=\int_A y^2\,\mathrm{d}A$", "pre": ["area"]},
    "parallel_axis": {"name": "平行軸の定理", "pre": ["moment_of_inertia"]},
    "composite_section": {"name": "平行軸の定理を用いた断面（T形など）", "pre": ["parallel_axis", "centroid_composite"]},
    "section_modulus": {"name": r"断面係数 $Z=\frac{I}{y_c}$", "pre": ["moment_of_inertia"]},
    "bending_stress": {"name": r"曲げ応力 $\sigma=\frac{M}{Z}$", "pre": ["section_modulus", "unit_conv"]},
    "polar_moment": {"name": "断面二次極モーメント・極断面係数", "pre": ["area"]},
    "torsion_stress": {"name": r"ねじりのせん断応力 $\tau=\frac{Tr}{I_p}=\frac{T}{Z_p}$", "pre": ["polar_moment"]},
    # 2026-12-05 衝撃荷重を引張・せん断・ねじり・曲げに分けたときに足した（各変形のばね定数・ひずみエネルギー）
    "spring_constant_shear": {"name": "せん断のブロックのばね定数", "pre": ["shear_hooke"]},
    "torsion_angle": {"name": r"ねじれ角 $\phi=\frac{TL}{GI_p}$", "pre": ["polar_moment", "shear_hooke"]},
    "strain_energy_torsion": {"name": r"ねじりのひずみエネルギー $U=\frac{T^2L}{2GI_p}$", "pre": ["strain_energy", "torsion_angle"]},
    "cantilever_deflection": {"name": r"はりのたわみの公式 $\delta=\frac{PL^3}{3EI}$・$\delta=\frac{PL^3}{48EI}$", "pre": ["moment_of_inertia"]},
    "strain_energy_bending": {"name": r"曲げのひずみエネルギー $U=\int\frac{M^2}{2EI}\,\mathrm{d}x$", "pre": ["strain_energy", "cantilever_deflection"]},
    # 2026-12-05 未作成だったスキル（KeywordSkills.MISSING）を全部足した
    "allowable_stress": {"name": r"許容応力と安全率 $\sigma_a=\frac{\sigma_s}{n}$", "pre": ["stress_def", "rearrange"]},
    "thermal_strain": {"name": "温度変化による伸び（線膨張係数）", "pre": ["strain_def"]},
    "thermal_stress": {"name": "両端を固定した棒の熱応力", "pre": ["thermal_strain", "hooke", "compatibility"]},
    "stress_concentration": {"name": "応力集中係数", "pre": ["stress_def"]},
    "centrifugal_force": {"name": "遠心力", "pre": ["angular_velocity"]},
    "support_types": {"name": "支点の種類と反力", "pre": []},
    "shear_force_sign": {"name": "仮想断面のせん断力（符号の約束）", "pre": ["moment_balance"]},
    "bending_moment_sign": {"name": "仮想断面の曲げモーメント（符号の約束）", "pre": ["moment_balance"]},
    "moment_shear_relation": {"name": "せん断力と曲げモーメントの関係（傾き・極値）",
                              "pre": ["shear_force_sign", "bending_moment_sign"]},
    "double_integral": {"name": "領域の2重積分（積分の範囲）", "pre": ["integral_poly", "width_function"]},
    "bending_stiffness": {"name": "曲げ剛性とたわみ（寸法・材料を変えたとき）", "pre": ["cantilever_deflection"]},
    "uniform_strength": {"name": "平等強さのはり（断面の寸法を $x$ の関数に）", "pre": ["bending_stress"]},
    "deflection_equation": {"name": "たわみの基礎式を積分する", "pre": ["integral_poly", "bending_moment_sign"]},
    "boundary_condition": {"name": "境界条件（支点・端のたわみとたわみ角）", "pre": ["support_types"]},
    "superposition": {"name": "重ね合わせの原理（たわみ）", "pre": ["cantilever_deflection"]},
    "euler_buckling": {"name": "オイラーの座屈荷重（端の条件・長さ・断面）", "pre": ["moment_of_inertia"]},
    "slenderness": {"name": "細長比（断面二次半径）", "pre": ["moment_of_inertia"]},
    "stress_transformation": {"name": "斜めの断面の応力（一軸の引張）", "pre": ["stress_def", "force_components"]},
    "stress_components": {"name": "応力成分（面と向き・独立な数）", "pre": []},
    "mohr_circle": {"name": "モールの応力円（中心と半径）", "pre": ["stress_components"]},
    "principal_stress": {"name": "主応力（モールの応力円の両端）", "pre": ["mohr_circle"]},
    "max_shear_stress": {"name": "面内の最大せん断応力（モールの応力円の半径）", "pre": ["principal_stress"]},
    "generalized_hooke": {"name": "平面応力のひずみ（ポアソン比の効果）", "pre": ["hooke", "poisson_ratio"]},
    "elastic_relation": {"name": r"弾性係数の関係 $G=\frac{E}{2(1+\nu)}$", "pre": ["rearrange"]},
    "thin_wall_vessel": {"name": "薄肉容器の応力（円周方向・軸方向）", "pre": ["force_balance", "stress_def"]},
    "equivalent_moment": {"name": "相当曲げモーメント・相当ねじりモーメント", "pre": ["bending_stress", "torsion_stress"]},
    "yield_criterion": {"name": "降伏条件（トレスカ・ミーゼスの相当応力）", "pre": ["principal_stress"]},
}

# スキル名に書いてよい式（小テストの参考資料にあるもの。2026-12-05 ユーザー指示）。資料: 材料定数抜粋（3ME・4ME）・
# 平面応力参考資料・各種静定梁のたわみ（4ME）。記号は問題と同じものに読み替える（資料の J → I_p、D → EI、y_c はそのまま）。
# 式でない記号（$w(x)$・$b(y)$・$x$）はこの表に無くてよい。ねじれ角は資料と同じ縦棒の通る $\phi$（ϕ。丸まった \varphi は使わない。2026-12-09 ユーザー指摘）。資料にある式は増やしてよいが、無い式を足さない。
REFERENCE_FORMULAS = {
    r"\sigma=\frac{P}{A}", r"\tau=\frac{P}{A}", r"\varepsilon=\frac{\delta}{L}", r"\gamma=\frac{\delta}{L}",
    r"\sigma=E\varepsilon", r"\tau=G\gamma", r"\nu=-\frac{\varepsilon'}{\varepsilon}", r"G=\frac{E}{2(1+\nu)}",
    r"\sigma_a=\frac{\sigma_s}{n}", r"\phi=\frac{TL}{GI_p}", r"\tau=\frac{Tr}{I_p}=\frac{T}{Z_p}", r"Z_p=\frac{I_p}{R}",
    r"U=\frac{P^2L}{2AE}", r"U=\frac{P^2L}{2AG}", r"U=\frac{T^2L}{2GI_p}", r"U=\int\frac{M^2}{2EI}\,\mathrm{d}x",
    r"\sigma=\frac{M}{Z}", r"Z=\frac{I}{y_c}", r"I_p=2I", r"H=T\omega",
    r"\delta=\frac{PL^3}{3EI}", r"\delta=\frac{PL^3}{48EI}", r"I=\int_A y^2\,\mathrm{d}A", r"I_p=\int_A r^2\,\mathrm{d}A",
}


# URL の状態（estimate.encode_state）でのスキルの番号＝この並びの位置。記録に残るので、足すときは末尾へ（並べ替え・削除しない）。
SKILL_CODES = (
    "unit_conv", "rearrange", "fraction_add", "linear_system", "solve_equation", "area", "graph_poly",
    "force_balance", "dist_load", "stress_def", "strain_def", "hooke", "axial_deformation",
    "compatibility", "indeterminate_bar",
    # 2026-12-04
    "trig_ratio", "force_components", "joint_equilibrium", "integral_poly", "width_function",
    "centroid_shape", "centroid_composite", "centroid_integral", "shear_stress_def", "shear_hooke",
    "strain_energy", "strain_energy_axial", "strain_energy_shear", "impact_energy",
    # 2026-12-04 夜（graph_poly は次数ごとに分けた。番号を保つため上に残す＝SKILLS には無い）
    "graph_linear", "graph_quadratic", "graph_cubic",
    "potential_energy", "kinetic_energy", "angular_velocity", "rotational_energy", "power_torque",
    "spring_constant_bar", "impact_factor", "moment_of_force", "moment_balance", "moment_of_inertia",
    "parallel_axis", "section_modulus", "bending_stress", "polar_moment", "torsion_stress",
    # 2026-12-05
    "spring_constant_shear", "torsion_angle", "strain_energy_torsion", "cantilever_deflection", "strain_energy_bending",
    # 2026-12-05 断面二次モーメントを形で分けた
    "moi_rect", "moi_circle", "moi_triangle", "moi_hollow", "moi_h", "moi_t",
    # 2026-12-05 ポアソン比・曲げモーメントの分布の形。面積・断面二次モーメントの形ごとの項目（FACETS）
    "poisson_ratio", "moment_shape",
    "area/circle", "area/rect", "area/triangle", "moment_of_inertia/rect", "moment_of_inertia/circle",
    "moment_of_inertia/triangle", "moment_of_inertia/hollow", "moment_of_inertia/h", "moment_of_inertia/t",
    # 2026-12-05 未作成だったスキル（KeywordSkills.MISSING）を全部足した
    "allowable_stress", "thermal_strain", "thermal_stress", "stress_concentration", "centrifugal_force",
    "support_types", "shear_force_sign", "bending_moment_sign", "moment_shear_relation", "double_integral",
    "bending_stiffness", "uniform_strength", "deflection_equation", "boundary_condition", "superposition",
    "euler_buckling", "slenderness", "stress_transformation", "stress_components", "mohr_circle",
    "principal_stress", "max_shear_stress", "generalized_hooke", "elastic_relation", "thin_wall_vessel",
    "equivalent_moment", "yield_criterion",
    # 2026-12-08 極断面係数の中実軸・中空軸（FACETS）
    "polar_moment/solid", "polar_moment/hollow",
    # 2026-12-09 T形を断面二次モーメントの形の項目から平行軸の定理を用いた断面へ（moment_of_inertia/t は上に残す＝FACETS には無い）
    "composite_section",
    # 2026-12-15 節点のつり合いの式をトラスの部材の軸力から分けた
    "joint_balance",
    # 2026-12-15 節点に働く力の図（式の前段）
    "truss_member_force",
)

# 別のスキルへ移した id（読み込むときに記録を移す。estimate.clean_state）
MOVED = {"moment_of_inertia/t": "composite_section"}

# もう使わないスキルの id（記録・リンクの状態に残っていることがある。読み込むときは捨てる）
RETIRED = {"graph_poly", "moi_rect", "moi_circle", "moi_triangle", "moi_hollow", "moi_h", "moi_t"}
# 2026-12-05 に一度 moi_* に分けたが、見た目は1つに戻して形は FACETS にした（moi_* の記録は teacher が問題のクラスで戻す）

# 見た目は1つのスキルの中の、形ごとの項目（2026-12-05 ユーザー指示「内部にこっそり図形別パラメータ」）。id は「スキル/項目」。
# 問題の種類（Drill.VARIANTS）が使う項目を持ち、実力は項目ごとにも数える。画面のレベルは、根拠のある項目のレベルの最小
# （怪しい形が1つでもあれば低く出す。まだ解いていない形は数えない。estimate.levels）。回は項目のレベルの低い形を選んで出す。
FACETS: Dict[str, Dict[str, str]] = {
    "area": {"circle": "円", "rect": "長方形・正方形", "triangle": "三角形"},
    "moment_of_inertia": {"rect": "長方形", "circle": "円", "triangle": "三角形", "hollow": "中空円・箱形",
                          "h": "H形・I形"},
    # 2026-12-08 ユーザー指示「中空軸もいるのでは」
    "polar_moment": {"solid": "中実軸", "hollow": "中空軸"},
}
FACET_IDS = [f"{k}/{f}" for k, fs in FACETS.items() for f in fs]


def name(skill: str) -> str:
    """表示名。式は `$…$` の LaTeX（2026-12-05 ユーザー指示「スキル名に数式が入る場合は数式として表示」）。
    ページ（app.js・map.js）は KaTeX で描く。PDF・ログなど数式を描けない所は `plain_name()` を使う。"""
    return SKILLS[skill]["name"]


# plain() が知っている LaTeX（スキル名に使ってよいのはこれだけ。selftest が確かめる）。ほかに ^2〜^4・_x・_{…}・\frac{…}{…}・
# \sqrt{…}・\mathrm{d}。分数は \frac（インラインの大きさ。\dfrac は関連図の枠・文の行に収まらない。2026-12-05 ユーザーと決定）、
# √ の中は斜線のまま（√ に分数を入れると高すぎる）
_TEX_SYMBOLS = {r"\varepsilon": "ε", r"\phi": "ϕ", r"\sigma": "σ", r"\delta": "δ", r"\tau": "τ", r"\gamma": "γ",
                r"\lambda": "λ", r"\omega": "ω", r"\theta": "θ", r"\Sigma": "Σ", r"\pi": "π",
                r"\cos": " cos", r"\sin": " sin", r"\tan": " tan", r"\,": "", r"\nu": "ν", r"\int_A": "∫", r"\int": "∫"}
_SUPERSCRIPTS = {"2": "²", "3": "³", "4": "⁴"}


def _frac_plain(m) -> str:
    """\\frac{a}{b} → a/b。2文字以上の分母（数字だけを除く）と、+・− を含む分子は括弧でくくる（PL/(AE)・2πn/60）。"""
    a, b = m.group(1), m.group(2)
    if re.search(r"[+\-]", a):
        a = f"({a})"
    if len(re.findall(r"\w(?:_\w|\^\d)?", b)) > 1 and not b.isdigit():   # I_p は1文字と数える
        b = f"({b})"
    return f"{a}/{b}"


def plain(text: str) -> str:
    """`$…$` の LaTeX を Unicode の文字に直す（σ=P/A・I_p→Ip・x²・√(…)）。知らない命令は残る（selftest が NG にする）。"""
    out = []
    for i, part in enumerate(text.split("$")):
        if i % 2:
            part = part.replace(" ", "").replace(r"\mathrm{d}", "d")   # 式の中の空白は LaTeX では効かない
            for k in sorted(_TEX_SYMBOLS, key=len, reverse=True):
                part = part.replace(k, _TEX_SYMBOLS[k])
            # ½Pδ → Pδ/2（1/2Pδ は読み違えるので、係数の分数は後ろへ）
            part = re.sub(r"\\frac\{1\}\{(\d+)\}([^=]+)", r"\2/\1", part)
            part = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", _frac_plain, part)
            part = re.sub(r"_\{([^{}]*)\}|_(\w)", lambda m: m.group(1) or m.group(2), part)
            part = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", part)
            part = re.sub(r"\^([234])", lambda m: _SUPERSCRIPTS[m.group(1)], part)
        out.append(part)
    s = "".join(out)
    return re.sub(r"(?<=[（・])\s+|^\s+", "", s)


def plain_name(skill: str) -> str:
    return plain(SKILLS[skill]["name"])


def prerequisites(skill: str) -> List[str]:
    return list(SKILLS[skill]["pre"])


def prerequisites_for(skill: str, uses=None) -> List[str]:
    """その問題で実際に使った前提。"any"（次数のどれか1つ）のうち uses に入っているものだけを残す
    （uses にどれも無ければ全部。種類の無い問題・古い記録）。uses に入っている項目の facet_pre を足す（今は使っている項目なし）。"""
    pre, alts = SKILLS[skill]["pre"], SKILLS[skill].get("any", [])
    picked = [a for a in alts if uses and a in uses]
    out = [p for p in pre if p not in alts or not picked or p in picked]
    for f, extra in SKILLS[skill].get("facet_pre", {}).items():
        if uses and f"{skill}/{f}" in uses:
            out += [e for e in extra if e not in out]
    return out


def facet_name(fid: str) -> str:
    skill, f = fid.split("/", 1)
    return f"{plain_name(skill).split(' ')[0]}（{FACETS[skill][f]}）"


def ancestors(skill: str, uses=None) -> List[str]:
    """前提をたどれるところまで（近い順・重複なし）。uses を渡すと、形・次数はその問題で使ったものだけをたどる。"""
    out: List[str] = []
    frontier = prerequisites_for(skill, uses)
    while frontier:
        nxt = []
        for s in frontier:
            if s not in out and s != skill:
                out.append(s)
                nxt += prerequisites_for(s, uses)
        frontier = nxt
    return out


def _check_acyclic() -> None:
    assert len(set(SKILL_CODES)) == len(SKILL_CODES), "SKILL_CODES が重複している"
    for s in SKILLS:
        assert s in SKILL_CODES, f"{s} を SKILL_CODES の末尾に足す"
        assert s not in ancestors(s), f"スキルの前提が循環している: {s}"
        for p in SKILLS[s]["pre"]:
            assert p in SKILLS, f"{s} の前提 {p} が未定義"
        for p in SKILLS[s].get("any", []):
            assert p in SKILLS[s]["pre"], f"{s} の any の {p} が pre に無い"
        for f, extra in SKILLS[s].get("facet_pre", {}).items():
            assert f in FACETS.get(s, {}) and all(e in SKILLS for e in extra), f"{s} の facet_pre {f}"
    for fid in FACET_IDS:
        assert fid in SKILL_CODES, f"{fid} を SKILL_CODES の末尾に足す"


_check_acyclic()
