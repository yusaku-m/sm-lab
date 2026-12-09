# 一問一答のページ（drill/app.js）から Worker 経由で呼ばれる入口。
# 問題・回の流れ・実力の推定は py/drill/（Grading の packages/drill/ の写し。直接直さない）。
import json

from drill import Session
from drill import estimate as _est
from drill import skills as _skills

_session = None
_base = _est.empty_state()   # この回を始める前の状態（リンクの st／前の回の結果）
_now = 0.0


def _levels_of(state, now):
    return _est.levels(state, now)


def set_state(arg_json):
    """リンクの st（状態）を読んで持つ。今のレベルとおすすめのスキルを返す。"""
    global _base, _now
    p = json.loads(arg_json)
    _now = float(p["now"])
    _base = _est.decode_state(p.get("st") or "")
    lv = _levels_of(_base, _now)
    return json.dumps({"ok": True, "levels": lv, "targets": _est.choose_targets(lv)}, ensure_ascii=False)


def start(params_json):
    global _session, _now
    p = json.loads(params_json)
    try:
        _now = float(p.get("now", _now))
        _session = Session(targets=p["targets"], seed=int(p["seed"]), max_items=int(p.get("max", 10)),
                           levels={k: int(v) for k, v in (p.get("levels") or {}).items()},
                           goals=({k: int(v) for k, v in p["goals"].items()} if p.get("goals") else None),
                           evidence=_est.evidence(_base, _now))
        return json.dumps({"ok": True, "item": _session.next_item()}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "message": str(e)}, ensure_ascii=False)


def answer(response_json):
    try:
        out = _session.answer(json.loads(response_json))
        out["records"] = _session.records
        # ここまでの回答を足した状態（途中で閉じても送れるように毎回作る）
        out["st"] = _est.encode_state(_est.apply_items(_base, _session.records, _now))
        return json.dumps({"ok": True, "result": out}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "message": str(e)}, ensure_ascii=False)


def finish_session(arg_json):
    """回を終えた状態を次の回の起点にする。新しいレベルとおすすめを返す。"""
    global _base, _now
    p = json.loads(arg_json)
    _base = _est.decode_state(p["st"])
    _now = float(p["now"])
    lv = _levels_of(_base, _now)
    return json.dumps({"ok": True, "levels": lv, "targets": _est.choose_targets(lv)}, ensure_ascii=False)


def skill_list():
    return json.dumps([{"id": k, "name": v["name"]} for k, v in _skills.SKILLS.items()], ensure_ascii=False)


def readiness(arg_json):
    """週の準備の目安（estimate.readiness）。st はページが持つ最新の状態、skills はその週で使うスキル。"""
    try:
        p = json.loads(arg_json)
        state = _est.decode_state(p.get("st") or "")
        lv = _levels_of(state, float(p["now"]))
        for k, v in (p.get("levels") or {}).items():   # 練習モードで URL の lv を渡されたとき
            if k in _skills.SKILLS and isinstance(v, int):
                lv.setdefault(k, v)
        r = _est.readiness(lv, p.get("skills") or [], state, float(p["now"]))   # 間違えの残るスキルに retry_later
        for row in r["skills"]:
            row["name"] = _skills.name(row["id"])
        return json.dumps({"ok": True, "levels": lv, **r}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "message": str(e)}, ensure_ascii=False)


def readiness_weeks(arg_json):
    """関連図のページ（map.js）の週の選択に出す準備の目安（readiness と同じ計算）。
    groups: [{"key", "skills"}]（週ごと・科目のすべての週）。st が無ければ levels（URL の lv）だけで数える。"""
    try:
        p = json.loads(arg_json)
        now = float(p["now"])
        state = _est.decode_state(p.get("st") or "")
        lv = _levels_of(state, now)
        for k, v in (p.get("levels") or {}).items():
            if k in _skills.SKILLS and isinstance(v, int):
                lv.setdefault(k, v)
        pcts = {g["key"]: _est.readiness(lv, g.get("skills") or [])["pct"] for g in p.get("groups") or []}
        return json.dumps({"ok": True, "levels": lv, "pcts": pcts}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "message": str(e)}, ensure_ascii=False)
