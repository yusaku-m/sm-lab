"""一問一答の基底クラスと数値の答え合わせ。

一問一答は週の問題（`weekN.py`）から独立したクラスで、公開ページ（sm-lab の `drill/`）でも Pyodide で同じコードを動かす。
そのため**標準ライブラリだけ**で書く（numpy・sympy・`packages.quiz` に依存しない。四捨五入の境界の判定だけは
`packages.quiz.Rounding` を使い、sm-lab へは同期スクリプトが `_rounding.py` として写す）。

数値の答えは R9 の規則（有効数字2桁に四捨五入して書く。ルート CLAUDE.md の C6）で答え合わせする。
3桁で書いた答えも2桁に丸めて比べる。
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

# 誤りの種類（どれにも当たらなければ "wrong"）。記録・推定で使うので、名前を変えるときは取り込み側も直す。
ERR_BLANK = "blank"
ERR_SIGN = "sign"            # 符号だけ違う
ERR_POWER10 = "power10"      # 10 の累乗だけ違う（単位換算の誤り）
ERR_ROUNDING = "rounding"    # 有効数字2桁の丸め・途中の丸めの違い（相対誤差 6% 未満）
ERR_WRONG = "wrong"
ERR_PARSE = "parse"          # 数として読めない


# ---------------------------------------------------------------- 数値

def round_sig(value: float, sig: int = SIG_FIGS) -> float:
    """有効数字 sig 桁に四捨五入（銀行丸めではなく 0.5 は切り上げ）。"""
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
    """$1.2 \\times 10^{3}$ の形（指数が 0 なら仮数だけ）。$ は付けない。"""
    mant, exp = split_sci(value, sig)
    s = mant if exp == 0 else f"{mant} \\times 10^{{{exp}}}"
    return s + (f"\\ \\mathrm{{{unit}}}" if unit else "")


def tex_num(value: float) -> str:
    """問題文に書く数値（与える数値は最大4桁。末尾の 0 は落とす）。"""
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


def parse_number(response) -> Optional[float]:
    """{"mantissa": "1.2", "exponent": "3"} / "1.2e3" / "1.2×10^3" / 数 を float に。読めなければ None。"""
    if response is None:
        return None
    if isinstance(response, (int, float)):
        return float(response)
    if isinstance(response, dict):
        m = str(response.get("mantissa", "")).strip()
        e = str(response.get("exponent", "") or "0").strip()
        if not m:
            return None
        try:
            return _to_float(m) * 10 ** int(_normalize(e) or "0")
        except (ValueError, OverflowError):
            return None
    s = _normalize(str(response))
    if not s:
        return None
    for sep in ("×10^", "*10^", "x10^", "×10**", "*10**"):
        if sep in s:
            m, e = s.split(sep, 1)
            try:
                return _to_float(m) * 10 ** int(e.strip("{}()"))
            except (ValueError, OverflowError):
                return None
    try:
        return _to_float(s)
    except ValueError:
        return None


def _normalize(s: str) -> str:
    table = str.maketrans("０１２３４５６７８９．－ー−＋ｅＥ", "0123456789.---+ee")
    return s.translate(table).replace(" ", "").replace("　", "").replace(",", "")


def _to_float(s: str) -> float:
    v = float(_normalize(s))
    if not math.isfinite(v):
        raise ValueError(s)
    return v


def same_2sig(a: float, b: float) -> bool:
    return round_sig(a) == round_sig(b)


def classify_number(student: Optional[float], answer: float,
                    misconceptions: Optional[Dict[str, float]] = None) -> str:
    """正しければ ""。違えば誤りの種類（よくある誤解の値に一致すればその名前を優先）。"""
    if student is None:
        return ERR_PARSE
    if same_2sig(student, answer):
        return ""
    for code, value in (misconceptions or {}).items():
        if value is not None and value != 0 and same_2sig(student, value):
            return code
    if answer != 0 and same_2sig(-student, answer):
        return ERR_SIGN
    if student != 0 and answer != 0 and (student > 0) == (answer > 0):
        ratio = math.log10(abs(student / answer))
        k = round(ratio)
        if k != 0 and same_2sig(student / 10 ** k, answer):
            return ERR_POWER10
        if abs(student / answer - 1) < 0.06:
            return ERR_ROUNDING
    return ERR_WRONG


# ---------------------------------------------------------------- 一問一答

@dataclass
class Choice:
    key: str     # "a"〜。出題ごとに並びを混ぜる
    text: str    # $...$ の TeX を含んでよい
    code: str    # 正解なら ""、誤答なら対応する誤解の名前


@dataclass
class Result:
    score: float                 # 1 / 0（部分点は付けない）
    err: str                     # 正しければ ""
    correct: str                 # 正答の表示（TeX を含む）
    explanation: List[str] = field(default_factory=list)


REGISTRY: Dict[str, type] = {}


def register(cls):
    """一問一答のクラスを登録する（id はクラス名）。"""
    REGISTRY[cls.__name__] = cls
    return cls


class Drill:
    """一問一答の基底クラス。

    サブクラスは `skill`・`answer_type` を持ち、`generate(rng)` で数値を引いて
    `self.answer`（numeric）または `self.choices`（choice）を決め、`prompt()`・`explanation()` を書く。
    数値は `seed` から決まる（同じ seed なら同じ問題）。
    """

    skill: str = ""
    answer_type: str = "numeric"     # "numeric" | "choice"
    unit: str = ""                   # 答えの単位（numeric。TeX の \\mathrm に入れる）
    max_tries: int = 50

    def __init__(self, seed: int = 0):
        self.seed = seed
        rng = random.Random(seed)
        for _ in range(self.max_tries):
            self.answer: Optional[float] = None
            self.choices: List[Choice] = []
            self.generate(rng)
            if self.answer_type != "numeric" or not is_boundary_ambiguous(self.answer, sig_figs=SIG_FIGS):
                break
        if self.answer_type == "choice":
            rng.shuffle(self.choices)
            for i, c in enumerate(self.choices):
                c.key = "abcdefgh"[i]

    # --- サブクラスが書くもの
    def generate(self, rng: random.Random) -> None:
        raise NotImplementedError

    def prompt(self) -> str:
        raise NotImplementedError

    def explanation(self) -> List[str]:
        return []

    def misconceptions(self) -> Dict[str, float]:
        """numeric のよくある誤解 → そのときの値（2桁で一致したらその名前を誤りの種類にする）。"""
        return {}

    # --- 共通
    @property
    def id(self) -> str:
        return type(self).__name__

    def correct_text(self) -> str:
        if self.answer_type == "numeric":
            return f"${tex_sci(self.answer, unit=self.unit)}$"
        return next(c.text for c in self.choices if c.code == "")

    def check(self, response) -> Result:
        if self.answer_type == "numeric":
            if response in (None, "") or (isinstance(response, dict) and not str(response.get("mantissa", "")).strip()):
                err = ERR_BLANK
            else:
                err = classify_number(parse_number(response), self.answer, self.misconceptions())
        else:
            chosen = next((c for c in self.choices if c.key == response), None)
            err = ERR_BLANK if chosen is None else chosen.code
        return Result(score=0.0 if err else 1.0, err=err,
                      correct=self.correct_text(), explanation=self.explanation())

    def public(self) -> dict:
        """公開ページへ渡す出題（正答は含めない。答え合わせは check）。"""
        d = {"drill": self.id, "skill": self.skill, "type": self.answer_type,
             "prompt": self.prompt(), "unit": self.unit}
        if self.answer_type == "choice":
            d["choices"] = [{"key": c.key, "text": c.text} for c in self.choices]
        return d
