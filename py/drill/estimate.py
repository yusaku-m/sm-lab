"""スキルごとの実力（記憶の持ち）の更新・レベル・出題するスキルの選び方。標準ライブラリだけ（sm-lab のページでも同じ計算をする）。

**忘却曲線だけで決める**（2026-12-09 ユーザーと決定。それまでは正解・不正解の数 a・b を別に持ち、42日で薄めた数で
「確かめが足りているか」「苦手か」を決めていた。数は 12/4 の最初の形の名残で、正解し続けても数が 42日で薄れて
「まだ分からない」に戻るので、間をあけて正解を重ねても出題の間が伸びなかった）。

仕組みの説明（先生の理解・学生への説明用）は `3-4ME_Quiz_Commons/一問一答_レベルの決め方.md`（コードを変えたら直す）。

状態（state）は JSON にそのまま書ける dict:
  {"v": 2, "skills": {スキル: {"t": 最後の回答の UNIX 秒, "s": 安定度（日）, "f": 最後が不正解なら 1}}}
- 今の正答確率 R = 0.5^(最後の回答からの日数 / s)（s は半減期）。
- 安定度の更新: 初めて正解したら `S_INIT` 日。正解するたびに、そのときの R が低いほど大きく延ばす（忘れかけたところで
  思い出せたほど強く残る。考え方は FSRS と同じだが式は違う。曲線は Half-Life Regression と同じ指数関数）: 倍率 1 + (S_GROW−1)×(1−R)/(1−R_SPACED)（半減期の半分あけて正解で `S_GROW` 倍、
  すぐ続けて正解すれば ≈1 倍＝詰め込みでは延びない、上限 `S_GROW_MAX`）。間違えたら `S_FAIL` 倍に縮め、f=1 にする。
  正解すれば f=0 に戻る。値は推測なので、記録がたまったら（前回からの日数と次の正答率で）合わせ直す。
- 上のスキルに正解したら、その土台（前提をたどった全部。形・次数はその問題で使ったものだけ）も `SOFT_CREDIT` の重みで延ばす
  （倍率 1 + (倍率−1)×SOFT_CREDIT。記録の無い土台は初めて正解したのと同じ `S_INIT`）。苦手（f=1）の土台は変えない（直接確かめる）。
- レベル（`level_at`）:
  ・記録なし → 0（まだ分からない）。
  ・最後が不正解（f=1）→ 苦手。安定度が `S_WEAK` 以下（続けて間違えた）なら 1、それ以外 2。正解するまで続く。
  ・最後が正解: R が `R_FORGOT`（0.5＝半減期を過ぎた）未満なら 0（忘れたかもしれない＝もう一度確かめる）。
    R が `RECALL_STRONG`（0.8）以上で、安定度が `S_SURE` 以上なら 4（できる）。それ以外は 3（だいたいできる）。
  ・`S_SURE` は初めの安定度の 1.5 倍: 1回の正解（当てずっぽうでも 1/4 は当たる）や同じ回に続けた正解では 4 にならず、
    約半日以上あけてもう一度正解すると 4。半減期の目安（間をあけて正解を続けたとき）: 3 → 11 → 38 → 135 → 365日。
- 面積・断面二次モーメントは形ごとの項目（skills.FACETS、"area/circle" 等）も数える。レベルは記録のある項目の最小。

状態は学生ごとに Power Automate のフローが OneDrive の `drill_state/{トークン}.json` に置く（ページが読み書き）。
教員側（teacher.py）は送られてきた回答の記録から同じ関数で計算し直す（ページ側の状態は学生が書き換えられるので集計には使わない）。
12/9 より前の状態（a・b を持つ）は読むときに直す（`_from_counts`）。
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from . import skills as S

S_INIT = 3.0      # 初めて正解したときの安定度（日）
S_GROW = 2.5      # 半減期の半分あけて正解したときの倍率（R が低いほど大きく、高いほど小さく）
S_GROW_MAX = 5.0  # 安定度の倍率の上限（ずっと前のことを思い出せたとき）
S_FAIL = 0.5      # 間違えたときの倍率
S_MIN, S_MAX = 1.0, 365.0
SPACING = 0.5     # 前回から 安定度×これ あけて正解したとき、ちょうど S_GROW 倍
R_SPACED = 0.5 ** SPACING
RECALL_STRONG = 0.8   # レベル4 の今の正答確率
R_FORGOT = 0.5        # これ未満はレベル0（もう一度確かめる）
S_SURE = S_INIT * 1.5 # レベル4 に要る安定度
S_WEAK = 1.0          # 最後が不正解でこれ以下ならレベル1
S_QUIZ = S_INIT * S_GROW   # 小テストの満点の小問のスキルの安定度の下限（teacher.observe_quiz）
SOFT_CREDIT = 0.3
N_TARGETS = 3
STATE_VERSION = 2


def empty_state() -> dict:
    return {"v": STATE_VERSION, "skills": {}}


def _decay(dt_s: float, s_days: float) -> float:
    return 0.5 ** (max(0.0, dt_s) / 86400 / s_days)


def _from_counts(a: float, b: float, t: float, s: float) -> dict:
    """12/9 より前の形（正解 a・不正解 b を 42日で薄めた数）を今の形にする。苦手（正答率の推定 0.6 未満）なら f=1。"""
    n = a + b
    f = 1 if n >= 0.5 and (a + 1) / (n + 2) < 0.6 else 0
    return {"t": t, "s": s, "f": f}


def clean_state(state) -> dict:
    """読み込んだ状態を検める（形の合わないもの・知らないスキルは捨てる。古い形は直す）。"""
    out = empty_state()
    sk = state.get("skills") if isinstance(state, dict) else None
    if not isinstance(sk, dict):
        return out
    for name, e in sk.items():
        if name in S.MOVED and S.MOVED[name] not in sk:   # 別のスキルへ移した項目（T形 → 平行軸の定理を用いた断面）
            name = S.MOVED[name]
        if (name not in S.SKILLS and name not in S.FACET_IDS) or not isinstance(e, dict):
            continue
        try:
            t = float(e["t"])
            s = float(e.get("s", S_INIT))
            s = min(S_MAX, max(S_MIN, s)) if s == s else S_INIT
            if "a" in e or "b" in e:
                a, b = float(e.get("a", 0)), float(e.get("b", 0))
                if not (0 <= a <= 1e4 and 0 <= b <= 1e4) or a + b <= 0:
                    continue
                out["skills"][name] = _from_counts(a, b, t, s)
            else:
                out["skills"][name] = {"t": t, "s": s, "f": 1 if e.get("f") else 0}
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _growth(r: float) -> float:
    return min(S_GROW_MAX, 1 + (S_GROW - 1) * (1 - r) / (1 - R_SPACED))


def _add(sk: dict, skill: str, ok: float, weight: float, when: float) -> None:
    e = sk.get(skill)
    if e is None:
        s0 = S_INIT if ok >= 1 else S_INIT * S_FAIL
        sk[skill] = {"t": when, "s": s0, "f": 0 if ok >= 1 else 1}   # 土台への加点でも初めは S_INIT（安定度が S_INIT 未満なら間違えた印）
        return
    if "a" in e:                            # 直す前の形（教員側の state.json）
        e = sk[skill] = _from_counts(e.get("a", 0), e.get("b", 0), e["t"], e.get("s", S_INIT))
    if weight < 1 and e.get("f"):           # 苦手は土台への加点では変えない（直接確かめる）
        return
    s = e.get("s", S_INIT)
    if ok >= 1:
        s *= 1 + (_growth(_decay(when - e["t"], s)) - 1) * weight
        if weight >= 1:
            e["f"] = 0
    else:
        s *= S_FAIL
        e["f"] = 1
    e["s"] = round(min(S_MAX, max(S_MIN, s)), 1)
    e["t"] = max(e["t"], when)


def observe(state: dict, skill: str, ok: float, when: float, uses=None) -> None:
    """uses: その問題で使った形・次数（Drill.uses）。土台への加点はその形・次数の側だけにする（円の応力に正解しても
    三角形の面積はできると分からない）。"""
    sk = state.setdefault("skills", {})
    _add(sk, skill, ok, 1.0, when)
    facets = [u for u in (uses or []) if u in S.FACET_IDS]
    for f in facets:                       # そのスキルの形の項目（面積なら「円」）は同じだけ数える
        if f.startswith(skill + "/"):
            _add(sk, f, ok, 1.0, when)
    if ok >= 1:
        for pre in S.ancestors(skill, uses):
            _add(sk, pre, 1.0, SOFT_CREDIT, when)
            for f in facets:               # 土台の形の項目（円の応力に正解 → 面積の「円」）
                if f.startswith(pre + "/"):
                    _add(sk, f, 1.0, SOFT_CREDIT, when)


def apply_items(state: dict, items: Iterable[dict], when: float) -> dict:
    """回答の記録（{"skill", "ok"}）を順に足した新しい状態を返す（元の state は変えない）。"""
    new = clean_state(state)
    for it in items:
        if it.get("skill") in S.SKILLS:
            uses = it.get("uses")
            observe(new, it["skill"], float(it.get("ok", 0)), when,
                    [u for u in uses if isinstance(u, str)] if isinstance(uses, list) else None)
    return new


def recall(e: dict, now: float) -> float:
    """今の正答確率の推定（最後の回答からの日数と安定度）。"""
    return _decay(now - e["t"], e.get("s", S_INIT))


def level_at(e: dict, now: float) -> int:
    """1つのスキル（{"t","s","f"}）の今のレベル（先頭の説明）。"""
    if "a" in e:                            # 直す前の形がそのまま渡された（教員側の state.json）
        e = _from_counts(e.get("a", 0), e.get("b", 0), e["t"], e.get("s", S_INIT))
    s = e.get("s", S_INIT)
    if e.get("f"):
        return 1 if s <= S_WEAK else 2
    r = recall(e, now)
    if r < R_FORGOT:
        return 0
    return 4 if r >= RECALL_STRONG and s >= S_SURE else 3


def levels(state: dict, now: Optional[float]) -> Dict[str, int]:
    """スキルと形の項目（"area/circle" 等）のレベル。形の項目を持つスキルは、記録のある項目のレベルの最小にする
    （2026-12-05 ユーザーと決定。平均だと苦手な形が隠れる。まだ解いていない形は数えない）。
    now=None なら各スキルを最後に答えた直後のレベル（忘却なし。先生用の集計で「直後」に使う）。"""
    out = {}
    for skill, e in (state.get("skills") or {}).items():
        if skill in S.SKILLS or skill in S.FACET_IDS:
            lv = level_at(e, e["t"] if now is None else now)
            if lv:
                out[skill] = lv
    for skill in S.FACETS:
        fl = [out[f"{skill}/{f}"] for f in S.FACETS[skill] if f"{skill}/{f}" in out]
        if fl:
            out[skill] = min(fl)
    return out


def evidence(state: dict, now: float) -> Dict[str, float]:
    """スキルと形の項目ごとの確かさ（安定度＝日）。同じレベルの形のうち、確かさの低いものから出すのに使う
    （2026-12-07: 三角形の面積だけがレベル4との境目にあり、3に戻るたびに同点の円・長方形より先に出ていた）。"""
    return {skill: float(e.get("s", S_INIT)) for skill, e in (state.get("skills") or {}).items()}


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



# ---------------------------------------------------------------- 週の準備の目安（2026-12-04 ユーザー指示）
# 「この週なら、ここまでやれば、その週で使う内容と土台は十分（予習・復習は完璧）」をプログレスバーで見せる。
# 目標: その週で直接使うスキルはレベル 4（ほぼ確実）、その土台（前提をたどった全部）はレベル 3（だいたいできる）。
# 目安 = Σ min(レベル, 目標) / Σ 目標（週のスキルは重み 2、土台は 1）。100% で十分。日がたつとレベルが下がるので目安も下がる
# （しばらく解かないとまた出題される忘却曲線の仕組みと同じ）。

READY_TARGET_LEVEL = 4
READY_BASE_LEVEL = 3
READY_TARGET_WEIGHT = 2


# 目標に届いていないスキルのうち、間違えて安定度が初めの値より短いままのものは「時間をおいて確かめる」印を付ける
# （2026-12-08 ユーザー決定: 間違えた後は同じ日に何回正解してもレベル4にならないので、そのことを画面に出す）。


def readiness(lv: Dict[str, int], week_skills: Iterable[str], state: Optional[dict] = None,
              now: Optional[float] = None) -> dict:
    """{"pct": 0〜100, "skills": [{"id", "level", "goal", "direct", "retry_later"}]（足りない順）}。知らないスキルは無視する。
    state・now を渡すと、目標に届いていないスキルで間違えて安定度が短いままのものに retry_later=True を付ける。"""
    direct = [s for s in dict.fromkeys(week_skills) if s in S.SKILLS]
    base = []
    for s in direct:
        for a in S.ancestors(s):
            if a not in direct and a not in base:
                base.append(a)
    rows = ([(s, READY_TARGET_LEVEL, READY_TARGET_WEIGHT, True) for s in direct]
            + [(s, READY_BASE_LEVEL, 1, False) for s in base])
    total = sum(goal * w for _, goal, w, _ in rows)
    got = sum(min(lv.get(s, 0), goal) * w for s, goal, w, _ in rows)
    pct = int(100 * got / total) if total else 0
    short = sorted(rows, key=lambda r: (lv.get(r[0], 0) - r[1], not r[3]))
    skills_state = (state or {}).get("skills") or {}

    def later(s, goal):
        e = skills_state.get(s)
        if not e or now is None or lv.get(s, 0) >= goal:
            return False
        return float(e.get("s", S_INIT)) < S_INIT

    return {"pct": pct, "skills": [{"id": s, "level": lv.get(s, 0), "goal": goal, "direct": d, "retry_later": later(s, goal)}
                                   for s, goal, _, d in short]}

# ---------------------------------------------------------------- URL に入れる形
# 状態はリンク（#st=…）に入れて受け渡す（フローが解き終わるたびに Teams で新しいリンクを送る）。
# 形（2026-12-04〜）: バイト列を base64url（英数字と - _ だけ）にしたもの。一見して中身が分からず、短い。
#   版 3（2026-12-09〜）/ 基準の時刻（UNIX 分）/ スキルごとに [番号, 基準からの分, 安定度×10×2＋f]。数はすべて varint。
#   版 2 は [番号, 正解×100, 不正解×100, 基準からの分, 安定度×10]、版 1（2026-12-04 の安定度より前）は安定度が無い（S_INIT）。
#   どちらも読むときに今の形に直す（_from_counts）。
#   スキルの番号は skills.SKILL_CODES の位置（足すときは末尾へ。並べ替え・削除はしない）。
# 古い形（スキル.正解×100.不正解×100.時刻 をカンマでつなぐ。時刻は UNIX 分、2026-12-04 の昼までは UNIX 日）も読む。
#   古い形の時刻は 100万未満なら日とみなす（分なら約2900万）。
# ページ（sm-lab drill/st.js の newerSt）は、端末に覚えた状態とリンクの状態のうち最後の時刻が新しい方を使う。

OLD_DAY_LIMIT = 1_000_000   # これ未満の時刻は古いリンクの UNIX 日
PACK_VERSION = 3
_STRIDE = {1: 4, 2: 5, 3: 3}


def _varint(n: int) -> bytes:
    out = bytearray()
    n = max(0, int(n))
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _read_varints(data: bytes) -> List[int]:
    out, n, shift = [], 0, 0
    for b in data:
        n |= (b & 0x7F) << shift
        shift += 7
        if not b & 0x80:
            out.append(n)
            n, shift = 0, 0
        elif shift > 63:
            raise ValueError("varint")
    if shift:
        raise ValueError("varint")
    return out


PRUNE_RECALL = 0.001   # 最後が正解で、リンクの中の最後の回答の時点で正答確率がこれ未満（半減期の10倍）のスキルは入れない


def encode_state(state: dict) -> str:
    """長さの目安: 1スキル約7字（番号が128以上なら約8字）。スキルが300あっても全部に記録があって約2400字
    （リンクの # 以降はサーバーへ送られないので、ブラウザ・Teams・PDF のリンクでは問題にならない長さ）。
    ずっと前に正解したきりのスキルは入れない（レベルは 0 のままで変わらない）。"""
    import base64
    rows = []
    sk = clean_state(state)["skills"]
    now = max((e["t"] for e in sk.values()), default=0.0)
    for skill in list(S.SKILLS) + S.FACET_IDS:   # 並びを決める（同じ状態なら同じ文字列）
        e = sk.get(skill)
        if not e or skill not in S.SKILL_CODES or (not e["f"] and recall(e, now) < PRUNE_RECALL):
            continue
        rows.append((S.SKILL_CODES.index(skill), int(e["t"] // 60), round(e["s"] * 10) * 2 + (1 if e["f"] else 0)))
    if not rows:
        return ""
    base = min(r[1] for r in rows)
    data = _varint(PACK_VERSION) + _varint(base)
    for code, t, sf in rows:
        data += _varint(code) + _varint(t - base) + _varint(sf)
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _decode_old(text: str) -> dict:
    raw = {}
    for part in text.split(","):
        p = part.strip().split(".")
        if len(p) != 4 or not all(x.isdigit() for x in p[1:]):
            continue
        t = int(p[3])
        raw[p[0]] = {"a": int(p[1]) / 100, "b": int(p[2]) / 100, "t": t * (86400.0 if t < OLD_DAY_LIMIT else 60.0)}
    return raw


def _decode_packed(text: str) -> dict:
    import base64
    try:
        data = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
        v = _read_varints(data)
    except (ValueError, TypeError):
        return {}
    ver = v[0] if v else -1
    k = _STRIDE.get(ver)
    if len(v) < 2 or not k or (len(v) - 2) % k:
        return {}
    raw = {}
    for i in range(2, len(v), k):
        code = v[i]
        if code >= len(S.SKILL_CODES):
            continue
        if ver == 3:
            dt, sf = v[i + 1:i + 3]
            raw[S.SKILL_CODES[code]] = {"t": (v[1] + dt) * 60.0, "s": (sf // 2) / 10, "f": sf % 2}
        else:
            a, b, dt = v[i + 1:i + 4]
            raw[S.SKILL_CODES[code]] = {"a": a / 100, "b": b / 100, "t": (v[1] + dt) * 60.0,
                                        "s": v[i + 4] / 10 if k == 5 else S_INIT}
    return raw


def decode_state(text: str) -> dict:
    """encode_state の逆（古い形も読む）。形の合わない部分は捨てる。"""
    text = (text or "")[:40000].strip()   # 約5000スキル分
    raw = _decode_old(text) if ("." in text or "," in text) else _decode_packed(text)
    return clean_state({"skills": raw})
