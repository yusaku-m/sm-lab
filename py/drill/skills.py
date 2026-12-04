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
    "graph_poly": {"name": "1次・2次・3次関数のグラフ", "pre": []},
    # 力学
    "force_balance": {"name": "力のつり合い（軸力）", "pre": ["rearrange"]},
    "dist_load": {"name": "分布荷重の大きさ w(x)", "pre": ["graph_poly"]},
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
}


# URL の状態（estimate.encode_state）でのスキルの番号＝この並びの位置。記録に残るので、足すときは末尾へ（並べ替え・削除しない）。
SKILL_CODES = (
    "unit_conv", "rearrange", "fraction_add", "linear_system", "solve_equation", "area", "graph_poly",
    "force_balance", "dist_load", "stress_def", "strain_def", "hooke", "axial_deformation",
    "compatibility", "indeterminate_bar",
)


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
