"""スキルごとの実力（根拠）の更新・レベル・出題するスキルの選び方。標準ライブラリだけ（sm-lab のページでも同じ計算をする）。

状態（state）は JSON にそのまま書ける dict:
  {"v": 1, "skills": {スキル: {"a": 正解, "b": 不正解, "t": 最後の更新の UNIX 秒, "s": 安定度（日）}}}
- 2つを分けて持つ（2026-12-07 ユーザーと決定。FSRS・半減期回帰と同じ考え方）:
  ・**覚えている強さ＝安定度 s**（日。今の正答確率 R = 0.5^(最後の回答からの日数 / s) の半減期）。
  ・**どれだけ確かめたか・正答率＝正解数 a・不正解数 b**。どちらも一定の半減期 `FAIL_HALF_LIFE_DAYS` で薄める
    （古い記録ほど軽く。2026-12-07 まで a は s で薄めていたので、間をあけて身についたスキルほど根拠が少なく見え、
    レベル4は同じ回に3問続けて正解した直後の数時間しか出なかった＝詰め込みを高く見ていた）。
- 安定度の更新: 初めは `S_INIT` 日。正解したら、そのときの正答確率 R が低いほど大きく延ばす（忘れかけたところで思い出せた
  ほど強く残る。FSRS と同じ形）: 倍率 1 + (S_GROW−1)×(1−R)/(1−R_SPACED)（R_SPACED = 半減期の半分あけたときの R ≈ 0.71 で
  `S_GROW` 倍、すぐ続けて正解すれば ≈1 倍、上限 `S_GROW_MAX`）。間違えたら `S_FAIL` 倍に縮める。
  できるたびに次に聞かれるまでの間が伸びる。値は推測なので、記録がたまったら（前回の正解からの日数と次の正答率で）合わせ直す。
- 面積・断面二次モーメントは形ごとの項目（skills.FACETS、"area/circle" 等）も数える。レベルは根拠のある項目の最小。
- 上のスキルに正解したら、その土台（前提をたどった全部。形・次数はその問題で使ったものだけ）にも `SOFT_CREDIT` 問ぶんの正解を足す（できているはずなので）。
  間をあけて使えていれば土台の安定度も少し延ばす（1 + (S_GROW-1)×SOFT_CREDIT 倍）。
- レベル（`level_at`）: 根拠（薄めた a+b）が `EVIDENCE_MIN`（0.5）未満なら 0（まだ分からない）。正答率の推定 (a+1)/(a+b+2) が
  0.4 未満 1・0.6 未満 2（苦手。間違えた記録があるときだけで、時間がたっただけでは 1・2 にしない）。それ以外は、
  今の正答確率 R が `RECALL_STRONG`（0.8）以上で、確かめが足りていれば 4（できる）、そうでなければ 3（だいたいできる＝復習の時期）。
  確かめが足りている＝正答率の推定が 0.8 以上で根拠 3 問ぶん（同じ回に3問正解）か、間をあけた正解で安定度が `S_INIT` より延びた（正答率 0.7 以上）。
  1回正解しただけでは 4 にしない。レベル4が続くのは s×0.32（半減期 7.5日→2.4日、19日→6日、47日→2週）。

状態は学生ごとに Power Automate のフローが OneDrive の `drill_state/{トークン}.json` に置く（ページが読み書き）。
教員側（teacher.py）は送られてきた回答の記録から同じ関数で計算し直す（ページ側の状態は学生が書き換えられるので集計には使わない）。
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from . import skills as S

FAIL_HALF_LIFE_DAYS = 42.0
S_INIT = 3.0      # 初めの安定度（日）
S_GROW = 2.5      # 半減期の半分あけて正解したときの倍率（R が低いほど大きく、高いほど小さく）
S_GROW_MAX = 5.0  # 安定度の倍率の上限（ずっと前のことを思い出せたとき）
S_FAIL = 0.5      # 間違えたときの倍率
S_MIN, S_MAX = 1.0, 365.0
SPACING = 0.5     # 前回から 安定度×これ あけて正解したとき、ちょうど S_GROW 倍
R_SPACED = 0.5 ** SPACING
RECALL_STRONG = 0.8   # レベル4 の今の正答確率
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
        if (name not in S.SKILLS and name not in S.FACET_IDS) or not isinstance(e, dict):
            continue
        try:
            a, b, t = float(e["a"]), float(e["b"]), float(e["t"])
            s = float(e.get("s", S_INIT))
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= a <= 1e4 and 0 <= b <= 1e4:
            s = min(S_MAX, max(S_MIN, s)) if s == s else S_INIT
            out["skills"][name] = {"a": a, "b": b, "t": t, "s": s}
    return out


def _decay(dt_s: float, s_days: float) -> float:
    return 0.5 ** (max(0.0, dt_s) / 86400 / s_days)


def _add(sk: dict, skill: str, ok: float, weight: float, when: float) -> None:
    e = sk.setdefault(skill, {"a": 0.0, "b": 0.0, "t": when, "s": S_INIT})
    s = e.get("s", S_INIT)
    dt = when - e["t"]
    r, df = _decay(dt, s), _decay(dt, FAIL_HALF_LIFE_DAYS)
    if ok >= 1:
        g = min(S_GROW_MAX, 1 + (S_GROW - 1) * (1 - r) / (1 - R_SPACED))
        s *= 1 + (g - 1) * weight
    elif weight >= 1:
        s *= S_FAIL
    e["s"] = round(min(S_MAX, max(S_MIN, s)), 1)
    e["a"] = round(e["a"] * df + weight * ok, 4)
    e["b"] = round(e["b"] * df + weight * (1 - ok), 4)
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


EVIDENCE_MIN = 0.5
# 2026-12-04 夜まで 1 だった。1問答えた直後の根拠はちょうど 1 で、時間がたつとすぐ 0.9999… に薄れるので、
# 1問だけ答えたスキルはレベルが出なかった（「衝撃のエネルギーの保存にレベルが出ない」）。0.5 なら半減期（初め3日）のあいだ出る。


STRONG_EVIDENCE = 3.0
STRONG_EVIDENCE_SLACK = 0.05
# レベル4 に要る根拠（同じ回に3問ぶん）。少しの薄れは許す（3問正解して数分で 2.999… になりレベル3に戻っていた）。


def level_of(a: float, b: float) -> int:
    n = a + b
    if n < EVIDENCE_MIN:
        return 0
    p = (a + 1) / (n + 2)
    if p < 0.4:
        return 1
    if p < 0.6:
        return 2
    if p < 0.8 or n < STRONG_EVIDENCE - STRONG_EVIDENCE_SLACK:
        return 3
    return 4


def recall(e: dict, now: float) -> float:
    """今の正答確率の推定（最後の回答からの日数と安定度）。"""
    return _decay(now - e["t"], e.get("s", S_INIT))


def level_at(e: dict, now: float) -> int:
    """1つのスキル（{"a","b","t","s"}）の今のレベル（先頭の説明）。"""
    df = _decay(now - e["t"], FAIL_HALF_LIFE_DAYS)
    a, b = e["a"] * df, e["b"] * df
    lv = level_of(a, b)
    if lv < 3:
        return lv
    p = (a + 1) / (a + b + 2)
    sure = (a >= 4 * b + STRONG_EVIDENCE - STRONG_EVIDENCE_SLACK) or (e.get("s", S_INIT) > S_INIT and p >= 0.7)
    return 4 if sure and recall(e, now) >= RECALL_STRONG else 3


def levels(state: dict, now: float) -> Dict[str, int]:
    """スキルと形の項目（"area/circle" 等）のレベル。形の項目を持つスキルは、根拠のある項目のレベルの最小にする
    （2026-12-05 ユーザーと決定。平均だと苦手な形が隠れる。まだ解いていない形は数えない）。"""
    out = {}
    for skill, e in (state.get("skills") or {}).items():
        if skill in S.SKILLS or skill in S.FACET_IDS:
            lv = level_at(e, now)
            if lv:
                out[skill] = lv
    for skill in S.FACETS:
        fl = [out[f"{skill}/{f}"] for f in S.FACETS[skill] if f"{skill}/{f}" in out]
        if fl:
            out[skill] = min(fl)
    return out


def evidence(state: dict, now: float) -> Dict[str, float]:
    """スキルと形の項目ごとの根拠の量（薄めた正解＋不正解）。同じレベルの形のうち、根拠の少ないものから出すのに使う
    （2026-12-07: 三角形の面積だけが正解3回でレベル4との境目にあり、薄れて3に戻るたびに同点の円・長方形より先に出ていた）。"""
    out = {}
    for skill, e in (state.get("skills") or {}).items():
        dt = now - e["t"]
        out[skill] = (e["a"] + e["b"]) * _decay(dt, FAIL_HALF_LIFE_DAYS)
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



# ---------------------------------------------------------------- 週の準備の目安（2026-12-04 ユーザー指示）
# 「この週なら、ここまでやれば、その週で使う内容と土台は十分（予習・復習は完璧）」をプログレスバーで見せる。
# 目標: その週で直接使うスキルはレベル 4（ほぼ確実）、その土台（前提をたどった全部）はレベル 3（だいたいできる）。
# 目安 = Σ min(レベル, 目標) / Σ 目標（週のスキルは重み 2、土台は 1）。100% で十分。日がたつとレベルが下がるので目安も下がる
# （しばらく解かないとまた出題される忘却曲線の仕組みと同じ）。

READY_TARGET_LEVEL = 4
READY_BASE_LEVEL = 3
READY_TARGET_WEIGHT = 2


RETRY_LATER_MISTAKES = 0.5
# 目標に届いていないスキルのうち、間違えの根拠（薄めた不正解）がこれ以上あるものは「時間をおいて確かめる」印を付ける
# （2026-12-08 ユーザー決定: 間違えた後は同じ日に何回正解してもレベル4になりにくいので、そのことを画面に出す。
#  レベル4の決まり（level_at）は変えない）。


def readiness(lv: Dict[str, int], week_skills: Iterable[str], state: Optional[dict] = None,
              now: Optional[float] = None) -> dict:
    """{"pct": 0〜100, "skills": [{"id", "level", "goal", "direct", "retry_later"}]（足りない順）}。知らないスキルは無視する。
    state・now を渡すと、目標に届いていないスキルで間違えの根拠が残るものに retry_later=True を付ける。"""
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
        return e.get("b", 0) * _decay(now - e["t"], FAIL_HALF_LIFE_DAYS) >= RETRY_LATER_MISTAKES

    return {"pct": pct, "skills": [{"id": s, "level": lv.get(s, 0), "goal": goal, "direct": d, "retry_later": later(s, goal)}
                                   for s, goal, _, d in short]}

# ---------------------------------------------------------------- URL に入れる形
# 状態はリンク（#st=…）に入れて受け渡す（フローが解き終わるたびに Teams で新しいリンクを送る）。
# 形（2026-12-04〜）: バイト列を base64url（英数字と - _ だけ）にしたもの。一見して中身が分からず、短い。
#   版 2 / 基準の時刻（UNIX 分）/ スキルごとに [番号, 正解×100, 不正解×100, 基準からの分, 安定度×10（日）]。数はすべて varint。
#   版 1（2026-12-04 の安定度より前）は安定度が無く、読むと S_INIT にする。
#   スキルの番号は skills.SKILL_CODES の位置（足すときは末尾へ。並べ替え・削除はしない）。
# 古い形（スキル.正解×100.不正解×100.時刻 をカンマでつなぐ。時刻は UNIX 分、2026-12-04 の昼までは UNIX 日）も読む。
#   古い形の時刻は 100万未満なら日とみなす（分なら約2900万）。
# ページ（app.js の newerSt）は、端末に覚えた状態とリンクの状態のうち最後の時刻が新しい方を使う。

OLD_DAY_LIMIT = 1_000_000   # これ未満の時刻は古いリンクの UNIX 日
PACK_VERSION = 2
_STRIDE = {1: 4, 2: 5}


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


PRUNE_EVIDENCE = 0.05   # 最後の更新の時点で、根拠（薄めた正解＋不正解）がこれ未満のスキルはリンクに入れない


def encode_state(state: dict) -> str:
    """長さの目安: 1スキル約11字（番号が128以上なら約12字）。スキルが300あっても全部に根拠があって約3600字
    （リンクの # 以降はサーバーへ送られないので、ブラウザ・Teams・PDF のリンクでは問題にならない長さ）。
    根拠が薄れきったスキルは入れない（レベルは 0 のままで変わらない）。"""
    import base64
    rows = []
    sk = state.get("skills") or {}
    now = max((e["t"] for e in sk.values()), default=0.0)
    for skill in list(S.SKILLS) + S.FACET_IDS:   # 並びを決める（同じ状態なら同じ文字列）
        e = sk.get(skill)
        if e and (e["a"] + e["b"]) * _decay(now - e["t"], FAIL_HALF_LIFE_DAYS) < PRUNE_EVIDENCE:
            continue
        if e and skill in S.SKILL_CODES:
            a, b = round(e["a"] * 100), round(e["b"] * 100)
            if a + b > 0:
                rows.append((S.SKILL_CODES.index(skill), a, b, int(e["t"] // 60), round(e.get("s", S_INIT) * 10)))
    if not rows:
        return ""
    base = min(r[3] for r in rows)
    data = _varint(PACK_VERSION) + _varint(base)
    for code, a, b, t, s in rows:
        data += _varint(code) + _varint(a) + _varint(b) + _varint(t - base) + _varint(s)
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
    k = _STRIDE.get(v[0] if v else -1)
    if len(v) < 2 or not k or (len(v) - 2) % k:
        return {}
    raw = {}
    for i in range(2, len(v), k):
        code, a, b, dt = v[i:i + 4]
        if code < len(S.SKILL_CODES):
            raw[S.SKILL_CODES[code]] = {"a": a / 100, "b": b / 100, "t": (v[1] + dt) * 60.0,
                                        "s": v[i + 4] / 10 if k == 5 else S_INIT}
    return raw


def decode_state(text: str) -> dict:
    """encode_state の逆（古い形も読む）。形の合わない部分は捨てる。"""
    text = (text or "")[:40000].strip()   # 約3000スキル分
    raw = _decode_old(text) if ("." in text or "," in text) else _decode_packed(text)
    return clean_state({"skills": raw})
