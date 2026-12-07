"""一問一答の1回分（間違えたら前提のスキルへ下りて確かめる）。

流れ:
- 確かめたいスキル（targets。教員側が学生×週ごとに選ぶ）を順に出す。
- 間違えたら、そのスキルの前提のうち、この回でまだ確かめていないものを先に出し（深さ優先で下りる）、
  そのあとで同じスキルを数値を変えてもう一度出す（1スキルにつき再挑戦は1回まで）。
- 合っていたスキルは「この回で確かめた」とし、前提として二度は出さない。
- `max_items` 問で終える。
- 教員側が推定した今のレベル（`levels`。0〜4、URL の `lv=`）が `STRONG` 以上の前提には下りない（確実なので）。
- 形・次数で分けた問題（`Drill.VARIANTS`。2026-12-05 ユーザー指示）は、使う下のスキル（円・長方形・三角形の面積、
  1・2・3次関数など）のレベルが低い種類を選んで出す（この回で間違えたものは 0、合っていたものは 4 とみる）。
  間違えたら、その問題で使った形・次数のスキルへだけ下り（`skills.prerequisites_for`）、再挑戦は同じ種類で出す。
  種類は seed を変えて探す（seed だけで同じ問題を作り直せるので、記録・報告に種類を足さなくてよい）。
- 週の準備の目安（`estimate.readiness`）のスキルの目標（`goals`: スキル → 目標のレベル。週で使うスキル 4・土台 3）を渡すと、
  前提へ下りるのは goals にあり、今のレベルが目標に届いていないスキルだけ（目標に届いたスキルは解いても目安が上がらないため。
  2026-12-07 ユーザー指示「100% に近づく可能性のある問題のみ」）。形の項目は親のスキルの目標で見る。
  形・次数の種類も、目標に届いていない項目を使う種類だけから選ぶ（届いた形を解いても目安が上がらないため）。
- 同じレベルの種類どうしは、項目の根拠（`evidence`: 薄めた正解＋不正解の量。`estimate.evidence`）の少ない方から出す。

記録（`records`）は公開ページから Power Automate へ送るもので、ここに氏名・学籍番号は入らない。
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import List, Optional

from . import skills as S
from .bank import drills_for
from .core import Drill

MAX_ITEMS = 10
LEVEL_MAX = 4      # 0: まだ根拠なし 1: 苦手 2: やや苦手 3: だいたいできる 4: できる
STRONG = 4


@dataclass
class _Pending:
    skill: str
    retry: bool = False      # 間違えた後の再挑戦
    via: str = ""            # どのスキルを間違えて下りてきたか
    variant: str = ""        # 再挑戦のとき、間違えた問題の種類
    prefer: tuple = ()       # 下りてきたとき、上の問題で使った形の項目（"area/circle"）。その形の問題を出す
    cls: Optional[type] = None   # 再挑戦のとき、間違えた問題のクラス


@dataclass
class Session:
    targets: List[str]
    seed: int = 0
    max_items: int = MAX_ITEMS
    levels: dict = field(default_factory=dict)
    goals: Optional[dict] = None   # 週の準備の目安の目標（スキル → レベル）。None なら STRONG 以上の前提に下りないだけ
    evidence: dict = field(default_factory=dict)   # スキル・項目 → 根拠の量（同じレベルの種類の並べ方）
    queue: List[_Pending] = field(default_factory=list)
    records: List[dict] = field(default_factory=list)
    passed: set = field(default_factory=set)
    failed: set = field(default_factory=set)
    current: Optional[Drill] = None
    _current_meta: Optional[_Pending] = None
    _counter: int = 0
    _offered: set = field(default_factory=set)   # 続けて出すために足した形の項目（同じ形を何度も足さない）

    def __post_init__(self):
        unknown = [t for t in self.targets if t not in S.SKILLS]
        if unknown:
            raise ValueError(f"未定義のスキル: {unknown}")
        self.queue = [_Pending(t) for t in self.targets]
        self._rng = random.Random(self.seed)

    # ------------------------------------------------------------
    def next_item(self) -> Optional[dict]:
        """次の出題（公開ページへ渡す形）。終わりなら None。"""
        if len(self.records) >= self.max_items:
            self.current = None
            return None
        while self.queue:
            p = self.queue.pop(0)
            if p.skill in self.passed and all(f in self.passed for f in p.prefer):
                continue
            classes = drills_for(p.skill)
            if not classes:
                continue
            self._counter += 1
            if p.retry:
                cls, variant = p.cls, p.variant
            else:
                cls, variant = self._choose(classes, p.prefer, p.skill)
            self.current = self._make(cls, variant)
            self._current_meta = p
            item = self.current.public()
            item.update({"index": len(self.records) + 1, "skill_name": S.name(p.skill), "seed": self.current.seed,
                         "retry": p.retry, "via": S.name(p.via) if p.via else ""})
            return item
        self.current = None
        return None

    def _level(self, skill: str) -> int:
        if skill in self.failed:
            return 0
        if skill in self.passed:
            return LEVEL_MAX
        return self.levels.get(skill, 0)

    def _evidence(self, key: str) -> float:
        return self.evidence.get(key, 0.0) + (1.0 if key in self.passed or key in self.failed else 0.0)

    def _choose(self, classes, prefer=(), skill: str = ""):
        """問題のクラスと種類。下りてきたときは上の問題で使った形の種類、それ以外は使う形・次数のレベルが一番低い種類
        （同じレベルなら根拠の少ない種類、それも同じなら乱数で）。週の目標（goals）があれば、目標に届いていない項目を
        使う種類だけから選ぶ（無ければ全部から）。種類の無いクラスは種類 ""。"""
        cands = [(c, v) for c in classes for v in (sorted(c.VARIANTS) or [""])]
        if prefer:
            hit = [(c, v) for c, v in cands if v and set(c.VARIANTS[v]) & set(prefer)]
            cands = hit or cands

        def uses(cv):
            c, v = cv
            return c.VARIANTS[v] if v else []
        if self.goals is not None and skill:
            goal = self.goals.get(skill, STRONG)
            short = [cv for cv in cands if any(self._level(s) < goal for s in uses(cv))]
            cands = short or cands
        score = [(min((self._level(s) for s in uses(cv)), default=LEVEL_MAX),
                  round(min((self._evidence(s) for s in uses(cv)), default=0.0), 6)) for cv in cands]
        low = min(score)
        pool = [cv for cv, x in zip(cands, score) if x == low]
        return pool[self._rng.randrange(len(pool))]

    def _make(self, cls, variant: str) -> Drill:
        base = self.seed * 1000 + self._counter
        d = cls(seed=base)
        k = 1
        while variant and d.variant != variant and k < 60:   # 種類は seed で決まるので、望みの種類になる seed を探す
            d = cls(seed=base + 1_000_000 * k)
            k += 1
        return d

    def answer(self, response) -> dict:
        """答え合わせして次の出題を決める。"""
        if self.current is None:
            raise RuntimeError("出題中の問題がない")
        d, p = self.current, self._current_meta
        r = d.check(response)
        self.records.append({"skill": d.skill, "drill": d.id, "seed": d.seed,
                             "ok": r.score, "err": r.err, "retry": p.retry, "uses": list(d.uses)})
        facets = [u for u in d.uses if u.startswith(d.skill + "/")]   # この問題の形の項目
        if r.score >= 1:
            self.passed.add(d.skill)
            self.passed.update(facets)
            self._queue_next_facet(d.skill)
        else:
            self.failed.add(d.skill)
            self.failed.update(facets)
            down = []
            for pre in S.prerequisites_for(d.skill, d.uses):
                prefer = tuple(u for u in d.uses if u.startswith(pre + "/"))
                keys = prefer or (pre,)            # 形の項目があればその形で確かめたか・レベルを見る
                done = pre in self.passed and all(f in self.passed for f in prefer)
                tried = any(k in self.failed for k in keys)
                if self.goals is not None and pre not in self.goals:
                    continue                       # 週の目安に入らない（解いても目安が上がらない）
                goal = self.goals.get(pre, STRONG) if self.goals is not None else STRONG
                strong = all(self.levels.get(k, 0) >= goal for k in keys)
                if not done and not tried and not strong:
                    down.append(_Pending(pre, via=d.skill, prefer=prefer))
            again = [] if p.retry else [_Pending(d.skill, retry=True, variant=d.variant, cls=type(d))]
            self.queue = down + again + self.queue
        nxt = self.next_item()
        out = {"ok": r.score >= 1, "err": r.err, "correct": r.correct, "correct_key": r.correct_key,
               "explanation": r.explanation, "next": nxt}
        if nxt is None:
            out["summary"] = self.summary()
        return out

    def _queue_next_facet(self, skill: str) -> None:
        """週の目安の回で形の項目を持つスキルに正解したら、目標に届いていない、この回でまだ出していない形を後ろに足す
        （2026-12-07: レベルは解いた形の最小なので、1回に1つの形しか出さないと、新しい形がレベル3で全体を下げ続け、
        後期10週の目安が 97% から進まなかった）。"""
        if self.goals is None or skill not in S.FACETS or skill not in self.goals:
            return
        if any(q.skill == skill and not q.retry for q in self.queue):
            return
        goal = self.goals[skill]
        rest = [f"{skill}/{f}" for f in S.FACETS[skill]]
        rest = [f for f in rest if f not in self.passed and f not in self.failed and f not in self._offered
                and self.levels.get(f, 0) < goal]
        if rest:
            rest.sort(key=lambda f: (self.levels.get(f, 0), self._evidence(f), f))
            self._offered.add(rest[0])
            self.queue.append(_Pending(skill, prefer=(rest[0],)))

    def summary(self) -> List[dict]:
        """スキルごとの結果（出た順）。"""
        seen: List[str] = []
        for rec in self.records:
            if rec["skill"] not in seen:
                seen.append(rec["skill"])
        out = []
        for s in seen:
            recs = [r for r in self.records if r["skill"] == s]
            out.append({"skill": s, "name": S.name(s), "n": len(recs),
                        "ok": sum(1 for r in recs if r["ok"] >= 1),
                        "last_ok": recs[-1]["ok"] >= 1})
        return out
