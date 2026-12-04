"""一問一答の問題（最初は不静定の組み合わせ棒に要るスキル）。

各クラスは `skills.SKILLS` の1つのスキルを確かめる。数値は seed から決まる。誤答の種類（`misconceptions` の名前・
選択肢の `code`）は記録に残るので、名前を変えるときは取り込み側も直す。
"""
from __future__ import annotations

import math
import random
from typing import Dict, List

from . import svgfig as G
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
    """式の変形（移項・分数式）。逆数にする（inverted）・掛けてしまう（multiplied）・引き算にする（subtracted）を見分ける。"""
    skill = "rearrange"

    # (元の式, 求める文字, 正解, [(誤解, 式), ...])
    FORMS = [
        (r"a = \dfrac{b}{c}", "c", r"\dfrac{b}{a}",
         [("inverted", r"\dfrac{a}{b}"), ("multiplied", "ab"), ("subtracted", "b - a")]),
        (r"a = \dfrac{b}{c}", "b", "ac",
         [("inverted", r"\dfrac{c}{a}"), ("divided", r"\dfrac{a}{c}"), ("added", "a + c")]),
        (r"a = \dfrac{bc}{d}", "d", r"\dfrac{bc}{a}",
         [("inverted", r"\dfrac{a}{bc}"), ("multiplied", "abc"), ("subtracted", "bc - a")]),
        (r"\sigma = E\dfrac{\delta}{L}", r"\delta", r"\dfrac{\sigma L}{E}",
         [("inverted", r"\dfrac{EL}{\sigma}"), ("multiplied", r"\dfrac{\sigma E}{L}"), ("divided", r"\dfrac{\sigma}{EL}")]),
        (r"\sigma = \dfrac{P}{A}", "A", r"\dfrac{P}{\sigma}",
         [("inverted", r"\dfrac{\sigma}{P}"), ("multiplied", r"\sigma P"), ("subtracted", r"P - \sigma")]),
        (r"\delta = \dfrac{PL}{AE}", "A", r"\dfrac{PL}{\delta E}",
         [("inverted", r"\dfrac{\delta E}{PL}"), ("multiplied", r"\dfrac{\delta PL}{E}"), ("divided", r"\dfrac{P}{\delta EL}")]),
    ]

    def generate(self, rng):
        self.form = rng.choice(self.FORMS)
        eq, var, right, wrongs = self.form
        self.choices = [Choice("", f"${var} = {right}$", "")] + [
            Choice("", f"${var} = {w}$", code) for code, w in wrongs]

    def prompt(self):
        eq, var, *_ = self.form
        return f"${eq}$ を ${var}$ について解いた式はどれか。"

    def explanation(self):
        eq, var, right, _ = self.form
        return ["分母にある文字は，両辺に掛けて分母を払ってから，残りの文字で両辺を割る。",
                f"${eq}$ より ${var} = {right}$"]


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


# ================================================================ 図（材料力学）

def _lab(x, y, s, sub="", val="", anchor="middle", color=G.INK, size=14):
    return G.text(x, y, G.sym(s, sub, val), size, anchor, color, italic=False)


def _name(x, y, s, size=13):
    return G.text(x, y, s, size, italic=False)


def _round_bar(x1, x2, yc, d_label, p_label="", L_label="", w=400):
    """両端を引っ張る丸棒（側面）と断面の円。"""
    body = G.rod(x1, x2, yc, 34)
    body += G.arrow(x1, yc, x1 - 42, yc, G.BLUE, 1.8) + G.arrow(x2, yc, x2 + 42, yc, G.BLUE, 1.8)
    body += _lab(x1 - 22, yc - 10, "P", color=G.BLUE, size=13)
    body += _lab(x2 + 4, yc - 10, "P", "", p_label, "start", G.BLUE, 13) if p_label else _lab(x2 + 22, yc - 10, "P", color=G.BLUE, size=13)
    if L_label:
        body += G.dim(x1, x2, yc + 40, "") + _lab((x1 + x2) / 2, yc + 35, "L", "", L_label, size=13)
    cx = w - 40
    body += f'<circle cx="{cx}" cy="{yc}" r="17" fill="#dfe5e8" stroke="{G.INK}" stroke-width="1.6"/>'
    body += G.dim(cx - 17, cx + 17, yc + 32, "") + _lab(cx, yc + 50, "d", "", d_label, size=13)
    body += G.text(cx, yc - 26, "断面", 11, color=G.MUTED, italic=False)
    return body


def _fig_parallel(dim_l=False):
    """剛体板ではさんだ丸棒（1）と円筒（2）。円筒は縦に切った断面で描く。"""
    body = G.rect(60, 40, 160, 14, "#c9d2d8") + G.rect(60, 146, 160, 14, "#c9d2d8")
    body += G.rect(80, 54, 18, 92, "#dfe5e8") + G.rect(182, 54, 18, 92, "#dfe5e8")
    body += G.rect(122, 54, 36, 92)
    body += G.arrow(140, 4, 140, 39, G.BLUE, 1.8) + G.arrow(140, 196, 140, 161, G.BLUE, 1.8)
    body += _lab(152, 22, "P", anchor="start", color=G.BLUE) + _lab(152, 188, "P", anchor="start", color=G.BLUE)
    body += _name(140, 104, "1") + _name(89, 104, "2") + _name(191, 104, "2")
    body += G.text(232, 52, "剛体板", 11, "start", G.MUTED, italic=False)
    body += G.text(232, 104, "円筒の断面", 11, "start", G.MUTED, italic=False)
    if dim_l:
        body += G.vdim(48, 54, 146, "") + _lab(42, 104, "L", anchor="end")
    return G.svg(300, 200, body)


def _fig_series(stepped, a_b=False):
    """両端を壁に固定した棒 A–C–B と、C に右向きの荷重 P。"""
    xa, xc, xb, yc = 40, 170, 300, 70
    h1, h2 = (34, 20) if stepped else (24, 24)
    body = G.wall(xa, yc - 40, yc + 40, "left") + G.wall(xb, yc - 40, yc + 40, "right")
    body += G.rod(xa, xc, yc, h1) + G.rod(xc, xb, yc, h2)
    body += G.rect(xc - 4, yc - 25, 8, 50, "#c9d2d8")
    body += G.arrow(xc - 54, yc - 21, xc - 5, yc - 21, G.BLUE, 1.6) + G.arrow(xc - 54, yc + 21, xc - 5, yc + 21, G.BLUE, 1.6)
    body += _lab(xc - 58, yc - 17, "P", anchor="end", color=G.BLUE)
    body += _name(xa + 8, yc + 58, "A") + _name(xc, yc + 58, "C") + _name(xb - 8, yc + 58, "B")
    if stepped:
        body += _name((xa + xc) / 2 - 25, yc + 36, "1") + _name((xc + xb) / 2, yc + 28, "2")
    if a_b:
        body += G.dim(xa, xc, yc + 78, "") + _lab((xa + xc) / 2, yc + 73, "a")
        body += G.dim(xc, xb, yc + 78, "") + _lab((xc + xb) / 2, yc + 73, "b")
    return G.svg(340, 160 if a_b else 140, body)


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
        self.figure = self._figure()

    def _figure(self):
        xa, xc, xb, yc = 40, 170, 280, 62
        body = G.wall(xa, yc - 34, yc + 34, "left") + G.rod(xa, xb, yc, 18)
        body += G.rect(xc - 4, yc - 17, 8, 34, "#c9d2d8")
        body += G.arrow(xc + 50, yc - 13, xc + 5, yc - 13, G.BLUE, 1.6) + G.arrow(xc + 50, yc + 13, xc + 5, yc + 13, G.BLUE, 1.6)
        body += _lab(xc + 8, yc - 24, "P", "2", f"{tex_num(self.p2)} kN", "start", G.BLUE, 13)
        body += G.arrow(xb, yc, xb + 46, yc, G.BLUE, 1.8)
        body += _lab(xb + 6, yc + 22, "P", "1", f"{tex_num(self.p1)} kN", "start", G.BLUE, 13)
        body += _name(xa + 8, yc + 46, "A") + _name(xc, yc + 46, "C") + _name(xb, yc + 46, "B")
        return G.svg(400, 125, body)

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
        self.figure = G.svg(400, 125, _round_bar(70, 225, 52, f"{tex_num(self.d)} mm", f"{tex_num(self.p)} kN"))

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
        yc = 50
        body = G.wall(40, yc - 30, yc + 30, "left") + G.rod(40, 250, yc, 20)
        body += G.rect(250, yc - 10, 40, 20, "none", G.RED, 1.2, "5 3")
        body += G.dim(40, 250, yc + 34, "") + _lab(145, yc + 29, "L", "", f"{tex_num(self.l_m)} m", size=13)
        body += G.dim(250, 290, yc - 22, "", G.RED) + _lab(270, yc - 27, "δ", "", "", color=G.RED, size=13)
        body += G.text(270, yc + 56, f"δ = {tex_num(self.delta)} mm（伸びは誇張）", 11, "middle", G.MUTED, italic=False)
        self.figure = G.svg(340, 115, body)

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
        ox, oy, ex, ey = 40, 160, 230, 25
        x0, y0 = 150, 70     # ε の点（線上）
        body = G.arrow(ox - 6, oy, ex + 14, oy, G.MUTED, 1.2, 6) + G.arrow(ox, oy + 6, ox, ey - 6, G.MUTED, 1.2, 6)
        body += _lab(ex + 16, oy + 4, "ε", anchor="start", color=G.MUTED) + _lab(ox, ey - 10, "σ", color=G.MUTED)
        body += G.text(ox - 6, oy + 15, "O", 11, color=G.MUTED)
        body += G.line(ox, oy, 205, oy - (oy - y0) * (205 - ox) / (x0 - ox), G.BLUE, 2.4)
        body += G.line(x0, oy, x0, y0, G.RED, 1.2, "4 3") + G.line(x0, y0, ox, y0, G.RED, 1.2, "4 3") + G.dot(x0, y0, 3, G.RED)
        k = round(self.eps * 1e4, 1)
        body += _lab(x0, oy + 18, "ε", "", f"{k:g} × 10⁻⁴", color=G.RED, size=12)
        body += G.text(ox - 6, y0 + 5, "?", 14, "end", G.RED, italic=False)
        body += _lab(x0 + 18, y0 + 30, "E", "", f"{tex_num(self.e_gpa)} GPa", "start", G.BLUE, 12)
        self.figure = G.svg(270, 185, body)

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
        self.figure = G.svg(400, 140, _round_bar(70, 225, 52, f"{tex_num(self.d)} mm", f"{tex_num(self.p)} kN",
                                                  f"{tex_num(self.l)} mm"))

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
        self.figure = _fig_parallel() if self.case == "parallel" else _fig_series(stepped=True)

    def prompt(self):
        if self.case == "parallel":
            return ("長さの等しい丸棒（部材1）とそれを囲む円筒（部材2）を，両端の剛体板ではさんで圧縮荷重 $P$ を加える。"
                    "部材 $i$ の伸び（縮みは負）を $\\delta_i$，軸力を $N_i$ とするとき，適合条件（変形の条件）はどれか。")
        return ("両端 A・B を壁に固定した段付き棒の段の位置 C に，軸方向の荷重 $P$ を加える。"
                "区間 AC（部材1）・CB（部材2）の伸びを $\\delta_1$・$\\delta_2$，軸力を $N_1$・$N_2$，"
                "壁の反力を $R_A$・$R_B$ とするとき，適合条件（変形の条件）はどれか。")

    def explanation(self):
        if self.case == "parallel":
            return ["両端が同じ剛体板に接しているので，2つの部材は同じだけ縮む: $\\delta_1 = \\delta_2$。",
                    "$N_1 + N_2 = P$ はつり合いの式（適合条件と組み合わせて $N_1$・$N_2$ を求める）。"]
        return ["両端が壁で動かないので，棒全体の伸びは 0: $\\delta_1 + \\delta_2 = 0$（一方が伸びた分だけ他方が縮む）。",
                "$R_A + R_B = P$ はつり合いの式（適合条件と組み合わせて反力を求める）。"]


# ================================================================ 面積

@register
class Area(Drill):
    """円・長方形・三角形の面積の式。周の長さ（perimeter）・1/2 の付け忘れ（no_half）・直径を半径に（diameter_as_radius）を見分ける。"""
    skill = "area"

    SHAPES = {
        "circle_d": ("直径 $d$ の円", r"\dfrac{\pi d^2}{4}",
                     [("diameter_as_radius", r"\pi d^2"), ("area_half", r"\dfrac{\pi d^2}{2}"), ("perimeter", r"\pi d")]),
        "circle_r": ("半径 $r$ の円", r"\pi r^2",
                     [("perimeter", r"2\pi r"), ("radius_as_diameter", r"\dfrac{\pi r^2}{4}"), ("wrong", r"2\pi r^2")]),
        "rect": ("幅 $b$，高さ $h$ の長方形", "bh",
                 [("perimeter", "2(b + h)"), ("half", r"\dfrac{bh}{2}"), ("added", "b + h")]),
        "tri": ("底辺 $b$，高さ $h$ の三角形", r"\dfrac{bh}{2}",
                [("no_half", "bh"), ("third", r"\dfrac{bh}{3}"), ("added", r"\dfrac{b + h}{2}")]),
    }

    def generate(self, rng):
        self.shape = rng.choice(sorted(self.SHAPES))
        name, right, wrongs = self.SHAPES[self.shape]
        self.choices = [Choice("", f"$A = {right}$", "")] + [Choice("", f"$A = {w}$", c) for c, w in wrongs]
        self.figure = self._figure(rng)

    def _figure(self, rng):
        if self.shape.startswith("circle"):
            body = '<circle cx="90" cy="80" r="56" fill="#fff" stroke="#1d2932" stroke-width="1.6"/>'
            body += G.line(90, 80, 90, 80, w=3)
            if self.shape == "circle_d":
                body += G.arrow(90, 80, 34, 80, w=1, head=6) + G.arrow(90, 80, 146, 80, w=1, head=6) + G.text(90, 74, "d")
            else:
                body += f'<circle cx="90" cy="80" r="2.2" fill="#1d2932"/>' + G.arrow(90, 80, 130, 40, w=1, head=6) + G.text(104, 56, "r")
            return G.svg(180, 160, body)
        if self.shape == "rect":
            body = G.polygon([(30, 30), (150, 30), (150, 110), (30, 110)])
            body += G.dim(30, 150, 132, "b") + G.vdim(18, 30, 110, "h")
            return G.svg(180, 150, body)
        top = rng.choice([50, 90, 130])
        body = G.polygon([(30, 110), (150, 110), (top, 30)])
        body += G.line(top, 30, top, 110, dash="4 3", w=1) + G.dim(30, 150, 132, "b") + G.text(top + 10, 76, "h", anchor="start")
        return G.svg(180, 150, body)

    def prompt(self):
        return f"{self.SHAPES[self.shape][0]}の面積 $A$ はどれか。"

    def explanation(self):
        name, right, _ = self.SHAPES[self.shape]
        notes = {"circle_d": "半径は $d/2$ なので $A = \\pi (d/2)^2 = \\dfrac{\\pi d^2}{4}$。$\\pi d$ は円周の長さ。",
                 "circle_r": "$A = \\pi r^2$。$2\\pi r$ は円周の長さ。",
                 "rect": "$A = bh$。$2(b+h)$ は周の長さ。",
                 "tri": "同じ底辺・高さの長方形の半分なので $A = \\dfrac{bh}{2}$。"}
        return [notes[self.shape]]


# ================================================================ 関数のグラフ

def _coef(a, first=False, var=""):
    """係数 a を TeX で（1 は省略、0.5 は 1/2）。"""
    sign = "-" if a < 0 else ("" if first else "+")
    m = abs(a)
    if abs(m - 0.5) < 1e-9:
        body = r"\dfrac{1}{2}" + var
    elif abs(m - 0.25) < 1e-9:
        body = r"\dfrac{1}{4}" + var
    elif abs(m - 1) < 1e-9 and var:
        body = var
    else:
        body = tex_num(m) + var
    return f"{sign} {body}".strip() if not first else f"{sign}{body}"


def _poly_tex(coefs):
    """[c3, c2, c1, c0] のうち 0 でない項を並べる。"""
    terms = []
    for p, c in zip(range(len(coefs) - 1, -1, -1), coefs):
        if abs(c) < 1e-12:
            continue
        var = "" if p == 0 else ("x" if p == 1 else f"x^{p}")
        terms.append(_coef(c, first=not terms, var=var))
    return " ".join(terms) if terms else "0"


def _factor_tex(r):
    return "x" if r == 0 else (f"(x - {tex_num(r)})" if r > 0 else f"(x + {tex_num(-r)})")


class _GraphDrill(Drill):
    """グラフを選ぶ問題。`candidates()` が [(誤解, 関数)] を返し（先頭が正解）、見た目が違う4つを選択肢にする。"""
    skill = "graph_poly"

    def generate(self, rng):
        self.pick(rng)
        cands = self.candidates()
        xs = [-2.5 + 0.1 * i for i in range(51)]
        chosen = []
        for code, f in cands:
            if all(max(abs(f(x) - g(x)) for x in xs) > 0.4 for _, g in chosen):
                chosen.append((code, f))
            if len(chosen) == 4:
                break
        ylim = max(1.5, max(abs(f(x)) for _, f in chosen for x in xs if abs(x) <= 2.5))
        ylim = min(ylim, 6.0) * 1.1
        self.choices = [Choice("", "", code, G.plot([(f, G.BLUE)], y_lim=ylim)) for code, f in chosen]

    def prompt(self):
        return f"$y = {self.formula()}$ のグラフはどれか。"


@register
class GraphLinear(_GraphDrill):
    """1次関数。傾きの符号（slope_sign）・切片の符号（intercept_sign）を見分ける。"""

    def pick(self, rng):
        self.a = rng.choice([-2, -1, -0.5, 0.5, 1, 2])
        self.b = rng.choice([-2, -1, 1, 2])

    def formula(self):
        return _poly_tex([self.a, self.b])

    def candidates(self):
        a, b = self.a, self.b
        return [("", lambda x: a * x + b), ("slope_sign", lambda x: -a * x + b),
                ("intercept_sign", lambda x: a * x - b), ("sign", lambda x: -a * x - b)]

    def explanation(self):
        return [f"傾きが ${tex_num(self.a)}$ なので{'右上がり' if self.a > 0 else '右下がり'}，"
                f"$x = 0$ のとき $y = {tex_num(self.b)}$（$y$ 切片）。"]


@register
class GraphQuadratic(_GraphDrill):
    """2次関数。上に凸か下に凸か（concavity）・頂点の左右（vertex_side）・頂点の高さ（vertex_height）を見分ける。"""

    def pick(self, rng):
        self.a = rng.choice([-1, -0.5, 0.5, 1])
        self.p = rng.choice([-1, 1])
        self.q = rng.choice([-1, 1, 2])

    def formula(self):
        a, p, q = self.a, self.p, self.q
        return _poly_tex([a, -2 * a * p, a * p * p + q])

    def candidates(self):
        a, p, q = self.a, self.p, self.q
        return [("", lambda x: a * (x - p) ** 2 + q), ("concavity", lambda x: -a * (x - p) ** 2 + q),
                ("vertex_side", lambda x: a * (x + p) ** 2 + q), ("vertex_height", lambda x: a * (x - p) ** 2 - q),
                ("sign", lambda x: -(a * (x - p) ** 2 + q))]

    def explanation(self):
        a, p, q = self.a, self.p, self.q
        return [f"平方完成すると $y = {_coef(a, True)}{_factor_tex(p)}^2 {_coef(q)}$。",
                f"$x^2$ の係数が{'正なので下に凸（谷形）' if a > 0 else '負なので上に凸（山形）'}，"
                f"頂点は $(x, y) = ({tex_num(p)}, {tex_num(q)})$。"]


@register
class GraphCubic(_GraphDrill):
    """3次関数（因数分解した形）。符号（sign）・左右反転（mirror）・x 軸との交点（roots）を見分ける。"""

    def pick(self, rng):
        self.a = rng.choice([-0.5, -0.25, 0.25, 0.5])
        self.r = sorted(rng.sample([-2, -1, 0, 1, 2], 3))
        others = [v for v in [-2, -1, 0, 1, 2] if v not in self.r]
        self.r2 = sorted(self.r[:2] + [others[0]])

    def formula(self):
        return _coef(self.a, True) + "".join(_factor_tex(v) for v in self.r)

    def candidates(self):
        a, (r1, r2, r3), (s1, s2, s3) = self.a, self.r, self.r2
        f = lambda x: a * (x - r1) * (x - r2) * (x - r3)
        return [("", f), ("sign", lambda x: -f(x)), ("mirror", lambda x: f(-x)),
                ("roots", lambda x: a * (x - s1) * (x - s2) * (x - s3)), ("roots", lambda x: -f(-x))]

    def explanation(self):
        roots = "，".join(tex_num(v) for v in self.r)
        return [f"$y = 0$ になるのは $x = {roots}$（グラフが $x$ 軸と交わる点）。",
                f"$x^3$ の係数が{'正なので右端で上へ（左端で下へ）' if self.a > 0 else '負なので右端で下へ（左端で上へ）'}伸びる。"]


# ================================================================ 分布荷重

@register
class DistributedLoadValue(Drill):
    """台形（三角形）分布荷重の任意の x での大きさ w(x)。向きを逆に読む（mirror）・平均（average）・
    片端を 0 とみなす（from_zero）を見分ける。"""
    skill = "dist_load"
    unit = "kN/m"

    def generate(self, rng):
        for _ in range(200):
            self.L = rng.choice([2, 3, 4, 5, 6])
            self.w1, self.w2 = rng.sample([0, 2, 3, 4, 6, 8], 2)
            self.a = rng.choice([0.5 * k for k in range(1, 2 * self.L) if 0.5 * k != self.L / 2])
            val = self.w(self.a)
            if abs(val * 2 - round(val * 2)) < 1e-9:   # 0.5 刻みの値になる位置だけ
                break
        w1, w2, L, a = self.w1, self.w2, self.L, self.a
        cands = [("", self.w(a)), ("mirror", w2 + (w1 - w2) * a / L), ("average", (w1 + w2) / 2),
                 ("from_zero", w2 * a / L), ("max", max(w1, w2)), ("slope_only", (w2 - w1) * a / L)]
        out, seen = [], set()
        for code, v in cands:
            key = round(v, 6)
            if key in seen or v < 0 or abs(v * 2 - round(v * 2)) > 1e-9:   # 0.5 刻みの値だけ
                continue
            seen.add(key)
            out.append(Choice("", f"${tex_num(round(v, 3))}\\ \\mathrm{{kN/m}}$", code))
            if len(out) == 4:
                break
        self.choices = out
        self.figure = self._figure()

    def w(self, x):
        return self.w1 + (self.w2 - self.w1) * x / self.L

    def _figure(self):
        x0, x1, yb, hmax = 30, 290, 120, 64
        sx = lambda x: x0 + (x1 - x0) * x / self.L
        top = lambda x: yb - 8 - hmax * self.w(x) / max(self.w1, self.w2)
        body = f'<rect x="{x0}" y="{yb}" width="{x1 - x0}" height="12" fill="#fff" stroke="#1d2932" stroke-width="1.6"/>'
        body += G.polygon([(sx(0), yb - 8), (sx(0), top(0)), (sx(self.L), top(self.L)), (sx(self.L), yb - 8)],
                          fill="#245b8d1c", stroke=G.BLUE, w=1.4)
        n = 10
        for i in range(n + 1):
            x = self.L * i / n
            if self.w(x) > 1e-9 and top(x) < yb - 14:
                body += G.arrow(sx(x), top(x), sx(x), yb - 1, G.BLUE, 1.1, 6)
        body += G.text(sx(0) + 4, top(0) - 6, f"{tex_num(self.w1)} kN/m", 12, "start", G.BLUE, italic=False)
        body += G.text(sx(self.L) - 4, top(self.L) - 6, f"{tex_num(self.w2)} kN/m", 12, "end", G.BLUE, italic=False)
        body += G.text(x0 - 4, yb + 26, "A", 13, italic=False) + G.text(x1 + 4, yb + 26, "B", 13, italic=False)
        body += G.line(sx(self.a), 20, sx(self.a), yb + 30, G.RED, 1.2, "4 3")
        body += G.dim(x0, sx(self.a), yb + 44, f"x = {tex_num(self.a)} m", G.RED)
        body += G.dim(x0, x1, yb + 70, f"L = {self.L} m")
        return G.svg(320, 200, body)

    def prompt(self):
        return (f"長さ $L = {self.L}\\ \\mathrm{{m}}$ のはり AB に，A で ${tex_num(self.w1)}\\ \\mathrm{{kN/m}}$，"
                f"B で ${tex_num(self.w2)}\\ \\mathrm{{kN/m}}$ の直線的に変わる分布荷重が働く。"
                f"A から $x = {tex_num(self.a)}\\ \\mathrm{{m}}$ の位置の分布荷重の大きさ $w(x)$ はどれか。")

    def explanation(self):
        return [f"$w(x)$ は $x$ の1次関数: $w(x) = w_A + (w_B - w_A)\\dfrac{{x}}{{L}}$。",
                f"$w({tex_num(self.a)}) = {tex_num(self.w1)} + ({tex_num(self.w2)} - {tex_num(self.w1)})"
                f"\\times\\dfrac{{{tex_num(self.a)}}}{{{self.L}}} = {tex_num(round(self.w(self.a), 3))}\\ \\mathrm{{kN/m}}$"]


# ================================================================ 分数・方程式

def _frac_tex(n, d):
    from math import gcd
    g = gcd(n, d)
    n, d = n // g, d // g
    return str(n) if d == 1 else f"\\dfrac{{{n}}}{{{d}}}"


@register
class FractionAdd(Drill):
    """分数の足し算。分子どうし・分母どうしを足す（add_both）・通分で分子を掛け忘れる（no_scale）を見分ける。"""
    skill = "fraction_add"

    SYMBOLIC = [
        (r"\dfrac{1}{a} + \dfrac{1}{b}", r"\dfrac{a + b}{ab}",
         [("add_both", r"\dfrac{1}{a + b}"), ("no_scale", r"\dfrac{2}{ab}"), ("wrong", r"\dfrac{2}{a + b}")]),
        (r"\dfrac{1}{k_1} + \dfrac{1}{k_2}", r"\dfrac{k_1 + k_2}{k_1 k_2}",
         [("add_both", r"\dfrac{1}{k_1 + k_2}"), ("no_scale", r"\dfrac{2}{k_1 k_2}"), ("inverted", r"\dfrac{k_1 k_2}{k_1 + k_2}")]),
        (r"\dfrac{L_1}{A_1 E} + \dfrac{L_2}{A_2 E}", r"\dfrac{L_1 A_2 + L_2 A_1}{A_1 A_2 E}",
         [("add_both", r"\dfrac{L_1 + L_2}{(A_1 + A_2) E}"), ("no_scale", r"\dfrac{L_1 + L_2}{A_1 A_2 E}"),
          ("cross_wrong", r"\dfrac{L_1 A_1 + L_2 A_2}{A_1 A_2 E}")]),
        (r"\dfrac{a}{x} - \dfrac{b}{2x}", r"\dfrac{2a - b}{2x}",
         [("add_both", r"\dfrac{a - b}{x}"), ("no_scale", r"\dfrac{a - b}{2x}"), ("sign", r"\dfrac{2a + b}{2x}")]),
    ]

    def generate(self, rng):
        if rng.random() < 0.5:
            self.expr, right, wrongs = rng.choice(self.SYMBOLIC)
            self.choices = [Choice("", f"${right}$", "")] + [Choice("", f"${w}$", c) for c, w in wrongs]
            self.how = "分母をそろえて（通分して）から分子を足す。分子にも、分母に掛けたものと同じものを掛ける。"
            return
        q1, q2 = rng.sample([2, 3, 4, 5, 6, 8], 2)
        p1, p2 = rng.randint(1, q1 - 1), rng.randint(1, q2 - 1)
        n, d = p1 * q2 + p2 * q1, q1 * q2
        self.expr = f"\\dfrac{{{p1}}}{{{q1}}} + \\dfrac{{{p2}}}{{{q2}}}"
        cands = [("", n, d), ("add_both", p1 + p2, q1 + q2), ("no_scale", p1 + p2, q1 * q2),
                 ("wrong", p1 * p2, q1 + q2), ("wrong", p1 * p2, q1 * q2)]
        out, seen = [], set()
        for code, a, b in cands:
            t = _frac_tex(a, b)
            if t not in seen:
                seen.add(t)
                out.append(Choice("", f"${t}$", code))
        self.choices = out[:4]
        self.how = (f"分母を ${q1}\\times{q2} = {d}$ にそろえる: "
                    f"$\\dfrac{{{p1 * q2}}}{{{d}}} + \\dfrac{{{p2 * q1}}}{{{d}}} = \\dfrac{{{n}}}{{{d}}} = {_frac_tex(n, d)}$")

    def prompt(self):
        return f"${self.expr}$ を1つの分数にしたものはどれか。"

    def explanation(self):
        return [self.how]


@register
class SolveEquation(Drill):
    """材料力学で出てくる方程式を、両辺に同じものを掛けて分母を払い・くくって解く。"""
    skill = "solve_equation"

    FORMS = [
        ("$\\dfrac{N_1 L}{A_1 E_1} = \\dfrac{N_2 L}{A_2 E_2}$，$N_1 + N_2 = P$ のとき，$N_1$ はどれか（組み合わせ棒）。",
         r"N_1 = \dfrac{A_1 E_1}{A_1 E_1 + A_2 E_2} P",
         [("swapped", r"N_1 = \dfrac{A_2 E_2}{A_1 E_1 + A_2 E_2} P"), ("no_sum", r"N_1 = \dfrac{A_1 E_1}{A_2 E_2} P"),
          ("equal_split", r"N_1 = \dfrac{P}{2}")],
         ["両辺に $\\dfrac{A_1 E_1 A_2 E_2}{L}$ を掛けて分母を払う: $N_1 A_2 E_2 = N_2 A_1 E_1$。",
          "$N_2 = P - N_1$ を入れて $N_1 A_2 E_2 = (P - N_1) A_1 E_1$。$N_1$ の項を左辺に集めてくくる: "
          "$N_1 (A_1 E_1 + A_2 E_2) = A_1 E_1 P$。"]),
        ("$\\dfrac{R_A a}{AE} = \\dfrac{(P - R_A) b}{AE}$ のとき，$R_A$ はどれか（両端固定の棒）。",
         r"R_A = \dfrac{b}{a + b} P",
         [("swapped", r"R_A = \dfrac{a}{a + b} P"), ("no_sum", r"R_A = \dfrac{b}{a} P"), ("equal_split", r"R_A = \dfrac{P}{2}")],
         ["両辺に $AE$ を掛けて分母を払う: $R_A a = (P - R_A) b$。",
          "$R_A$ の項を左辺に集めてくくる: $R_A (a + b) = P b$。"]),
        ("$\\dfrac{N L}{A E} + \\alpha \\Delta T L = 0$ のとき，$N$ はどれか（両端固定の棒の温度変化）。",
         r"N = -\alpha \Delta T A E",
         [("sign", r"N = \alpha \Delta T A E"), ("inverted", r"N = -\dfrac{\alpha \Delta T}{A E}"),
          ("no_cancel", r"N = -\alpha \Delta T A E L")],
         ["両辺を $L$ で割り，$AE$ を掛ける: $N + \\alpha \\Delta T A E = 0$。"]),
        ("$x a + x b = c$ のとき，$x$ はどれか。",
         r"x = \dfrac{c}{a + b}",
         [("split", r"x = \dfrac{c}{a} + \dfrac{c}{b}"), ("multiplied", r"x = \dfrac{c}{ab}"), ("subtracted", r"x = c - a - b")],
         ["$x$ でくくる: $x (a + b) = c$。両辺を $(a + b)$ で割る。"]),
        ("$\\dfrac{P x}{E I} - \\dfrac{P L}{E I} = 0$ のとき，$x$ はどれか。",
         r"x = L",
         [("inverted", r"x = \dfrac{1}{L}"), ("no_cancel", r"x = \dfrac{L}{EI}"), ("sign", r"x = -L")],
         ["両辺に $\\dfrac{EI}{P}$ を掛ける: $x - L = 0$。"]),
    ]

    def generate(self, rng):
        self.form = rng.choice(self.FORMS)
        q, right, wrongs, _ = self.form
        self.choices = [Choice("", f"${right}$", "")] + [Choice("", f"${w}$", c) for c, w in wrongs]

    def prompt(self):
        return self.form[0]

    def explanation(self):
        return list(self.form[3]) + [f"よって ${self.form[1]}$"]


@register
class IndeterminateBar(Drill):
    """不静定の棒で、未知の力を決める式の組（つり合い＋適合条件）を選ぶ。"""
    skill = "indeterminate_bar"

    CASES = {
        "parallel": ("長さ $L$ の丸棒（部材1：$A_1, E_1$）とそれを囲む円筒（部材2：$A_2, E_2$）を，両端の剛体板ではさんで"
                     "圧縮荷重 $P$ を加える。軸力 $N_1$・$N_2$（圧縮を正）を求めるための式の組はどれか。",
                     r"N_1 + N_2 = P,\quad \dfrac{N_1 L}{A_1 E_1} = \dfrac{N_2 L}{A_2 E_2}",
                     [("force_equal", r"N_1 + N_2 = P,\quad N_1 = N_2"),
                      ("series_parallel", r"N_1 + N_2 = P,\quad \dfrac{N_1 L}{A_1 E_1} + \dfrac{N_2 L}{A_2 E_2} = 0"),
                      ("no_equilibrium", r"N_1 = N_2,\quad \dfrac{N_1 L}{A_1 E_1} = \dfrac{N_2 L}{A_2 E_2}")],
                     ["つり合い: 剛体板に働く力 $N_1 + N_2 = P$。",
                      r"適合条件: 2つの部材は同じだけ縮む $\delta_1 = \delta_2$，$\delta_i = \dfrac{N_i L}{A_i E_i}$。"]),
        "series": ("両端 A・B を壁に固定した断面積 $A$，縦弾性係数 $E$ の棒の点 C（AC $= a$，CB $= b$）に，B 向きの荷重 $P$ を加える。"
                   "壁の反力 $R_A$・$R_B$（どちらも A から B へ向かう荷重に逆らう向きを正）を求めるための式の組はどれか。",
                   r"R_A + R_B = P,\quad \dfrac{R_A a}{AE} = \dfrac{R_B b}{AE}",
                   [("force_equal", r"R_A + R_B = P,\quad R_A = R_B"),
                    ("sign", r"R_A + R_B = P,\quad \dfrac{R_A a}{AE} + \dfrac{R_B b}{AE} = 0"),
                    ("no_equilibrium", r"R_A = R_B,\quad \dfrac{R_A a}{AE} = \dfrac{R_B b}{AE}")],
                   ["つり合い: $R_A + R_B = P$。",
                    r"適合条件: 棒全体の伸びは 0。AC は $R_A$ で伸び（$\dfrac{R_A a}{AE}$），CB は $R_B$ で縮む（$\dfrac{R_B b}{AE}$）ので，"
                    "伸びと縮みが等しい。"]),
    }

    def generate(self, rng):
        self.case = rng.choice(sorted(self.CASES))
        q, right, wrongs, _ = self.CASES[self.case]
        self.choices = [Choice("", f"${right}$", "")] + [Choice("", f"${w}$", c) for c, w in wrongs]
        self.figure = _fig_parallel(dim_l=True) if self.case == "parallel" else _fig_series(stepped=False, a_b=True)

    def prompt(self):
        return self.CASES[self.case][0]

    def explanation(self):
        return list(self.CASES[self.case][3]) + ["未知数2つに式2つ（つり合い1つ＋適合条件1つ）で解ける。"]


def drills_for(skill: str) -> List[type]:
    """そのスキルを確かめる問題のクラス（登録順）。"""
    from .core import REGISTRY
    return [c for c in REGISTRY.values() if c.skill == skill]
