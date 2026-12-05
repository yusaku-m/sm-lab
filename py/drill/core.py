"""一問一答の基底クラス。

一問一答は週の問題（`weekN.py`）から独立したクラスで、公開ページ（sm-lab の `drill/`）でも Pyodide で同じコードを動かす。
そのため**標準ライブラリだけ**で書く（numpy・sympy・`packages.quiz` に依存しない。四捨五入の境界の判定だけは
`packages.quiz.Rounding` を使い、sm-lab へは同期スクリプトが `_rounding.py` として写す）。

**全部4択**（2026-12-04 ユーザー指示。ざっくり本質を分かっているかを見るため、数値は入力させない）。
- 式・図を選ぶ問題は `generate()` で `self.choices`（正解1つ＋誤答3つ。誤答の `code` はよくある誤解の名前）を作る。
- 数値を選ぶ問題は `generate()` で `self.answer` と `misconceptions()`（誤解 → そのときの値）を決めれば、
  基底クラスが正答・誤解の値・10倍ずれ・符号違いから4つの選択肢を作る（有効数字2桁。R9 の規則 C6。
  4つとも 0.01 以上1万未満なら 60 のように普通に書き、そうでなければ全部 ×10^n で書く）。
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Tuple

try:  # Grading の中
    from ..quiz.Rounding import is_boundary_ambiguous
except ImportError:  # sm-lab（drill がトップレベルのパッケージ）
    from ._rounding import is_boundary_ambiguous

SIG_FIGS = 2
N_CHOICES = 4

# 誤りの種類（記録・推定で使うので、名前を変えるときは取り込み側も直す）
ERR_BLANK = "blank"
ERR_SIGN = "sign"            # 符号だけ違う
ERR_POWER10 = "power10"      # 10 の累乗だけ違う（単位換算の誤り）
ERR_WRONG = "wrong"


# ---------------------------------------------------------------- 数値の表示

def round_sig(value: float, sig: int = SIG_FIGS) -> float:
    """有効数字 sig 桁に四捨五入（0.5 は切り上げ）。"""
    if value == 0 or not math.isfinite(value):
        return value
    exp = math.floor(math.log10(abs(value)))
    q = Decimal(1).scaleb(exp - sig + 1)
    return float(Decimal(repr(value)).quantize(q, rounding=ROUND_HALF_UP))


def split_sci(value: float, sig: int = SIG_FIGS) -> Tuple[str, int]:
    """有効数字 sig 桁の仮数（文字列）と指数。 1234 → ("1.2", 3)"""
    v = round_sig(value, sig)
    if v == 0:
        return "0." + "0" * (sig - 1), 0
    exp = math.floor(math.log10(abs(v)))
    mant = v / 10 ** exp
    if abs(mant) >= 9.999999:  # 丸めで桁が上がった
        exp += 1
        mant /= 10
    return f"{mant:.{sig - 1}f}", exp


def tex_sci(value: float, sig: int = SIG_FIGS, unit: str = "") -> str:
    """1.2 \\times 10^{3}（指数が 0 なら仮数だけ）。$ は付けない。"""
    mant, exp = split_sci(value, sig)
    s = mant if exp == 0 else f"{mant} \\times 10^{{{exp}}}"
    return s + (f"\\ \\mathrm{{{unit}}}" if unit else "")


def tex_num(value: float) -> str:
    """問題文に書く数値（整数はそのまま、他は最大4桁。末尾の 0 は落とす）。"""
    if value == 0:
        return "0"
    a = abs(value)
    if a < 1e6 and abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    if 1e-3 <= a < 1e5:
        s = f"{value:.4g}"
        if "e" not in s:
            return s
    mant, exp = f"{value:.3e}".split("e")
    mant = mant.rstrip("0").rstrip(".")
    return f"{mant} \\times 10^{{{int(exp)}}}"


# ---------------------------------------------------------------- 一問一答

@dataclass
class Choice:
    key: str     # "a"〜。出題ごとに並びを混ぜる
    text: str    # $...$ の TeX を含んでよい
    code: str    # 正解なら ""、誤答なら対応する誤解の名前
    svg: str = ""  # 選択肢が図のとき（グラフ等）


@dataclass
class Result:
    score: float                 # 1 / 0
    err: str                     # 正しければ ""
    correct: str                 # 正答の表示（TeX を含む）
    explanation: List[str] = field(default_factory=list)
    correct_key: str = ""


REGISTRY: Dict[str, type] = {}


def register(cls):
    """一問一答のクラスを登録する（id はクラス名）。"""
    REGISTRY[cls.__name__] = cls
    return cls


class Drill:
    """一問一答（4択）の基底クラス。数値は `seed` から決まる（同じ seed なら同じ問題・同じ並び）。"""

    skill: str = ""
    unit: str = ""                   # 数値の選択肢の単位（TeX の \\mathrm に入れる）
    max_tries: int = 50
    # 形・次数で分けた問題（2026-12-05）: 種類 → その種類で使う下のスキル（skills の "any" のどれか）。
    # generate() で pick_variant(rng) を呼ぶと self.variant・self.uses が決まる。回（session）は uses のレベルが低い種類を
    # 選んで出し（seed を変えて探す。seed だけで同じ問題を作り直せるように）、間違えたら uses のスキルへ下りる。
    VARIANTS: Dict[str, List[str]] = {}

    def __init__(self, seed: int = 0):
        self.seed = seed
        self.variant = ""
        self.uses: List[str] = []
        rng = random.Random(seed)
        for _ in range(self.max_tries):
            self.answer: Optional[float] = None
            self.choices: List[Choice] = []
            self.figure: str = ""     # 問題の図（SVG）
            self.generate(rng)
            if self.answer is not None and not self.choices:
                if is_boundary_ambiguous(self.answer, sig_figs=SIG_FIGS):
                    continue
                self.choices = self._numeric_choices()
            if self._choices_ok():
                break
        else:
            raise RuntimeError(f"{type(self).__name__}: 4つの異なる選択肢を作れない（seed={seed}）")
        rng.shuffle(self.choices)
        for i, c in enumerate(self.choices):
            c.key = "abcd"[i]

    def pick_variant(self, rng: random.Random) -> str:
        self.variant = rng.choice(sorted(self.VARIANTS))
        self.uses = list(self.VARIANTS[self.variant])
        return self.variant

    # --- サブクラスが書くもの
    def generate(self, rng: random.Random) -> None:
        raise NotImplementedError

    def prompt(self) -> str:
        raise NotImplementedError

    def explanation(self) -> List[str]:
        return []

    def misconceptions(self) -> Dict[str, float]:
        """数値の問題のよくある誤解 → そのときの値（選択肢に先に入れる）。"""
        return {}

    # --- 共通
    def _numeric_choices(self) -> List[Choice]:
        a = self.answer
        cands = [("", a)] + list(self.misconceptions().items()) + [
            (ERR_POWER10, a * 10), (ERR_POWER10, a / 10), (ERR_SIGN, -a),
            (ERR_POWER10, a * 1e3), (ERR_POWER10, a / 1e3), (ERR_WRONG, a * 2), (ERR_WRONG, a / 2)]
        picked, seen = [], set()
        for code, v in cands:
            if v is None or v == 0 or not math.isfinite(v):
                continue
            key = round_sig(v)
            if key in seen:
                continue
            seen.add(key)
            picked.append((code, key))
            if len(picked) == N_CHOICES:
                break
        # 4つとも普通の書き方で短く書ける（0.01 以上 1万未満）なら 60 kN のように書く。1つでも書けなければ全部を
        # 有効数字2桁の ×10^n にする（書き方の違いで正解が分からないように、1問の中ではそろえる）
        plain = all(1e-2 <= abs(v) < 1e4 for _, v in picked)
        unit = f"\\ \\mathrm{{{self.unit}}}" if self.unit else ""
        return [Choice("", f"${tex_num(v) + unit if plain else tex_sci(v, unit=self.unit)}$", code) for code, v in picked]

    def _choices_ok(self) -> bool:
        if len(self.choices) != N_CHOICES:
            return False
        if sum(1 for c in self.choices if c.code == "") != 1:
            return False
        texts = [c.text + c.svg for c in self.choices]
        return len(set(texts)) == N_CHOICES

    @property
    def id(self) -> str:
        return type(self).__name__

    def correct_choice(self) -> Choice:
        return next(c for c in self.choices if c.code == "")

    def check(self, response) -> Result:
        chosen = next((c for c in self.choices if c.key == response), None)
        err = ERR_BLANK if chosen is None else chosen.code
        right = self.correct_choice()
        return Result(score=0.0 if err else 1.0, err=err, correct=right.text or f"({right.key})",
                      explanation=self.explanation(), correct_key=right.key)

    def public(self) -> dict:
        """公開ページへ渡す出題（どれが正解か・誤答の種類は含めない。答え合わせは check）。"""
        return {"drill": self.id, "skill": self.skill, "type": "choice", "prompt": self.prompt(),
                "figure": self.figure,
                "choices": [{"key": c.key, "text": c.text, "svg": c.svg} for c in self.choices]}
