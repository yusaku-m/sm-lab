"""一問一答の問題（最初は不静定の組み合わせ棒に要るスキル）。

数値の計算は九九で解ける数にする（2026-12-04 ユーザー指示。電卓なしで考え方だけを確かめるため）: 値は1桁×10の累乗、
割り算は割り切れる組だけ。数値がややこしくなる問題（円の面積の π が入る応力・伸び）は文字式を選ばせる。

各クラスは `skills.SKILLS` の1つのスキルを確かめる。数値は seed から決まる。誤答の種類（`misconceptions` の名前・
選択肢の `code`）は記録に残るので、名前を変えるときは取り込み側も直す。
"""
from __future__ import annotations

import math
import random
from typing import Dict, List

from . import svgfig as G
from .core import Choice, Drill, register, round_sig, tex_num, tex_sci


def _pick(rng: random.Random, lo: float, hi: float, step: float) -> float:
    n = int(round((hi - lo) / step))
    return round(lo + step * rng.randint(0, n), 10)


def _digit(rng: random.Random, lo: int = 1, hi: int = 9) -> int:
    return rng.randint(lo, hi)


# ================================================================ 数学

@register
class UnitConversion(Drill):
    """単位の換算。10 の累乗の誤り（power10）がそのまま記録される。"""
    skill = "unit_conv"

    KINDS = [
        # (元の量の TeX, 元の単位, 答えの単位, 倍率, 値（1桁×この中の倍率）, 考え方)
        ("長さ", "mm", "m", 1e-3, (10, 100), "$1\\ \\mathrm{mm} = 10^{-3}\\ \\mathrm{m}$"),
        ("荷重", "kN", "N", 1e3, (1, 10), "$1\\ \\mathrm{kN} = 10^{3}\\ \\mathrm{N}$"),
        ("断面積", "mm^2", "m^2", 1e-6, (10, 100),
         "$1\\ \\mathrm{mm^2} = (10^{-3}\\ \\mathrm{m})^2 = 10^{-6}\\ \\mathrm{m^2}$"),
        ("応力", "Pa", "MPa", 1e-6, (1e6, 1e7, 1e8), "$1\\ \\mathrm{MPa} = 10^{6}\\ \\mathrm{Pa}$"),
        ("縦弾性係数", "GPa", "MPa", 1e3, (10, 100), "$1\\ \\mathrm{GPa} = 10^{3}\\ \\mathrm{MPa}$"),
        ("応力", "N/mm^2", "Pa", 1e6, (10, 100),
         "$1\\ \\mathrm{N/mm^2} = 1\\ \\mathrm{N}/(10^{-3}\\ \\mathrm{m})^2 = 10^{6}\\ \\mathrm{Pa}$（$=1\\ \\mathrm{MPa}$）"),
    ]

    def generate(self, rng):
        self.kind = rng.choice(self.KINDS)
        name, u_from, u_to, factor, scales, _ = self.kind
        self.value = _digit(rng) * rng.choice(scales)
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
        self.p, self.q = rng.sample(range(1, 6), 2)   # p x = q y
        m = _digit(rng, 2, 9)
        self.s = (self.p + self.q) * m            # x + y = s（x = q m, y = p m で割り切れる）
        self.x, self.y = self.q * m, self.p * m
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


def _round_bar(x1, x2, yc, with_l=False, w=400):
    """両端を引っ張る丸棒（側面）と断面の円。ラベルは記号だけ。"""
    body = G.rod(x1, x2, yc, 34)
    body += G.arrow(x1, yc, x1 - 42, yc, G.BLUE, 1.8) + G.arrow(x2, yc, x2 + 42, yc, G.BLUE, 1.8)
    body += _lab(x1 - 22, yc - 10, "P", color=G.BLUE, size=14) + _lab(x2 + 22, yc - 10, "P", color=G.BLUE, size=14)
    if with_l:
        body += G.dim(x1, x2, yc + 40, "") + _lab((x1 + x2) / 2, yc + 35, "L")
    cx = w - 50
    body += f'<circle cx="{cx}" cy="{yc}" r="17" fill="#dfe5e8" stroke="{G.INK}" stroke-width="1.6"/>'
    body += G.dim(cx - 17, cx + 17, yc + 32, "") + _lab(cx, yc + 50, "d")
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
        self.p1, self.p2 = (10 * k for k in rng.sample(range(1, 10), 2))   # B に右向き・C に左向き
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

@register
class StressDefinition(Drill):
    """丸棒の垂直応力の式（数値は π が入って計算がややこしいので文字式で答える。2026-12-04 ユーザー指示）。
    断面積を πd²（diameter_as_radius）・πd²/2（area_half）にする誤り・逆数（inverted）を見分ける（角棒は bh/2（half）・周の長さ（perimeter））。
    断面は丸棒（円の面積）と角棒（長方形の面積）（2026-12-05。苦手な形の方を出す）。"""
    skill = "stress_def"
    VARIANTS = {'circle': ['area/circle'], 'rect': ['area/rect']}

    def generate(self, rng):
        if self.pick_variant(rng) == "circle":
            self.choices = [Choice("", r"$\sigma = \dfrac{4P}{\pi d^2}$", ""),
                            Choice("", r"$\sigma = \dfrac{P}{\pi d^2}$", "diameter_as_radius"),
                            Choice("", r"$\sigma = \dfrac{2P}{\pi d^2}$", "area_half"),
                            Choice("", r"$\sigma = \dfrac{\pi d^2}{4P}$", "inverted")]
            self.figure = G.svg(400, 125, _round_bar(70, 225, 52))
            return
        self.choices = [Choice("", r"$\sigma = \dfrac{P}{bh}$", ""),
                        Choice("", r"$\sigma = \dfrac{2P}{bh}$", "half"),   # 断面積を bh/2 にした（2026-12-07 まで area_half＝円の一言が出ていた）
                        Choice("", r"$\sigma = \dfrac{P}{2(b + h)}$", "perimeter"),
                        Choice("", r"$\sigma = \dfrac{bh}{P}$", "inverted")]
        x1, x2, yc = 70, 225, 52
        body = G.rect(x1, yc - 17, x2 - x1, 34, "#fff")
        body += G.arrow(x1, yc, x1 - 42, yc, G.BLUE, 1.8) + G.arrow(x2, yc, x2 + 42, yc, G.BLUE, 1.8)
        body += _lab(x1 - 22, yc - 10, "P", color=G.BLUE, size=14) + _lab(x2 + 22, yc - 10, "P", color=G.BLUE, size=14)
        cx = 332
        body += G.rect(cx - 22, yc - 15, 44, 30, "#dfe5e8")
        body += G.dim(cx - 22, cx + 22, yc + 30, "") + _lab(cx, yc + 48, "b") + G.vdim(cx + 34, yc - 15, yc + 15, "")
        body += _lab(cx + 44, yc + 5, "h", anchor="start") + G.text(cx, yc - 26, "断面", 11, color=G.MUTED, italic=False)
        self.figure = G.svg(400, 125, body)

    def prompt(self):
        if self.variant == "circle":
            return "直径 $d$ の丸棒に引張荷重 $P$ を加える。断面に生じる垂直応力 $\\sigma$ を表す式はどれか。"
        return "断面が幅 $b$，高さ $h$ の長方形の角棒に引張荷重 $P$ を加える。断面に生じる垂直応力 $\\sigma$ を表す式はどれか。"

    def explanation(self):
        if self.variant == "circle":
            return ["断面積は半径 $d/2$ の円: $A = \\pi\\left(\\dfrac{d}{2}\\right)^2 = \\dfrac{\\pi d^2}{4}$。",
                    "$\\sigma = \\dfrac{P}{A} = \\dfrac{4P}{\\pi d^2}$"]
        return ["断面積は長方形: $A = bh$（$2(b+h)$ は周の長さ）。", "$\\sigma = \\dfrac{P}{A} = \\dfrac{P}{bh}$"]


@register
class StrainDefinition(Drill):
    """縦ひずみ。L/δ（inverted）・m と mm の混在（power10）を見分ける。"""
    skill = "strain_def"

    def generate(self, rng):
        self.l_m = _digit(rng, 1, 5)               # m
        k = _digit(rng)
        self.delta = round(self.l_m * k * 0.1, 10)  # mm（ε = k×10⁻⁴ で割り切れる）
        self.answer = self.delta / (self.l_m * 1e3)
        yc = 50
        body = G.wall(40, yc - 30, yc + 30, "left") + G.rod(40, 250, yc, 20)
        body += G.rect(250, yc - 10, 40, 20, "none", G.RED, 1.2, "5 3")
        body += G.dim(40, 250, yc + 34, "") + _lab(145, yc + 29, "L", "", f"{tex_num(self.l_m)} m", size=13)
        body += G.dim(250, 290, yc - 22, "", G.RED) + _lab(270, yc - 27, "δ", "", "", color=G.RED, size=13)
        body += G.text(250, yc + 56, f"δ = {tex_num(self.delta)} mm（伸びは誇張）", 11, "middle", G.MUTED, italic=False)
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

    MATERIALS = [("鋼", 200), ("アルミニウム合金", 70), ("銅", 100), ("チタン合金", 100)]

    def generate(self, rng):
        self.mat, self.e_gpa = rng.choice(self.MATERIALS)
        self.eps = _digit(rng) * 1e-4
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
    """丸棒の伸びの式（数値は π が入って計算がややこしいので文字式で答える。2026-12-04 ユーザー指示）。
    直径を半径に（diameter_as_radius）・E と L の取り違え（swapped）・逆数（inverted）を見分ける。"""
    skill = "axial_deformation"

    def generate(self, rng):
        self.choices = [Choice("", r"$\delta = \dfrac{4PL}{\pi d^2 E}$", ""),
                        Choice("", r"$\delta = \dfrac{PL}{\pi d^2 E}$", "diameter_as_radius"),
                        Choice("", r"$\delta = \dfrac{4PE}{\pi d^2 L}$", "swapped"),
                        Choice("", r"$\delta = \dfrac{\pi d^2 E}{4PL}$", "inverted")]
        self.figure = G.svg(400, 140, _round_bar(70, 225, 52, with_l=True))

    def prompt(self):
        return ("直径 $d$，長さ $L$，縦弾性係数 $E$ の丸棒に引張荷重 $P$ を加える。"
                "棒の伸び $\\delta$ を表す式はどれか。")

    def explanation(self):
        return ["$\\sigma = E\\varepsilon$ に $\\sigma = P/A$，$\\varepsilon = \\delta/L$ を入れて "
                "$\\delta = \\dfrac{PL}{AE}$。",
                "$A = \\dfrac{\\pi d^2}{4}$ を入れて $\\delta = \\dfrac{4PL}{\\pi d^2 E}$"]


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
                Choice("", "$N_1 + N_2 = -P$", "equilibrium"),
            ]
        else:
            self.choices = [
                Choice("", "$\\delta_1 + \\delta_2 = 0$", ""),
                Choice("", "$\\delta_1 = \\delta_2$", "series_parallel"),
                Choice("", "$N_1 = N_2$", "force_equal"),
                Choice("", "$N_1 - N_2 = P$", "equilibrium"),
            ]
        self.figure = _fig_parallel() if self.case == "parallel" else _fig_series(stepped=True)

    def prompt(self):
        if self.case == "parallel":
            return ("長さの等しい丸棒（部材1）とそれを囲む円筒（部材2）を，両端の剛体板ではさんで圧縮荷重 $P$ を加える。"
                    "部材 $i$ の伸び（縮みは負）を $\\delta_i$，軸力（引張を正）を $N_i$ とするとき，適合条件（変形の条件）はどれか。")
        return ("両端 A・B を壁に固定した段付き棒の段の位置 C に，B 向きの荷重 $P$ を加える。"
                "区間 AC（部材1）・CB（部材2）の伸び（縮みは負）を $\\delta_1$・$\\delta_2$，軸力（引張を正）を $N_1$・$N_2$ "
                "とするとき，適合条件（変形の条件）はどれか。")

    def explanation(self):
        if self.case == "parallel":
            return ["両端が同じ剛体板に接しているので，2つの部材は同じだけ縮む: $\\delta_1 = \\delta_2$。",
                    "$N_1 + N_2 = -P$ はつり合いの式（圧縮なので負。適合条件と組み合わせて $N_1$・$N_2$ を求める）。"]
        return ["両端が壁で動かないので，棒全体の伸びは 0: $\\delta_1 + \\delta_2 = 0$（一方が伸びた分だけ他方が縮む）。",
                "$N_1 - N_2 = P$ は点 C のつり合いの式（適合条件と組み合わせて $N_1$・$N_2$ を求める）。"]


# ================================================================ 面積

@register
class Area(Drill):
    """円・長方形・三角形の面積の式。周の長さ（perimeter）・1/2 の付け忘れ（no_half）・直径を半径に（diameter_as_radius）を見分ける。
    形は種類（VARIANTS）で、実力は形ごとにも数える（2026-12-05 ユーザー指示。見た目は1つのスキル）。"""
    skill = "area"
    VARIANTS = {"circle": ["area/circle"], "rect": ["area/rect"], "triangle": ["area/triangle"]}
    SHAPE_KEYS = {"circle": ("circle_d", "circle_r"), "rect": ("rect", "square"), "triangle": ("tri",)}

    SHAPES = {
        "circle_d": ("直径 $d$ の円", r"\dfrac{\pi d^2}{4}",
                     [("diameter_as_radius", r"\pi d^2"), ("area_half", r"\dfrac{\pi d^2}{2}"), ("perimeter", r"\pi d")]),
        "circle_r": ("半径 $r$ の円", r"\pi r^2",
                     [("perimeter", r"2\pi r"), ("radius_as_diameter", r"\dfrac{\pi r^2}{4}"), ("wrong", r"2\pi r^2")]),
        "rect": ("幅 $b$，高さ $h$ の長方形", "bh",
                 [("perimeter", "2(b + h)"), ("half", r"\dfrac{bh}{2}"), ("added", "b + h")]),
        "square": ("一辺 $a$ の正方形", "a^2",
                   [("perimeter", "4a"), ("doubled", "2a"), ("half", r"\dfrac{a^2}{2}")]),
        "tri": ("底辺 $b$，高さ $h$ の三角形", r"\dfrac{bh}{2}",
                [("no_half", "bh"), ("third", r"\dfrac{bh}{3}"), ("added", r"\dfrac{b + h}{2}")]),
    }

    def generate(self, rng):
        self.shape = rng.choice(self.SHAPE_KEYS[self.pick_variant(rng)])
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
        if self.shape == "square":
            body = G.polygon([(50, 30), (130, 30), (130, 110), (50, 110)])
            body += G.dim(50, 130, 132, "a") + G.vdim(38, 30, 110, "a")
            return G.svg(180, 150, body)
        top = rng.choice([30, 50, 90, 130])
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
                 "square": "$A = a\\times a = a^2$。$4a$ は周の長さ。",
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
    skill = "graph_linear"

    def y_limit(self, f, xs) -> float:
        """縦軸の範囲（None なら選んだ4つから決める）。根のあいだの山・谷を見せたい問題は上書きする。"""
        return None

    def generate(self, rng):
        self.pick(rng)
        cands = self.candidates()
        xs = [-2.5 + 0.1 * i for i in range(51)]
        fixed = self.y_limit(cands[0][1], xs)
        if fixed is None:
            chosen = []
            for code, f in cands:
                if all(max(abs(f(x) - g(x)) for x in xs) > 0.4 for _, g in chosen):
                    chosen.append((code, f))
                if len(chosen) == 4:
                    break
            ylim = max(1.5, max(abs(f(x)) for _, f in chosen for x in xs if abs(x) <= 2.5))
            ylim = min(ylim, 6.0) * 1.1
        else:
            # 描く範囲で見た目が違うか（枠の外は切れるので、切った値で比べる。差が縦の範囲の 15% より大きい）
            ylim = fixed
            clip = lambda v: max(-ylim, min(ylim, v))  # noqa: E731
            chosen = []
            for code, f in cands:
                if all(max(abs(clip(f(x)) - clip(g(x))) for x in xs) > 0.15 * ylim for _, g in chosen):
                    chosen.append((code, f))
                if len(chosen) == 4:
                    break
        self.choices = [Choice("", "", code, G.plot([(f, G.BLUE)], y_lim=ylim)) for code, f in chosen]

    def prompt(self):
        return f"$y = {self.formula()}$ のグラフはどれか。"


@register
class GraphLinear(_GraphDrill):
    """1次関数。傾きの符号（slope_sign）・切片の符号（intercept_sign）を見分ける。"""
    skill = "graph_linear"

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
    """2次関数（展開した形 → 平方完成して頂点を読む）。上に凸か下に凸か（concavity）・頂点の左右（vertex_side）・
    頂点の高さ（vertex_height）を見分ける。"""
    skill = "graph_quadratic"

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


def _hump_limit(f, xs, roots) -> float:
    """根のあいだ（少し外まで）の山・谷が枠の6割ほどになる縦の範囲（2026-12-04 夜。端の大きな値に合わせると平たく見えた）。"""
    lo, hi = min(roots) - 0.3, max(roots) + 0.3
    m = max(abs(f(x)) for x in xs if lo <= x <= hi)
    return max(0.8, 1.6 * m)


@register
class GraphQuadraticRoots(_GraphDrill):
    """2次関数（展開した形 → 因数分解して x 軸との交点を読む）。2026-12-04 ユーザー指示「平方完成・因数分解どちらも」。
    凸の向き（concavity）・交点の符号の取り違え（roots_sign）・交点の誤り（roots）を見分ける。"""
    skill = "graph_quadratic"

    def pick(self, rng):
        self.a = rng.choice([-1, -0.5, 0.5, 1])
        self.r = sorted(rng.sample([-2, -1, 0, 1, 2], 2))
        rest = [v for v in [-2, -1, 0, 1, 2] if v not in self.r and -v not in self.r]
        self.r_wrong = rng.choice(rest) if rest else None

    def formula(self):
        a, (r1, r2) = self.a, self.r
        return _poly_tex([a, -a * (r1 + r2), a * r1 * r2])

    def y_limit(self, f, xs):
        return _hump_limit(f, xs, self.r)

    def candidates(self):
        a, (r1, r2), rw = self.a, self.r, self.r_wrong
        f = lambda x: a * (x - r1) * (x - r2)
        out = [("", f), ("concavity", lambda x: -f(x)), ("roots_sign", lambda x: f(-x))]
        if rw is not None:
            out.append(("roots", lambda x: a * (x - r1) * (x - rw)))
        out.append(("vertex_height", lambda x: f(x) + 1))
        return out

    def explanation(self):
        a, (r1, r2) = self.a, self.r
        return [f"因数分解すると $y = {_coef(a, True)}{_factor_tex(r1)}{_factor_tex(r2)}$。",
                f"$y = 0$ になるのは $x = {tex_num(r1)},\\ {tex_num(r2)}$（$x$ 軸との交点）。"
                f"$x^2$ の係数が{'正なので下に凸（谷形）' if a > 0 else '負なので上に凸（山形）'}。"]


@register
class GraphCubic(_GraphDrill):
    """3次関数（展開した形 → x でくくって因数分解）。材料力学で出るのは x がくくれる形（はりのたわみ x²(3L−x) 等。
    2026-12-04 ユーザー指示）。符号（sign）・左右反転（mirror）・x 軸との交点（roots）・重解の位置（double_root）を見分ける。"""
    skill = "graph_cubic"

    def pick(self, rng):
        self.a = rng.choice([-0.5, -0.25, 0.25, 0.5])
        self.kind = rng.choice(["x_r1_r2", "x2_r"])
        vals = [-2, -1, 1, 2]
        self.r = sorted(rng.sample(vals, 2)) if self.kind == "x_r1_r2" else [rng.choice(vals)]
        rest = [v for v in vals if v not in self.r]
        self.r_wrong = rng.choice(rest)

    def _coefs(self):
        a = self.a
        if self.kind == "x_r1_r2":
            r1, r2 = self.r
            return [a, -a * (r1 + r2), a * r1 * r2, 0]
        (r,) = self.r
        return [a, -a * r, 0, 0]

    def formula(self):
        return _poly_tex(self._coefs())

    def y_limit(self, f, xs):
        return _hump_limit(f, xs, [0] + self.r)

    def _factored(self):
        if self.kind == "x_r1_r2":
            return _coef(self.a, True) + "x" + "".join(_factor_tex(v) for v in self.r)
        return _coef(self.a, True) + "x^2" + _factor_tex(self.r[0])

    def candidates(self):
        a, rw = self.a, self.r_wrong
        c3, c2, c1, _ = self._coefs()
        f = lambda x: c3 * x ** 3 + c2 * x ** 2 + c1 * x
        out = [("", f), ("sign", lambda x: -f(x)), ("mirror", lambda x: f(-x))]
        if self.kind == "x_r1_r2":
            r1 = self.r[0]
            out.append(("roots", lambda x: a * x * (x - r1) * (x - rw)))
        else:
            r = self.r[0]
            out.append(("double_root", lambda x: a * x * (x - r) ** 2))
            out.append(("roots", lambda x: a * x ** 2 * (x - rw)))
        return out

    def explanation(self):
        if self.kind == "x_r1_r2":
            roots = "，".join(tex_num(v) for v in [0] + self.r)
            first = f"$x$ でくくって因数分解すると $y = {self._factored()}$。$y = 0$ になるのは $x = {roots}$。"
        else:
            first = (f"$x^2$ でくくると $y = {self._factored()}$。$x = 0$ は重解なので，グラフは原点で $x$ 軸に接する"
                     f"（$x$ 軸を横切らない）。もう1つの交点は $x = {tex_num(self.r[0])}$。")
        return [first, f"$x^3$ の係数が{'正なので右端で上へ（左端で下へ）' if self.a > 0 else '負なので右端で下へ（左端で上へ）'}伸びる。"]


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
        ("$\\dfrac{N a}{AE} + \\dfrac{(N - P) b}{AE} = 0$ のとき，$N$ はどれか（両端固定の棒）。",
         r"N = \dfrac{b}{a + b} P",
         [("swapped", r"N = \dfrac{a}{a + b} P"), ("no_sum", r"N = \dfrac{b}{a} P"), ("equal_split", r"N = \dfrac{P}{2}")],
         ["両辺に $AE$ を掛けて分母を払う: $N a + (N - P) b = 0$。",
          "$N$ の項を左辺に集めてくくる: $N (a + b) = P b$。"]),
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
                     "圧縮荷重 $P$ を加える。軸力 $N_1$・$N_2$（引張を正）を求めるための式の組はどれか。",
                     r"N_1 + N_2 = -P,\quad \dfrac{N_1 L}{A_1 E_1} = \dfrac{N_2 L}{A_2 E_2}",
                     [("sign", r"N_1 + N_2 = P,\quad \dfrac{N_1 L}{A_1 E_1} = \dfrac{N_2 L}{A_2 E_2}"),
                      ("force_equal", r"N_1 + N_2 = -P,\quad N_1 = N_2"),
                      ("series_parallel", r"N_1 + N_2 = -P,\quad \dfrac{N_1 L}{A_1 E_1} + \dfrac{N_2 L}{A_2 E_2} = 0")],
                     ["つり合い: 剛体板に働く力。引張を正とすると，部材は圧縮されるので $N_1 + N_2 = -P$。",
                      r"適合条件: 2つの部材は同じだけ縮む $\delta_1 = \delta_2$，$\delta_i = \dfrac{N_i L}{A_i E_i}$。"]),
        "series": ("両端 A・B を壁に固定した断面積 $A$，縦弾性係数 $E$ の棒の点 C（AC $= a$，CB $= b$）に，B 向きの荷重 $P$ を加える。"
                   "区間 AC・CB の軸力 $N_1$・$N_2$（引張を正）を求めるための式の組はどれか。",
                   r"N_1 - N_2 = P,\quad \dfrac{N_1 a}{AE} + \dfrac{N_2 b}{AE} = 0",
                   [("sign", r"N_1 + N_2 = P,\quad \dfrac{N_1 a}{AE} + \dfrac{N_2 b}{AE} = 0"),
                    ("force_equal", r"N_1 - N_2 = P,\quad N_1 = N_2"),
                    ("series_parallel", r"N_1 - N_2 = P,\quad \dfrac{N_1 a}{AE} = \dfrac{N_2 b}{AE}")],
                   ["つり合い: 点 C を切り出すと，引張の軸力 $N_1$ は C を A 側へ，$N_2$ は B 側へ引く。"
                    "B 向きを正として $-N_1 + N_2 + P = 0$，つまり $N_1 - N_2 = P$。",
                    r"適合条件: 両端が壁で動かないので，棒全体の伸びは 0: $\dfrac{N_1 a}{AE} + \dfrac{N_2 b}{AE} = 0$。",
                    r"解くと $N_1 = \dfrac{b}{a + b} P$（引張），$N_2 = -\dfrac{a}{a + b} P$（負なので圧縮）。"
                    "壁の反力は軸力から決まる（A の壁は AC に引かれ，B の壁は CB に押される）。"]),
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


# ================================================================ 三角比・力の分解・トラス（2026-12-04）

def _signed(s: int, body: str) -> str:
    return ("-" if s < 0 else "") + body


def _arc(cx, cy, r, a0, a1, n=12):
    """角度の円弧（度。画面の上向きを正の角度にとる）。"""
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append(f"{cx + r * math.cos(a):.1f},{cy - r * math.sin(a):.1f}")
    return f'<polyline points="{" ".join(pts)}" fill="none" stroke="{G.INK}" stroke-width="1"/>'


@register
class TrigRatio(Drill):
    """直角三角形の辺と三角比。sin と cos の取り違え（sin_cos）・tan（tan）・割るか掛けるか（divided/multiplied）を見分ける。"""
    skill = "trig_ratio"

    # (与える辺, 求める辺, 正解, [(誤解, 式)])
    KINDS = [
        ("c", "a", r"c\cos\theta", [("sin_cos", r"c\sin\theta"), ("tan", r"c\tan\theta"), ("divided", r"\dfrac{c}{\cos\theta}")]),
        ("c", "b", r"c\sin\theta", [("sin_cos", r"c\cos\theta"), ("tan", r"c\tan\theta"), ("divided", r"\dfrac{c}{\sin\theta}")]),
        ("a", "c", r"\dfrac{a}{\cos\theta}", [("multiplied", r"a\cos\theta"), ("sin_cos", r"\dfrac{a}{\sin\theta}"), ("tan", r"a\tan\theta")]),
        ("a", "b", r"a\tan\theta", [("inverted", r"\dfrac{a}{\tan\theta}"), ("sin_cos", r"a\sin\theta"), ("wrong", r"a\cos\theta")]),
    ]
    NAMES = {"a": "底辺 $a$", "b": "高さ $b$", "c": "斜辺 $c$"}

    def generate(self, rng):
        self.kind = rng.choice(self.KINDS)
        given, target, right, wrongs = self.kind
        self.choices = [Choice("", f"${target} = {right}$", "")] + [Choice("", f"${target} = {w}$", c) for c, w in wrongs]
        body = G.polygon([(30, 120), (170, 120), (170, 40)])
        body += G.line(160, 120, 160, 110, w=1) + G.line(160, 110, 170, 110, w=1)   # 直角の印
        body += _arc(30, 120, 30, 0, 29.7) + G.text(68, 114, "θ", 13)
        body += G.text(100, 138, "a") + G.text(182, 85, "b") + G.text(92, 72, "c")
        self.figure = G.svg(200, 150, body)

    def prompt(self):
        given, target, *_ = self.kind
        return f"図の直角三角形で，{self.NAMES[given]}と角 $\\theta$ から{self.NAMES[target]}を表す式はどれか。"

    def explanation(self):
        return ["$\\cos\\theta = \\dfrac{a}{c}$（底辺/斜辺），$\\sin\\theta = \\dfrac{b}{c}$（高さ/斜辺），"
                "$\\tan\\theta = \\dfrac{b}{a}$（高さ/底辺）。",
                f"よって ${self.kind[1]} = {self.kind[2]}$"]


@register
class ForceComponents(Drill):
    """力を x・y の分力に分ける。sin と cos の取り違え（swapped）・向きの符号（sign）・分けずに F のまま（no_decompose）を見分ける。"""
    skill = "force_components"

    def generate(self, rng):
        self.sx, self.sy = rng.choice([1, -1]), rng.choice([1, -1])
        sx, sy = self.sx, self.sy
        cos, sin = r"F\cos\theta", r"F\sin\theta"
        line = lambda a, b: f"$F_x = {a},\\ F_y = {b}$"
        self.choices = [
            Choice("", line(_signed(sx, cos), _signed(sy, sin)), ""),
            Choice("", line(_signed(sx, sin), _signed(sy, cos)), "swapped"),
            Choice("", line(_signed(sx, cos), _signed(-sy, sin)), "sign"),
            Choice("", line(_signed(sx, "F"), _signed(sy, "F")), "no_decompose"),
        ]
        cx, cy, L, ang = 110, 85, 70, 35
        ex, ey = cx + sx * L * math.cos(math.radians(ang)), cy - sy * L * math.sin(math.radians(ang))
        body = G.arrow(30, cy, 195, cy, G.MUTED, 1, 6) + G.arrow(cx, 160, cx, 12, G.MUTED, 1, 6)
        body += G.text(192, cy + 16, "x", 12, color=G.MUTED) + G.text(cx + 10, 18, "y", 12, color=G.MUTED)
        body += G.arrow(cx, cy, ex, ey, G.BLUE, 2.2, 9) + G.text(ex + sx * 10, ey - sy * 4 + 5, "F", 14, color=G.BLUE)
        a0 = 0 if sx > 0 else 180
        a1 = a0 + (ang if sx * sy > 0 else -ang)
        body += _arc(cx, cy, 28, min(a0, a1), max(a0, a1))
        tm = math.radians((a0 + a1) / 2)
        body += G.text(cx + 40 * math.cos(tm), cy - 40 * math.sin(tm) + 5, "θ", 13)
        self.figure = G.svg(220, 170, body)

    def prompt(self):
        return ("大きさ $F$ の力が図の向き（水平から角 $\\theta$）に働く。右向きを $x$，上向きを $y$ の正とするとき，"
                "分力 $F_x$・$F_y$ はどれか。")

    def explanation(self):
        return ["角 $\\theta$ をはさむ側（ここでは水平）の分力が $F\\cos\\theta$，向かい側（鉛直）の分力が $F\\sin\\theta$。",
                "左向き・下向きなら負の符号を付ける。"]


@register
class JointEquilibrium(Drill):
    """壁から出た2本の部材の節点に荷重 P（トラスの節点のつり合い）。分けずに P のまま（no_decompose）・
    sin と cos の取り違え（sin_cos）・割らずに掛ける（multiplied）を見分ける。"""
    skill = "joint_equilibrium"

    KINDS = {
        "inclined": ("傾いた部材2", r"\dfrac{P}{\sin\theta}",
                     [("multiplied", r"P\sin\theta"), ("sin_cos", r"\dfrac{P}{\cos\theta}"), ("no_decompose", "P")]),
        "horizontal": ("水平な部材1", r"\dfrac{P}{\tan\theta}",
                       [("inverted", r"P\tan\theta"), ("other_member", r"\dfrac{P}{\sin\theta}"), ("sin_cos", r"P\cos\theta")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        name, right, wrongs = self.KINDS[self.kind]
        self.choices = [Choice("", f"$|N| = {right}$", "")] + [Choice("", f"$|N| = {w}$", c) for c, w in wrongs]
        nx, ny, wx, low = 170, 45, 40, 125
        body = G.wall(wx, 20, 150, "left")
        body += G.line(wx, ny, nx, ny, w=3) + G.line(wx, low, nx, ny, w=3)
        body += G.dot(wx, ny) + G.dot(wx, low) + G.dot(nx, ny)
        body += G.arrow(nx, ny, nx, ny + 60, G.RED, 2, 8) + G.text(nx + 10, ny + 52, "P", 14, "start", G.RED)
        ang = math.degrees(math.atan2(low - ny, nx - wx))
        body += _arc(nx, ny, 26, 180, 180 + ang) + G.text(nx - 40, ny + 16, "θ", 13)
        body += _name(100, ny - 8, "部材1") + _name(122, 108, "部材2")
        self.figure = G.svg(220, 165, body)

    def prompt(self):
        return (f"壁にピンで留めた2本の部材の節点に，下向きの荷重 $P$ が働く。{self.KINDS[self.kind][0]}の"
                "軸力の大きさ $|N|$ はどれか（部材の重さは考えない）。")

    def explanation(self):
        return ["節点で上下のつり合い: 部材2の軸力の鉛直の分力 $N_2\\sin\\theta$ だけが $P$ とつり合うので $|N_2| = \\dfrac{P}{\\sin\\theta}$。",
                "左右のつり合い: $|N_1| = |N_2|\\cos\\theta = \\dfrac{P}{\\tan\\theta}$。"]


# 2026-12-15 ユーザー指示: 節点のつり合いを「水平・鉛直のつり合いの式を立てる」（joint_balance）と
# 「解いて部材の軸力を出す」（joint_equilibrium）に分け、軸力に演習の「両方が斜めの部材」を足した。
# 図は演習（3ME 前期11週の Truss）と同じ: 壁にピンで留めた下の部材1（水平から θ1）と上の部材2（θ2 < θ1）が右上の節点で会う。

def _two_member_figure(load: str, upper_inclined: bool, t1: str = "θ₁", t2: str = "θ₂") -> str:
    """壁の2つのピンから右上の節点へ伸びる部材1（下）・部材2（上）と荷重 P（load: down / right）。"""
    nx, ny, wx = 160, 40, 75
    a1, a2 = 60, (30 if upper_inclined else 0)
    y1 = ny + (nx - wx) * math.tan(math.radians(a1))
    y2 = ny + (nx - wx) * math.tan(math.radians(a2))
    body = G.wall(wx, ny - 18 if not upper_inclined else ny - 5, y1 + 12, "left")
    body += G.line(wx, y1, nx, ny, w=3) + G.line(wx, y2, nx, ny, w=3)
    body += G.dot(wx, y1) + G.dot(wx, y2) + G.dot(nx, ny)
    # 角度はそれぞれのピンで水平の線から測る（節点に2つの円弧を重ねると θ1 が部材の間の角に見える）
    pins = [(y1, a1, t1, 30)] + ([(y2, a2, t2, 24)] if upper_inclined else [])
    for y, a, t, r in pins:
        body += G.line(wx, y, wx + r + 22, y, G.MUTED, 1, "4 3")
        body += _arc(wx, y, r, 0, a)
        m = math.radians(a / 2)
        body += G.text(wx + (r + 12) * math.cos(m), y - (r + 12) * math.sin(m) + 5, t, 13, italic=t.startswith("θ"))
    if load == "down":
        body += G.arrow(nx, ny, nx, ny + 60, G.RED, 2, 8) + G.text(nx + 10, ny + 55, "P", 14, "start", G.RED)
    else:
        body += G.arrow(nx, ny, nx + 60, ny, G.RED, 2, 8) + G.text(nx + 55, ny - 8, "P", 14, "middle", G.RED)
    body += _name((wx + nx) / 2 + 30, (y1 + ny) / 2 + 8, "部材1", 12)
    body += _name((wx + nx) / 2 - 12, (y2 + ny) / 2 - 16, "部材2", 12)
    return G.svg(240, y1 + 22, body)


def _node_fbd(load: str, upper_inclined: bool, style: str) -> str:
    """節点に働く力の図（選択肢）。部材は点線、力は矢印。style:
    along（部材に沿って節点から部材の側へ＝引張）・toward（部材に沿って節点へ向かう）・
    xy（部材1が鉛直、部材2が水平の力）・perp（部材に垂直）。"""
    nx, ny, L = 120, 66, 44
    a1, a2 = 60, (30 if upper_inclined else 0)
    body = ""
    for a in (a1, a2):     # 部材の向き（節点から左下）を点線で
        r = math.radians(a)
        body += G.line(nx, ny, nx - 95 * math.cos(r), ny + 95 * math.sin(r), G.MUTED, 1.2, "5 4")
    vecs = []
    for k, a in ((1, a1), (2, a2)):
        r = math.radians(a)
        u = (-math.cos(r), math.sin(r))                       # 画面の座標（下が +y）で節点から部材の側
        if style == "xy":
            u = (0.0, -1.0) if k == 1 else (-1.0, 0.0)
        elif style == "perp":                                 # 部材に垂直で上側（荷重の矢印と重ねない）
            u = (-u[1], u[0]) if u[0] <= 0 else (u[1], -u[0])
            if u[1] > 0:
                u = (-u[0], -u[1])
        vecs.append((k, u))
    for k, (ux, uy) in vecs:
        tip = (nx + L * ux, ny + L * uy)
        if style == "toward":
            body += G.arrow(tip[0], tip[1], nx, ny, G.BLUE, 2, 8)
        else:
            body += G.arrow(nx, ny, tip[0], tip[1], G.BLUE, 2, 8)
        side = 1 if ux * -1 >= 0 else -1                      # 矢印の線から横へずらす（点線と重ねない）
        lx = nx + (L + 6) * ux + 11 * uy * side
        ly = ny + (L + 6) * uy - 11 * ux * side + 5
        body += G.text(lx, ly, G.sym("N", str(k)), 13, color=G.BLUE, italic=False)
    if load == "down":
        body += G.arrow(nx, ny, nx, ny + 45, G.RED, 2, 8) + G.text(nx + 10, ny + 42, "P", 13, "start", G.RED)
    else:
        body += G.arrow(nx, ny, nx + 45, ny, G.RED, 2, 8) + G.text(nx + 40, ny - 8, "P", 13, "middle", G.RED)
    body += G.dot(nx, ny, 3.2)
    return G.svg(180, 150, body)


@register
class TrussMemberForce(Drill):
    """節点に働く力の図を選ぶ（トラスの部材の力は部材に沿う）。鉛直・水平に描く（not_along_member）・
    部材に垂直（perpendicular）・引張と仮定したのに節点を押す向き（sign）を見分ける。"""
    skill = "truss_member_force"

    def generate(self, rng):
        self.load = rng.choice(["down", "right"])
        self.upper_inclined = rng.random() < 0.6
        self.choices = [Choice("", "", code, _node_fbd(self.load, self.upper_inclined, style))
                        for code, style in (("", "along"), ("sign", "toward"),
                                            ("not_along_member", "xy"), ("perpendicular", "perp"))]
        self.figure = _two_member_figure(self.load, self.upper_inclined)

    def prompt(self):
        load = "下向き" if self.load == "down" else "右向き"
        return (f"壁にピンで留めた2本の部材の節点に，{load}の荷重 $P$ が働く。部材の軸力 $N_1$・$N_2$ をどちらも"
                "引張と仮定するとき，節点に働く力を正しく描いた図はどれか（点線は部材の向き）。")

    def explanation(self):
        return ["トラスの部材は両端をピンで留め，荷重は節点だけに働く。だから部材は両端で引っ張られるか押されるだけで，"
                "部材が節点に及ぼす力（軸力）は必ず部材に沿う（荷重の向きや水平・鉛直には描かない）。",
                "引張の部材は節点を部材の側へ引くので，矢印は節点から部材の向こう側の端へ向ける"
                "（計算して負になれば圧縮）。",
                "この図に力を描いてから，水平・鉛直の分力に分けてつり合いの式を立てる。"]


def _equation(terms, rhs="0") -> str:
    """[(符号 ±1, 項の TeX)] → $-N_1\\cos\\theta_1 + P = 0$。"""
    s = ""
    for sign, t in terms:
        s += ("-" if sign < 0 else ("" if not s else "+")) + t
    return f"${s} = {rhs}$"


@register
class JointBalanceEquation(Drill):
    """節点の水平・鉛直の力のつり合いの式を選ぶ。sin と cos の取り違え（sin_cos）・軸力か荷重の向きの符号（sign）・
    荷重を入れる向きの誤り（load_axis）を見分ける。"""
    skill = "joint_balance"

    def generate(self, rng):
        self.axis = rng.choice(["h", "v"])
        self.load = rng.choice(["down", "right"])
        self.upper_inclined = rng.random() < 0.7
        f = "cos" if self.axis == "h" else "sin"
        g = "sin" if self.axis == "h" else "cos"
        load_here = (self.axis == "h") == (self.load == "right")
        load_sign = 1 if self.load == "right" else -1      # 右向き・上向きを正

        def members(func, s1=-1, s2=-1):
            out = [(s1, f"N_1\\{func}\\theta_1")]
            if self.upper_inclined:
                out.append((s2, f"N_2\\{func}\\theta_2"))
            elif func == "cos":                            # 水平な部材2: cos0 = 1, sin0 = 0
                out.append((s2, "N_2"))
            return out

        right = members(f) + ([(load_sign, "P")] if load_here else [])
        swapped = members(g) + ([(load_sign, "P")] if load_here else [])
        if load_here:
            third = (members(f) + [(-load_sign, "P")], "sign")
            axis = members(f)                               # 荷重を入れ忘れる
        else:
            if len(members(f)) == 2:
                third = (members(f, -1, 1), "sign")         # 片方の部材の向きを逆に
            else:                                           # 項が1つだと符号を変えても同じ式になる
                third = ([(-1, "N_1\\sin\\theta_1"), (-1, "N_2")], "horizontal_member")
            axis = members(f) + [(load_sign, "P")]          # 別の向きの荷重を入れる
        self.choices = [Choice("", _equation(right), ""), Choice("", _equation(swapped), "sin_cos"),
                        Choice("", _equation(third[0]), third[1]), Choice("", _equation(axis), "load_axis")]
        self.figure = _two_member_figure(self.load, self.upper_inclined)

    def prompt(self):
        upper = "部材2（水平から $\\theta_2$）" if self.upper_inclined else "水平な部材2"
        axis = "水平方向（右向きを正）" if self.axis == "h" else "鉛直方向（上向きを正）"
        load = "下向き" if self.load == "down" else "右向き"
        return (f"壁にピンで留めた部材1（水平から $\\theta_1$）と{upper}の節点に，{load}の荷重 $P$ が働く。"
                f"軸力 $N_1$・$N_2$ を引張を正（節点を部材の向きに引く）とするとき，節点の{axis}の力のつり合いの式はどれか。")

    def explanation(self):
        lines = ["引張の軸力は節点を部材の側（左下）へ引くので，軸力の分力はどれも左向き・下向き（負）になる。",
                 "角 $\\theta$ をはさむ水平の分力が $N\\cos\\theta$，鉛直の分力が $N\\sin\\theta$。"]
        if not self.upper_inclined:
            lines.append("水平な部材2の軸力は水平の分力だけ（$\\cos 0 = 1$，$\\sin 0 = 0$）。")
        load_here = (self.axis == "h") == (self.load == "right")
        lines.append("荷重 $P$ はこの向きのつり合いに入る（" + ("右向きなので正）。" if self.load == "right" else "下向きなので負）。")
                     if load_here else "荷重 $P$ はこの向きの分力を持たないので，この式には入らない。")
        lines.append(f"よって {self.correct_choice().text}")
        return lines


# 両方が斜めの部材（θ1 = 60°, θ2 = 30°。sin(θ1 − θ2) = 1/2 で答えが √3 と整数になる）。値は P の何倍か（引張を正）
_K_TEX = {1: "P", 3 ** 0.5: "\\sqrt{3}P", 1 / 3 ** 0.5: "\\dfrac{P}{\\sqrt{3}}", 2: "2P", 0.5: "\\dfrac{P}{2}",
          2 / 3 ** 0.5: "\\dfrac{2P}{\\sqrt{3}}", 3 ** 0.5 / 2: "\\dfrac{\\sqrt{3}}{2}P"}


def _k_tex(k: float) -> str:
    for v, t in _K_TEX.items():
        if abs(abs(k) - v) < 1e-9:
            return ("-" if k < 0 else "") + t
    raise ValueError(k)


def _solve_two_members(c1, s1, c2, s2, load):
    """右向き・上向きを正: -N1 c1 - N2 c2 + Px = 0, -N1 s1 - N2 s2 - Py = 0 の N1, N2（P = 1）。"""
    px, py = (1, 0) if load == "right" else (0, 1)
    # N1 c1 + N2 c2 = px, N1 s1 + N2 s2 = -py
    det = c1 * s2 - c2 * s1
    return (px * s2 - c2 * (-py)) / det, (c1 * (-py) - px * s1) / det


@register
class JointEquilibriumInclined(Drill):
    """両方が斜めの2本の部材の節点（演習のトラス）。軸力の符号（sign）・もう一方の部材（other_member）・
    sin と cos の取り違え（sin_cos）を見分ける。"""
    skill = "joint_equilibrium"

    def generate(self, rng):
        self.load = rng.choice(["down", "right"])
        self.member = rng.choice([1, 2])
        c = lambda a: math.cos(math.radians(a))
        s = lambda a: math.sin(math.radians(a))
        self.n = _solve_two_members(c(60), s(60), c(30), s(30), self.load)
        swapped = _solve_two_members(s(60), c(60), s(30), c(30), self.load)
        i = self.member - 1
        ans = self.n[i]
        cands = [("", ans), ("sign", -ans), ("other_member", self.n[1 - i]), ("sin_cos", swapped[i])]
        fill = [k * sg for k in (1, 3 ** 0.5, 2, 0.5, 1 / 3 ** 0.5) for sg in (1, -1)]
        rng.shuffle(fill)
        cands += [("wrong", k) for k in fill]
        picked, seen = [], set()
        for code, k in cands:
            key = round(k, 9)
            if key in seen:
                continue
            seen.add(key)
            picked.append(Choice("", f"$N_{self.member} = {_k_tex(k)}$", code))
            if len(picked) == 4:
                break
        self.choices = picked
        self.figure = _two_member_figure(self.load, True, "60°", "30°")

    def prompt(self):
        load = "下向き" if self.load == "down" else "右向き"
        return (f"壁にピンで留めた部材1（水平から $60^\\circ$）と部材2（水平から $30^\\circ$）の節点に，{load}の荷重 $P$ が働く。"
                f"部材{self.member}の軸力 $N_{self.member}$（引張を正，圧縮は負）はどれか。")

    def explanation(self):
        px = "+ P " if self.load == "right" else ""
        py = "- P " if self.load == "down" else ""
        n1, n2 = (_k_tex(v) for v in self.n)
        return ["引張の軸力は節点を部材の側（左下）へ引く。右向き・上向きを正として節点のつり合いは",
                f"水平: $-N_1\\cos 60^\\circ - N_2\\cos 30^\\circ {px}= 0$ → $-\\dfrac{{1}}{{2}}N_1 - \\dfrac{{\\sqrt{{3}}}}{{2}}N_2 {px}= 0$",
                f"鉛直: $-N_1\\sin 60^\\circ - N_2\\sin 30^\\circ {py}= 0$ → $-\\dfrac{{\\sqrt{{3}}}}{{2}}N_1 - \\dfrac{{1}}{{2}}N_2 {py}= 0$",
                f"2式を連立して解くと $N_1 = {n1}$，$N_2 = {n2}$（負は圧縮）。"]


# ================================================================ 積分・図心（2026-12-04。3ME 後期9週）

@register
class IntegralPoly(Drill):
    """多項式の定積分。次数で割り忘れ（no_divide）・微分してしまう（derivative）を見分ける。"""
    skill = "integral_poly"

    def generate(self, rng):
        for _ in range(100):
            self.form = rng.choice(["mono", "binom"])
            self.a = _digit(rng, 1, 6)
            if self.form == "mono":
                self.c, self.n = _digit(rng, 1, 9), rng.choice([1, 2])
                ans = self.c * self.a ** (self.n + 1) / (self.n + 1)
                self.mis = {"no_divide": self.c * self.a ** (self.n + 1), "derivative": self.n * self.c * self.a ** (self.n - 1)}
            else:
                self.p, self.q = _digit(rng, 1, 9), _digit(rng, 1, 9)
                ans = self.p * self.a + self.q * self.a ** 2 / 2
                self.mis = {"no_divide": self.p * self.a + self.q * self.a ** 2, "derivative": self.q}
            if ans == int(ans) and ans >= 2 and round_sig(ans) == ans:
                self.answer = ans
                return

    def misconceptions(self):
        return self.mis

    def integrand(self):
        if self.form == "mono":
            return f"{tex_num(self.c) if self.c != 1 else ''}y{'^2' if self.n == 2 else ''}"
        return f"\\left({self.p} + {self.q if self.q != 1 else ''}y\\right)"

    def prompt(self):
        return f"$\\displaystyle\\int_0^{{{self.a}}} {self.integrand()}\\,\\mathrm{{d}}y$ を求めよ。"

    def explanation(self):
        if self.form == "mono":
            k = self.n + 1
            return [f"$\\displaystyle\\int y^{self.n}\\,\\mathrm{{d}}y = \\frac{{y^{k}}}{{{k}}}$（次数を1つ上げ，その数で割る）。",
                    f"$= \\left[\\dfrac{{{self.c if self.c != 1 else ''}y^{k}}}{{{k}}}\\right]_0^{{{self.a}}} = {tex_num(self.answer)}$"]
        return [f"$= \\left[{self.p}y + \\dfrac{{{self.q if self.q != 1 else ''}y^2}}{{2}}\\right]_0^{{{self.a}}} = "
                f"{self.p}\\times{self.a} + \\dfrac{{{self.q}\\times{self.a}^2}}{{2}} = {tex_num(self.answer)}$"]


def _section_svg(pts_mm, dims, scale, ox=40, oy=24, w=220, h=170):
    """断面の図（mm の座標、y 下向き。上端に原点）と寸法 [(種類, a, b, 位置, ラベル)]。"""
    P = lambda x, y: (ox + x * scale, oy + y * scale)
    body = G.polygon([P(x, y) for x, y in pts_mm], fill="#e8eef4")
    for kind, a, b, at, label in dims:
        if kind == "h":
            body += G.dim(P(a, 0)[0], P(b, 0)[0], P(0, at)[1], label)
        else:
            body += G.vdim(P(at, 0)[0], P(0, a)[1], P(0, b)[1], label)
    return G.svg(w, h, body)


@register
class WidthFunction(Drill):
    """上端から y の位置の幅 b(y)。上下を逆にする（flipped）・高さで割り忘れ（no_scale）を見分ける。"""
    skill = "width_function"

    KINDS = {
        "tri_down": ("上の頂点から下へ広がる三角形（下の辺の幅 $B$，高さ $H$）", r"\dfrac{B}{H}y",
                     [("flipped", r"\dfrac{B}{H}(H - y)"), ("inverted", r"\dfrac{H}{B}y"), ("no_scale", "By")]),
        "tri_up": ("上の辺（幅 $B$）から下の頂点へ狭まる三角形（高さ $H$）", r"\dfrac{B}{H}(H - y)",
                   [("flipped", r"\dfrac{B}{H}y"), ("sign", r"\dfrac{B}{H}(H + y)"), ("no_scale", "B - y")]),
        "trap": ("上の辺の幅 $b_1$，下の辺の幅 $b_2$，高さ $H$ の台形", r"b_1 + \dfrac{b_2 - b_1}{H}y",
                 [("flipped", r"b_2 + \dfrac{b_1 - b_2}{H}y"), ("no_scale", r"b_1 + (b_2 - b_1)y"), ("average", r"\dfrac{b_1 + b_2}{2}")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        name, right, wrongs = self.KINDS[self.kind]
        self.choices = [Choice("", f"$b(y) = {right}$", "")] + [Choice("", f"$b(y) = {w}$", c) for c, w in wrongs]
        if self.kind == "tri_down":
            pts, dims = [(0, 0), (40, 80), (-40, 80)], [("h", -40, 40, 92, "B"), ("v", 0, 80, -52, "H")]
        elif self.kind == "tri_up":
            pts, dims = [(-40, 0), (40, 0), (0, 80)], [("h", -40, 40, -10, "B"), ("v", 0, 80, -52, "H")]
        else:
            pts, dims = [(-20, 0), (20, 0), (45, 80), (-45, 80)], [("h", -20, 20, -10, "b₁"), ("h", -45, 45, 92, "b₂"),
                                                                  ("v", 0, 80, -57, "H")]
        # 上の辺の寸法（y=-10）の文字が上端で切れないよう、上に余白をとる（2026-12-04 ユーザー指摘「B が見切れている」）
        self.figure = _section_svg(pts, dims, 1.4, ox=110, oy=42, w=230, h=190)

    def prompt(self):
        return f"{self.KINDS[self.kind][0]}で，上端から $y$ の位置の幅 $b(y)$ はどれか。"

    def explanation(self):
        return ["幅は $y$ について直線的に変わるので，$y=0$ と $y=H$ の幅を通る1次式にする。",
                f"$b(y) = {self.KINDS[self.kind][1]}$（$y=0$・$y=H$ を代入して確かめる）"]


@register
class CentroidShape(Drill):
    """基本の図形の図心の位置（上端から）。反対側から測る（from_other_side）・真ん中にする（half）を見分ける。"""
    skill = "centroid_shape"

    KINDS = {
        "rect": ("幅 $b$，高さ $h$ の長方形", r"\dfrac{h}{2}", [("third", r"\dfrac{h}{3}"), ("two_thirds", r"\dfrac{2h}{3}"), ("quarter", r"\dfrac{h}{4}")]),
        "tri_apex_top": ("頂点が上，底辺が下の三角形（高さ $h$）", r"\dfrac{2h}{3}",
                         [("from_other_side", r"\dfrac{h}{3}"), ("half", r"\dfrac{h}{2}"), ("wrong", r"\dfrac{3h}{4}")]),
        "tri_base_top": ("底辺が上，頂点が下の三角形（高さ $h$）", r"\dfrac{h}{3}",
                         [("from_other_side", r"\dfrac{2h}{3}"), ("half", r"\dfrac{h}{2}"), ("wrong", r"\dfrac{h}{4}")]),
        "semicircle": ("直線の辺が上にある半径 $r$ の半円", r"\dfrac{4r}{3\pi}",
                       [("half", r"\dfrac{r}{2}"), ("from_other_side", r"r - \dfrac{4r}{3\pi}"), ("wrong", r"\dfrac{r}{\pi}")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        name, right, wrongs = self.KINDS[self.kind]
        self.choices = [Choice("", f"$y_g = {right}$", "")] + [Choice("", f"$y_g = {w}$", c) for c, w in wrongs]
        if self.kind == "rect":
            pts, dims = [(-35, 0), (35, 0), (35, 70), (-35, 70)], [("v", 0, 70, -47, "h")]
        elif self.kind == "tri_apex_top":
            pts, dims = [(0, 0), (40, 70), (-40, 70)], [("v", 0, 70, -52, "h")]
        elif self.kind == "tri_base_top":
            pts, dims = [(-40, 0), (40, 0), (0, 70)], [("v", 0, 70, -52, "h")]
        else:
            pts = [(50 * math.cos(math.pi * i / 30), 50 * math.sin(math.pi * i / 30)) for i in range(31)]
            dims = [("v", 0, 50, -62, "r")]
        self.figure = _section_svg(pts, dims, 1.5, ox=115, oy=30, w=230, h=150)

    def prompt(self):
        return f"{self.KINDS[self.kind][0]}の図心の，上端からの距離 $y_g$ はどれか。"

    def explanation(self):
        notes = {"rect": "長方形の図心は真ん中。",
                 "tri_apex_top": "三角形の図心は底辺から高さの $\\dfrac{1}{3}$（頂点から $\\dfrac{2}{3}$）。底辺が下なので上端（頂点）から $\\dfrac{2h}{3}$。",
                 "tri_base_top": "三角形の図心は底辺から高さの $\\dfrac{1}{3}$。底辺が上なので上端から $\\dfrac{h}{3}$。",
                 "semicircle": "半円の図心は直線の辺から $\\dfrac{4r}{3\\pi}$（$\\approx 0.42r$。半分より辺に近い）。"}
        return [notes[self.kind]]


@register
class CentroidComposite(Drill):
    """長方形を組み合わせた断面（T形・穴あき）の図心。面積で重みを付けずに平均（unweighted）・
    穴の分を足してしまう（hole_added）を見分ける。"""
    skill = "centroid_composite"
    VARIANTS = {'rect': ['area/rect']}
    unit = "mm"

    def generate(self, rng):
        self.pick_variant(rng)
        for _ in range(200):
            self.kind = rng.choice(["T", "hole"])
            if self.kind == "T":
                B, t = rng.choice([40, 60, 80]), rng.choice([10, 20])
                w, h = rng.choice([10, 20]), rng.choice([30, 40, 60])
                parts = [(B * t, t / 2), (w * h, t + h / 2)]
                self.dims = (B, t, w, h)
                self.mis = {"unweighted": (parts[0][1] + parts[1][1]) / 2}
            else:
                B, H = rng.choice([40, 60]), rng.choice([60, 80])
                b, d = rng.choice([20]), rng.choice([20, 30, 40])
                parts = [(B * H, H / 2), (-b * b, d)]
                self.dims = (B, H, b, d)
                self.mis = {"hole_added": (B * H * H / 2 + b * b * d) / (B * H + b * b),
                            "unweighted": (H / 2 + d) / 2}
            A = sum(a for a, _ in parts)
            ans = sum(a * y for a, y in parts) / A
            if round_sig(ans) == ans and abs(ans - parts[0][1]) > 1e-9:
                self.parts, self.answer = parts, ans
                break
        self.figure = self._figure()

    def _figure(self):
        if self.kind == "T":
            B, t, w, h = self.dims
            pts = [(-B / 2, 0), (B / 2, 0), (B / 2, t), (w / 2, t), (w / 2, t + h), (-w / 2, t + h), (-w / 2, t), (-B / 2, t)]
            dims = [("h", -B / 2, B / 2, -10, f"{B}"), ("h", -w / 2, w / 2, t + h + 12, f"{w}"),
                    ("v", 0, t, -B / 2 - 12, f"{t}"), ("v", t, t + h, -B / 2 - 12, f"{h}")]
            sc = min(150 / B, 110 / (t + h + 14))
            return _section_svg(pts, dims, sc, ox=120, oy=44, w=240, h=190)
        B, H, b, d = self.dims
        sc = 120 / max(B, H)
        P = lambda x, y: (120 + x * sc, 26 + y * sc)
        body = G.polygon([P(-B / 2, 0), P(B / 2, 0), P(B / 2, H), P(-B / 2, H)], fill="#e8eef4")
        body += G.polygon([P(-b / 2, d - b / 2), P(b / 2, d - b / 2), P(b / 2, d + b / 2), P(-b / 2, d + b / 2)])
        body += G.dim(P(-B / 2, 0)[0], P(B / 2, 0)[0], P(0, H)[1] + 14, f"{B}")
        body += G.vdim(P(-B / 2, 0)[0] - 14, P(0, 0)[1], P(0, H)[1], f"{H}")
        body += G.vdim(P(B / 2, 0)[0] + 30, P(0, 0)[1], P(0, d)[1], f"{d}")
        body += G.line(P(b / 2, d)[0], P(0, d)[1], P(B / 2, 0)[0] + 36, P(0, d)[1], G.MUTED, 0.8, "3 2")
        return G.svg(260, 180, body)

    def prompt(self):
        if self.kind == "T":
            return "図のT形の断面（寸法は mm）の図心の，上端からの距離 $y_g$ はどれか。"
        return (f"図の長方形から一辺 ${self.dims[2]}\\ \\mathrm{{mm}}$ の正方形の穴（中心は上端から図の距離）を抜いた断面"
                "（寸法は mm）の図心の，上端からの距離 $y_g$ はどれか。")

    def explanation(self):
        terms_q = " + ".join(f"({tex_num(a)})\\times{tex_num(y)}" for a, y in self.parts)
        terms_a = " + ".join(f"({tex_num(a)})" for a, _ in self.parts)
        head = ("上のフランジと下のウェブの2つの長方形に分ける。" if self.kind == "T"
                else "穴の無い長方形から，穴の分を負の面積として引く。")
        return [head, "$y_g = \\dfrac{\\sum A_i y_i}{\\sum A_i}$（面積で重みを付けた平均）",
                f"$y_g = \\dfrac{{{terms_q}}}{{{terms_a}}} = {tex_num(self.answer)}\\ \\mathrm{{mm}}$"]


@register
class CentroidIntegral(Drill):
    """積分で図心を求める式。帯の面積（no_dy・y_as_width）・y の重み（no_weight）・割り忘れ（no_divide）を見分ける。"""
    skill = "centroid_integral"

    KINDS = {
        "formula": ("上端から $y$ の位置の幅が $b(y)$ の断面（高さ $H$）の図心の，上端からの距離 $y_g$ を求める式はどれか。",
                    r"y_g = \dfrac{\int_0^H y\,b(y)\,\mathrm{d}y}{\int_0^H b(y)\,\mathrm{d}y}",
                    [("no_divide", r"y_g = \int_0^H y\,b(y)\,\mathrm{d}y"),
                     ("inverted", r"y_g = \dfrac{\int_0^H b(y)\,\mathrm{d}y}{\int_0^H y\,b(y)\,\mathrm{d}y}"),
                     ("no_weight", r"y_g = \dfrac{\int_0^H y\,\mathrm{d}y}{H}")]),
        "strip": ("上端から $y$ の位置にある厚さ $\\mathrm{d}y$ の横の帯の面積 $\\mathrm{d}A$ はどれか（幅は $b(y)$）。",
                  r"\mathrm{d}A = b(y)\,\mathrm{d}y",
                  [("no_dy", r"\mathrm{d}A = b(y)"), ("y_as_width", r"\mathrm{d}A = y\,\mathrm{d}y"),
                   ("moment", r"\mathrm{d}A = y\,b(y)\,\mathrm{d}y")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        q, right, wrongs = self.KINDS[self.kind]
        self.choices = [Choice("", f"${right}$", "")] + [Choice("", f"${w}$", c) for c, w in wrongs]
        sc = 1.4
        P = lambda x, y: (115 + x * sc, 24 + y * sc)
        body = G.polygon([P(0, 0), P(45, 85), P(-45, 85)], fill="#e8eef4")
        yb = 50
        body += G.polygon([P(-yb * 45 / 85, yb), P(yb * 45 / 85, yb), P((yb + 6) * 45 / 85, yb + 6), P(-(yb + 6) * 45 / 85, yb + 6)],
                          fill=G.BLUE, stroke=G.BLUE, w=0.5)
        body += G.vdim(P(-60, 0)[0], P(0, 0)[1], P(0, yb)[1], "y")
        body += G.text(P(45, yb)[0] + 2, P(0, yb + 4)[1], "dy", 12, "start")
        body += G.text(P(0, yb)[0], P(0, yb)[1] - 5, "b(y)", 12)
        self.figure = G.svg(230, 160, body)

    def prompt(self):
        return self.KINDS[self.kind][0]

    def explanation(self):
        return ["横の帯の面積は 幅×厚さ $= b(y)\\,\\mathrm{d}y$。全体の面積 $A = \\int_0^H b(y)\\,\\mathrm{d}y$。",
                "図心は帯の位置 $y$ を面積で重みを付けて平均したもの: "
                "$y_g = \\dfrac{\\int_0^H y\\,b(y)\\,\\mathrm{d}y}{\\int_0^H b(y)\\,\\mathrm{d}y}$"]


# ================================================================ せん断・ひずみエネルギー・衝撃（2026-12-04。4ME 後期7〜8週）

def _block_svg(label_force="P", show_a=True):
    """床に固定したブロックの上面に水平な力。"""
    body = G.hwall(130, 30, 200, "below")
    body += G.rect(60, 60, 100, 70, "#e8eef4")
    body += G.arrow(60, 60, 140, 60, G.RED, 2.2, 9) + G.text(100, 52, label_force, 14, color=G.RED)
    body += (G.dim(60, 160, 148, "a") if show_a else "") + G.vdim(192, 60, 130, "L")
    return G.svg(230, 165, body)


@register
class ShearStressDefinition(Drill):
    """せん断応力 τ=P/A。せん断面ではなく側面の面積（wrong_face）・単位の換算（power10）を見分ける。
    ブロック（長方形の面積）とピン（円の面積）（2026-12-05。苦手な形の方を出す）。"""
    skill = "shear_stress_def"
    VARIANTS = {'block': ['area/rect'], 'pin': ['area/circle']}
    unit = "MPa"

    def generate(self, rng):
        if self.pick_variant(rng) == "pin":
            # π が入るので丸棒の応力と同じく文字式で答える
            self.choices = [Choice("", r"$\tau = \dfrac{4P}{\pi d^2}$", ""),
                            Choice("", r"$\tau = \dfrac{P}{\pi d^2}$", "diameter_as_radius"),
                            Choice("", r"$\tau = \dfrac{P}{\pi d}$", "perimeter"),
                            Choice("", r"$\tau = \dfrac{\pi d^2}{4P}$", "inverted")]
            body = G.rect(20, 50, 150, 22, "#e8eef4") + G.rect(110, 72, 150, 22, "#e8eef4")
            body += G.rect(132, 40, 16, 64, "#c9d2d8")
            body += G.arrow(60, 61, 10, 61, G.RED, 2.2, 9) + G.arrow(220, 83, 270, 83, G.RED, 2.2, 9)
            body += G.text(34, 50, "P", 14, color=G.RED) + G.text(250, 74, "P", 14, color=G.RED)
            body += G.dim(132, 148, 122, "") + _lab(140, 140, "d")
            self.figure = G.svg(280, 150, body)
            return
        for _ in range(200):
            self.a, self.b = rng.choice([20, 40, 50, 100]), rng.choice([20, 40, 50, 100])
            self.L = rng.choice([10, 20, 30])
            self.P = _digit(rng) * rng.choice([1, 10])
            ans = self.P * 1e3 / (self.a * self.b)
            if round_sig(ans) == ans and 0.1 <= ans < 1000:
                self.answer = ans
                break
        self.figure = _block_svg()

    def misconceptions(self):
        return {"wrong_face": self.P * 1e3 / (self.a * self.L), "half": self.answer / 2}

    def prompt(self):
        if self.variant == "pin":
            return ("重ねた2枚の板を直径 $d$ のピン1本でつなぎ，荷重 $P$ で引っ張る。"
                    "ピンの断面に生じるせん断応力 $\\tau$ を表す式はどれか。")
        return (f"床に固定したブロック（上面 $a\\times b = {self.a}\\ \\mathrm{{mm}}\\times{self.b}\\ \\mathrm{{mm}}$，"
                f"厚さ $L = {self.L}\\ \\mathrm{{mm}}$）の上面に，水平な力 $P = {self.P}\\ \\mathrm{{kN}}$ が働く。"
                "ブロックに生じるせん断応力 $\\tau$ はどれか。")

    def explanation(self):
        if self.variant == "pin":
            return ["ピンは2枚の板の境目の1つの断面（直径 $d$ の円）でせん断される: $A = \\dfrac{\\pi d^2}{4}$（$\\pi d$ は円周の長さ）。",
                    "$\\tau = \\dfrac{P}{A} = \\dfrac{4P}{\\pi d^2}$"]
        return ["せん断応力は力に平行な面（ここでは上面と平行な水平の断面）の面積で割る: $\\tau = \\dfrac{P}{ab}$。",
                f"$\\tau = \\dfrac{{{self.P}\\times10^3\\ \\mathrm{{N}}}}{{{self.a}\\times{self.b}\\ \\mathrm{{mm^2}}}} = "
                f"{tex_num(self.answer)}\\ \\mathrm{{MPa}}$（$\\mathrm{{N/mm^2 = MPa}}$）"]


@register
class ShearHooke(Drill):
    """τ=Gγ と λ=γL。G の単位（power10）・掛けると割るの取り違え（multiplied/divided）を見分ける。"""
    skill = "shear_hooke"

    def generate(self, rng):
        self.kind = rng.choice(["gamma", "lambda"])
        if self.kind == "gamma":
            self.G = rng.choice([20, 40, 80])
            self.tau = self.G * _digit(rng, 1, 5) / 10 * rng.choice([1, 10])   # γ = τ/G が1桁×10^n
            self.answer = self.tau / (self.G * 1e3)
            self.unit = ""
        else:
            self.gamma_m, self.gamma_e = _digit(rng, 1, 9), rng.choice([-3, -2])
            self.L = rng.choice([10, 20, 50])
            self.answer = self.gamma_m * 10 ** self.gamma_e * self.L
            self.unit = "mm"

    def misconceptions(self):
        if self.kind == "gamma":
            return {"multiplied": self.tau * self.G * 1e3}
        return {"divided": self.gamma_m * 10 ** self.gamma_e / self.L}

    def prompt(self):
        if self.kind == "gamma":
            return (f"横弾性係数 $G = {self.G}\\ \\mathrm{{GPa}}$ の材料にせん断応力 $\\tau = {tex_num(self.tau)}\\ \\mathrm{{MPa}}$ が生じた。"
                    "せん断ひずみ $\\gamma$ はどれか。")
        return (f"厚さ $L = {self.L}\\ \\mathrm{{mm}}$ のブロックにせん断ひずみ $\\gamma = {self.gamma_m}\\times10^{{{self.gamma_e}}}$ が生じた。"
                "上面の横のずれ $\\lambda$ はどれか。")

    def explanation(self):
        if self.kind == "gamma":
            return ["$\\tau = G\\gamma$ より $\\gamma = \\dfrac{\\tau}{G}$。単位をそろえる（$1\\ \\mathrm{GPa} = 10^3\\ \\mathrm{MPa}$）。",
                    f"$\\gamma = \\dfrac{{{tex_num(self.tau)}}}{{{self.G}\\times10^3}} = {tex_sci(self.answer)}$"]
        return ["せん断ひずみはずれの角度（小さい角）で，$\\gamma = \\dfrac{\\lambda}{L}$。よって $\\lambda = \\gamma L$。",
                f"$\\lambda = {self.gamma_m}\\times10^{{{self.gamma_e}}}\\times{self.L} = {tex_num(self.answer)}\\ \\mathrm{{mm}}$"]


@register
class StrainEnergy(Drill):
    """ひずみエネルギー U=Pδ/2（荷重と変形の線の下の三角形）。1/2 の付け忘れ（no_half）・単位（power10）を見分ける。"""
    skill = "strain_energy"
    VARIANTS = {'triangle': ['area/triangle']}
    unit = "J"

    def generate(self, rng):
        self.pick_variant(rng)
        for _ in range(100):
            self.P, self.d = _digit(rng, 1, 9) * rng.choice([1, 10]), _digit(rng, 1, 9) * rng.choice([0.1, 1])
            self.d = round(self.d, 1)
            ans = self.P * self.d / 2          # kN×mm = J
            if round_sig(ans) == ans:
                self.answer = ans
                break
        body = G.arrow(30, 140, 210, 140, G.MUTED, 1.2, 6) + G.arrow(30, 140, 30, 15, G.MUTED, 1.2, 6)
        body += G.polygon([(30, 140), (170, 40), (170, 140)], fill="#cfe0ef", stroke="none")
        body += G.line(30, 140, 170, 40, G.BLUE, 2.4) + G.line(170, 40, 170, 140, G.MUTED, 1, "4 3")
        body += G.line(30, 40, 170, 40, G.MUTED, 1, "4 3")
        body += G.text(205, 157, "δ", 13, color=G.MUTED) + G.text(18, 22, "P", 13, color=G.MUTED)
        body += G.text(170, 157, f"{tex_num(self.d)} mm", 12, italic=False) + G.text(36, 34, f"{tex_num(self.P)} kN", 12, "start", italic=False)
        self.figure = G.svg(240, 170, body)

    def misconceptions(self):
        return {"no_half": self.P * self.d}

    def prompt(self):
        return ("棒をゆっくり引っ張ると，荷重 $P$ と伸び $\\delta$ は図の直線のように比例して増え，"
                f"$P = {tex_num(self.P)}\\ \\mathrm{{kN}}$ で $\\delta = {tex_num(self.d)}\\ \\mathrm{{mm}}$ になった。"
                "棒に蓄えられたひずみエネルギー $U$ はどれか。")

    def explanation(self):
        return ["荷重がした仕事＝線の下の三角形の面積: $U = \\dfrac{1}{2}P\\delta$（荷重は0から $P$ まで増えるので半分）。",
                f"$U = \\dfrac{{1}}{{2}}\\times{tex_num(self.P)}\\times10^3\\ \\mathrm{{N}}\\times{tex_num(self.d)}\\times10^{{-3}}\\ \\mathrm{{m}}"
                f" = {tex_num(self.answer)}\\ \\mathrm{{J}}$"]


@register
class StrainEnergyAxial(Drill):
    """棒のひずみエネルギーの式。2乗の付け忘れ（no_square）・1/2 の付け忘れ（no_half）を見分ける。"""
    skill = "strain_energy_axial"

    KINDS = {
        "P": ("長さ $L$，断面積 $A$，縦弾性係数 $E$ の棒を荷重 $P$ で引っ張る。蓄えられるひずみエネルギー $U$ はどれか。",
              r"U = \dfrac{P^2 L}{2AE}",
              [("no_square", r"U = \dfrac{PL}{2AE}"), ("no_half", r"U = \dfrac{P^2 L}{AE}"), ("wrong_square", r"U = \dfrac{PL^2}{2AE}")]),
        "sigma": ("体積 $V$ の棒に一様な垂直応力 $\\sigma$ が生じている（縦弾性係数 $E$）。蓄えられるひずみエネルギー $U$ はどれか。",
                  r"U = \dfrac{\sigma^2}{2E}V",
                  [("no_square", r"U = \dfrac{\sigma}{2E}V"), ("no_half", r"U = \dfrac{\sigma^2}{E}V"), ("inverted", r"U = \dfrac{E\sigma^2}{2}V")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        q, right, wrongs = self.KINDS[self.kind]
        self.choices = [Choice("", f"${right}$", "")] + [Choice("", f"${w}$", c) for c, w in wrongs]

    def prompt(self):
        return self.KINDS[self.kind][0]

    def explanation(self):
        return ["$U = \\dfrac{1}{2}P\\delta$ に $\\delta = \\dfrac{PL}{AE}$ を入れると $U = \\dfrac{P^2L}{2AE}$。",
                "$P = \\sigma A$，$V = AL$ とすると $U = \\dfrac{\\sigma^2}{2E}V$（単位体積あたり $\\dfrac{\\sigma^2}{2E}$）。"]


@register
class StrainEnergyShear(Drill):
    """せん断のひずみエネルギーの式。G の代わりに E（e_for_g）・2乗や 1/2 の付け忘れを見分ける。"""
    skill = "strain_energy_shear"

    KINDS = {
        "P": ("上面の面積 $A$，厚さ $L$，横弾性係数 $G$ のブロックの上面に水平な力 $P$ が働く。蓄えられるひずみエネルギー $U$ はどれか。",
              r"U = \dfrac{P^2 L}{2AG}",
              [("e_for_g", r"U = \dfrac{P^2 L}{2AE}"), ("no_half", r"U = \dfrac{P^2 L}{AG}"), ("no_square", r"U = \dfrac{PL}{2AG}")]),
        "tau": ("体積 $V$ のブロックに一様なせん断応力 $\\tau$ が生じている（横弾性係数 $G$）。蓄えられるひずみエネルギー $U$ はどれか。",
                r"U = \dfrac{\tau^2}{2G}V",
                [("e_for_g", r"U = \dfrac{\tau^2}{2E}V"), ("no_half", r"U = \dfrac{\tau^2}{G}V"), ("no_square", r"U = \dfrac{\tau}{2G}V")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        q, right, wrongs = self.KINDS[self.kind]
        self.choices = [Choice("", f"${right}$", "")] + [Choice("", f"${w}$", c) for c, w in wrongs]
        self.figure = _block_svg(show_a=False) if self.kind == "P" else ""

    def prompt(self):
        return self.KINDS[self.kind][0]

    def explanation(self):
        return ["上面のずれは $\\lambda = \\gamma L = \\dfrac{\\tau}{G}L = \\dfrac{PL}{AG}$。",
                "$U = \\dfrac{1}{2}P\\lambda = \\dfrac{P^2L}{2AG}$。$\\tau = \\dfrac{P}{A}$，$V = AL$ とすると $U = \\dfrac{\\tau^2}{2G}V$"
                "（引張の $\\dfrac{\\sigma^2}{2E}$ の $\\sigma\\to\\tau$，$E\\to G$）。"]


@register
class ImpactEnergy(Drill):
    """衝撃のエネルギーの保存。落ちた後の変形の分の位置エネルギー（no_extra_drop）・1/2（no_half）・力とエネルギーの取り違え
    （force_energy）・運動量（momentum）を見分ける。"""
    skill = "impact_energy"

    KINDS = {
        "drop": ("質量 $m$ の物体が高さ $h$ から落ちて，ばね定数 $k$ の緩衝材を最大 $\\delta$ 縮めた。"
                 "そのときのエネルギーの保存の式はどれか（重力加速度 $g$，緩衝材の質量は考えない）。",
                 r"mg(h + \delta) = \dfrac{1}{2}k\delta^2",
                 [("no_extra_drop", r"mgh = \dfrac{1}{2}k\delta^2"), ("no_half", r"mg(h + \delta) = k\delta^2"),
                  ("force_energy", r"mg(h + \delta) = k\delta")]),
        "cart": ("質量 $m$ の台車が速さ $v$ で，ばね定数 $k$ の緩衝ゴムに水平に衝突し，ゴムを最大 $\\lambda$ 変形させて止まった。"
                 "そのときのエネルギーの保存の式はどれか。",
                 r"\dfrac{1}{2}mv^2 = \dfrac{1}{2}k\lambda^2",
                 [("momentum", r"mv = k\lambda"), ("force_energy", r"\dfrac{1}{2}mv^2 = k\lambda"),
                  ("no_half", r"\dfrac{1}{2}mv^2 = k\lambda^2")]),
        "sudden": ("重さ $W$ の物体を，高さ0から急に（手を放して）棒に載せた。最大の伸びは，静かに載せたときの伸びの何倍か。",
                   "2 倍", [("static", "1 倍（同じ）"), ("wrong", r"$\sqrt{2}$ 倍"), ("squared", "4 倍")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        q, right, wrongs = self.KINDS[self.kind]
        wrap = (lambda s: s) if self.kind == "sudden" else (lambda s: f"${s}$")
        self.choices = [Choice("", wrap(right), "")] + [Choice("", wrap(w), c) for c, w in wrongs]

    def prompt(self):
        return self.KINDS[self.kind][0]

    def explanation(self):
        if self.kind == "drop":
            return ["物体は $h$ 落ちた後さらに $\\delta$ 下がるので，失う位置エネルギーは $mg(h+\\delta)$。",
                    "最も縮んだ瞬間は止まっているので，これが全部ひずみエネルギー $\\dfrac{1}{2}k\\delta^2$ になる。"]
        if self.kind == "cart":
            return ["運動エネルギー $\\dfrac{1}{2}mv^2$ が，止まった瞬間に全部ひずみエネルギー $\\dfrac{1}{2}k\\lambda^2$ になる。"]
        return ["$h = 0$ のとき $W\\delta = \\dfrac{1}{2}k\\delta^2$ より $\\delta = \\dfrac{2W}{k} = 2\\delta_{st}$。"
                "衝撃係数 $1 + \\sqrt{1 + 2h/\\delta_{st}}$ に $h = 0$ を入れても2。"]


# ================================================================ エネルギー・回転・衝撃（2026-12-04 夜。4ME 後期7〜10週の衝撃荷重）

def _choices_from(right: str, wrongs, wrap=lambda s: f"${s}$"):
    return [Choice("", wrap(right), "")] + [Choice("", wrap(w), c) for c, w in wrongs]


@register
class PotentialEnergy(Drill):
    """位置エネルギー mgh。g を掛け忘れる（no_g）・mm のまま（power10）・1/2 を付ける（half）を見分ける。"""
    skill = "potential_energy"
    unit = "J"

    def generate(self, rng):
        for _ in range(200):
            self.m = rng.choice([1, 2, 5, 10, 20, 50])
            self.h = rng.choice([0.1, 0.2, 0.5, 1, 2, 5])
            ans = round(self.m * 9.8 * self.h, 9)
            if round_sig(ans) == ans:
                self.answer = ans
                break
        self.h_mm = rng.random() < 0.4

    def misconceptions(self):
        return {"no_g": self.m * self.h, "half": self.answer / 2}

    def prompt(self):
        h = f"{tex_num(self.h * 1e3)}\\ \\mathrm{{mm}}" if self.h_mm else f"{tex_num(self.h)}\\ \\mathrm{{m}}"
        return (f"質量 $m = {self.m}\\ \\mathrm{{kg}}$ の物体を高さ $h = {h}$ だけ持ち上げた。増えた位置エネルギーはどれか"
                "（重力加速度 $g = 9.8\\ \\mathrm{m/s^2}$）。")

    def explanation(self):
        out = ["位置エネルギーは 重さ（力）$mg$ × 高さ $h$: $U = mgh$。"]
        if self.h_mm:
            out.append(f"高さを m にする: $h = {tex_num(self.h)}\\ \\mathrm{{m}}$。")
        out.append(f"$U = {self.m}\\times9.8\\times{tex_num(self.h)} = {tex_num(self.answer)}\\ \\mathrm{{J}}$")
        return out


@register
class KineticEnergy(Drill):
    """運動エネルギー mv²/2。1/2 の付け忘れ（no_half）・2乗の付け忘れ（no_square）を見分ける。"""
    skill = "kinetic_energy"
    unit = "J"

    def generate(self, rng):
        for _ in range(200):
            self.m = rng.choice([2, 4, 6, 8, 10, 20, 50])
            self.v = rng.choice([1, 3, 4, 5, 10])      # v=2 だと mv²/2 と mv が同じ値になる
            ans = self.m * self.v ** 2 / 2
            if round_sig(ans) == ans:
                self.answer = ans
                break

    def misconceptions(self):
        return {"no_half": self.m * self.v ** 2, "no_square": self.m * self.v / 2}

    def prompt(self):
        return f"質量 $m = {self.m}\\ \\mathrm{{kg}}$ の台車が速さ $v = {self.v}\\ \\mathrm{{m/s}}$ で走っている。運動エネルギーはどれか。"

    def explanation(self):
        return ["$K = \\dfrac{1}{2}mv^2$（速さの2乗に比例）。",
                f"$K = \\dfrac{{1}}{{2}}\\times{self.m}\\times{self.v}^2 = {tex_num(self.answer)}\\ \\mathrm{{J}}$"]


@register
class AngularVelocity(Drill):
    """回転数 n [rpm] → 角速度 ω=2πn/60 [rad/s]。60 で割り忘れ（no_60）・2π を掛け忘れ（no_2pi）・π だけ（no_2）を見分ける。"""
    skill = "angular_velocity"

    def generate(self, rng):
        self.n = rng.choice([60, 120, 150, 300, 600, 900, 1200, 1500, 1800, 3000, 3600])

        def pi(c):
            return "$\\pi\\ \\mathrm{rad/s}$" if c == 1 else f"${tex_num(c)}\\pi\\ \\mathrm{{rad/s}}$"
        self.choices = [Choice("", pi(self.n / 30), ""), Choice("", pi(2 * self.n), "no_60"),
                        Choice("", f"${tex_num(self.n / 60)}\\ \\mathrm{{rad/s}}$", "no_2pi"),
                        Choice("", pi(self.n / 60), "no_2")]

    def prompt(self):
        return f"軸が毎分 $n = {self.n}$ 回（${self.n}\\ \\mathrm{{rpm}}$）で回っている。角速度 $\\omega$ はどれか。"

    def explanation(self):
        return ["1回転は $2\\pi\\ \\mathrm{rad}$，1分は $60\\ \\mathrm{s}$: $\\omega = \\dfrac{2\\pi n}{60}$。",
                f"$\\omega = \\dfrac{{2\\pi\\times{self.n}}}{{60}} = {tex_num(self.n / 30)}\\pi\\ \\mathrm{{rad/s}}$"]


@register
class RotationalEnergy(Drill):
    """回転体の運動エネルギー Iω²/2。1/2（no_half）・2乗（no_square）の付け忘れを見分ける。円板の I=mr²/2 を入れる問い
    （no_inertia：I に mr² を入れる）もある。"""
    skill = "rotational_energy"

    def generate(self, rng):
        self.kind = rng.choice(["numeric", "numeric", "disk"])
        if self.kind == "disk":
            self.choices = _choices_from(r"K = \dfrac{1}{4}mr^2\omega^2",
                                         [("no_inertia", r"K = \dfrac{1}{2}mr^2\omega^2"),
                                          ("linear", r"K = \dfrac{1}{2}mr\omega^2"), ("no_square", r"K = \dfrac{1}{4}mr^2\omega")])
            return
        self.unit = "J"
        for _ in range(200):
            self.I = rng.choice([0.1, 0.2, 0.4, 0.5, 1, 2])
            self.w = rng.choice([10, 20, 30, 40, 50])
            ans = round(self.I * self.w ** 2 / 2, 9)
            if round_sig(ans) == ans:
                self.answer = ans
                break

    def misconceptions(self):
        return {"no_half": self.I * self.w ** 2, "no_square": self.I * self.w / 2}

    def prompt(self):
        if self.kind == "disk":
            return ("質量 $m$，半径 $r$ の一様な円板（中心の軸まわりの慣性モーメント $I = \\dfrac{1}{2}mr^2$）が角速度 $\\omega$ で回っている。"
                    "回転の運動エネルギー $K$ はどれか。")
        return (f"慣性モーメント $I = {tex_num(self.I)}\\ \\mathrm{{kg\\cdot m^2}}$ のはずみ車が角速度 $\\omega = {self.w}\\ \\mathrm{{rad/s}}$ "
                "で回っている。回転の運動エネルギーはどれか。")

    def explanation(self):
        head = "回転の運動エネルギーは $K = \\dfrac{1}{2}I\\omega^2$（$\\dfrac{1}{2}mv^2$ の $m \\to I$，$v \\to \\omega$）。"
        if self.kind == "disk":
            return [head, "$I = \\dfrac{1}{2}mr^2$ を入れて $K = \\dfrac{1}{4}mr^2\\omega^2$。"]
        return [head, f"$K = \\dfrac{{1}}{{2}}\\times{tex_num(self.I)}\\times{self.w}^2 = {tex_num(self.answer)}\\ \\mathrm{{J}}$"]


@register
class PowerTorque(Drill):
    """動力 H=Tω（参考資料の記号）。割る（divided）・W と kW（power10）を見分ける。"""
    skill = "power_torque"
    unit = "kW"

    def generate(self, rng):
        for _ in range(200):
            self.T = rng.choice([10, 20, 50, 100, 200, 500])
            self.w = rng.choice([10, 20, 30, 50, 100])
            ans = round(self.T * self.w / 1e3, 9)
            if round_sig(ans) == ans:
                self.answer = ans
                break

    def misconceptions(self):
        return {"divided": self.T / self.w / 1e3}

    def prompt(self):
        return (f"トルク $T = {self.T}\\ \\mathrm{{N\\cdot m}}$ を伝える軸が角速度 $\\omega = {self.w}\\ \\mathrm{{rad/s}}$ で回っている。"
                "伝える動力 $H$ はどれか。")

    def explanation(self):
        return ["動力は 仕事/時間。トルク×回転角/時間 なので $H = T\\omega$（$\\mathrm{N\\cdot m \\times rad/s = W}$）。",
                f"$H = {self.T}\\times{self.w} = {tex_num(self.T * self.w)}\\ \\mathrm{{W}} = {tex_num(self.answer)}\\ \\mathrm{{kW}}$"]


@register
class SpringConstantBar(Drill):
    """棒を軸方向のばねとみたときのばね定数 k=AE/L。逆数（inverted）・L を掛ける（swapped）・A の付け忘れ（no_area）を見分ける。"""
    skill = "spring_constant_bar"

    def generate(self, rng):
        self.choices = _choices_from(r"k = \dfrac{AE}{L}", [("inverted", r"k = \dfrac{L}{AE}"), ("swapped", r"k = \dfrac{EL}{A}"),
                                                          ("no_area", r"k = \dfrac{E}{L}")])

    def prompt(self):
        return ("長さ $L$，断面積 $A$，縦弾性係数 $E$ の棒を，軸方向の力 $P$ と伸び $\\delta$ が $P = k\\delta$ の関係にあるばねとみる。"
                "ばね定数 $k$ はどれか。")

    def explanation(self):
        return ["$\\delta = \\dfrac{PL}{AE}$ を $P = k\\delta$ の形にすると $P = \\dfrac{AE}{L}\\delta$。",
                "よって $k = \\dfrac{AE}{L}$（太く・硬く・短いほど伸びにくい）。"]


@register
class ImpactFactor(Drill):
    """落下による最大の伸び δ=δst(1+√(1+2h/δst))。静かに載せたまま（static）・急に載せた2倍（sudden）・
    1+ の付け忘れ（no_one）を見分ける。"""
    skill = "impact_factor"
    unit = "mm"

    FACTORS = {4: 4, 12: 6, 24: 8, 40: 10}   # h/δst → δ/δst（√(1+2h/δst) が整数になる組）

    def generate(self, rng):
        self.dst = rng.choice([0.1, 0.2, 0.5, 1])
        self.c = rng.choice(sorted(self.FACTORS))
        self.h = round(self.dst * self.c, 9)
        self.answer = round(self.dst * self.FACTORS[self.c], 9)

    def misconceptions(self):
        return {"static": self.dst, "sudden": 2 * self.dst, "no_one": round(self.dst * (self.FACTORS[self.c] - 1), 9)}

    def prompt(self):
        return (f"棒の下端の受け台に重さ $W$ のおもりを静かに載せると，棒は $\\delta_{{st}} = {tex_num(self.dst)}\\ \\mathrm{{mm}}$ 伸びる。"
                f"このおもりを受け台の $h = {tex_num(self.h)}\\ \\mathrm{{mm}}$ 上から落とすと，棒の最大の伸び $\\delta$ はどれか"
                "（棒の質量は考えない）。")

    def explanation(self):
        r = self.FACTORS[self.c] - 1
        return ["エネルギーの保存 $W(h + \\delta) = \\dfrac{1}{2}k\\delta^2$ に $k = \\dfrac{W}{\\delta_{st}}$ を入れて解くと "
                "$\\delta = \\delta_{st}\\left(1 + \\sqrt{1 + \\dfrac{2h}{\\delta_{st}}}\\right)$。",
                f"$\\dfrac{{2h}}{{\\delta_{{st}}}} = {2 * self.c}$ なので $\\delta = \\delta_{{st}}(1 + \\sqrt{{{2 * self.c + 1}}}) = "
                f"{tex_num(self.dst)}\\times(1 + {r}) = {tex_num(self.answer)}\\ \\mathrm{{mm}}$"]


# ================================================================ モーメント・曲げ・ねじり（2026-12-04 夜）

@register
class MomentOfForce(Drill):
    """点 O まわりの力のモーメント（反時計回りを正）。符号（sign）・割る（divided）・mm のまま（power10）を見分ける。"""
    skill = "moment_of_force"
    unit = "kN\\cdot m"

    def generate(self, rng):
        for _ in range(200):
            self.F = _digit(rng)
            self.d = rng.choice([0.2, 0.3, 0.5, 2, 3, 4])
            if round_sig(self.F * self.d) == round(self.F * self.d, 9) and self.F != self.d:
                break
        self.side = rng.choice([1, -1])      # 力の位置: O の右 (+1)・左 (-1)
        self.up = rng.choice([1, -1])        # 力の向き: 上 (+1)・下 (-1)
        self.d_mm = rng.random() < 0.3
        self.answer = round(self.side * self.up * self.F * self.d, 9)   # 右で上向き → 反時計回り
        self.figure = self._figure()

    def _figure(self):
        ox, yc = 200, 75
        xf = ox + self.side * 160
        body = G.rod(min(ox, xf) - 10, max(ox, xf) + 10, yc, 12)
        body += f'<circle cx="{ox}" cy="{yc}" r="5" fill="#fff" stroke="{G.INK}" stroke-width="1.6"/>'
        y0, y1 = (yc + 52, yc + 7) if self.up > 0 else (yc - 52, yc - 7)
        body += G.arrow(xf, y0, xf, y1, G.BLUE, 2, 8)
        anchor = "end" if self.side > 0 else "start"      # 文字は O の側（外側は枠からはみ出す）
        body += _lab(xf - 8 * self.side, (y0 + yc) / 2 + 5, "F", "", f"{self.F} kN", anchor, G.BLUE, 13)
        dl = f"{tex_num(self.d * 1e3)} mm" if self.d_mm else f"{tex_num(self.d)} m"
        yd = yc - 36 if self.up > 0 else yc + 40
        body += G.dim(min(ox, xf), max(ox, xf), yd, "") + _lab((ox + xf) / 2, yd - 5, "d", "", dl, size=13)
        body += _name(ox, yc + 26, "O")
        return G.svg(400, 150, body)

    def misconceptions(self):
        # 符号を確かめる問題なので、符号違いを必ず選択肢に入れる（自動の候補の順では入らないことがあった）
        return {"sign": -self.answer, "divided": round(self.side * self.up * self.F / self.d, 9)}

    def prompt(self):
        return "図の棒の点 O まわりに，力 $F$ が作るモーメント $M$ はどれか（反時計回りを正）。"

    def explanation(self):
        rot = "反時計回り（正）" if self.answer > 0 else "時計回り（負）"
        out = ["モーメントの大きさは 力 × 腕の長さ（O から力の作用線までの距離）: $|M| = Fd$。",
               f"力は O の{'右' if self.side > 0 else '左'}で{'上' if self.up > 0 else '下'}向きなので，棒を{rot}に回す。"]
        if self.d_mm:
            out.append(f"$d = {tex_num(self.d)}\\ \\mathrm{{m}}$ にそろえる。")
        out.append(f"$M = {tex_num(self.answer)}\\ \\mathrm{{kN\\cdot m}}$")
        return out


@register
class MomentBalance(Drill):
    """単純支持ばりの反力（支点 A まわりのモーメントのつり合い）。もう一方の反力（swapped）・半分ずつ（half）・
    L で割り忘れ（no_divide）を見分ける。"""
    skill = "moment_balance"
    unit = "kN"

    def generate(self, rng):
        for _ in range(300):
            self.L = rng.choice([2, 3, 4, 5, 6])
            self.P = rng.choice([2, 3, 4, 6, 8, 10, 12, 20])
            self.a = rng.choice([0.5 * k for k in range(1, 2 * self.L) if 0.5 * k != self.L / 2])
            rb = round(self.P * self.a / self.L, 9)
            if round_sig(rb) == rb and abs(rb * 2 - round(rb * 2)) < 1e-9:
                self.answer = rb
                break
        self.figure = self._figure()

    def _figure(self):
        x0, x1, yb = 40, 300, 70
        sx = lambda x: x0 + (x1 - x0) * x / self.L
        body = G.rect(x0, yb - 6, x1 - x0, 12)
        body += G.polygon([(x0, yb + 6), (x0 - 10, yb + 24), (x0 + 10, yb + 24)])
        body += f'<circle cx="{x1}" cy="{yb + 15}" r="8" fill="#fff" stroke="{G.INK}" stroke-width="1.6"/>'
        body += G.hwall(yb + 24, x0 - 18, x0 + 18) + G.hwall(yb + 24, x1 - 18, x1 + 18)
        body += G.arrow(sx(self.a), yb - 52, sx(self.a), yb - 7, G.BLUE, 2, 8)
        anchor = "start" if self.a <= self.L / 2 else "end"
        body += _lab(sx(self.a) + (8 if anchor == "start" else -8), yb - 36, "P", "", f"{self.P} kN", anchor, G.BLUE, 13)
        body += _name(x0, yb + 48, "A") + _name(x1, yb + 48, "B")
        body += G.dim(x0, sx(self.a), yb + 70, f"a = {tex_num(self.a)} m")
        body += G.dim(x0, x1, yb + 98, f"L = {self.L} m")
        return G.svg(340, 180, body)

    def misconceptions(self):
        return {"swapped": round(self.P * (self.L - self.a) / self.L, 9), "half": self.P / 2, "no_divide": round(self.P * self.a, 9)}

    def prompt(self):
        return (f"長さ $L = {self.L}\\ \\mathrm{{m}}$ の単純支持ばり AB の，A から $a = {tex_num(self.a)}\\ \\mathrm{{m}}$ の位置に"
                f"下向きの荷重 $P = {self.P}\\ \\mathrm{{kN}}$ が働く。支点 B の反力 $R_B$（上向き）はどれか。")

    def explanation(self):
        return ["A まわりのモーメントのつり合い（反時計回りを正）: $R_B L - Pa = 0$（A の反力は A を通るのでモーメントを作らない）。",
                f"$R_B = \\dfrac{{Pa}}{{L}} = \\dfrac{{{self.P}\\times{tex_num(self.a)}}}{{{self.L}}} = {tex_num(self.answer)}\\ \\mathrm{{kN}}$"
                f"（$R_A = P - R_B = {tex_num(round(self.P - self.answer, 9))}\\ \\mathrm{{kN}}$）"]


def _section_rect_svg():
    body = G.rect(70, 30, 60, 100, "#e8eef4")
    body += G.line(40, 80, 160, 80, G.RED, 1.2, "6 3") + G.text(164, 84, "中立軸", 11, "start", G.RED, italic=False)
    body += G.dim(70, 130, 150, "b") + G.vdim(56, 30, 130, "h")
    return G.svg(230, 165, body)


def _section_circle_svg(axis=True):
    body = '<circle cx="100" cy="80" r="50" fill="#e8eef4" stroke="#1d2932" stroke-width="1.6"/>'
    if axis:
        body += G.line(30, 80, 170, 80, G.RED, 1.2, "6 3") + G.text(174, 84, "中立軸", 11, "start", G.RED, italic=False)
    body += G.dim(50, 150, 150, "d")
    return G.svg(230, 165, body)


# 断面二次モーメントは断面の形で分ける（2026-12-05 ユーザー指示「円，三角形，長方形，T型，H型…に分割」）。
# 図の赤い破線が中立軸（問題文で言う）。

def _neutral_axis(y, x1, x2):
    return G.line(x1, y, x2, y, G.RED, 1.2, "6 3")


@register
class MoiRect(Drill):
    """長方形の中立軸まわり bh³/12。軸の取り違え（axis_swapped）・底辺まわり（base_axis）・断面係数（section_modulus）を見分ける。"""
    skill = "moment_of_inertia"
    VARIANTS = {'rect': ['moment_of_inertia/rect', 'area/rect']}

    def generate(self, rng):
        self.pick_variant(rng)
        self.choices = _choices_from(r"I = \dfrac{bh^3}{12}", [("axis_swapped", r"I = \dfrac{b^3h}{12}"), ("base_axis", r"I = \dfrac{bh^3}{3}"),
                                                              ("section_modulus", r"I = \dfrac{bh^2}{6}")])
        self.figure = _section_rect_svg()

    def prompt(self):
        return "幅 $b$，高さ $h$ の長方形断面の，図の中立軸（図心を通る水平な軸）まわりの断面二次モーメント $I$ はどれか。"

    def explanation(self):
        return ["$I = \\int y^2\\,\\mathrm{d}A = \\int_{-h/2}^{h/2} y^2 b\\,\\mathrm{d}y = \\dfrac{bh^3}{12}$。",
                "中立軸に直角な方向の寸法 $h$ が3乗で効く。底辺まわりなら $\\dfrac{bh^3}{3}$。"]


@register
class MoiCircle(Drill):
    """円の中立軸まわり πd⁴/64。断面二次極モーメント（polar）・断面係数（section_modulus）・係数の誤り（wrong）を見分ける。"""
    skill = "moment_of_inertia"
    VARIANTS = {'circle': ['moment_of_inertia/circle', 'area/circle']}

    def generate(self, rng):
        self.pick_variant(rng)
        self.choices = _choices_from(r"I = \dfrac{\pi d^4}{64}", [("polar", r"I = \dfrac{\pi d^4}{32}"), ("section_modulus", r"I = \dfrac{\pi d^3}{32}"),
                                                                  ("wrong", r"I = \dfrac{\pi d^4}{16}")])
        self.figure = _section_circle_svg()

    def prompt(self):
        return "直径 $d$ の円形断面の，図の中立軸（図心を通る水平な軸）まわりの断面二次モーメント $I$ はどれか。"

    def explanation(self):
        return ["円の中立軸まわりは $I = \\dfrac{\\pi d^4}{64}$。",
                "中心まわりの断面二次極モーメントはその2倍 $I_p = \\dfrac{\\pi d^4}{32}$（$I_p = I_x + I_y$）。"]


@register
class MoiTriangle(Drill):
    """三角形の図心まわり bh³/36・底辺まわり bh³/12。長方形と同じにする（rect）・軸の取り違え（other_axis）を見分ける。"""
    skill = "moment_of_inertia"
    VARIANTS = {'triangle': ['moment_of_inertia/triangle', 'area/triangle']}

    KINDS = {
        "G": ("図心を通る（底辺に平行な）軸", r"I = \dfrac{bh^3}{36}",
              [("rect", r"I = \dfrac{bh^3}{12}"), ("other_axis", r"I = \dfrac{bh^3}{4}"), ("wrong", r"I = \dfrac{bh^3}{24}")]),
        "base": ("底辺の軸", r"I = \dfrac{bh^3}{12}",
                 [("other_axis", r"I = \dfrac{bh^3}{36}"), ("apex", r"I = \dfrac{bh^3}{4}"), ("rect_base", r"I = \dfrac{bh^3}{3}")]),
    }

    def generate(self, rng):
        self.pick_variant(rng)
        self.kind = rng.choice(sorted(self.KINDS))
        self.choices = _choices_from(*self.KINDS[self.kind][1:])
        y = 100 if self.kind == "G" else 130
        body = G.polygon([(60, 130), (140, 130), (100, 40)], fill="#e8eef4")
        body += _neutral_axis(y, 36, 176) + G.dim(60, 140, 150, "b") + G.vdim(48, 40, 130, "h")
        self.figure = G.svg(210, 165, body)

    def prompt(self):
        return f"底辺 $b$，高さ $h$ の三角形断面の，{self.KINDS[self.kind][0]}（図の赤い破線）まわりの断面二次モーメント $I$ はどれか。"

    def explanation(self):
        return ["底辺まわりは $I = \\int_0^h y^2\\,b(y)\\,\\mathrm{d}y$（頂点から測った幅 $\\dfrac{b}{h}y$ で積分）から $\\dfrac{bh^3}{12}$。",
                "図心は底辺から $\\dfrac{h}{3}$。平行軸の定理で $I_G = \\dfrac{bh^3}{12} - \\dfrac{bh}{2}\\left(\\dfrac{h}{3}\\right)^2 = \\dfrac{bh^3}{36}$。"]


@register
class MoiHollow(Drill):
    """中空円・箱形は外側から内側を引く。寸法を先に引く（diff_first）・極（polar）・足す（plus）・外側だけ（outer_only）を見分ける。"""
    skill = "moment_of_inertia"
    VARIANTS = {'box': ['moment_of_inertia/hollow', 'area/rect'], 'pipe': ['moment_of_inertia/hollow', 'area/circle']}

    KINDS = {
        "pipe": ("外径 $d_2$，内径 $d_1$ の中空円の断面", r"I = \dfrac{\pi(d_2^4 - d_1^4)}{64}",
                 [("diff_first", r"I = \dfrac{\pi(d_2 - d_1)^4}{64}"), ("polar", r"I = \dfrac{\pi(d_2^4 - d_1^4)}{32}"),
                  ("outer_only", r"I = \dfrac{\pi d_2^4}{64}")]),
        "box": ("外側の幅 $B$・高さ $H$，内側の幅 $b$・高さ $h$ の箱形断面", r"I = \dfrac{BH^3 - bh^3}{12}",
                [("diff_first", r"I = \dfrac{(B - b)(H - h)^3}{12}"), ("plus", r"I = \dfrac{BH^3 + bh^3}{12}"),
                 ("outer_only", r"I = \dfrac{BH^3}{12}")]),
    }

    def generate(self, rng):
        self.kind = self.pick_variant(rng)
        self.choices = _choices_from(*self.KINDS[self.kind][1:])
        if self.kind == "pipe":
            body = ('<circle cx="100" cy="80" r="52" fill="#e8eef4" stroke="#1d2932" stroke-width="1.6"/>'
                    '<circle cx="100" cy="80" r="28" fill="#fff" stroke="#1d2932" stroke-width="1.6"/>')
            body += _neutral_axis(80, 34, 166) + G.dim(48, 152, 150, "d₂") + G.dim(72, 128, 103, "d₁")
        else:
            body = G.rect(60, 25, 80, 110, "#e8eef4") + G.rect(78, 48, 44, 64, "#fff")
            body += _neutral_axis(80, 52, 150) + G.dim(60, 140, 150, "B") + G.vdim(46, 25, 135, "H")
            body += G.dim(78, 122, 104, "b") + G.vdim(168, 48, 112, "h")
        self.figure = G.svg(210, 165, body)

    def prompt(self):
        return f"{self.KINDS[self.kind][0]}の，図の中立軸（赤い破線）まわりの断面二次モーメント $I$ はどれか。"

    def explanation(self):
        return ["中立軸が同じなら，断面二次モーメントは足し引きできる: $I = I_{外側} - I_{内側}$。",
                "寸法を先に引いてから4乗・3乗するのは誤り（$\\int y^2\\,\\mathrm{d}A$ は面積の部分ごとの和）。"
                + (" $I = \\dfrac{\\pi d_2^4}{64} - \\dfrac{\\pi d_1^4}{64}$。" if self.kind == "pipe" else " $I = \\dfrac{BH^3}{12} - \\dfrac{bh^3}{12}$。")]


@register
class MoiH(Drill):
    """H形（I形）断面は外形の長方形から左右の切り欠きを引く。片側だけ引く（one_side）・足す（plus）・ウェブだけ（web_only）を見分ける。"""
    skill = "moment_of_inertia"
    VARIANTS = {'h': ['moment_of_inertia/h']}

    def generate(self, rng):
        self.pick_variant(rng)
        self.choices = _choices_from(r"I = \dfrac{BH^3 - 2bh^3}{12}",
                                     [("one_side", r"I = \dfrac{BH^3 - bh^3}{12}"), ("plus", r"I = \dfrac{BH^3 + 2bh^3}{12}"),
                                      ("web_only", r"I = \dfrac{(B - 2b)H^3}{12}")])
        pts = [(50, 25), (150, 25), (150, 43), (108, 43), (108, 117), (150, 117), (150, 135), (50, 135), (50, 117),
               (92, 117), (92, 43), (50, 43)]
        body = G.polygon(pts, fill="#e8eef4") + _neutral_axis(80, 30, 160)
        body += G.dim(50, 150, 150, "B") + G.vdim(36, 25, 135, "H") + G.vdim(178, 43, 117, "h") + G.dim(108, 150, 62, "b")
        self.figure = G.svg(210, 165, body)

    def prompt(self):
        return ("図の H 形断面（外形の幅 $B$・高さ $H$，左右の切り欠きはそれぞれ幅 $b$・高さ $h$）の，"
                "中立軸（赤い破線）まわりの断面二次モーメント $I$ はどれか。")

    def explanation(self):
        return ["外形の長方形 $\\dfrac{BH^3}{12}$ から，中立軸を挟んで対称な切り欠き2つ（どちらも図心が中立軸の上）$\\dfrac{bh^3}{12}\\times 2$ を引く。",
                "$I = \\dfrac{BH^3 - 2bh^3}{12}$（I 形・溝形も同じ考え方。中立軸が同じ長方形どうしなら足し引きできる）。"]


@register
class MoiT(Drill):
    """T形断面は図心 G を求め，長方形ごとに平行軸の定理で G の軸へ移して足す。移し忘れ（no_transfer）・引く（minus）・
    自分の I を忘れる（no_own）を見分ける。"""
    skill = "composite_section"   # 2026-12-09 まで moment_of_inertia の形の項目（T形）

    def generate(self, rng):
        self.choices = _choices_from(
            r"I = \dfrac{b_1h_1^3}{12} + b_1h_1e_1^2 + \dfrac{b_2h_2^3}{12} + b_2h_2e_2^2",
            [("no_transfer", r"I = \dfrac{b_1h_1^3}{12} + \dfrac{b_2h_2^3}{12}"),
             ("minus", r"I = \dfrac{b_1h_1^3}{12} - b_1h_1e_1^2 + \dfrac{b_2h_2^3}{12} - b_2h_2e_2^2"),
             ("no_own", r"I = b_1h_1e_1^2 + b_2h_2e_2^2")])
        pts = [(50, 37), (150, 37), (150, 57), (110, 57), (110, 147), (90, 147), (90, 57), (50, 57)]
        body = G.polygon(pts, fill="#e8eef4") + _neutral_axis(73, 30, 168)
        body += G.dot(100, 47) + G.dot(100, 102) + G.text(104, 70, "G", 12, "start", G.RED)
        body += G.dim(50, 150, 24, "b₁") + G.vdim(40, 37, 57, "h₁") + G.vdim(40, 57, 147, "h₂") + G.dim(90, 110, 162, "b₂")
        body += G.vdim(188, 47, 73, "e₁") + G.vdim(188, 73, 102, "e₂")
        body += G.line(100, 47, 188, 47, G.INK, 0.6, "2 3") + G.line(100, 102, 188, 102, G.INK, 0.6, "2 3")
        self.figure = G.svg(215, 177, body)

    def prompt(self):
        return ("図の T 形断面（上の長方形 $b_1\\times h_1$，下の長方形 $b_2\\times h_2$）の図心 G を通る中立軸（赤い破線）まわりの"
                "断面二次モーメント $I$ はどれか。$e_1$，$e_2$ は G からそれぞれの長方形の図心（黒い点）までの距離。")

    def explanation(self):
        return ["中立軸が各長方形の図心を通らないので，長方形ごとに平行軸の定理 $I = I_G + Ae^2$ で G の軸へ移してから足す。",
                "上: $\\dfrac{b_1h_1^3}{12} + b_1h_1e_1^2$，下: $\\dfrac{b_2h_2^3}{12} + b_2h_2e_2^2$（$Ae^2$ はいつも足す）。",
                "先に図心の位置を $\\dfrac{\\Sigma A_iy_i}{\\Sigma A_i}$ で求めておく。"]


@register
class ParallelAxis(Drill):
    """平行軸の定理 I=I_G+Ae²。引く（minus）・e の2乗の付け忘れ（no_square）・A の掛け忘れ（no_area）を見分ける。"""
    skill = "parallel_axis"
    unit = "mm^4"

    def generate(self, rng):
        for _ in range(300):
            self.IG = _digit(rng) * 10 ** rng.choice([4, 5])
            self.A = _digit(rng) * 100
            self.e = rng.choice([10, 20, 30, 40, 50])
            ans = self.IG + self.A * self.e ** 2
            if round_sig(ans) == ans:
                self.answer = ans
                break

    def misconceptions(self):
        return {"minus": self.IG - self.A * self.e ** 2, "no_square": self.IG + self.A * self.e, "no_area": self.IG + self.e ** 2}

    def prompt(self):
        return (f"図心を通る軸まわりの断面二次モーメントが $I_G = {tex_sci(self.IG, unit='mm^4')}$，断面積 $A = {tex_num(self.A)}\\ \\mathrm{{mm^2}}$ "
                f"の断面がある。図心の軸から $e = {self.e}\\ \\mathrm{{mm}}$ 離れた平行な軸まわりの断面二次モーメント $I$ はどれか。")

    def explanation(self):
        return ["平行軸の定理: $I = I_G + Ae^2$（図心の軸から離れるほど大きくなる。引くことはない）。",
                f"$I = {tex_sci(self.IG)} + {tex_num(self.A)}\\times{self.e}^2 = {tex_sci(self.answer, unit='mm^4')}$"]


@register
class SectionModulus(Drill):
    """断面係数 Z=I/e。I そのもの（moment_of_inertia）・軸の取り違え（axis_swapped）・極断面係数（polar）を見分ける。"""
    skill = "section_modulus"
    VARIANTS = {'circle': ['moment_of_inertia/circle'], 'rect': ['moment_of_inertia/rect']}

    KINDS = {
        "rect": ("幅 $b$，高さ $h$ の長方形断面", r"Z = \dfrac{bh^2}{6}",
                 [("moment_of_inertia", r"Z = \dfrac{bh^3}{12}"), ("axis_swapped", r"Z = \dfrac{b^2h}{6}"), ("wrong", r"Z = \dfrac{bh^2}{12}")]),
        "circle": ("直径 $d$ の円形断面", r"Z = \dfrac{\pi d^3}{32}",
                   [("moment_of_inertia", r"Z = \dfrac{\pi d^4}{64}"), ("polar", r"Z = \dfrac{\pi d^3}{16}"), ("wrong", r"Z = \dfrac{\pi d^3}{64}")]),
    }

    def generate(self, rng):
        self.kind = self.pick_variant(rng)
        self.choices = _choices_from(*self.KINDS[self.kind][1:])
        self.figure = _section_rect_svg() if self.kind == "rect" else _section_circle_svg()

    def prompt(self):
        return f"{self.KINDS[self.kind][0]}の，図の中立軸まわりの断面係数 $Z$ はどれか。"

    def explanation(self):
        if self.kind == "rect":
            return ["$Z = \\dfrac{I}{y_c}$（$y_c$ は中立軸から縁までの距離）。$I = \\dfrac{bh^3}{12}$，$y_c = \\dfrac{h}{2}$ より $Z = \\dfrac{bh^2}{6}$。"]
        return ["$Z = \\dfrac{I}{y_c}$。$I = \\dfrac{\\pi d^4}{64}$，$y_c = \\dfrac{d}{2}$ より $Z = \\dfrac{\\pi d^3}{32}$。",
                "ねじりの極断面係数 $Z_p = \\dfrac{\\pi d^3}{16}$ はその2倍。"]


@register
class BendingStress(Drill):
    """曲げ応力 σ=M/Z。逆数（inverted）・kN·m→N·mm の換算（power10）を見分ける。"""
    skill = "bending_stress"
    unit = "MPa"

    def generate(self, rng):
        for _ in range(300):
            self.M = _digit(rng)                                   # kN·m
            self.Z = _digit(rng, 1, 5) * 10 ** rng.choice([4, 5])  # mm³
            ans = round(self.M * 1e6 / self.Z, 9)
            if round_sig(ans) == ans and 1 <= ans < 1000:
                self.answer = ans
                break

    def misconceptions(self):
        return {"inverted": self.Z / (self.M * 1e6)}

    def prompt(self):
        return (f"断面係数 $Z = {tex_sci(self.Z, unit='mm^3')}$ のはりの断面に，曲げモーメント $M = {self.M}\\ \\mathrm{{kN\\cdot m}}$ が働く。"
                "最大の曲げ応力 $\\sigma$ はどれか。")

    def explanation(self):
        return ["$\\sigma = \\dfrac{M}{Z}$。単位をそろえる: $1\\ \\mathrm{kN\\cdot m} = 10^3\\ \\mathrm{N}\\times10^3\\ \\mathrm{mm} = 10^6\\ \\mathrm{N\\cdot mm}$。",
                f"$\\sigma = \\dfrac{{{self.M}\\times10^6}}{{{tex_sci(self.Z)}}} = {tex_num(self.answer)}\\ \\mathrm{{MPa}}$（$\\mathrm{{N/mm^2}}$）"]


@register
class PolarMoment(Drill):
    """丸軸の断面二次極モーメント Ip と極断面係数 Zp。曲げの I・Z との取り違え（moment_of_inertia/section_modulus）を見分ける。
    中空軸（2026-12-08 ユーザー指示「中実軸しか問われない」）: 寸法を先に引く（diff_first）・外側だけ（outer_only）・
    外側と内側の Zp を引く（subtract_z）・内半径で割る（inner_radius）。形は項目 polar_moment/solid・hollow で数える。"""
    skill = "polar_moment"
    VARIANTS = {'Ip': ['polar_moment/solid', 'area/circle'], 'Zp': ['polar_moment/solid', 'area/circle'],
                'Ip_hollow': ['polar_moment/hollow', 'area/circle'], 'Zp_hollow': ['polar_moment/hollow', 'area/circle']}

    KINDS = {
        "Ip": ("断面二次極モーメント $I_p$", r"I_p = \dfrac{\pi d^4}{32}",
               [("moment_of_inertia", r"I_p = \dfrac{\pi d^4}{64}"), ("section_modulus", r"I_p = \dfrac{\pi d^3}{16}"), ("area", r"I_p = \dfrac{\pi d^2}{4}")]),
        "Zp": ("極断面係数 $Z_p$", r"Z_p = \dfrac{\pi d^3}{16}",
               [("section_modulus", r"Z_p = \dfrac{\pi d^3}{32}"), ("polar", r"Z_p = \dfrac{\pi d^4}{32}"), ("inverted", r"Z_p = \dfrac{16}{\pi d^3}")]),
        "Ip_hollow": ("断面二次極モーメント $I_p$", r"I_p = \dfrac{\pi(d_2^4 - d_1^4)}{32}",
                      [("diff_first", r"I_p = \dfrac{\pi(d_2 - d_1)^4}{32}"), ("moment_of_inertia", r"I_p = \dfrac{\pi(d_2^4 - d_1^4)}{64}"),
                       ("outer_only", r"I_p = \dfrac{\pi d_2^4}{32}")]),
        "Zp_hollow": ("極断面係数 $Z_p$", r"Z_p = \dfrac{\pi(d_2^4 - d_1^4)}{16d_2}",
                      [("subtract_z", r"Z_p = \dfrac{\pi(d_2^3 - d_1^3)}{16}"), ("section_modulus", r"Z_p = \dfrac{\pi(d_2^4 - d_1^4)}{32d_2}"),
                       ("inner_radius", r"Z_p = \dfrac{\pi(d_2^4 - d_1^4)}{16d_1}")]),
    }

    def generate(self, rng):
        self.kind = self.pick_variant(rng)
        self.choices = _choices_from(*self.KINDS[self.kind][1:])
        if self.kind.endswith("_hollow"):
            body = ('<circle cx="100" cy="80" r="52" fill="#e8eef4" stroke="#1d2932" stroke-width="1.6"/>'
                    '<circle cx="100" cy="80" r="28" fill="#fff" stroke="#1d2932" stroke-width="1.6"/>')
            self.figure = G.svg(210, 165, body + G.dim(48, 152, 150, "d₂") + G.dim(72, 128, 103, "d₁"))
        else:
            self.figure = _section_circle_svg(axis=False)

    def prompt(self):
        what = "外径 $d_2$，内径 $d_1$ の中空軸" if self.kind.endswith("_hollow") else "直径 $d$ の丸軸"
        return f"{what}の断面の{self.KINDS[self.kind][0]}はどれか。"

    def explanation(self):
        if self.kind.endswith("_hollow"):
            return [r"$I_p = \int r^2\,\mathrm{d}A$ は面積の部分ごとの和なので，外側の円から内側の円を引く: "
                    r"$I_p = \dfrac{\pi d_2^4}{32} - \dfrac{\pi d_1^4}{32}$（寸法を先に引いてから4乗するのは誤り）。",
                    r"せん断応力が最大になるのは外側の表面（$r = d_2/2$）なので，$Z_p = \dfrac{I_p}{d_2/2} = \dfrac{\pi(d_2^4 - d_1^4)}{16d_2}$。"
                    r"外側と内側の $Z_p$ を引いても（$\dfrac{\pi(d_2^3 - d_1^3)}{16}$）正しくない（$Z_p$ は足し引きできない）。"]
        return [r"$I_p = \int r^2\,\mathrm{d}A = \dfrac{\pi d^4}{32}$（曲げの $I = \dfrac{\pi d^4}{64}$ の2倍）。",
                r"$Z_p = \dfrac{I_p}{d/2} = \dfrac{\pi d^3}{16}$（曲げの $Z = \dfrac{\pi d^3}{32}$ の2倍）。"]


@register
class TorsionStress(Drill):
    """丸軸のねじりのせん断応力。曲げの Z を使う（section_modulus）・r を掛け忘れ（no_radius）・逆数（inverted）を見分ける。"""
    skill = "torsion_stress"

    KINDS = {
        "max": ("直径 $d$ の丸軸にトルク $T$ が働く。軸の表面のせん断応力 $\\tau$ はどれか。", r"\tau = \dfrac{16T}{\pi d^3}",
                [("section_modulus", r"\tau = \dfrac{32T}{\pi d^3}"), ("no_radius", r"\tau = \dfrac{32T}{\pi d^4}"), ("area", r"\tau = \dfrac{4T}{\pi d^2}")]),
        "radius": ("断面二次極モーメント $I_p$ の丸軸にトルク $T$ が働く。中心から $r$ の位置のせん断応力 $\\tau$ はどれか。",
                   r"\tau = \dfrac{Tr}{I_p}",
                   [("inverted", r"\tau = \dfrac{I_p}{Tr}"), ("no_radius", r"\tau = \dfrac{T}{I_p}"), ("divided", r"\tau = \dfrac{T}{I_p r}")]),
    }

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        self.choices = _choices_from(*self.KINDS[self.kind][1:])

    def prompt(self):
        return self.KINDS[self.kind][0]

    def explanation(self):
        return ["せん断応力は中心からの距離 $r$ に比例: $\\tau = \\dfrac{Tr}{I_p}$。",
                "表面（$r = d/2$）で最大: $\\tau = \\dfrac{T}{Z_p} = \\dfrac{16T}{\\pi d^3}$（$Z_p = \\dfrac{\\pi d^3}{16}$）。"]


# ================================================================ 衝撃荷重を引張・せん断・ねじり・曲げに分ける（2026-12-05）

class _FormulaDrill(Drill):
    """KINDS = {種類: (問題文, 正しい式, [(誤りの種類, 誤った式), …])} から1つ選ぶ4択の式の問題。"""
    KINDS: dict = {}

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        self.choices = _choices_from(*self.KINDS[self.kind][1:])

    def prompt(self):
        return self.KINDS[self.kind][0]


@register
class SpringConstantShear(_FormulaDrill):
    """せん断のブロックを水平のばねとみたときのばね定数 k=AG/L。E を使う（e_for_g）・逆数（inverted）・A の付け忘れ（no_area）を見分ける。"""
    skill = "spring_constant_shear"

    KINDS = {
        "k": ("上面の面積 $A$，厚さ $L$，横弾性係数 $G$ のゴムのブロックを，上面に働く水平な力 $P$ と上面のずれ $\\lambda$ が"
              " $P = k\\lambda$ の関係にあるばねとみる。ばね定数 $k$ はどれか。", r"k = \dfrac{AG}{L}",
              [("e_for_g", r"k = \dfrac{AE}{L}"), ("inverted", r"k = \dfrac{L}{AG}"), ("no_area", r"k = \dfrac{G}{L}")]),
    }

    def generate(self, rng):
        super().generate(rng)
        self.figure = _block_svg(show_a=False)

    def explanation(self):
        return ["ずれは $\\lambda = \\gamma L = \\dfrac{\\tau}{G}L = \\dfrac{PL}{AG}$。",
                "$P = k\\lambda$ の形にすると $P = \\dfrac{AG}{L}\\lambda$，よって $k = \\dfrac{AG}{L}$（引張の $\\dfrac{AE}{L}$ の $E\\to G$）。"]


@register
class TorsionAngle(_FormulaDrill):
    """丸軸のねじれ角 φ=TL/(GIp)。E を使う（e_for_g）・曲げの I を使う（moment_of_inertia）・逆数（inverted）を見分ける。"""
    skill = "torsion_angle"

    KINDS = {
        "Ip": ("長さ $L$，断面二次極モーメント $I_p$，横弾性係数 $G$ の丸軸にトルク $T$ が働く。両端のねじれ角 $\\phi$ [rad] はどれか。",
               r"\phi = \dfrac{TL}{GI_p}",
               [("e_for_g", r"\phi = \dfrac{TL}{EI_p}"), ("inverted", r"\phi = \dfrac{GI_p}{TL}"), ("no_length", r"\phi = \dfrac{T}{GI_p}")]),
        "d": ("長さ $L$，直径 $d$，横弾性係数 $G$ の丸軸にトルク $T$ が働く。両端のねじれ角 $\\phi$ [rad] はどれか。",
              r"\phi = \dfrac{32TL}{\pi d^4 G}",
              [("moment_of_inertia", r"\phi = \dfrac{64TL}{\pi d^4 G}"), ("section_modulus", r"\phi = \dfrac{16TL}{\pi d^3 G}"),
               ("e_for_g", r"\phi = \dfrac{32TL}{\pi d^4 E}")]),
    }

    def explanation(self):
        return ["表面のせん断ひずみ $\\gamma = \\dfrac{\\tau}{G}$ と $\\gamma L = \\dfrac{d}{2}\\phi$，$\\tau = \\dfrac{T}{I_p}\\cdot\\dfrac{d}{2}$ から "
                "$\\phi = \\dfrac{TL}{GI_p}$（引張の $\\delta = \\dfrac{PL}{AE}$ と同じ形）。",
                "丸軸は $I_p = \\dfrac{\\pi d^4}{32}$ なので $\\phi = \\dfrac{32TL}{\\pi d^4 G}$。"]


@register
class StrainEnergyTorsion(_FormulaDrill):
    """ねじりのひずみエネルギー U=Tφ/2=T²L/(2GIp)。1/2 の付け忘れ（no_half）・E を使う（e_for_g）・2乗の付け忘れ（no_square）を見分ける。"""
    skill = "strain_energy_torsion"

    KINDS = {
        "T": ("長さ $L$，断面二次極モーメント $I_p$，横弾性係数 $G$ の丸軸にトルク $T$ が働く。蓄えられるひずみエネルギー $U$ はどれか。",
              r"U = \dfrac{T^2 L}{2GI_p}",
              [("no_half", r"U = \dfrac{T^2 L}{GI_p}"), ("e_for_g", r"U = \dfrac{T^2 L}{2EI_p}"), ("no_square", r"U = \dfrac{TL}{2GI_p}")]),
        "phi": ("丸軸にトルク $T$ が働き，両端が $\\phi$ [rad] ねじれた。蓄えられるひずみエネルギー $U$ はどれか。",
                r"U = \dfrac{1}{2}T\phi",
                [("no_half", r"U = T\phi"), ("square", r"U = \dfrac{1}{2}T\phi^2"), ("divided", r"U = \dfrac{T}{2\phi}")]),
    }

    def explanation(self):
        return ["トルクとねじれ角は比例する（$T$–$\\phi$ の線が直線）ので，線の下の三角形の面積 $U = \\dfrac{1}{2}T\\phi$（引張の $\\dfrac{1}{2}P\\delta$）。",
                "$\\phi = \\dfrac{TL}{GI_p}$ を入れると $U = \\dfrac{T^2L}{2GI_p}$。"]


@register
class CantileverDeflection(_FormulaDrill):
    """片持ちばりの先端の集中荷重によるたわみ δ=PL³/(3EI)。係数（coef）・べき（power）・逆数（inverted）を見分ける。"""
    skill = "cantilever_deflection"

    KINDS = {
        "cant": ("長さ $L$，曲げ剛性 $EI$ の片持ちばりの自由端に集中荷重 $P$ が働く。自由端のたわみ $\\delta$ はどれか。",
                 r"\delta = \dfrac{PL^3}{3EI}",
                 [("coef", r"\delta = \dfrac{PL^3}{48EI}"), ("power", r"\delta = \dfrac{PL^2}{2EI}"), ("inverted", r"\delta = \dfrac{3EI}{PL^3}")]),
        "simple": ("長さ $L$，曲げ剛性 $EI$ の両端単純支持ばりの中央に集中荷重 $P$ が働く。中央のたわみ $\\delta$ はどれか。",
                   r"\delta = \dfrac{PL^3}{48EI}",
                   [("coef", r"\delta = \dfrac{PL^3}{3EI}"), ("power", r"\delta = \dfrac{PL^2}{16EI}"), ("inverted", r"\delta = \dfrac{48EI}{PL^3}")]),
    }

    def explanation(self):
        return ["片持ちばりの先端: $\\delta = \\dfrac{PL^3}{3EI}$（たわみ角は $\\dfrac{PL^2}{2EI}$）。",
                "両端単純支持の中央: $\\delta = \\dfrac{PL^3}{48EI}$（長さ $L/2$ の片持ちに $P/2$ が働くとみると $\\dfrac{(P/2)(L/2)^3}{3EI}$）。",
                "どちらも $L^3$ に比例し $EI$ に反比例する。ばねとみると $k = \\dfrac{P}{\\delta} = \\dfrac{3EI}{L^3}$ などになる。"]


@register
class StrainEnergyBending(_FormulaDrill):
    """片持ちばりの曲げのひずみエネルギー U=Pδ/2=P²L³/(6EI)。1/2 の付け忘れ（no_half）・δ の式の係数（coef）・2乗の付け忘れ（no_square）を見分ける。"""
    skill = "strain_energy_bending"

    KINDS = {
        "cant": ("長さ $L$，曲げ剛性 $EI$ の片持ちばりの自由端に集中荷重 $P$ が働く（自由端のたわみ $\\delta = \\dfrac{PL^3}{3EI}$）。"
                 "蓄えられる曲げのひずみエネルギー $U$ はどれか。",
                 r"U = \dfrac{P^2L^3}{6EI}",
                 [("no_half", r"U = \dfrac{P^2L^3}{3EI}"), ("coef", r"U = \dfrac{P^2L^3}{2EI}"), ("no_square", r"U = \dfrac{PL^3}{6EI}")]),
        "M": ("曲げ剛性 $EI$ の長さ $L$ のはりで，曲げモーメント $M$ がどこでも同じ（一様な曲げ）とき，蓄えられる曲げのひずみエネルギー $U$ はどれか。",
              r"U = \dfrac{M^2 L}{2EI}",
              [("no_half", r"U = \dfrac{M^2 L}{EI}"), ("no_square", r"U = \dfrac{ML}{2EI}"), ("inverted", r"U = \dfrac{2EI}{M^2L}")]),
    }

    def explanation(self):
        return ["荷重とたわみは比例するので $U = \\dfrac{1}{2}P\\delta = \\dfrac{1}{2}P\\cdot\\dfrac{PL^3}{3EI} = \\dfrac{P^2L^3}{6EI}$。",
                "一般には $U = \\displaystyle\\int_0^L \\dfrac{M^2}{2EI}\\,\\mathrm{d}x$（$M$ が一定なら $\\dfrac{M^2L}{2EI}$。引張の $\\dfrac{P^2L}{2AE}$ と同じ形）。"]


# ================================================================ 2026-12-05 ポアソン比・曲げモーメントの分布の形

@register
class PoissonRatio(Drill):
    """ポアソン比 ν=−ε'/ε（参考資料の式）。逆数（inverted）・ひずみにせず変形量で割る（no_strain）を見分ける。"""
    skill = "poisson_ratio"

    def generate(self, rng):
        self.L, self.d = rng.choice([100, 200, 250, 500]), rng.choice([10, 20, 25, 40])
        self.eps = _digit(rng, 2, 9) * 1e-4
        self.nu = rng.choice([0.25, 0.3])
        self.delta = round(self.eps * self.L, 6)
        self.dd = round(self.nu * self.eps * self.d, 7)
        self.answer = round_sig((self.dd / self.d) / (self.delta / self.L))
        self.figure = G.svg(400, 140, _round_bar(70, 225, 52, with_l=True))

    def misconceptions(self):
        return {"inverted": 1 / self.answer, "no_strain": self.dd / self.delta}

    def prompt(self):
        return (f"長さ $L = {self.L}\\ \\mathrm{{mm}}$，直径 $d = {self.d}\\ \\mathrm{{mm}}$ の丸棒を引っ張ると，"
                f"長さが ${tex_num(self.delta)}\\ \\mathrm{{mm}}$ 伸び，直径が ${tex_num(self.dd)}\\ \\mathrm{{mm}}$ 細くなった。"
                "この材料のポアソン比 $\\nu$ はどれか。")

    def explanation(self):
        return [f"荷重方向のひずみ $\\varepsilon = \\dfrac{{{tex_num(self.delta)}}}{{{self.L}}} = {tex_sci(self.eps)}$，"
                f"直径方向のひずみ $\\varepsilon' = -\\dfrac{{{tex_num(self.dd)}}}{{{self.d}}} = -{tex_sci(self.nu * self.eps)}$（細くなるので負）。",
                f"$\\nu = -\\dfrac{{\\varepsilon'}}{{\\varepsilon}} = {tex_num(self.answer)}$（変形量どうしではなく，ひずみどうしの比）。"]


def _moment_curve_svg(n):
    """片持ちばり（左が固定端）の曲げモーメントの大きさ |M| の分布。n 次（0 は一定）。自由端で 0。"""
    x0, x1, yb, hgt = 22, 150, 74, 52
    pts = []
    for i in range(41):
        t = i / 40
        v = 1.0 if n == 0 else (1 - t) ** n
        pts.append((x0 + (x1 - x0) * t, yb - hgt * v))
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    body = G.line(x0, yb, x1 + 8, yb, G.MUTED, 1.2) + G.line(x0, yb + 4, x0, yb - hgt - 10, G.MUTED, 1.2)
    body += f'<polygon points="{x0},{yb} {path} {x1},{yb}" fill="#245b8d22" stroke="none"/>'
    body += f'<polyline points="{path}" fill="none" stroke="{G.BLUE}" stroke-width="2.2"/>'
    body += G.text(x0 - 6, yb - hgt - 12, "|M|", 11, "start", G.MUTED, italic=False)
    body += G.text(x0, yb + 15, "固定端", 10, color=G.MUTED, italic=False) + G.text(x1, yb + 15, "自由端", 10, color=G.MUTED, italic=False)
    return G.svg(172, 96, body)


@register
class MomentShape(Drill):
    """片持ちばりの荷重の種類 → 曲げモーメントの分布の次数（荷重を積分するたびに次数が1つ上がる）。
    種類ごとに使う関数の次数が違う（集中荷重=1次・等分布=2次・三角形分布=3次）ので、苦手な次数の方を出し、間違えたらその次数のグラフへ下りる。
    次数を1つ低く（one_lower）・高く（one_higher）読む誤りを見分ける。"""
    skill = "moment_shape"
    VARIANTS = {"point": ["graph_linear"], "uniform": ["graph_quadratic"], "triangle": ["graph_cubic"]}
    ORDER = {"point": 1, "uniform": 2, "triangle": 3}
    NAMES = {0: "一定", 1: "1次関数（直線）", 2: "2次関数（放物線）", 3: "3次関数"}
    LOADS = {"point": "自由端に集中荷重 $P$", "uniform": "全長に等分布荷重 $w$",
             "triangle": "固定端で $w_0$，自由端で 0 の三角形分布荷重"}

    def generate(self, rng):
        n = self.ORDER[self.pick_variant(rng)]
        codes = {n: "", n - 1: "one_lower", n + 1: "one_higher"}
        self.choices = [Choice("", self.NAMES[k], codes.get(k, "wrong"), _moment_curve_svg(k)) for k in range(4)]
        self.figure = self._figure()

    def _figure(self):
        x0, x1, yb = 40, 250, 92
        body = G.wall(x0, yb - 34, yb + 26) + G.rect(x0, yb, x1 - x0, 12, "#fff")
        if self.variant == "point":
            body += G.arrow(x1, yb - 50, x1, yb - 1, G.BLUE, 2, 8) + _lab(x1 + 8, yb - 34, "P", anchor="start", color=G.BLUE)
        else:
            top = lambda x: yb - 8 - (44 if self.variant == "uniform" else 44 * (x1 - x) / (x1 - x0))  # noqa: E731
            body += G.polygon([(x0, yb - 8), (x0, top(x0)), (x1, top(x1)), (x1, yb - 8)], fill="#245b8d1c", stroke=G.BLUE, w=1.4)
            for i in range(9):
                x = x0 + (x1 - x0) * i / 8
                if top(x) < yb - 14:
                    body += G.arrow(x, top(x), x, yb - 1, G.BLUE, 1.1, 6)
            body += _lab(x0 + 12, top(x0) - 6, "w" if self.variant == "uniform" else "w₀", anchor="start", color=G.BLUE)
        return G.svg(290, 130, body)

    def prompt(self):
        return f"片持ちばりの{self.LOADS[self.variant]}が働く。曲げモーメントの大きさ $|M|$ の分布の形はどれか。"

    def explanation(self):
        n = self.ORDER[self.variant]
        steps = {1: "集中荷重 → せん断力は一定（0次）→ 曲げモーメントは1次（直線）",
                 2: "等分布荷重（0次）→ せん断力は1次 → 曲げモーメントは2次",
                 3: "三角形分布荷重（1次）→ せん断力は2次 → 曲げモーメントは3次"}
        return [f"荷重を積分するとせん断力、せん断力を積分すると曲げモーメントになり、積分するたびに次数が1つ上がる: {steps[n]}。",
                "自由端では曲げモーメントもせん断力も 0 なので、自由端で傾きが 0 の曲線になる（2次・3次のとき）。"]


# ================================================================ 2026-12-05 未作成だったスキル（KeywordSkills.MISSING）を全部足した

def _exact(v) -> bool:
    """有効数字2桁で割り切れる（九九で解ける）値か。"""
    return v != 0 and abs(round_sig(v) - v) <= 1e-9 * abs(v)


class _ConceptDrill(Drill):
    """KINDS = {種類: (問題文, 正しい選択肢, [(誤りの種類, 誤った選択肢), …])}。選択肢は文（式は $…$ で書く）。"""
    KINDS: dict = {}
    EXPLAIN: dict = {}

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.KINDS))
        self.choices = _choices_from(*self.KINDS[self.kind][1:], wrap=lambda s: s)
        self.figure = self.make_figure()

    def make_figure(self):
        return ""

    def prompt(self):
        return self.KINDS[self.kind][0]

    def explanation(self):
        return list(self.EXPLAIN.get(self.kind, self.EXPLAIN.get("", [])))


def _ratio(t: str) -> str:
    """"1/8" → $\\frac{1}{8}$ 倍、"8" → $8$ 倍"""
    if "/" in t:
        a, b = t.split("/")
        return f"$\\frac{{{a}}}{{{b}}}$ 倍"
    return f"${t}$ 倍"


# ---------------------------------------------------------------- 許容応力・熱応力・応力集中・遠心力

@register
class AllowableStress(Drill):
    """許容応力 σa=σs/n と、それで決める断面積。安全率を掛ける（times）・安全率を使わない（no_factor）を見分ける。"""
    skill = "allowable_stress"

    def generate(self, rng):
        self.kind = rng.choice(["sa", "A"])
        self.sa = rng.choice([40, 50, 60, 80, 90, 100, 120])
        self.n = rng.choice([2, 3, 4, 5])
        self.ss = self.sa * self.n
        if self.kind == "sa":
            self.unit = "MPa"
            self.answer = self.sa
        else:
            self.unit = "mm^2"
            for _ in range(100):
                self.A = rng.choice([50, 100, 150, 200, 250, 300, 400, 500])
                self.P = self.A * self.sa / 1e3
                if _exact(self.P) and self.P >= 1:
                    break
            self.answer = self.A

    def misconceptions(self):
        if self.kind == "sa":
            return {"times": self.ss * self.n, "minus": self.ss - self.n}
        return {"no_factor": self.P * 1e3 / self.ss, "times": self.P * 1e3 / (self.ss * self.n)}

    def prompt(self):
        base = f"基準強さ $\\sigma_s = {self.ss}\\ \\mathrm{{MPa}}$，安全率 $n = {self.n}$ の材料がある。"
        if self.kind == "sa":
            return base + "許容応力 $\\sigma_a$ はどれか。"
        return base + f"引張荷重 $P = {tex_num(self.P)}\\ \\mathrm{{kN}}$ を支えるのに要る最小の断面積 $A$ はどれか。"

    def explanation(self):
        out = [f"許容応力 $\\sigma_a = \\dfrac{{\\sigma_s}}{{n}} = \\dfrac{{{self.ss}}}{{{self.n}}} = {self.sa}\\ \\mathrm{{MPa}}$"
               "（基準強さを安全率で割って，使ってよい応力を小さくする）。"]
        if self.kind == "A":
            out.append(f"$\\sigma = \\dfrac{{P}}{{A}} \\le \\sigma_a$ より $A \\ge \\dfrac{{P}}{{\\sigma_a}} = "
                       f"\\dfrac{{{tex_num(self.P * 1e3)}\\ \\mathrm{{N}}}}{{{self.sa}\\ \\mathrm{{N/mm^2}}}} = {tex_num(self.A)}\\ \\mathrm{{mm^2}}$。")
        return out


@register
class ThermalStrain(Drill):
    """温度が上がったときの棒の伸び δ=αΔTL。L を掛け忘れる（no_length）・ΔT で割る（divided）を見分ける。"""
    skill = "thermal_strain"
    unit = "mm"

    def generate(self, rng):
        for _ in range(200):
            self.a = rng.choice([1.0, 1.2, 1.5, 2.0, 2.5]) * 1e-5
            self.dT = rng.choice([10, 20, 25, 30, 40, 50])
            self.L = rng.choice([200, 400, 500, 1000, 2000])
            v = self.a * self.dT * self.L
            if _exact(v):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        return {"no_length": round_sig(self.a * self.dT), "divided": self.a * self.L / self.dT}

    def prompt(self):
        return (f"長さ $L = {self.L}\\ \\mathrm{{mm}}$，線膨張係数 $\\alpha = {tex_sci(self.a)}\\ \\mathrm{{1/K}}$ の棒の温度が "
                f"$\\Delta T = {self.dT}\\ \\mathrm{{K}}$ 上がった。自由に伸びられるとき，棒の伸び $\\delta$ はどれか。")

    def explanation(self):
        return ["温度による（熱）ひずみは $\\varepsilon = \\alpha\\Delta T$。伸びはひずみ × 長さ: $\\delta = \\alpha\\Delta T L$。",
                f"$\\delta = {tex_sci(self.a)} \\times {self.dT} \\times {self.L} = {tex_num(self.answer)}\\ \\mathrm{{mm}}$"]


@register
class ThermalStress(Drill):
    """両端を固定した棒の熱応力 σ=EαΔT。弾性係数を掛け忘れる（no_modulus）・L を掛ける（length）を見分ける。"""
    skill = "thermal_stress"
    unit = "MPa"

    def generate(self, rng):
        for _ in range(200):
            self.E = rng.choice([70, 100, 200])
            self.a = rng.choice([1.0, 1.2, 1.5, 2.0, 2.5]) * 1e-5
            self.dT = rng.choice([10, 20, 25, 30, 40, 50])
            v = self.E * 1e3 * self.a * self.dT
            if _exact(v):
                self.answer = round_sig(v)
                break
        self.figure = self._figure()

    def _figure(self):
        x0, x1, yc = 50, 270, 50
        body = G.wall(x0, yc - 30, yc + 30) + G.wall(x1, yc - 30, yc + 30, side="right") + G.rod(x0, x1, yc, 20, "#f3dcd5")
        body += G.text((x0 + x1) / 2, yc + 46, "温度が ΔT 上がる", 12, color=G.MUTED, italic=False)
        return G.svg(320, 110, body)

    def misconceptions(self):
        return {"no_modulus": round_sig(self.a * self.dT), "length": self.answer * 1e3}

    def prompt(self):
        return (f"両端を壁に固定した棒（縦弾性係数 $E = {self.E}\\ \\mathrm{{GPa}}$，線膨張係数 $\\alpha = {tex_sci(self.a)}\\ \\mathrm{{1/K}}$）"
                f"の温度が $\\Delta T = {self.dT}\\ \\mathrm{{K}}$ 上がった。棒に生じる応力の大きさ $|\\sigma|$ はどれか。")

    def explanation(self):
        return ["自由なら $\\alpha\\Delta T L$ 伸びるが，両端が固定されているので伸びは 0（適合条件）。"
                "熱による伸びと同じだけ壁に押し縮められる: ひずみの大きさ $\\alpha\\Delta T$。",
                f"$|\\sigma| = E\\alpha\\Delta T = {self.E}\\times10^3 \\times {tex_sci(self.a)} \\times {self.dT} = {tex_num(self.answer)}\\ \\mathrm{{MPa}}$"
                "（圧縮。棒の長さによらない）"]


@register
class StressConcentration(Drill):
    """穴のある板の最大応力 σmax=ασn（σn は穴の断面の平均）。穴を引かない断面積（gross_area）・係数で割る（divided）・
    係数を掛け忘れる（no_factor）を見分ける。"""
    skill = "stress_concentration"
    unit = "MPa"

    def generate(self, rng):
        for _ in range(300):
            self.b, self.d = rng.choice([40, 50, 60, 80]), rng.choice([10, 20])
            self.t = rng.choice([5, 10])
            self.sn = rng.choice([20, 30, 40, 50, 60])
            self.al = rng.choice([2.0, 2.2, 2.5, 3.0])
            self.P = self.sn * (self.b - self.d) * self.t / 1e3
            v = self.al * self.sn
            if _exact(v) and _exact(self.P):
                self.answer = round_sig(v)
                break
        self.figure = self._figure()

    def _figure(self):
        x0, x1, y0, y1 = 70, 250, 30, 100
        body = G.rect(x0, y0, x1 - x0, y1 - y0, "#fff")
        body += f'<circle cx="{(x0 + x1) / 2}" cy="{(y0 + y1) / 2}" r="13" fill="#fff" stroke="{G.INK}" stroke-width="1.6"/>'
        body += G.arrow(x0, 65, x0 - 44, 65, G.BLUE, 1.8) + G.arrow(x1, 65, x1 + 44, 65, G.BLUE, 1.8)
        body += _lab(x0 - 24, 55, "P", color=G.BLUE) + _lab(x1 + 24, 55, "P", color=G.BLUE)
        return G.svg(320, 120, body)

    def misconceptions(self):
        return {"gross_area": self.al * self.P * 1e3 / (self.b * self.t), "divided": self.sn / self.al, "no_factor": self.sn}

    def prompt(self):
        return (f"幅 $b = {self.b}\\ \\mathrm{{mm}}$，厚さ $t = {self.t}\\ \\mathrm{{mm}}$ の板の中央に直径 $d = {self.d}\\ \\mathrm{{mm}}$ の穴がある。"
                f"引張荷重 $P = {tex_num(self.P)}\\ \\mathrm{{kN}}$ のとき，穴の縁の最大応力 $\\sigma_{{max}}$ はどれか"
                f"（応力集中係数 $\\alpha = {tex_num(self.al)}$）。")

    def explanation(self):
        return [f"基準の応力（公称応力）は穴の断面の平均: $\\sigma_n = \\dfrac{{P}}{{(b-d)t}} = "
                f"\\dfrac{{{tex_num(self.P * 1e3)}}}{{{self.b - self.d}\\times{self.t}}} = {self.sn}\\ \\mathrm{{MPa}}$。",
                f"$\\sigma_{{max}} = \\alpha\\sigma_n = {tex_num(self.al)}\\times{self.sn} = {tex_num(self.answer)}\\ \\mathrm{{MPa}}$"
                "（穴の縁では平均の何倍もの応力になる）。"]


@register
class CentrifugalForce(Drill):
    """回転する質量の遠心力 F=mrω²。2乗の付け忘れ（no_square）・r を2乗する（r_square）を見分ける。"""
    skill = "centrifugal_force"
    unit = "N"

    def generate(self, rng):
        for _ in range(200):
            self.m = rng.choice([0.5, 1, 2, 3, 4])
            self.r = rng.choice([0.1, 0.2, 0.3, 0.5])
            self.w = rng.choice([10, 20, 30, 40])
            v = self.m * self.r * self.w ** 2
            if _exact(v):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        return {"no_square": self.m * self.r * self.w, "r_square": self.m * self.r ** 2 * self.w ** 2}

    def prompt(self):
        return (f"質量 $m = {tex_num(self.m)}\\ \\mathrm{{kg}}$ のおもりが，半径 $r = {tex_num(self.r)}\\ \\mathrm{{m}}$ の円周上を"
                f"角速度 $\\omega = {self.w}\\ \\mathrm{{rad/s}}$ で回っている。おもりに働く遠心力 $F$ はどれか。")

    def explanation(self):
        return ["遠心力（円運動に要る向心力の大きさ）は $F = mr\\omega^2$（$v = r\\omega$ なら $F = \\dfrac{mv^2}{r}$）。",
                f"$F = {tex_num(self.m)}\\times{tex_num(self.r)}\\times{self.w}^2 = {tex_num(self.answer)}\\ \\mathrm{{N}}$"]


# ---------------------------------------------------------------- はり: 支点・仮想断面・せん断力と曲げモーメント

def _pin_svg(x, y):
    return G.polygon([(x, y), (x - 10, y + 18), (x + 10, y + 18)]) + G.hwall(y + 18, x - 18, x + 18)


def _roller_svg(x, y):
    return (G.polygon([(x, y), (x - 10, y + 14), (x + 10, y + 14)]) +
            f'<circle cx="{x - 5}" cy="{y + 18}" r="4" fill="#fff" stroke="{G.INK}" stroke-width="1.4"/>'
            f'<circle cx="{x + 5}" cy="{y + 18}" r="4" fill="#fff" stroke="{G.INK}" stroke-width="1.4"/>' +
            G.hwall(y + 22, x - 18, x + 18))


SUPPORT_CHOICES = {"roller": "鉛直方向の力だけ", "pin": "鉛直方向と水平方向の力",
                   "fixed": "鉛直方向・水平方向の力とモーメント", "moment": "モーメントだけ"}


@register
class SupportTypes(Drill):
    """支点の種類と反力の種類（移動・回転・固定）。ほかの支点の反力と取り違える誤りを、その支点の名前で記録する。"""
    skill = "support_types"
    NAMES = {"roller": "移動支点（ローラー）", "pin": "回転支点（ピン）", "fixed": "固定支点（壁に固定した端）"}

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.NAMES))
        self.choices = [Choice("", t, "" if k == self.kind else f"{k}_like") for k, t in SUPPORT_CHOICES.items()]
        x, y = 160, 46
        body = G.rect(60, y - 12, 200, 12, "#fff")
        if self.kind == "roller":
            body += _roller_svg(x, y)
        elif self.kind == "pin":
            body += _pin_svg(x, y)
        else:
            body = G.wall(100, y - 40, y + 30) + G.rect(100, y - 12, 160, 12, "#fff")
        self.figure = G.svg(320, 100, body)

    def prompt(self):
        return f"はりを{self.NAMES[self.kind]}で支える。支点がはりに及ぼす反力として正しいものはどれか。"

    def explanation(self):
        return ["移動支点: 面に沿って動け，回れる → 面に垂直な力（鉛直方向）だけ。",
                "回転支点: 動けないが回れる → 鉛直方向と水平方向の力（モーメントは支えない）。",
                "固定支点: 動けず回れもしない → 鉛直方向・水平方向の力とモーメント。"]


class _BeamSection(Drill):
    """単純支持ばり（集中荷重 P）か片持ちばり（自由端に P）の仮想断面。符号の約束は前提ブロックと同じ
    （左側の部分の右端で V 下向き・M 反時計回りが正＝M は下に凸に曲げる向きが正）。"""
    unit = "kN"
    SIGN = ("せん断力 $V$ は，仮想断面の左側の部分の右端で下向き（右側の部分の左端で上向き）を正とする。")

    def _setup(self, rng, need):
        for _ in range(500):
            self.kind = rng.choice(["ss", "ss", "cant"])
            if self.kind == "ss":
                self.L = 4
                self.a = rng.choice([1, 2, 3])
                self.P = rng.choice([4, 8, 12, 16, 20])
                self.ra = self.P * (self.L - self.a) / self.L
                self.rb = self.P * self.a / self.L
                self.x = rng.choice([0.5 * k for k in range(1, 8) if 0.5 * k != self.a])
            else:
                self.L = rng.choice([2, 3, 4])
                self.P = rng.choice([2, 3, 4, 5, 6, 8])
                self.x = rng.choice([0.5 * k for k in range(1, 2 * self.L)])
            v = need()
            if _exact(v):
                return v
        raise RuntimeError("値が決まらない")

    def _figure(self):
        x0, x1, yb = 40, 280, 64
        sx = lambda x: x0 + (x1 - x0) * x / self.L  # noqa: E731
        body = G.rect(x0, yb - 6, x1 - x0, 12)
        if self.kind == "ss":
            body += _pin_svg(x0, yb + 6) + _roller_svg(x1, yb + 6)
            xa = sx(self.a)
        else:
            body += G.wall(x0, yb - 34, yb + 30)
            xa = x1
        body += G.arrow(xa, yb - 50, xa, yb - 7, G.BLUE, 2, 8)
        anchor = "end" if xa > 200 else "start"
        body += _lab(xa + (-8 if anchor == "end" else 8), yb - 34, "P", anchor=anchor, color=G.BLUE)
        xs = sx(self.x)
        body += G.line(xs, yb - 26, xs, yb + 26, G.RED, 1.6, "4 3")
        body += G.dim(x0, xs, yb + 50, "") + _lab((x0 + xs) / 2, yb + 45, "x")
        return G.svg(320, 130, body)

    def _beam_text(self):
        if self.kind == "ss":
            return (f"長さ $L = {self.L}\\ \\mathrm{{m}}$ の単純支持ばりの左端から $a = {self.a}\\ \\mathrm{{m}}$ の位置に"
                    f"下向きの荷重 $P = {self.P}\\ \\mathrm{{kN}}$ が働く。左端から $x = {tex_num(self.x)}\\ \\mathrm{{m}}$ の断面の")
        return (f"長さ $L = {self.L}\\ \\mathrm{{m}}$ の片持ちばり（左端を壁に固定）の自由端に下向きの荷重 $P = {self.P}\\ \\mathrm{{kN}}$ が働く。"
                f"左端から $x = {tex_num(self.x)}\\ \\mathrm{{m}}$ の断面の")

    def _reactions(self):
        if self.kind == "ss":
            return (f"反力は左端 $R_A = \\dfrac{{P(L-a)}}{{L}} = {tex_num(self.ra)}\\ \\mathrm{{kN}}$，"
                    f"右端 $R_B = \\dfrac{{Pa}}{{L}} = {tex_num(self.rb)}\\ \\mathrm{{kN}}$（上向き）。")
        return "片持ちばりは，荷重のある右側の部分で考えると反力が要らない。"


@register
class ShearForceSign(_BeamSection):
    """仮想断面のせん断力（符号の約束つき）。符号（sign）・荷重の大きさそのもの（load）・反対側の反力（other_side）を見分ける。"""
    skill = "shear_force_sign"

    def generate(self, rng):
        self.answer = self._setup(rng, self._v)
        self.figure = self._figure()

    def _v(self):
        if self.kind == "ss":
            return self.ra if self.x < self.a else self.ra - self.P
        return float(self.P)

    def misconceptions(self):
        m = {"sign": -self.answer, "load": float(self.P)}
        if self.kind == "ss":
            m["other_side"] = self.rb if self.x < self.a else self.ra
        return m

    def prompt(self):
        return self._beam_text() + "せん断力 $V$ はどれか。" + self.SIGN

    def explanation(self):
        out = [self._reactions()]
        if self.kind == "ss":
            if self.x < self.a:
                out.append(f"左側の部分（上向きの $R_A$ だけ）の上下のつり合い: $R_A - V = 0$ → $V = {tex_num(self.answer)}\\ \\mathrm{{kN}}$。")
            else:
                out.append(f"左側の部分（$R_A$ と $P$）の上下のつり合い: $R_A - P - V = 0$ → $V = {tex_num(self.answer)}\\ \\mathrm{{kN}}$"
                           "（荷重を越えると負になる）。")
        else:
            out.append(f"右側の部分（下向きの $P$）の上下のつり合い: 左端に上向き正の $V$ があり $V - P = 0$ → $V = {self.P}\\ \\mathrm{{kN}}$。")
        return out


@register
class BendingMomentSign(_BeamSection):
    """仮想断面の曲げモーメント（符号の約束つき）。符号（sign）・反対側の距離を使う（other_side）・荷重×距離だけ（load_arm）を見分ける。"""
    skill = "bending_moment_sign"
    unit = "kN\\cdot m"
    SIGN = "曲げモーメント $M$ は，はりを下に凸に曲げる向き（仮想断面の左側の部分の右端で反時計回り）を正とする。"

    def generate(self, rng):
        self.answer = self._setup(rng, self._m)
        self.figure = self._figure()

    def _m(self):
        if self.kind == "ss":
            return self.ra * self.x if self.x < self.a else self.rb * (self.L - self.x)
        return -self.P * (self.L - self.x)

    def misconceptions(self):
        m = {"sign": -self.answer}
        if self.kind == "ss":
            m["other_side"] = self.ra * (self.L - self.x) if self.x < self.a else self.rb * self.x
            m["load_arm"] = self.P * abs(self.x - self.a)
        else:
            m["other_side"] = -self.P * self.x
        return m

    def prompt(self):
        return self._beam_text() + "曲げモーメント $M$ はどれか。" + self.SIGN

    def explanation(self):
        out = [self._reactions()]
        if self.kind == "ss":
            if self.x < self.a:
                out.append(f"左側の部分の断面まわりのモーメント: $M = R_A x = {tex_num(self.ra)}\\times{tex_num(self.x)} = {tex_num(self.answer)}\\ \\mathrm{{kN\\cdot m}}$。")
            else:
                out.append(f"右側の部分（$R_B$ だけ）で考えると早い: $M = R_B(L - x) = {tex_num(self.rb)}\\times{tex_num(self.L - self.x)} = "
                           f"{tex_num(self.answer)}\\ \\mathrm{{kN\\cdot m}}$。")
            out.append("単純支持ばりに下向きの荷重なら，はりは下に凸に曲がるので $M$ は正。")
        else:
            out.append(f"右側の部分の断面まわりのモーメント: 荷重 $P$ の腕の長さは $L - x$。片持ちばりは上に凸に曲がるので "
                       f"$M = -P(L-x) = {tex_num(self.answer)}\\ \\mathrm{{kN\\cdot m}}$。")
        return out


@register
class MomentShearRelation(_ConceptDrill):
    """せん断力と曲げモーメントの関係（M の傾きが V、V=0 で M が極値）。"""
    skill = "moment_shear_relation"
    KINDS = {
        "max": ("はりの曲げモーメントが極大（または極小）になるのは，どの断面か。",
                "せん断力が 0 になる（符号が変わる）断面",
                [("max_shear", "せん断力の大きさが最大の断面"), ("support", "支点の位置"), ("center", "はりの長さの中央")]),
        "slope": ("曲げモーメント線図の各点の傾き $\\frac{\\mathrm{d}M}{\\mathrm{d}x}$ は何に等しいか。",
                  "その断面のせん断力 $V$",
                  [("load", "その断面に働く分布荷重の大きさ $w$"), ("deflection", "その断面のたわみ角"), ("self", "その断面の曲げモーメント $M$")]),
        "const": ("せん断力が一定（0 でない）の区間で，曲げモーメント線図はどうなるか。",
                  "傾きが一定の直線",
                  [("same", "一定（水平な直線）"), ("one_higher", "放物線"), ("zero", "0 のまま")]),
    }
    EXPLAIN = {"": ["微小な区間のつり合いから $\\dfrac{\\mathrm{d}M}{\\mathrm{d}x} = V$（せん断力は曲げモーメントの傾き）。",
                    "傾きが 0（$V = 0$）の断面で $M$ は極大・極小になる。$V$ が一定なら $M$ は直線，$V$ が1次なら $M$ は放物線。"]}


@register
class DoubleIntegral(_ConceptDrill):
    """領域の2重積分の範囲（内側の積分の範囲が外側の変数の関数になる）。"""
    skill = "double_integral"
    KINDS = {
        "tri": ("図の三角形（頂点 $(0,0)$，$(b,0)$，$(0,h)$）の面積を2重積分で表したものはどれか。",
                "$\\int_0^h\\int_0^{b(1-y/h)}\\mathrm{d}x\\,\\mathrm{d}y$",
                [("rectangle", "$\\int_0^h\\int_0^{b}\\mathrm{d}x\\,\\mathrm{d}y$"),
                 ("flipped", "$\\int_0^h\\int_0^{by/h}\\mathrm{d}x\\,\\mathrm{d}y$"),
                 ("wrong_variable", "$\\int_0^h\\int_0^{h(1-x/b)}\\mathrm{d}x\\,\\mathrm{d}y$")]),
        "moi": ("幅 $b$，高さ $h$ の長方形の，図心を通る $z$ 軸（横軸）まわりの断面二次モーメント $I_z$ を2重積分で表したものはどれか（$y$ は図心からの縦の距離，$z$ は横の距離）。",
                "$\\int_{-h/2}^{h/2}\\int_{-b/2}^{b/2}y^2\\,\\mathrm{d}z\\,\\mathrm{d}y$",
                [("base_axis", "$\\int_0^{h}\\int_0^{b}y^2\\,\\mathrm{d}z\\,\\mathrm{d}y$"),
                 ("no_square", "$\\int_{-h/2}^{h/2}\\int_{-b/2}^{b/2}y\\,\\mathrm{d}z\\,\\mathrm{d}y$"),
                 ("swapped", "$\\int_{-h/2}^{h/2}\\int_{-b/2}^{b/2}z^2\\,\\mathrm{d}z\\,\\mathrm{d}y$")]),
    }
    EXPLAIN = {"tri": ["外側の $y$ を 0〜$h$ で動かし，その高さでの横の範囲（内側の $x$）を決める。",
                       "高さ $y$ での三角形の右端は $x = b\\left(1 - \\dfrac{y}{h}\\right)$（$y = 0$ で $b$，$y = h$ で 0）。"],
               "moi": ["$I_z = \\displaystyle\\int_A y^2\\,\\mathrm{d}A$ の $y$ は軸（図心）からの距離なので，範囲は図心から上下に $h/2$ ずつ。",
                       "$\\mathrm{d}A = \\mathrm{d}z\\,\\mathrm{d}y$。内側の $z$ の積分で幅 $b$ が出て $\\displaystyle\\int_{-h/2}^{h/2} by^2\\,\\mathrm{d}y = \\dfrac{bh^3}{12}$。"]}

    def make_figure(self):
        if self.kind != "tri":
            return ""
        ox, oy = 50, 130
        body = G.arrow(ox - 10, oy, 230, oy, G.MUTED, 1.2, 6) + G.arrow(ox, oy + 10, ox, 14, G.MUTED, 1.2, 6)
        body += G.polygon([(ox, oy), (190, oy), (ox, 40)], fill="#245b8d22", stroke=G.BLUE)
        body += _lab(222, oy + 16, "x", color=G.MUTED) + _lab(ox - 12, 22, "y", color=G.MUTED)
        body += _lab(190, oy + 16, "b") + _lab(ox - 10, 46, "h", anchor="end") + _lab(ox - 8, oy + 16, "O", anchor="end")
        return G.svg(250, 150, body)


# ---------------------------------------------------------------- たわみ

@register
class BendingStiffness(_ConceptDrill):
    """寸法・材料を変えたときの片持ちばりのたわみの倍率（δ=PL³/3EI と I の寸法の何乗か）。"""
    skill = "bending_stiffness"
    BASE = "長さ $L$ の片持ちばりの自由端に荷重 $P$ が働く。"
    KINDS = {
        "E": (BASE + "材料だけを縦弾性係数 $E$ が2倍のものに替えると，自由端のたわみは何倍になるか。",
              _ratio("1/2"), [("same_direction", _ratio("2")), ("square", _ratio("1/4")), ("cube", _ratio("1/8"))]),
        "h": (BASE + "長方形の断面の高さ $h$ だけを2倍にすると，自由端のたわみは何倍になるか。",
              _ratio("1/8"), [("linear", _ratio("1/2")), ("square", _ratio("1/4")), ("same_direction", _ratio("8"))]),
        "b": (BASE + "長方形の断面の幅 $b$ だけを2倍にすると，自由端のたわみは何倍になるか。",
              _ratio("1/2"), [("cube", _ratio("1/8")), ("square", _ratio("1/4")), ("same_direction", _ratio("2"))]),
        "L": (BASE + "長さ $L$ だけを2倍にすると，自由端のたわみは何倍になるか。",
              _ratio("8"), [("linear", _ratio("2")), ("square", _ratio("4")), ("inverted", _ratio("1/8"))]),
        "d": (BASE + "円の断面の直径 $d$ だけを2倍にすると，自由端のたわみは何倍になるか。",
              _ratio("1/16"), [("cube", _ratio("1/8")), ("square", _ratio("1/4")), ("same_direction", _ratio("16"))]),
    }
    EXPLAIN = {"": ["自由端のたわみ $\\delta = \\dfrac{PL^3}{3EI}$: 曲げ剛性 $EI$ に反比例し，$L$ の3乗に比例する。",
                    "長方形 $I = \\dfrac{bh^3}{12}$（高さの3乗・幅の1乗），円 $I = \\dfrac{\\pi d^4}{64}$（直径の4乗）。"]}


_US_F = {"lin": r"\frac{x}{L}", "sqrt": r"\sqrt{\frac{x}{L}}", "sq": r"\left(\frac{x}{L}\right)^2"}


def _us(var, f):
    return f"${var}(x) = {var}_0 {_US_F[f]}$" if f != "const" else f"${var}(x) = {var}_0$（一定）"


@register
class UniformStrength(_ConceptDrill):
    """平等強さのはり（どの断面でも最大曲げ応力が同じ）の寸法の変え方。M ∝ x と Z ∝ bh² から決める。"""
    skill = "uniform_strength"
    BASE = "片持ちばりの自由端から $x$ の断面の曲げモーメントの大きさを $M(x)$ とする。どの断面でも最大曲げ応力が同じになるように，"
    KINDS = {
        "width_point": (BASE + "高さ $h$ は一定で幅 $b(x)$ を変える。自由端に集中荷重 $P$ が働くとき，$b(x)$ はどれか"
                        "（$b_0$ は固定端 $x = L$ での幅）。",
                        _us("b", "lin"), [("square_root", _us("b", "sqrt")), ("squared", _us("b", "sq")), ("constant", _us("b", "const"))]),
        "height_point": (BASE + "幅 $b$ は一定で高さ $h(x)$ を変える。自由端に集中荷重 $P$ が働くとき，$h(x)$ はどれか"
                         "（$h_0$ は固定端 $x = L$ での高さ）。",
                         _us("h", "sqrt"), [("linear", _us("h", "lin")), ("squared", _us("h", "sq")), ("constant", _us("h", "const"))]),
        "width_uniform": (BASE + "高さ $h$ は一定で幅 $b(x)$ を変える。全長に等分布荷重 $w$ が働くとき，$b(x)$ はどれか"
                          "（$b_0$ は固定端 $x = L$ での幅）。",
                          _us("b", "sq"), [("linear", _us("b", "lin")), ("square_root", _us("b", "sqrt")), ("constant", _us("b", "const"))]),
    }
    EXPLAIN = {"": ["長方形の断面係数 $Z = \\dfrac{bh^2}{6}$，曲げ応力 $\\sigma = \\dfrac{M}{Z}$ が一定 → $bh^2 \\propto M(x)$。",
                    "自由端の集中荷重なら $M = Px$（$x$ に比例），全長の等分布荷重なら $M = \\dfrac{wx^2}{2}$（$x^2$ に比例）。",
                    "幅だけ変えるなら $b \\propto M$，高さだけ変えるなら $h \\propto \\sqrt{M}$。"]}


@register
class DeflectionEquation(_ConceptDrill):
    """たわみの基礎式 EI y''=−M を1回積分してたわみ角の式を出す。符号（sign）・積分定数の付け忘れ（no_constant）・係数（coef）を見分ける。"""
    skill = "deflection_equation"
    BASE = ("たわみ $y$ を下向きを正として，たわみの基礎式 $EI\\frac{\\mathrm{d}^2y}{\\mathrm{d}x^2} = -M(x)$ を使う。"
            "曲げモーメントが $M(x) = {m}$ のとき，1回積分した式はどれか（$C_1$ は積分定数）。")
    L = "EI\\frac{\\mathrm{d}y}{\\mathrm{d}x} = "
    KINDS = {
        "Px": (BASE.replace("{m}", "Px"), f"${L}-\\frac{{Px^2}}{{2}} + C_1$",
               [("sign", f"${L}\\frac{{Px^2}}{{2}} + C_1$"), ("no_constant", f"${L}-\\frac{{Px^2}}{{2}}$"), ("coef", f"${L}-Px^2 + C_1$")]),
        "wx2": (BASE.replace("{m}", "\\frac{wx^2}{2}"), f"${L}-\\frac{{wx^3}}{{6}} + C_1$",
                [("sign", f"${L}\\frac{{wx^3}}{{6}} + C_1$"), ("no_constant", f"${L}-\\frac{{wx^3}}{{6}}$"), ("coef", f"${L}-\\frac{{wx^3}}{{2}} + C_1$")]),
        "M0": (BASE.replace("{m}", "M_0") + "（$M_0$ は一定）", f"${L}-M_0x + C_1$",
               [("sign", f"${L}M_0x + C_1$"), ("no_constant", f"${L}-M_0x$"), ("coef", f"${L}-\\frac{{M_0x^2}}{{2}} + C_1$")]),
    }
    EXPLAIN = {"": ["両辺を $x$ で積分する: 左辺は $EI\\dfrac{\\mathrm{d}y}{\\mathrm{d}x}$（$EI\\theta$），右辺は $-\\displaystyle\\int M\\,\\mathrm{d}x$。",
                    "$x^n$ の積分は $\\dfrac{x^{n+1}}{n+1}$。不定積分なので積分定数 $C_1$ を必ず付け，境界条件で決める。"]}


@register
class BoundaryCondition(_ConceptDrill):
    """はりの支点・端・対称の中央で、たわみ y とたわみ角が 0 になるか。ほかの場所の条件と取り違える誤りを、その場所の名前で記録する。"""
    skill = "boundary_condition"
    OPTIONS = {"pin": "$y = 0$ だけ", "fixed": "$y = 0$ と $\\frac{\\mathrm{d}y}{\\mathrm{d}x} = 0$",
               "center": "$\\frac{\\mathrm{d}y}{\\mathrm{d}x} = 0$ だけ", "free": "どちらも 0 とは限らない"}
    WHERE = {"pin": "単純支持ばりの支点", "fixed": "片持ちばりの固定端（壁に固定した端）",
             "center": "中央に集中荷重が働く単純支持ばりの中央", "free": "片持ちばりの自由端"}

    def generate(self, rng):
        self.kind = rng.choice(sorted(self.WHERE))
        self.choices = [Choice("", t, "" if k == self.kind else f"{k}_like") for k, t in self.OPTIONS.items()]

    def prompt(self):
        return (f"{self.WHERE[self.kind]}で，たわみ $y$ とたわみ角 $\\frac{{\\mathrm{{d}}y}}{{\\mathrm{{d}}x}}$ について"
                "必ず成り立つ条件はどれか。")

    def explanation(self):
        return ["支点は上下に動けない → $y = 0$。単純支持の支点は回れるのでたわみ角は 0 でない。",
                "固定端は動けず回れもしない → $y = 0$ かつ $\\dfrac{\\mathrm{d}y}{\\mathrm{d}x} = 0$。",
                "左右対称なはりの中央はたわみが最大で，傾きが 0 → $\\dfrac{\\mathrm{d}y}{\\mathrm{d}x} = 0$。自由端はどちらも 0 でない。"]


@register
class Superposition(Drill):
    """重ね合わせの原理（荷重ごとのたわみを足す・荷重に比例させる）。掛ける（product）・大きい方だけ（max_only）・
    倍率を掛け忘れる（no_scale）を見分ける。"""
    skill = "superposition"
    unit = "mm"

    def generate(self, rng):
        self.kind = rng.choice(["sum", "scale", "opposite"])
        for _ in range(300):
            self.d1 = rng.choice([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0])
            self.d2 = rng.choice([0.5, 1.0, 1.5, 2.0, 3.0, 5.0])
            self.k = rng.choice([2, 3])
            if self.d1 == self.d2:
                continue
            v = {"sum": self.d1 + self.d2, "scale": self.k * self.d1 + self.d2, "opposite": abs(self.d1 - self.d2)}[self.kind]
            if _exact(v):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        if self.kind == "scale":
            return {"no_scale": self.d1 + self.d2, "product": self.k * self.d1 * self.d2}
        if self.kind == "opposite":
            return {"added": self.d1 + self.d2, "max_only": max(self.d1, self.d2)}
        return {"product": self.d1 * self.d2, "max_only": max(self.d1, self.d2)}

    def prompt(self):
        base = (f"片持ちばりの自由端に集中荷重 $P$ だけが働くと，自由端のたわみは ${tex_num(self.d1)}\\ \\mathrm{{mm}}$，"
                f"全長に等分布荷重 $w$ だけが働くと ${tex_num(self.d2)}\\ \\mathrm{{mm}}$（どちらも下向き）である。")
        if self.kind == "sum":
            return base + "$P$ と $w$ が同時に働くとき，自由端のたわみの大きさはどれか。"
        if self.kind == "scale":
            return base + f"集中荷重を ${self.k}P$ にして $w$ と同時に働かせると，自由端のたわみの大きさはどれか。"
        return base + "集中荷重を上向きにして $w$ と同時に働かせると，自由端のたわみの大きさはどれか。"

    def explanation(self):
        out = ["たわみは荷重に比例するので（線形），荷重ごとのたわみを足し合わせればよい（重ね合わせの原理）。"]
        if self.kind == "scale":
            out.append(f"$P$ を ${self.k}$ 倍にするとそのたわみも ${self.k}$ 倍: ${self.k}\\times{tex_num(self.d1)} + {tex_num(self.d2)} = {tex_num(self.answer)}\\ \\mathrm{{mm}}$。")
        elif self.kind == "opposite":
            out.append(f"向きが逆なら引く: $|{tex_num(self.d1)} - {tex_num(self.d2)}| = {tex_num(self.answer)}\\ \\mathrm{{mm}}$。")
        else:
            out.append(f"${tex_num(self.d1)} + {tex_num(self.d2)} = {tex_num(self.answer)}\\ \\mathrm{{mm}}$")
        return out


# ---------------------------------------------------------------- 座屈

@register
class EulerBuckling(_ConceptDrill):
    """オイラーの座屈荷重の倍率（長さの2乗に反比例・EI に比例・端の条件の係数）。"""
    skill = "euler_buckling"
    BASE = "両端を回転自由（ピン）で支えた長柱の座屈荷重を $P_{cr}$ とする。"
    KINDS = {
        "L": (BASE + "長さだけを2倍にすると，座屈荷重は何倍になるか。",
              _ratio("1/4"), [("linear", _ratio("1/2")), ("cube", _ratio("1/8")), ("inverted", _ratio("4"))]),
        "I": (BASE + "断面二次モーメントだけを2倍にすると，座屈荷重は何倍になるか。",
              _ratio("2"), [("square", _ratio("4")), ("inverted", _ratio("1/2")), ("unchanged", _ratio("1"))]),
        "d": (BASE + "円の断面の直径だけを2倍にすると，座屈荷重は何倍になるか。",
              _ratio("16"), [("area", _ratio("4")), ("cube", _ratio("8")), ("linear", _ratio("2"))]),
        "fixed": (BASE + "両端を固定にすると，座屈荷重は何倍になるか。",
                  _ratio("4"), [("linear", _ratio("2")), ("inverted", _ratio("1/4")), ("unchanged", _ratio("1"))]),
        "cant": (BASE + "一端を固定し，他端を自由にすると，座屈荷重は何倍になるか。",
                 _ratio("1/4"), [("fixed_like", _ratio("4")), ("linear", _ratio("1/2")), ("unchanged", _ratio("1"))]),
    }
    EXPLAIN = {"": ["オイラーの座屈荷重 $P_{cr} = \\dfrac{n\\pi^2EI}{L^2}$: $EI$ に比例し，長さの2乗に反比例する。",
                    "端の条件の係数 $n$: 両端ピン 1，両端固定 4，一端固定・他端自由 $\\dfrac{1}{4}$，一端固定・他端ピン約 2。",
                    "円の断面は $I = \\dfrac{\\pi d^4}{64}$ なので直径の4乗に比例する。"]}


@register
class Slenderness(Drill):
    """細長比 λ=L/k（断面二次半径 k=√(I/A)）。平方根の取り忘れ（no_root）・逆数（inverted）を見分ける。"""
    skill = "slenderness"
    unit = ""

    def generate(self, rng):
        for _ in range(200):
            self.k = rng.choice([5, 10, 20, 25, 40])
            self.A = rng.choice([100, 200, 400, 500])
            self.L = rng.choice([500, 1000, 1500, 2000, 3000])
            self.I = self.A * self.k ** 2
            v = self.L / self.k
            if _exact(v) and 10 <= v <= 300:
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        return {"no_root": self.L / self.k ** 2, "inverted": self.k / self.L, "area": self.L / self.A}

    def prompt(self):
        return (f"長さ $L = {self.L}\\ \\mathrm{{mm}}$ の柱の断面積が $A = {self.A}\\ \\mathrm{{mm^2}}$，"
                f"最小の断面二次モーメントが $I = {tex_num(self.I)}\\ \\mathrm{{mm^4}}$ である。細長比 $\\lambda$ はどれか。")

    def explanation(self):
        return [f"断面二次半径 $k = \\sqrt{{\\dfrac{{I}}{{A}}}} = \\sqrt{{\\dfrac{{{tex_num(self.I)}}}{{{self.A}}}}} = {self.k}\\ \\mathrm{{mm}}$。",
                f"細長比 $\\lambda = \\dfrac{{L}}{{k}} = \\dfrac{{{self.L}}}{{{self.k}}} = {tex_num(self.answer)}$（単位なし。大きいほど座屈しやすい）。"]


# ---------------------------------------------------------------- 応力の座標変換・モールの応力円

@register
class StressTransformation(Drill):
    """一軸引張の棒の斜めの断面の応力（σcos²θ・σ sinθcosθ）。面積の変化を忘れる（no_area）・sin と cos の取り違え（sin_cos）を見分ける。"""
    skill = "stress_transformation"
    unit = "MPa"

    def generate(self, rng):
        self.kind = rng.choice(["normal", "normal", "shear"])
        for _ in range(200):
            self.s = rng.choice([40, 60, 80, 100, 120, 160, 200])
            self.th = rng.choice([30, 45, 60]) if self.kind == "normal" else 45
            c2 = {30: 0.75, 45: 0.5, 60: 0.25}[self.th]
            v = self.s * c2 if self.kind == "normal" else self.s / 2
            if _exact(v):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        th = math.radians(self.th)
        if self.kind == "normal":
            return {"no_area": self.s * math.cos(th), "sin_cos": self.s * math.sin(th) ** 2}
        return {"no_area": self.s * math.sin(th), "full": float(self.s)}

    def prompt(self):
        what = "垂直応力 $\\sigma_\\theta$" if self.kind == "normal" else "せん断応力の大きさ $|\\tau_\\theta|$"
        return (f"引張応力 $\\sigma = {self.s}\\ \\mathrm{{MPa}}$ が働く棒を，軸に垂直な断面から $\\theta = {self.th}^\\circ$ 傾いた"
                f"断面で切る。この断面の{what}はどれか。")

    def explanation(self):
        return ["斜めの断面の面積は $\\dfrac{A}{\\cos\\theta}$ に増え，軸力 $P$ を断面に垂直・平行に分けると $P\\cos\\theta$・$P\\sin\\theta$。",
                "よって $\\sigma_\\theta = \\sigma\\cos^2\\theta$，$\\tau_\\theta = \\sigma\\sin\\theta\\cos\\theta$（$\\theta = 45^\\circ$ で最大 $\\dfrac{\\sigma}{2}$）。",
                f"答え: ${tex_num(self.answer)}\\ \\mathrm{{MPa}}$"]


@register
class StressComponents(_ConceptDrill):
    """応力成分の数え方（面と向き、共役せん断応力が等しいこと）。"""
    skill = "stress_components"
    KINDS = {
        "total": ("3次元の微小な立方体の面に働く応力成分（$\\sigma_x$，$\\tau_{xy}$ など）は全部でいくつあるか。",
                  "9", [("symmetric", "6"), ("normal_only", "3"), ("cube", "27")]),
        "indep": ("3次元の応力成分のうち，独立に決められるものはいくつあるか。",
                  "6", [("no_symmetry", "9"), ("normal_only", "3"), ("plane", "4")]),
        "plane": ("$xy$ 面内の平面応力で，独立に決められる応力成分はいくつあるか。",
                  "3", [("no_symmetry", "4"), ("normal_only", "2"), ("three_d", "6")]),
        "sub": ("せん断応力 $\\tau_{xy}$ の添字の意味はどれか。",
                "$x$ 軸に垂直な面に働く，$y$ 方向の成分",
                [("swapped", "$y$ 軸に垂直な面に働く，$x$ 方向の成分"), ("plane", "$xy$ 面に垂直な方向の成分"),
                 ("difference", "$x$ 方向と $y$ 方向の垂直応力の差")]),
    }
    EXPLAIN = {"": ["応力成分は「どの面（1つ目の添字＝面の法線の向き）」の「どの向き（2つ目の添字）」で決まる: 3面 × 3方向 = 9 成分。",
                    "微小な立方体が回らない（モーメントのつり合い）ので $\\tau_{xy} = \\tau_{yx}$ など3組が等しく，独立なのは 6。",
                    "平面応力（$xy$ 面内）は $\\sigma_x$，$\\sigma_y$，$\\tau_{xy}$ の 3 つ。"]}


_TRIPLES = [(30, 40, 50), (40, 30, 50), (60, 80, 100), (80, 60, 100), (15, 20, 25), (20, 15, 25), (50, 120, 130), (120, 50, 130),
            (30, 0, 30), (0, 40, 40)]


class _Mohr(Drill):
    unit = "MPa"

    def _setup(self, rng, need):
        for _ in range(300):
            self.a, self.t, self.R = rng.choice(_TRIPLES)
            self.C = rng.choice([-40, -20, 10, 20, 30, 40, 50, 60, 80, 100])
            self.sx, self.sy = self.C + self.a, self.C - self.a
            v = need()
            if _exact(v) and self.sy != 0 and self.sx != 0:
                return v
        raise RuntimeError("値が決まらない")

    def _given(self):
        return (f"平面応力 $\\sigma_x = {self.sx}\\ \\mathrm{{MPa}}$，$\\sigma_y = {self.sy}\\ \\mathrm{{MPa}}$，"
                f"$\\tau_{{xy}} = {self.t}\\ \\mathrm{{MPa}}$ が働く。")

    def _center_radius(self):
        return [f"モールの応力円の中心 $C = \\dfrac{{\\sigma_x + \\sigma_y}}{{2}} = {self.C}\\ \\mathrm{{MPa}}$，",
                f"半径 $R = \\sqrt{{\\left(\\dfrac{{\\sigma_x - \\sigma_y}}{{2}}\\right)^2 + \\tau_{{xy}}^2}} = \\sqrt{{{self.a}^2 + {self.t}^2}} = {self.R}\\ \\mathrm{{MPa}}$。"]


@register
class MohrCircle(_Mohr):
    """モールの応力円の中心と半径。中心に差を使う（difference）・半径で2で割り忘れる（no_half）・足す（added）を見分ける。"""
    skill = "mohr_circle"

    def generate(self, rng):
        self.kind = rng.choice(["center", "radius"])
        self.answer = self._setup(rng, lambda: self.C if self.kind == "center" else self.R)

    def misconceptions(self):
        if self.kind == "center":
            return {"difference": self.a, "no_half": self.sx + self.sy, "radius": self.R}
        return {"no_half": math.hypot(2 * self.a, self.t), "added": self.a + self.t, "center": self.C}

    def prompt(self):
        what = "中心の $\\sigma$ 座標" if self.kind == "center" else "半径"
        return self._given() + f"モールの応力円の{what}はどれか。"

    def explanation(self):
        return self._center_radius()


@register
class PrincipalStress(_Mohr):
    """主応力（モールの応力円の両端 C±R）。中心だけ（center）・半径だけ（radius）・τ を足す（plus_tau）を見分ける。"""
    skill = "principal_stress"

    def generate(self, rng):
        self.kind = rng.choice(["s1", "s2"])
        self.answer = self._setup(rng, lambda: self.C + self.R if self.kind == "s1" else self.C - self.R)

    def misconceptions(self):
        sg = 1 if self.kind == "s1" else -1
        return {"center": self.C, "radius": self.R, "plus_tau": self.C + sg * self.t}

    def prompt(self):
        what = "最大主応力 $\\sigma_1$" if self.kind == "s1" else "最小主応力 $\\sigma_2$"
        return self._given() + f"面内の{what}はどれか。"

    def explanation(self):
        return self._center_radius() + [
            f"主応力は円と $\\sigma$ 軸の交点（せん断応力が 0 の面）: $\\sigma_1 = C + R = {self.C + self.R}$，$\\sigma_2 = C - R = {self.C - self.R}\\ \\mathrm{{MPa}}$。"]


@register
class MaxShearStress(Drill):
    """主応力からの面内の最大せん断応力 (σ1−σ2)/2。2で割り忘れる（no_half）・和を使う（sum）を見分ける。"""
    skill = "max_shear_stress"
    unit = "MPa"

    def generate(self, rng):
        for _ in range(200):
            self.s1 = rng.choice([40, 60, 80, 100, 120, 150])
            self.s2 = rng.choice([-80, -60, -40, -20, 10, 20, 30])
            v = (self.s1 - self.s2) / 2
            if self.s1 > self.s2 and _exact(v) and self.s1 + self.s2 != 0:
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        return {"no_half": self.s1 - self.s2, "sum": (self.s1 + self.s2) / 2, "max_principal": self.s1}

    def prompt(self):
        return (f"$xy$ 面内の主応力が $\\sigma_1 = {self.s1}\\ \\mathrm{{MPa}}$，$\\sigma_2 = {self.s2}\\ \\mathrm{{MPa}}$ である。"
                "面内の最大せん断応力 $\\tau_{max}$ はどれか。")

    def explanation(self):
        return ["モールの応力円の直径の両端が $\\sigma_1$・$\\sigma_2$。せん断応力の最大は円の一番下（上）の点で，半径に等しい。",
                f"$\\tau_{{max}} = \\dfrac{{\\sigma_1 - \\sigma_2}}{{2}} = \\dfrac{{{self.s1} - ({self.s2})}}{{2}} = {tex_num(self.answer)}\\ \\mathrm{{MPa}}$"
                "（主応力の面から 45° の面）。"]


# ---------------------------------------------------------------- 弾性係数・平面応力のひずみ

@register
class GeneralizedHooke(Drill):
    """平面応力の x 方向のひずみ εx=(σx−νσy)/E。ポアソン比を忘れる（no_poisson）・符号を足す（plus）を見分ける。"""
    skill = "generalized_hooke"

    def generate(self, rng):
        for _ in range(300):
            self.E = rng.choice([100, 200])
            self.nu = rng.choice([0.25, 0.3])
            self.sx = rng.choice([40, 60, 80, 100, 120])
            self.sy = rng.choice([-80, -40, 20, 40, 60, 100])
            v = (self.sx - self.nu * self.sy) / (self.E * 1e3)
            if _exact(v):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        e = self.E * 1e3
        return {"no_poisson": self.sx / e, "plus": (self.sx + self.nu * self.sy) / e}

    def prompt(self):
        return (f"縦弾性係数 $E = {self.E}\\ \\mathrm{{GPa}}$，ポアソン比 $\\nu = {tex_num(self.nu)}$ の板に，平面応力 "
                f"$\\sigma_x = {self.sx}\\ \\mathrm{{MPa}}$，$\\sigma_y = {self.sy}\\ \\mathrm{{MPa}}$ が働く。$x$ 方向のひずみ $\\varepsilon_x$ はどれか。")

    def explanation(self):
        return ["$\\sigma_x$ による伸び $\\dfrac{\\sigma_x}{E}$ に，$\\sigma_y$ によるポアソン比の分の縮み $-\\nu\\dfrac{\\sigma_y}{E}$ を足す（重ね合わせ）。",
                f"$\\varepsilon_x = \\dfrac{{\\sigma_x - \\nu\\sigma_y}}{{E}} = \\dfrac{{{self.sx} - {tex_num(self.nu)}\\times({self.sy})}}{{{self.E}\\times10^3}} = {tex_sci(self.answer)}$"]


@register
class ElasticRelation(Drill):
    """G=E/(2(1+ν)) で G か ν を求める。2を忘れる（no_two）・1−ν（minus）・1を引き忘れる（no_minus）を見分ける。"""
    skill = "elastic_relation"

    def generate(self, rng):
        self.kind = rng.choice(["G", "nu"])
        for _ in range(200):
            self.E = rng.choice([70, 75, 100, 130, 150, 200, 260])
            self.nu = rng.choice([0.25, 0.3])
            G_ = self.E / (2 * (1 + self.nu))
            if _exact(G_):
                self.G = round_sig(G_)
                break
        if self.kind == "G":
            self.unit = "GPa"
            self.answer = self.G
        else:
            self.unit = ""
            self.answer = self.nu

    def misconceptions(self):
        if self.kind == "G":
            return {"no_two": self.E / (1 + self.nu), "minus": self.E / (2 * (1 - self.nu))}
        return {"no_minus": self.E / (2 * self.G), "inverted": 2 * self.G / self.E}

    def prompt(self):
        if self.kind == "G":
            return f"縦弾性係数 $E = {self.E}\\ \\mathrm{{GPa}}$，ポアソン比 $\\nu = {tex_num(self.nu)}$ の材料の横弾性係数 $G$ はどれか。"
        return f"縦弾性係数 $E = {self.E}\\ \\mathrm{{GPa}}$，横弾性係数 $G = {tex_num(self.G)}\\ \\mathrm{{GPa}}$ の材料のポアソン比 $\\nu$ はどれか。"

    def explanation(self):
        out = ["$G = \\dfrac{E}{2(1+\\nu)}$（等方性の材料の3つの弾性係数のうち，独立なのは2つ）。"]
        if self.kind == "G":
            out.append(f"$G = \\dfrac{{{self.E}}}{{2\\times(1+{tex_num(self.nu)})}} = {tex_num(self.G)}\\ \\mathrm{{GPa}}$")
        else:
            out.append(f"$\\nu = \\dfrac{{E}}{{2G}} - 1 = \\dfrac{{{self.E}}}{{2\\times{tex_num(self.G)}}} - 1 = {tex_num(self.nu)}$")
        return out


@register
class ThinWallVessel(Drill):
    """薄肉容器の応力（円筒の円周方向 pd/2t・軸方向 pd/4t、球 pd/4t）。円周と軸の取り違え（swapped）・2で割り忘れ（no_half）を見分ける。"""
    skill = "thin_wall_vessel"
    unit = "MPa"

    def generate(self, rng):
        self.kind = rng.choice(["hoop", "axial", "sphere"])
        for _ in range(300):
            self.p = rng.choice([0.5, 1, 1.5, 2, 3])
            self.d = rng.choice([200, 300, 400, 500, 600, 1000])
            self.t = rng.choice([2, 4, 5, 6, 8, 10])
            v = self.p * self.d / (2 * self.t) if self.kind == "hoop" else self.p * self.d / (4 * self.t)
            if _exact(v):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        base = self.p * self.d / self.t
        if self.kind == "hoop":
            return {"swapped": base / 4, "no_half": base}
        return {"swapped": base / 2, "no_half": base}

    def prompt(self):
        vessel = "球形の容器" if self.kind == "sphere" else "円筒形の容器"
        what = {"hoop": "円周方向の応力 $\\sigma_\\theta$", "axial": "軸方向の応力 $\\sigma_z$", "sphere": "壁の応力 $\\sigma$"}[self.kind]
        return (f"内径 $d = {self.d}\\ \\mathrm{{mm}}$，板厚 $t = {self.t}\\ \\mathrm{{mm}}$ の薄肉の{vessel}に内圧 "
                f"$p = {tex_num(self.p)}\\ \\mathrm{{MPa}}$ が働く。{what}はどれか。")

    def explanation(self):
        return ["円筒を軸を含む面で半分に切る: 内圧の力 $pdL$ を壁の2つの断面 $2tL$ で支える → $\\sigma_\\theta = \\dfrac{pd}{2t}$。",
                "軸に垂直に切る（球はどこで切っても同じ）: 内圧の力 $p\\dfrac{\\pi d^2}{4}$ を壁の断面 $\\pi dt$ で支える → $\\dfrac{pd}{4t}$。",
                f"答え: ${tex_num(self.answer)}\\ \\mathrm{{MPa}}$"]


# ---------------------------------------------------------------- 組み合わせ荷重・降伏条件

_MT = [(3, 4), (4, 3), (6, 8), (8, 6), (5, 12), (12, 5), (9, 12), (12, 9), (8, 15), (15, 8)]


@register
class EquivalentMoment(Drill):
    """曲げとねじりを同時に受ける軸の相当ねじりモーメント √(M²+T²)・相当曲げモーメント (M+√(M²+T²))/2。
    足すだけ（sum）・相当ねじりと相当曲げの取り違え（swapped）・2で割り忘れ（no_half）を見分ける。"""
    skill = "equivalent_moment"
    unit = "kN\\cdot m"

    def generate(self, rng):
        self.kind = rng.choice(["Te", "Me"])
        for _ in range(200):
            self.M, self.T = rng.choice(_MT)
            self.Te = math.hypot(self.M, self.T)
            self.Me = (self.M + self.Te) / 2
            v = self.Te if self.kind == "Te" else self.Me
            if _exact(v) and _exact(self.Me):
                self.answer = round_sig(v)
                break

    def misconceptions(self):
        if self.kind == "Te":
            return {"sum": self.M + self.T, "swapped": self.Me}
        return {"swapped": self.Te, "no_half": self.M + self.Te, "sum": (self.M + self.T) / 2}

    def prompt(self):
        what = "相当ねじりモーメント $T_e$" if self.kind == "Te" else "相当曲げモーメント $M_e$"
        return (f"軸に曲げモーメント $M = {self.M}\\ \\mathrm{{kN\\cdot m}}$ とトルク $T = {self.T}\\ \\mathrm{{kN\\cdot m}}$ が同時に働く。"
                f"{what}はどれか。")

    def explanation(self):
        return [f"$T_e = \\sqrt{{M^2 + T^2}} = \\sqrt{{{self.M}^2 + {self.T}^2}} = {tex_num(self.Te)}$（最大せん断応力 $\\tau = \\dfrac{{T_e}}{{Z_p}}$ で設計する）。",
                f"$M_e = \\dfrac{{M + \\sqrt{{M^2 + T^2}}}}{{2}} = \\dfrac{{{self.M} + {tex_num(self.Te)}}}{{2}} = {tex_num(self.Me)}$（最大主応力 $\\sigma = \\dfrac{{M_e}}{{Z}}$ で設計する）。"]


@register
class YieldCriterion(Drill):
    """平面応力（σ3=0）のトレスカの相当応力と、ミーゼスの相当応力の式。面内だけで考える（in_plane）・2で割る（half）・
    最大主応力だけ（max_principal）・ミーゼスの符号（sign）を見分ける。"""
    skill = "yield_criterion"

    def generate(self, rng):
        self.kind = rng.choice(["tresca_opp", "tresca_same", "mises"])
        self.unit = "MPa"
        if self.kind == "mises":
            self.choices = _choices_from(r"\sigma_{eq} = \sqrt{\sigma_1^2 - \sigma_1\sigma_2 + \sigma_2^2}",
                                         [("sign", r"\sigma_{eq} = \sqrt{\sigma_1^2 + \sigma_1\sigma_2 + \sigma_2^2}"),
                                          ("no_root", r"\sigma_{eq} = \sigma_1^2 - \sigma_1\sigma_2 + \sigma_2^2"),
                                          ("tresca", r"\sigma_{eq} = \sigma_1 - \sigma_2")])
            return
        if self.kind == "tresca_opp":
            self.s1, self.s2 = rng.choice([40, 60, 80, 100, 120]), rng.choice([-20, -40, -60, -80])
            self.answer = float(self.s1 - self.s2)
        else:
            self.s1 = rng.choice([60, 80, 100, 120, 150])
            self.s2 = rng.choice([20, 30, 40]) if self.s1 != 60 else 20
            self.answer = float(self.s1)

    def misconceptions(self):
        if self.kind == "tresca_opp":
            return {"max_principal": self.s1, "half": (self.s1 - self.s2) / 2}
        return {"in_plane": self.s1 - self.s2, "half": self.s1 / 2}

    def prompt(self):
        if self.kind == "mises":
            return "平面応力（主応力 $\\sigma_1$，$\\sigma_2$，$\\sigma_3 = 0$）のとき，ミーゼスの相当応力 $\\sigma_{eq}$ はどれか。"
        return (f"平面応力の主応力が $\\sigma_1 = {self.s1}\\ \\mathrm{{MPa}}$，$\\sigma_2 = {self.s2}\\ \\mathrm{{MPa}}$（$\\sigma_3 = 0$）である。"
                "トレスカの条件（最大せん断応力説）で引張の降伏応力と比べる相当応力 $\\sigma_{eq}$ はどれか。")

    def explanation(self):
        out = ["トレスカ: 最大せん断応力 $\\dfrac{\\sigma_{max} - \\sigma_{min}}{2}$ を引張試験の $\\dfrac{\\sigma_Y}{2}$ と比べる → "
               "相当応力 $\\sigma_{eq} = \\sigma_{max} - \\sigma_{min}$（$\\sigma_3 = 0$ も含めた3つの主応力で）。",
               "ミーゼス: $\\sigma_{eq} = \\sqrt{\\sigma_1^2 - \\sigma_1\\sigma_2 + \\sigma_2^2}$（平面応力。同符号の主応力どうしは打ち消し合う向き）。"]
        if self.kind == "tresca_opp":
            out.append(f"異符号なので $\\sigma_{{eq}} = \\sigma_1 - \\sigma_2 = {self.s1} - ({self.s2}) = {tex_num(self.answer)}\\ \\mathrm{{MPa}}$。")
        elif self.kind == "tresca_same":
            out.append(f"同符号なので最小は $\\sigma_3 = 0$: $\\sigma_{{eq}} = \\sigma_1 - 0 = {self.s1}\\ \\mathrm{{MPa}}$（面内だけの $\\sigma_1 - \\sigma_2$ ではない）。")
        return out
