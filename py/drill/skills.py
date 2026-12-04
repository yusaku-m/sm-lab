"""スキルとそのつながり（前提関係）。

間違えたら前提のスキルへ下りて確かめる（`session.Session`）。小テストの小問のキーワード（`packages/quiz/Keyword.py`）
から、そのキーワードに要るスキルへの対応はここではなく推定の側で持つ（まだ無い。一問一答バックログ）。
id は記録（drill_results の JSON・実力の表）に残るので変えない。
"""
from __future__ import annotations

from typing import Dict, List

SKILLS: Dict[str, dict] = {
    # 数学
    "unit_conv": {"name": "単位の換算（mm↔m・kN↔N・MPa=N/mm²・GPa）", "pre": []},
    "rearrange": {"name": "式の変形（移項・分数式）", "pre": []},
    "fraction_add": {"name": "分数の足し算（通分）", "pre": []},
    "linear_system": {"name": "連立一次方程式", "pre": ["rearrange"]},
    "solve_equation": {"name": "式を整理して解く（両辺に掛けて分母を払う・くくる）",
                       "pre": ["rearrange", "fraction_add", "linear_system"]},
    "area": {"name": "面積（円・長方形・三角形）", "pre": []},
    # 関数のグラフは次数ごと（2026-12-04 ユーザー指示。旧 graph_poly を分けた。記録の graph_poly は teacher が問題のクラスで振り分ける）
    "graph_linear": {"name": "1次関数のグラフ", "pre": []},
    "graph_quadratic": {"name": "2次関数のグラフ（平方完成・因数分解）", "pre": ["graph_linear"]},
    "graph_cubic": {"name": "3次関数のグラフ（x でくくって因数分解）", "pre": ["graph_quadratic"]},
    # 力学
    "force_balance": {"name": "力のつり合い（軸力）", "pre": ["rearrange"]},
    "dist_load": {"name": "分布荷重の大きさ w(x)", "pre": ["graph_linear"]},
    # 材料力学（引張・圧縮）
    "stress_def": {"name": "応力の定義 σ=P/A", "pre": ["unit_conv", "rearrange", "area"]},
    "strain_def": {"name": "ひずみの定義 ε=δ/L", "pre": ["unit_conv", "rearrange"]},
    "hooke": {"name": "フックの法則 σ=Eε", "pre": ["stress_def", "strain_def"]},
    "axial_deformation": {"name": "棒の伸び δ=PL/(AE)", "pre": ["hooke", "force_balance"]},
    # 適合条件は部材のつながり（一方が伸びた分だけ他方が縮む・同じだけ縮む）だけで決まり、伸びの式は要らない（2026-12-04 ユーザー指摘）。
    # 伸びの式 δ=PL/(AE) は、適合条件に入れて解く不静定の棒の前提にする。
    "compatibility": {"name": "適合条件（変形のつながり）", "pre": []},
    "indeterminate_bar": {"name": "不静定の棒を解く（つり合い＋適合条件）",
                          "pre": ["compatibility", "axial_deformation", "solve_equation"]},
    # 2026-12-04 追加（3ME 後期9週 図心・4ME 後期7〜8週 ひずみエネルギー・トラス）
    "trig_ratio": {"name": "三角比（sin・cos・tan と辺の長さ）", "pre": []},
    "force_components": {"name": "力の分解（分力 F cosθ・F sinθ）", "pre": ["trig_ratio"]},
    "joint_equilibrium": {"name": "節点のつり合い（トラスの部材の軸力）", "pre": ["force_components", "force_balance"]},
    "integral_poly": {"name": "多項式の定積分", "pre": ["fraction_add"]},
    "width_function": {"name": "直線的に変わる幅 b(y) の式", "pre": ["graph_linear"]},
    "centroid_shape": {"name": "基本の図形の図心の位置", "pre": []},
    "centroid_composite": {"name": "組み合わせた図形の図心 Σ(Ay)/ΣA", "pre": ["area", "centroid_shape"]},
    "centroid_integral": {"name": "積分で図心を求める（横の帯 dA=b(y)dy）",
                          "pre": ["integral_poly", "width_function", "centroid_composite"]},
    "shear_stress_def": {"name": "せん断応力の定義 τ=P/A（せん断面）", "pre": ["unit_conv", "rearrange", "area"]},
    "shear_hooke": {"name": "せん断ひずみと横弾性係数 τ=Gγ・λ=γL", "pre": ["shear_stress_def", "strain_def"]},
    "strain_energy": {"name": "ひずみエネルギー U=Pδ/2（荷重と変形の線の下の面積）", "pre": ["area"]},
    "strain_energy_axial": {"name": "棒のひずみエネルギー U=P²L/(2AE)", "pre": ["strain_energy", "axial_deformation"]},
    "strain_energy_shear": {"name": "せん断のひずみエネルギー U=P²L/(2AG)", "pre": ["strain_energy", "shear_hooke"]},
    "impact_energy": {"name": "衝撃のエネルギーの保存（落下・衝突）",
                      "pre": ["strain_energy", "potential_energy", "kinetic_energy"]},
    # 2026-12-04 夜に追加（衝撃荷重に要るエネルギー・回転、モーメント・曲げ・ねじり）
    "potential_energy": {"name": "位置エネルギー mgh", "pre": ["unit_conv"]},
    "kinetic_energy": {"name": "運動エネルギー mv²/2", "pre": ["unit_conv"]},
    "angular_velocity": {"name": "回転数と角速度 ω=2πn/60", "pre": ["unit_conv"]},
    "rotational_energy": {"name": "回転体の運動エネルギー Iω²/2", "pre": ["kinetic_energy", "angular_velocity"]},
    "power_torque": {"name": "動力 P=Tω", "pre": ["angular_velocity"]},
    "spring_constant_bar": {"name": "棒のばね定数 k=AE/L", "pre": ["axial_deformation"]},
    "impact_factor": {"name": "落下による最大の伸び δ=δst(1+√(1+2h/δst))", "pre": ["impact_energy", "solve_equation"]},
    "moment_of_force": {"name": "力のモーメント M=Fd（向きと符号）", "pre": ["unit_conv"]},
    "moment_balance": {"name": "モーメントのつり合い（はりの反力）", "pre": ["moment_of_force", "force_balance"]},
    "moment_of_inertia": {"name": "断面二次モーメント bh³/12・πd⁴/64", "pre": ["area"]},
    "parallel_axis": {"name": "平行軸の定理 I=I_G+Ae²", "pre": ["moment_of_inertia"]},
    "section_modulus": {"name": "断面係数 Z=I/e（bh²/6・πd³/32）", "pre": ["moment_of_inertia"]},
    "bending_stress": {"name": "曲げ応力 σ=M/Z", "pre": ["section_modulus", "unit_conv"]},
    "polar_moment": {"name": "断面二次極モーメント Ip=πd⁴/32・極断面係数 Zp=πd³/16", "pre": ["area"]},
    "torsion_stress": {"name": "ねじりのせん断応力 τ=Tr/Ip=T/Zp", "pre": ["polar_moment"]},
    # 2026-12-05 衝撃荷重を引張・せん断・ねじり・曲げに分けたときに足した（各変形のばね定数・ひずみエネルギー）
    "spring_constant_shear": {"name": "せん断のブロックのばね定数 k=AG/L", "pre": ["shear_hooke"]},
    "torsion_angle": {"name": "ねじれ角 φ=TL/(GIp)", "pre": ["polar_moment", "shear_hooke"]},
    "strain_energy_torsion": {"name": "ねじりのひずみエネルギー U=Tφ/2=T²L/(2GIp)", "pre": ["strain_energy", "torsion_angle"]},
    "cantilever_deflection": {"name": "はりのたわみの公式 PL³/(3EI)・PL³/(48EI)", "pre": ["moment_of_inertia"]},
    "strain_energy_bending": {"name": "曲げのひずみエネルギー U=Pδ/2・M²L/(2EI)", "pre": ["strain_energy", "cantilever_deflection"]},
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
)

# もう使わないスキルの id（記録・リンクの状態に残っていることがある。読み込むときは捨てる）
RETIRED = {"graph_poly"}


def name(skill: str) -> str:
    return SKILLS[skill]["name"]


def prerequisites(skill: str) -> List[str]:
    return list(SKILLS[skill]["pre"])


def ancestors(skill: str) -> List[str]:
    """前提をたどれるところまで（近い順・重複なし）。"""
    out: List[str] = []
    frontier = prerequisites(skill)
    while frontier:
        nxt = []
        for s in frontier:
            if s not in out:
                out.append(s)
                nxt += prerequisites(s)
        frontier = nxt
    return out


def _check_acyclic() -> None:
    assert len(set(SKILL_CODES)) == len(SKILL_CODES), "SKILL_CODES が重複している"
    for s in SKILLS:
        assert s in SKILL_CODES, f"{s} を SKILL_CODES の末尾に足す"
        assert s not in ancestors(s), f"スキルの前提が循環している: {s}"
        for p in SKILLS[s]["pre"]:
            assert p in SKILLS, f"{s} の前提 {p} が未定義"


_check_acyclic()
