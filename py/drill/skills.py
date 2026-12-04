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
    "linear_system": {"name": "連立一次方程式", "pre": ["rearrange"]},
    # 力学
    "force_balance": {"name": "力のつり合い（軸力）", "pre": ["rearrange"]},
    # 材料力学（引張・圧縮）
    "stress_def": {"name": "応力の定義 σ=P/A", "pre": ["unit_conv", "rearrange"]},
    "strain_def": {"name": "ひずみの定義 ε=δ/L", "pre": ["unit_conv", "rearrange"]},
    "hooke": {"name": "フックの法則 σ=Eε", "pre": ["stress_def", "strain_def"]},
    "axial_deformation": {"name": "棒の伸び δ=PL/(AE)", "pre": ["hooke", "force_balance"]},
    "compatibility": {"name": "適合条件（変形のつながり）", "pre": ["axial_deformation"]},
}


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
    for s in SKILLS:
        assert s not in ancestors(s), f"スキルの前提が循環している: {s}"
        for p in SKILLS[s]["pre"]:
            assert p in SKILLS, f"{s} の前提 {p} が未定義"


_check_acyclic()
