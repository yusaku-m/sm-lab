# 一問一答のページ（drill/app.js）から Worker 経由で呼ばれる入口。
# 問題・回の流れは py/drill/（Grading の packages/drill/ の写し。直接直さない）。
import json

from drill import Session
from drill import skills as _skills

_session = None


def start(params_json):
    global _session
    p = json.loads(params_json)
    try:
        _session = Session(targets=p["targets"], seed=int(p["seed"]), max_items=int(p.get("max", 10)),
                           levels={k: int(v) for k, v in (p.get("levels") or {}).items()})
        return json.dumps({"ok": True, "item": _session.next_item()}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "message": str(e)}, ensure_ascii=False)


def answer(response_json):
    try:
        out = _session.answer(json.loads(response_json))
        out["records"] = _session.records
        return json.dumps({"ok": True, "result": out}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "message": str(e)}, ensure_ascii=False)


def skill_list():
    return json.dumps([{"id": k, "name": v["name"]} for k, v in _skills.SKILLS.items()], ensure_ascii=False)
