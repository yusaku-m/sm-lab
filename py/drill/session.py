"""一問一答の1回分（間違えたら前提のスキルへ下りて確かめる）。

流れ:
- 確かめたいスキル（targets。教員側が学生×週ごとに選ぶ）を順に出す。
- 間違えたら、そのスキルの前提のうち、この回でまだ確かめていないものを先に出し（深さ優先で下りる）、
  そのあとで同じスキルを数値を変えてもう一度出す（1スキルにつき再挑戦は1回まで）。
- 合っていたスキルは「この回で確かめた」とし、前提として二度は出さない。
- `max_items` 問で終える。
- 教員側が推定した今のレベル（`levels`。0〜4、URL の `lv=`）が `STRONG` 以上の前提には下りない（確実なので）。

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


@dataclass
class Session:
    targets: List[str]
    seed: int = 0
    max_items: int = MAX_ITEMS
    levels: dict = field(default_factory=dict)
    queue: List[_Pending] = field(default_factory=list)
    records: List[dict] = field(default_factory=list)
    passed: set = field(default_factory=set)
    failed: set = field(default_factory=set)
    current: Optional[Drill] = None
    _current_meta: Optional[_Pending] = None
    _counter: int = 0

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
            if p.skill in self.passed:
                continue
            classes = drills_for(p.skill)
            if not classes:
                continue
            self._counter += 1
            cls = classes[self._rng.randrange(len(classes))]
            self.current = cls(seed=self.seed * 1000 + self._counter)
            self._current_meta = p
            item = self.current.public()
            item.update({"index": len(self.records) + 1, "skill_name": S.name(p.skill), "seed": self.current.seed,
                         "retry": p.retry, "via": S.name(p.via) if p.via else ""})
            return item
        self.current = None
        return None

    def answer(self, response) -> dict:
        """答え合わせして次の出題を決める。"""
        if self.current is None:
            raise RuntimeError("出題中の問題がない")
        d, p = self.current, self._current_meta
        r = d.check(response)
        self.records.append({"skill": d.skill, "drill": d.id, "seed": d.seed,
                             "ok": r.score, "err": r.err, "retry": p.retry})
        if r.score >= 1:
            self.passed.add(d.skill)
        else:
            self.failed.add(d.skill)
            down = [_Pending(pre, via=d.skill) for pre in S.prerequisites(d.skill)
                    if pre not in self.passed and pre not in self.failed
                    and self.levels.get(pre, 0) < STRONG]
            again = [] if p.retry else [_Pending(d.skill, retry=True)]
            self.queue = down + again + self.queue
        nxt = self.next_item()
        out = {"ok": r.score >= 1, "err": r.err, "correct": r.correct, "correct_key": r.correct_key,
               "explanation": r.explanation, "next": nxt}
        if nxt is None:
            out["summary"] = self.summary()
        return out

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
