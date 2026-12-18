"""Pyodide Worker から呼ぶトラスの計算ブリッジ（compute_truss(json) -> json）。

計算・節点法の式は Grading の packages/quiz/TrussFrame.py（py/quiz_web/ に無改造コピー）。
ここは画面に出す形（数値の書き方・表・ひずみエネルギーと変位の式）に整えるだけ。

単位: 座標 mm、力 N（画面は kN）、A mm²、E MPa（画面は GPa）、応力 MPa、U N·mm、変位 mm。
"""

import json
import math

import numpy as np

from quiz_web.TrussFrame import TrussFrame, member_tex, state_word


def _g(v, sig=4):
    """有効数字 sig 桁の数値（指数表記にしない。-0 は 0）。"""
    v = float(v)
    if abs(v) < 1e-12:
        return "0"
    e = int(math.floor(math.log10(abs(v))))
    d = max(0, sig - 1 - e)
    s = f"{round(v, d):.{d}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _kn(v):
    return f"{_g(v / 1e3)} kN"


def _sci(v):
    """大きい数を a×10^n の TeX に。"""
    v = float(v)
    if abs(v) < 1e-12:
        return "0"
    e = int(math.floor(math.log10(abs(v))))
    if -3 <= e <= 5:
        return _g(v)
    return f"{_g(v / 10 ** e)}\\times10^{{{e}}}"


def compute_truss(config_json):
    try:
        return json.dumps({"ok": True, "result": _compute(json.loads(config_json))}, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001  画面には短い日本語だけ出す
        return json.dumps({"ok": False, "message": f"{type(e).__name__}: {e}"}, ensure_ascii=False)


def _compute(cfg):
    nodes = [tuple(map(float, p)) for p in cfg["nodes"]]
    members = [tuple(map(int, m)) for m in cfg["members"]]
    supports = {int(i): tuple(bool(v) for v in f) for i, f in cfg.get("supports", {}).items()}
    loads = {int(i): np.array(f, dtype=float) for i, f in cfg.get("loads", {}).items()}
    names = cfg.get("names")
    sym = cfg.get("sym", "N")
    A = float(cfg.get("A", 100.0))
    E = float(cfg.get("E", 206e3))
    strength = float(cfg.get("strength", 400.0))
    sf = float(cfg.get("sf", 3.0))

    def S(text):
        """軸力の記号を T から sym に（TrussFrame は T_{AB} で書く）。"""
        if sym == "T":
            return text
        return text.replace("T_{\\mathrm{", f"{sym}_{{\\mathrm{{").replace("T_i", f"{sym}_i")

    # 荷重が2つ以上なら P_1, P_2 …（節点の名前の順）
    load_names = None
    if len(loads) > 1:
        tmp = names or [str(i) for i in range(len(nodes))]
        order = sorted(loads, key=lambda i: tmp[i])
        load_names = {i: f"P_{{{n + 1}}}" for n, i in enumerate(order)}
    tf = TrussFrame(nodes, members, supports, loads, names=names, load_names=load_names)
    m, r, j = len(tf.members), len(tf.reaction_dofs()), tf.n_nodes
    out = {
        "names": tf.names,
        "members": [list(x) for x in tf.members],
        "member_names": [tf.member_name(k) for k in range(m)],
        "lengths": [tf.length(k) for k in range(m)],
        "count": {"m": m, "r": r, "j": j},
    }
    if j == 0 or m == 0:
        out["status"] = "empty"
        return out
    status = tf.status()
    out["status"] = status
    if status != "determinate":
        return out

    T, R = tf.forces, tf.reactions
    out["forces"] = [float(t) for t in T]
    out["force_tex"] = [S(member_tex(tf.member_name(k))) for k in range(m)]
    out["states"] = [state_word(t).split("（")[0] for t in T]
    out["reactions"] = [{"node": i, "dir": d, "tex": tf.reaction_tex(i, d), "value": float(v)}
                        for (i, d), v in zip(tf.reaction_dofs(), R)]

    # --- 節点法の手順
    seq = tf.joint_sequence()
    if seq is None:
        out["steps"] = None
    else:
        steps = [{"node": None, "lines": [S(
            "軸力は引張を正とし，節点を部材の向きに引く向きに描く。右向き・上向きを正として，"
            "未知の軸力が2つ以下の節点から順に力のつり合いを立てる。")]}]
        for node, lines in tf.joint_method_paragraphs(_kn):
            steps.append({"node": node, "lines": [S(x) for x in lines]})
        out["steps"] = steps
    out["load_tex"] = {str(i): {"name": tf.load_names.get(i, "P"), "value": float(np.linalg.norm(f))}
                       for i, f in tf.loads.items()}

    # --- 応力・強度
    sig = T / A
    allow = strength / sf
    out["stress"] = [float(s) for s in sig]
    out["allow"] = allow
    tmax = float(np.max(np.abs(T))) if m else 0.0
    out["strength"] = {
        "allow": allow,
        "need_A": tmax / allow if allow > 0 else None,
        "member_sf": [strength / abs(s) if abs(s) > 1e-12 else None for s in sig],
        "ok": bool(np.all(np.abs(sig) <= allow + 1e-9)),
    }

    # --- ひずみエネルギー
    L = tf.lengths()
    terms = [(k, float(T[k]), float(L[k])) for k in range(m) if abs(T[k]) > 1e-9]
    Ssum = float(sum(t * t * l for _, t, l in terms))
    U = Ssum / (2 * A * E)
    out["energy"] = {
        "U": U,
        "terms": [{"k": k, "TL": t * t * l, "U": t * t * l / (2 * A * E)} for k, t, l in terms],
        "sum_tex": _sci(Ssum),
    }

    # --- 変位（単位荷重法）。自由な向きごとに単位荷重の軸力 t も返す（画面で式を書く）
    disp = []
    for i in range(j):
        fix = tf.supports.get(i, (False, False))
        item = {"node": i}
        for d, key in ((0, "x"), (1, "y")):
            if fix[d]:
                item[key] = 0.0
                item["t" + key] = None
                continue
            t = tf.unit_forces(i, (1.0, 0.0) if d == 0 else (0.0, 1.0))
            item[key] = float(np.sum(T * t * L) / (A * E))
            item["t" + key] = [float(v) for v in t]
        disp.append(item)
    out["disp"] = disp
    return out
