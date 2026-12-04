"""正答が「四捨五入の境界」上に乗ってしまう問題を避けるための共通ロジック。

## 背景
解答欄（`Answer.AnswerV2`, digits=3）は仮数3桁（例: 1.23×10⁴）で、生徒には
「（計算の最後に）四捨五入せず、計算結果の3桁をそのまま書く」よう指導しているが、
何度アナウンスしても徹底されず、生徒ごとに4桁目を四捨五入したりしなかったりする。

普段は4桁目が0〜3や6〜9であれば「四捨五入する/しない」で3桁目の結果が変わらない
（切り捨てても四捨五入しても3桁目は同じ）ので実害はない。問題なのは、真の答えの
4桁目が5に極めて近い場合——このときだけ、生徒がどちらの流儀で書いたか、あるいは
中間計算のわずかな丸め方の違い（例: g=9.8 と 9.80665 のどちらを使ったか）によって
3桁目の結果が変わってしまい、採点トラブルの原因になる。

## 対策
問題（乱数パラメータ）を生成した時点で、正答の4桁目が5に近い「際どい」値になって
いないかを検査し、際どければ乱数を引き直す（シードをずらして再生成する）。

適用範囲は `packages/CLAUDE.md` を参照。2026年度は後期（2nd）の小テストにのみ適用し、
前期（1st）は変更しない（前期はすでに授業が終わっており、再テストのみ運用中のため）。
R9年度（2027年度）以降は前期・後期の全週に適用する予定。
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Tuple

# 解答欄の仮数桁数（Answer.AnswerV2 の既定値 digits=3 と一致させる）
DEFAULT_SIG_FIGS = 3

# 4桁目が「5」からどれだけ離れていれば安全とみなすか（digit の単位、0〜10未満のスケール）。
# 既定 0.5 は「4桁目が 4.5〜5.5（＝丸めた数字としての4 or 5）」を際どいとみなす。
# 狭すぎる(小さい)と実質「4桁目がちょうど5」しか拾えず、生徒の計算誤差による
# 揺れを見逃す。広すぎる(大きい)と再抽選が頻発してPDF生成が遅くなる／収束しない
# おそれがある。運用してみて外れ値が出るようなら調整すること。
DEFAULT_MARGIN = 0.5

# 実施日由来のシード（YYYYMMDD, 8桁）と衝突しないよう十分大きいオフセット
DEFAULT_SEED_STEP = 10_000_000
DEFAULT_MAX_ATTEMPTS = 200

LogFn = Callable[[str], None]


def _boundary_remainder(value: float, sig_figs: int) -> float:
    """value の絶対値について、(sig_figs+1)桁目以降を連続値として返す（0〜10未満）。

    例: value=12345, sig_figs=3 → 上位3桁は 1,2,3。4桁目以降を連続値にすると
    "45..." → 4.5 が返る（4桁目=4, 5桁目=5 の連続的な位置を表す）。
    """
    f = abs(value)
    d = math.floor(math.log10(f))
    scale = 10.0 ** (d - sig_figs)
    return (f / scale) % 10.0


def is_boundary_ambiguous(value, sig_figs: int = DEFAULT_SIG_FIGS, margin: float = DEFAULT_MARGIN) -> bool:
    """value を仮数 sig_figs 桁に丸めるとき、四捨五入の境界(5)に極めて近く、
    生徒の計算経路の僅かな違いで丸めた結果（sig_figs桁目）が変わりうるかを判定する。

    value が数値でない／0／非有限の場合は False（際どくない）を返す。
    """
    try:
        f = float(value)
    except (TypeError, ValueError):
        return False
    if f == 0 or not math.isfinite(f):
        return False

    remainder = _boundary_remainder(f, sig_figs)
    return abs(remainder - 5.0) <= margin


def _flatten(value) -> List:
    """BigQuestion.raw_answer が返しうるネストしたlist（設問×複数正答）を平坦化する。"""
    if isinstance(value, (list, tuple)):
        flat: List = []
        for v in value:
            flat.extend(_flatten(v))
        return flat
    return [value]


def has_ambiguous_rounding(question, sig_figs: int = DEFAULT_SIG_FIGS, margin: float = DEFAULT_MARGIN) -> bool:
    """1つの Question/BigQuestion インスタンスの正答（複数可）に際どい値が含まれるか。"""
    for value in _flatten(question.raw_answer):
        if isinstance(value, (int, float)) and is_boundary_ambiguous(value, sig_figs, margin):
            return True
    return False


def resolve_unambiguous_minitest(
    week_module,
    base_seed: int,
    *,
    sig_figs: int = DEFAULT_SIG_FIGS,
    margin: float = DEFAULT_MARGIN,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    seed_step: int = DEFAULT_SEED_STEP,
    log: Optional[LogFn] = None,
) -> Tuple[List, int]:
    """week_module.MiniTest(seed) を生成し、正答が四捨五入境界上で際どい問題が
    一つもない組み合わせが見つかるまでシードをずらして再生成する。

    まず base_seed（実施日由来の YYYYMMDD）自体を試し、際どければ
    base_seed + seed_step*k (k=1,2,...) を順に試す。PDF生成時・採点時のどちらも
    同じ base_seed からこの関数を通して辿るため、常に同じシードに決定的に収束する
    （乱数を都度引き直すのではなく、id を変えて再構築するだけなので再現性がある）。

    戻り値: (questions, resolved_seed)
    """
    for attempt in range(max_attempts):
        candidate = base_seed if attempt == 0 else base_seed + seed_step * attempt
        questions = week_module.MiniTest(seed=candidate)
        offenders = [q for q in questions if has_ambiguous_rounding(q, sig_figs, margin)]

        if not offenders:
            if attempt > 0 and log:
                log(
                    f"  ⚠ seed={base_seed} は正答が四捨五入境界上で際どいため、"
                    f"seed={candidate} に置き換えました（{attempt}回再抽選）"
                )
            return questions, candidate

        if log:
            names = ", ".join(sorted({q.__class__.__name__ for q in offenders}))
            log(f"  ⚠ seed={candidate} は正答が四捨五入境界上で際どい問題があります（{names}）。再抽選します…")

    raise RuntimeError(
        f"seed={base_seed} を起点に{max_attempts}回試しても、四捨五入非依存の正答の組み合わせが"
        f"見つかりませんでした。margin（現在={margin}）を見直すか、該当問題の仕様を調整してください。"
    )
