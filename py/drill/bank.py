"""一問一答の問題（最初は不静定の組み合わせ棒に要るスキル）。

各クラスは `skills.SKILLS` の1つのスキルを確かめる。数値は seed から決まる。誤答の種類（`misconceptions` の名前・
選択肢の `code`）は記録に残るので、名前を変えるときは取り込み側も直す。
"""
from __future__ import annotations

import math
import random
from typing import Dict, List

from .core import Choice, Drill, register, tex_num, tex_sci


def _pick(rng: random.Random, lo: float, hi: float, step: float) -> float:
    n = int(round((hi - lo) / step))
    return round(lo + step * rng.randint(0, n), 10)


# ================================================================ 数学

@register
class UnitConversion(Drill):
    """単位の換算。10 の累乗の誤り（power10）がそのまま記録される。"""
    skill = "unit_conv"

    KINDS = [
        # (元の量の TeX, 元の単位, 答えの単位, 倍率, 値の範囲(lo, hi, step), 考え方)
        ("長さ", "mm", "m", 1e-3, (15, 950, 5), "$1\\ \\mathrm{mm} = 10^{-3}\\ \\mathrm{m}$"),
        ("荷重", "kN", "N", 1e3, (1.5, 95, 0.5), "$1\\ \\mathrm{kN} = 10^{3}\\ \\mathrm{N}$"),
        ("断面積", "mm^2", "m^2", 1e-6, (15, 950, 5),
         "$1\\ \\mathrm{mm^2} = (10^{-3}\\ \\mathrm{m})^2 = 10^{-6}\\ \\mathrm{m^2}$"),
        ("応力", "Pa", "MPa", 1e-6, (1.5e6, 9.5e8, 5e5), "$1\\ \\mathrm{MPa} = 10^{6}\\ \\mathrm{Pa}$"),
        ("縦弾性係数", "GPa", "MPa", 1e3, (69, 210, 1), "$1\\ \\mathrm{GPa} = 10^{3}\\ \\mathrm{MPa}$"),
        ("応力", "N/mm^2", "Pa", 1e6, (12, 480, 2),
         "$1\\ \\mathrm{N/mm^2} = 1\\ \\mathrm{N}/(10^{-3}\\ \\mathrm{m})^2 = 10^{6}\\ \\mathrm{Pa}$（$=1\\ \\mathrm{MPa}$）"),
    ]

    def generate(self, rng):
        self.kind = rng.choice(self.KINDS)
        name, u_from, u_to, factor, rng_val, _ = self.kind
        self.value = _pick(rng, *rng_val)
        self.answer = self.value * factor
        self.unit = u_to

    def prompt(self):
        name, u_from, u_to, *_ = self.kind
        return (f"{name} ${tex_num(self.value)}\\ \\mathrm{{{u_from}}}$ を "
                f"$\\mathrm{{{u_to}}}$ で表せ。")

    def explanation(self):
        name, u_from, u_to, factor, _, how = self.kind
        return [how, f"${tex_num(self.value)}\\ \\mathrm{{{u_from}}} = "
                     f"{tex_sci(self.answer, unit=u_to)}$"]


@register
class Rearrange(Drill):
    """分数式の移項。逆数にしてしまう（inverted）・掛けてしまう（multiplied）を見分ける。"""
    skill = "rearrange"

    FORMS = ["a=b/c:c", "a=b/c:b", "a=bc/d:d", "a=b/(cd):c"]

    def generate(self, rng):
        self.form = rng.choice(self.FORMS)
        self.a = _pick(rng, 1.5, 9.5, 0.5) * 10 ** rng.randint(0, 2)
        self.b = _pick(rng, 1.2, 9.8, 0.1) * 10 ** rng.randint(1, 3)
        self.c = _pick(rng, 1.5, 9.5, 0.5)
        self.d = _pick(rng, 2, 8, 1)
        a, b, c, d = self.a, self.b, self.c, self.d
        if self.form == "a=b/c:c":        # c = b/a
            self.answer, self._inv, self._mul = b / a, a / b, a * b
        elif self.form == "a=b/c:b":      # b = a c
            self.answer, self._inv, self._mul = a * c, a / c, c / a
        elif self.form == "a=bc/d:d":     # d = b c / a
            self.answer, self._inv, self._mul = b * c / a, a / (b * c), a * b * c
        else:                              # c = b/(a d)
            self.answer, self._inv, self._mul = b / (a * d), a * d / b, a * b * d

    def prompt(self):
        a, b, c, d = (tex_num(v) for v in (self.a, self.b, self.c, self.d))
        if self.form == "a=b/c:c":
            return f"$a = \\dfrac{{b}}{{c}}$ で $a = {a}$，$b = {b}$ のとき，$c$ を求めよ。"
        if self.form == "a=b/c:b":
            return f"$a = \\dfrac{{b}}{{c}}$ で $a = {a}$，$c = {c}$ のとき，$b$ を求めよ。"
        if self.form == "a=bc/d:d":
            return f"$a = \\dfrac{{bc}}{{d}}$ で $a = {a}$，$b = {b}$，$c = {c}$ のとき，$d$ を求めよ。"
        return f"$a = \\dfrac{{b}}{{cd}}$ で $a = {a}$，$b = {b}$，$d = {d}$ のとき，$c$ を求めよ。"

    def misconceptions(self):
        return {"inverted": self._inv, "multiplied": self._mul}

    def explanation(self):
        ans = tex_sci(self.answer)
        if self.form == "a=b/c:c":
            return ["両辺に $c$ を掛けて $ac = b$，両辺を $a$ で割って $c = \\dfrac{b}{a}$。", f"$c = {ans}$"]
        if self.form == "a=b/c:b":
            return ["両辺に $c$ を掛けて $b = ac$。", f"$b = {ans}$"]
        if self.form == "a=bc/d:d":
            return ["両辺に $d$ を掛けて $ad = bc$，両辺を $a$ で割って $d = \\dfrac{bc}{a}$。", f"$d = {ans}$"]
        return ["両辺に $cd$ を掛けて $acd = b$，両辺を $ad$ で割って $c = \\dfrac{b}{ad}$。", f"$c = {ans}$"]


@register
class LinearSystem(Drill):
    """2元の連立一次方程式（反力・組み合わせ棒の分担の形）。x と y の取り違え（swapped）を見分ける。"""
    skill = "linear_system"

    def generate(self, rng):
        self.s = _pick(rng, 12, 96, 2)          # x + y = s
        self.p = _pick(rng, 1.5, 6, 0.5)         # p x = q y
        self.q = _pick(rng, 1, 9, 1)
        if self.p == self.q:
            self.q += 1
        self.x = self.s * self.q / (self.p + self.q)
        self.y = self.s - self.x
        self.answer = self.x

    def prompt(self):
        return (f"$x + y = {tex_num(self.s)}$，${tex_num(self.p)}\\,x = {tex_num(self.q)}\\,y$ "
                f"を満たす $x$ を求めよ。")

    def misconceptions(self):
        return {"swapped": self.y}

    def explanation(self):
        p, q, s = tex_num(self.p), tex_num(self.q), tex_num(self.s)
        return [f"2つ目の式から $y = \\dfrac{{{p}}}{{{q}}}x$。1つ目の式に代入して "
                f"$\\left(1 + \\dfrac{{{p}}}{{{q}}}\\right)x = {s}$。",
                f"$x = {tex_sci(self.x)}$（このとき $y = {tex_sci(self.y)}$）"]


# ================================================================ 力のつり合い

@register
class AxialForceBalance(Drill):
    """段のある棒の軸力。荷重を足してしまう（added）・符号（sign）を見分ける。"""
    skill = "force_balance"

    def generate(self, rng):
        self.p1 = _pick(rng, 5, 60, 1)       # 右端 B に右向き
        self.p2 = _pick(rng, 5, 90, 1)       # 中間 C に左向き
        if self.p1 == self.p2:
            self.p2 += 3
        self.answer = self.p1 - self.p2      # 区間 AC の軸力（引張を正）
        self.unit = "kN"

    def prompt(self):
        return ("左端 A を壁に固定した棒 AB の右端 B に右向きの力 "
                f"$P_1 = {tex_num(self.p1)}\\ \\mathrm{{kN}}$，中間の点 C に左向きの力 "
                f"$P_2 = {tex_num(self.p2)}\\ \\mathrm{{kN}}$ を加える。"
                "区間 AC の軸力（引張を正）を求めよ。")

    def misconceptions(self):
        return {"added": self.p1 + self.p2}

    def explanation(self):
        return ["区間 AC に仮想断面を入れ，右側（自由端 B を含む側）のつり合いを考える（壁の反力を求めずに済む）。",
                "右側の部分に働く力は，断面の軸力 $N_{AC}$（引張なら左向き）・$P_2$（左向き）・$P_1$（右向き）。"
                "右向きを正として $-N_{AC} - P_2 + P_1 = 0$。",
                f"$N_{{AC}} = P_1 - P_2 = {tex_sci(self.answer, unit='kN')}$"
                + ("（負なので圧縮）" if self.answer < 0 else "（正なので引張）")]


# ================================================================ 材料力学

def _area_circle(d):
    return math.pi * d ** 2 / 4


@register
class StressDefinition(Drill):
    """丸棒の垂直応力。断面積を πd²（diameter_as_radius）・πd²/2 にする誤り、kN のまま（power10）を見分ける。"""
    skill = "stress_def"
    unit = "MPa"

    def generate(self, rng):
        self.d = _pick(rng, 8, 40, 2)            # mm
        self.p = _pick(rng, 2, 60, 1)            # kN
        self.answer = self.p * 1e3 / _area_circle(self.d)

    def prompt(self):
        return (f"直径 $d = {tex_num(self.d)}\\ \\mathrm{{mm}}$ の丸棒に引張荷重 "
                f"$P = {tex_num(self.p)}\\ \\mathrm{{kN}}$ を加える。断面に生じる垂直応力を求めよ。")

    def misconceptions(self):
        return {"diameter_as_radius": self.p * 1e3 / (math.pi * self.d ** 2),
                "area_half": self.p * 1e3 / (math.pi * self.d ** 2 / 2)}

    def explanation(self):
        a = _area_circle(self.d)
        return [f"断面積 $A = \\dfrac{{\\pi d^2}}{{4}} = {tex_sci(a, 3, 'mm^2')}$",
                f"$\\sigma = \\dfrac{{P}}{{A}} = \\dfrac{{{tex_num(self.p * 1e3)}\\ \\mathrm{{N}}}}"
                f"{{{tex_sci(a, 3, 'mm^2')}}} = {tex_sci(self.answer, unit='MPa')}$"
                "（$\\mathrm{N/mm^2} = \\mathrm{MPa}$）"]


@register
class StrainDefinition(Drill):
    """縦ひずみ。L/δ（inverted）・m と mm の混在（power10）を見分ける。"""
    skill = "strain_def"

    def generate(self, rng):
        self.l_m = _pick(rng, 0.5, 4.0, 0.1)    # m
        self.delta = _pick(rng, 0.12, 2.4, 0.02)  # mm
        self.answer = self.delta / (self.l_m * 1e3)

    def prompt(self):
        return (f"長さ $L = {tex_num(self.l_m)}\\ \\mathrm{{m}}$ の棒が "
                f"$\\delta = {tex_num(self.delta)}\\ \\mathrm{{mm}}$ 伸びた。縦ひずみ $\\varepsilon$ を求めよ。")

    def misconceptions(self):
        return {"inverted": self.l_m * 1e3 / self.delta}

    def explanation(self):
        return ["単位をそろえる: $L = " + tex_num(self.l_m * 1e3) + "\\ \\mathrm{mm}$",
                f"$\\varepsilon = \\dfrac{{\\delta}}{{L}} = \\dfrac{{{tex_num(self.delta)}}}{{{tex_num(self.l_m * 1e3)}}}"
                f" = {tex_sci(self.answer)}$（単位なし）"]


@register
class HookeLaw(Drill):
    """フックの法則。σ=ε/E（inverted）・GPa のまま（power10）を見分ける。"""
    skill = "hooke"
    unit = "MPa"

    MATERIALS = [("軟鋼", 206), ("アルミニウム合金", 69), ("銅", 118), ("チタン合金", 106)]

    def generate(self, rng):
        self.mat, self.e_gpa = rng.choice(self.MATERIALS)
        self.eps = _pick(rng, 1.2, 9.5, 0.1) * 1e-4
        self.answer = self.e_gpa * 1e3 * self.eps

    def prompt(self):
        return (f"縦弾性係数 $E = {tex_num(self.e_gpa)}\\ \\mathrm{{GPa}}$ の{self.mat}の棒に，縦ひずみ "
                f"$\\varepsilon = {tex_num(self.eps)}$ が生じている。垂直応力を求めよ。")

    def misconceptions(self):
        return {"inverted": self.eps / (self.e_gpa * 1e3)}

    def explanation(self):
        return [f"$E = {tex_num(self.e_gpa)}\\ \\mathrm{{GPa}} = {tex_num(self.e_gpa * 1e3)}\\ \\mathrm{{MPa}}$",
                f"$\\sigma = E\\varepsilon = {tex_num(self.e_gpa * 1e3)} \\times {tex_num(self.eps)} = "
                f"{tex_sci(self.answer, unit='MPa')}$"]


@register
class AxialDeformation(Drill):
    """棒の伸び δ=PL/(AE)。直径を半径に（diameter_as_radius）・単位（power10）を見分ける。"""
    skill = "axial_deformation"
    unit = "mm"

    MATERIALS = [("軟鋼", 206), ("アルミニウム合金", 69), ("銅", 118)]

    def generate(self, rng):
        self.mat, self.e_gpa = rng.choice(self.MATERIALS)
        self.d = _pick(rng, 10, 40, 2)            # mm
        self.l = _pick(rng, 400, 3000, 100)       # mm
        self.p = _pick(rng, 5, 80, 1)             # kN
        self.answer = self.p * 1e3 * self.l / (_area_circle(self.d) * self.e_gpa * 1e3)

    def prompt(self):
        return (f"直径 $d = {tex_num(self.d)}\\ \\mathrm{{mm}}$，長さ $L = {tex_num(self.l)}\\ \\mathrm{{mm}}$ の"
                f"{self.mat}（$E = {tex_num(self.e_gpa)}\\ \\mathrm{{GPa}}$）の丸棒に引張荷重 "
                f"$P = {tex_num(self.p)}\\ \\mathrm{{kN}}$ を加える。棒の伸び $\\delta$ を求めよ。")

    def misconceptions(self):
        return {"diameter_as_radius": self.p * 1e3 * self.l / (math.pi * self.d ** 2 * self.e_gpa * 1e3)}

    def explanation(self):
        a = _area_circle(self.d)
        return ["$\\sigma = E\\varepsilon$ に $\\sigma = P/A$，$\\varepsilon = \\delta/L$ を入れて "
                "$\\delta = \\dfrac{PL}{AE}$。単位は N・mm・MPa（$=\\mathrm{N/mm^2}$）にそろえる。",
                f"$A = \\dfrac{{\\pi d^2}}{{4}} = {tex_sci(a, 3, 'mm^2')}$，"
                f"$E = {tex_num(self.e_gpa * 1e3)}\\ \\mathrm{{MPa}}$",
                f"$\\delta = \\dfrac{{{tex_num(self.p * 1e3)} \\times {tex_num(self.l)}}}"
                f"{{{tex_sci(a, 3)} \\times {tex_num(self.e_gpa * 1e3)}}} = {tex_sci(self.answer, unit='mm')}$"]


@register
class Compatibility(Drill):
    """不静定の棒の適合条件を選ぶ。並列と直列の取り違え・つり合いの式を選ぶ誤りを見分ける。"""
    skill = "compatibility"
    answer_type = "choice"

    def generate(self, rng):
        self.case = rng.choice(["parallel", "series"])
        if self.case == "parallel":
            self.choices = [
                Choice("", "$\\delta_1 = \\delta_2$", ""),
                Choice("", "$\\delta_1 + \\delta_2 = 0$", "series_parallel"),
                Choice("", "$N_1 = N_2$", "force_equal"),
                Choice("", "$N_1 + N_2 = P$", "equilibrium"),
            ]
        else:
            self.choices = [
                Choice("", "$\\delta_1 + \\delta_2 = 0$", ""),
                Choice("", "$\\delta_1 = \\delta_2$", "series_parallel"),
                Choice("", "$N_1 = N_2$", "force_equal"),
                Choice("", "$R_A + R_B = P$", "equilibrium"),
            ]

    def prompt(self):
        if self.case == "parallel":
            return ("長さの等しい丸棒（部材1）とそれを囲む円筒（部材2）を，両端の剛体板ではさんで圧縮荷重 $P$ を加える。"
                    "部材 $i$ の縮み（伸びを正）を $\\delta_i$，軸力を $N_i$ とするとき，適合条件（変形の条件）はどれか。")
        return ("両端 A・B を壁に固定した段付き棒の段の位置 C に，軸方向の荷重 $P$ を加える。"
                "区間 AC（部材1）・CB（部材2）の伸びを $\\delta_1$・$\\delta_2$，軸力を $N_1$・$N_2$，"
                "壁の反力を $R_A$・$R_B$ とするとき，適合条件（変形の条件）はどれか。")

    def explanation(self):
        if self.case == "parallel":
            return ["両端が同じ剛体板に接しているので，2つの部材は同じだけ縮む: $\\delta_1 = \\delta_2$。",
                    "$N_1 + N_2 = P$ はつり合いの式（適合条件と組み合わせて $N_1$・$N_2$ を求める）。"]
        return ["両端が壁で動かないので，棒全体の伸びは 0: $\\delta_1 + \\delta_2 = 0$（一方が伸びた分だけ他方が縮む）。",
                "$R_A + R_B = P$ はつり合いの式（適合条件と組み合わせて反力を求める）。"]


def drills_for(skill: str) -> List[type]:
    """そのスキルを確かめる問題のクラス（登録順）。"""
    from .core import REGISTRY
    return [c for c in REGISTRY.values() if c.skill == skill]
