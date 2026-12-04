"""スキルごとの実力（根拠）の更新・レベル・出題するスキルの選び方。標準ライブラリだけ（sm-lab のページでも同じ計算をする）。

状態（state）は JSON にそのまま書ける dict: {"v": 1, "skills": {スキル: {"a": 正解, "b": 不正解, "t": 最後の更新の UNIX 秒}}}
- 正解数 a・不正解数 b は、日がたつと半減期 `HALF_LIFE_DAYS` で薄める（忘れる・根拠が古くなる）。
- 上のスキルに正解したら、その土台（前提をたどった全部）にも `SOFT_CREDIT` 問ぶんの正解を足す（できているはずなので）。
- レベル: 根拠（a+b）が 1 未満なら 0（まだ分からない）。正答率の推定 (a+1)/(a+b+2) が 0.4 未満 1・0.6 未満 2・0.8 未満 3・
  それ以上 4（ただし 4 は根拠 3 以上のときだけ。少ない根拠で「確実」にしない）。

状態は学生ごとに Power Automate のフローが OneDrive の `drill_state/{トークン}.json` に置く（ページが読み書き）。
教員側（teacher.py）は送られてきた回答の記録から同じ関数で計算し直す（ページ側の状態は学生が書き換えられるので集計には使わない）。
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from . import skills as S

HALF_LIFE_DAYS = 42.0
SOFT_CREDIT = 0.3
N_TARGETS = 3


def empty_state() -> dict:
    return {"v": 1, "skills": {}}


def clean_state(state) -> dict:
    """読み込んだ状態を検める（形の合わないもの・知らないスキルは捨てる）。"""
    out = empty_state()
    sk = state.get("skills") if isinstance(state, dict) else None
    if not isinstance(sk, dict):
        return out
    for name, e in sk.items():
        if name not in S.SKILLS or not isinstance(e, dict):
            continue
        try:
            a, b, t = float(e["a"]), float(e["b"]), float(e["t"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= a <= 1e4 and 0 <= b <= 1e4:
            out["skills"][name] = {"a": a, "b": b, "t": t}
    return out


def _decay(dt_s: float) -> float:
    return 0.5 ** (max(0.0, dt_s) / 86400 / HALF_LIFE_DAYS)


def _add(sk: dict, skill: str, ok: float, weight: float, when: float) -> None:
    e = sk.setdefault(skill, {"a": 0.0, "b": 0.0, "t": when})
    d = _decay(when - e["t"])
    e["a"] = round(e["a"] * d + weight * ok, 4)
    e["b"] = round(e["b"] * d + weight * (1 - ok), 4)
    e["t"] = max(e["t"], when)


def observe(state: dict, skill: str, ok: float, when: float) -> None:
    sk = state.setdefault("skills", {})
    _add(sk, skill, ok, 1.0, when)
    if ok >= 1:
        for pre in S.ancestors(skill):
            _add(sk, pre, 1.0, SOFT_CREDIT, when)


def apply_items(state: dict, items: Iterable[dict], when: float) -> dict:
    """回答の記録（{"skill", "ok"}）を順に足した新しい状態を返す（元の state は変えない）。"""
    new = clean_state(state)
    for it in items:
        if it.get("skill") in S.SKILLS:
            observe(new, it["skill"], float(it.get("ok", 0)), when)
    return new


def level_of(a: float, b: float) -> int:
    n = a + b
    if n < 1:
        return 0
    p = (a + 1) / (n + 2)
    if p < 0.4:
        return 1
    if p < 0.6:
        return 2
    if p < 0.8 or n < 3:
        return 3
    return 4


def levels(state: dict, now: float) -> Dict[str, int]:
    out = {}
    for skill, e in (state.get("skills") or {}).items():
        if skill in S.SKILLS:
            d = _decay(now - e["t"])
            lv = level_of(e["a"] * d, e["b"] * d)
            if lv:
                out[skill] = lv
    return out


def choose_targets(lv: Dict[str, int], n: int = N_TARGETS, only: Optional[List[str]] = None) -> List[str]:
    """確かめるスキル。苦手（1・2）を、使う先の多い順に。足りなければ、まだ分からない（0・記録なし）スキルのうち
    土台の多い（上の）ものから（間違えれば土台へ下りるので、上から入るほど広く確かめられる）。
    全部 3 以上ならレベルの低い・上のものから確かめ直す。only を渡すとその中から選ぶ。"""
    pool = [s for s in S.SKILLS if only is None or s in only]
    users = {s: 0 for s in S.SKILLS}
    for s in S.SKILLS:
        for a in S.ancestors(s):
            users[a] += 1
    weak = sorted((s for s in pool if lv.get(s, 0) in (1, 2)), key=lambda s: (lv[s], -users[s], s))
    unknown = sorted((s for s in pool if lv.get(s, 0) == 0), key=lambda s: (-len(S.ancestors(s)), s))
    out = (weak + unknown)[:n]
    if not out:
        out = sorted(pool, key=lambda s: (lv.get(s, 0), -len(S.ancestors(s)), s))[:n]
    return out


# ---------------------------------------------------------------- URL に入れる形
# 状態はリンク（#st=…）に入れて受け渡す（フローが解き終わるたびに Teams で新しいリンクを送る）。
# 形: スキル.正解×100.不正解×100.時刻（UNIX 分）をカンマでつなぐ（整数だけ。使う文字は [a-z_0-9.,]）。
# 時刻は 2026-12-04 まで UNIX 日だった（古いリンク）。100万未満なら日とみなして読む（分なら約2900万）。
# ページ（app.js の newerSt）は、端末に覚えた状態とリンクの状態のうち最後の時刻が新しい方を使う。

OLD_DAY_LIMIT = 1_000_000   # これ未満の時刻は古いリンクの UNIX 日


def encode_state(state: dict) -> str:
    out = []
    for skill in S.SKILLS:   # 並びを決める（同じ状態なら同じ文字列）
        e = (state.get("skills") or {}).get(skill)
        if e:
            a, b = round(e["a"] * 100), round(e["b"] * 100)
            if a + b > 0:
                out.append(f"{skill}.{a}.{b}.{int(e['t'] // 60)}")
    return ",".join(out)


def decode_state(text: str) -> dict:
    """encode_state の逆。形の合わない部分は捨てる。"""
    raw = {}
    for part in (text or "")[:4000].split(","):
        p = part.strip().split(".")
        if len(p) != 4 or not all(x.isdigit() for x in p[1:]):
            continue
        t = int(p[3])
        raw[p[0]] = {"a": int(p[1]) / 100, "b": int(p[2]) / 100, "t": t * (86400.0 if t < OLD_DAY_LIMIT else 60.0)}
    return clean_state({"skills": raw})
