"""名前付き節点の平面トラス（2026-12-18。材料力学Ⅱ 後期11週の演習・小テスト、R9 の材料力学Ⅰ 前期11週、sm-lab のトラス編集で使う想定）。

節点は A・B・C… の名前で呼び、部材は両端の名前（AB）、軸力は $T_{\\mathrm{AB}}$ のように書く。
節点の名前は座標の読み順（左から右、同じ x なら上から下）で自動で付ける（`auto_names`）。

- 単位: 座標・長さ mm、力 N、断面積 mm²、縦弾性係数 MPa（N/mm²）→ 変位 mm、ひずみエネルギー N·mm。
- 座標は数学の向き（x 右・y 上が正）。図（SVG）に描くときだけ y を反転する。
- 軸力は引張を正。節点 i に働く部材 k の軸力は、i から部材の向こうの端へ向く（節点を引く）向き。
- 支点 `supports` = {節点: (x を拘束, y を拘束)}。ピン=(True, True)、水平な床のローラー=(False, True)。
- 静定かどうかは、つり合いの係数行列の大きさと階数で決める（`status`）。不静定・不安定のときは軸力を求めない。
- 変位は単位荷重法（カスティリアーノの定理で荷重 P・仮想荷重 Q の偏微分を取るのと同じ）で求める:
  $\\delta=\\sum T_i t_i L_i/(AE)$（$t_i$ はその点・その向きの単位荷重による軸力）。

既存の `Truss.py`（R8 の材料力学Ⅰ 前期11週）は変えない。節点の分力の図はその描画（`Truss.joint_force_figure`・
`joint_component_figure`）を、`joint_forces` を持つこのクラスに当てはめて使う（`joint_explanation_figures`）。
"""
from fractions import Fraction

import numpy as np

from .Figure import Figure

#: 自動で付ける節点の名前（I・O は数字と紛らわしいので使わない）
NAMES = "ABCDEFGHJKLMNPQRSTUVWXYZ"

#: 角度で書いてよい（三角関数の値を覚えている）角
NICE_ANGLES = (30, 45, 60)


def auto_names(nodes):
    """座標の読み順（x の小さい順、同じ x なら y の大きい＝上の順）に A, B, C… を付けた名前のリスト。"""
    order = sorted(range(len(nodes)), key=lambda i: (round(nodes[i][0], 6), -round(nodes[i][1], 6)))
    names = [None] * len(nodes)
    for k, i in enumerate(order):
        names[i] = NAMES[k]
    return names


class TrussFrame:
    """平面トラス。nodes=[(x, y) mm]、members=[(i, j)]、supports={i: (bool, bool)}、loads={i: (Fx, Fy) N}。"""

    def __init__(self, nodes, members, supports, loads, names=None, load_names=None):
        self.nodes = np.array(nodes, dtype=float)
        self.names = list(names) if names is not None else auto_names(self.nodes)
        # 部材は名前の順（AB であって BA でない）に端をそろえる
        self.members = [tuple(sorted(m, key=lambda i: self.names[i])) for m in members]
        self.supports = {int(i): (bool(f[0]), bool(f[1])) for i, f in supports.items()}
        self.loads = {int(i): np.array(f, dtype=float) for i, f in loads.items()}
        #: 図・解説での荷重の名前 {節点: "P"}
        self.load_names = dict(load_names) if load_names else {i: "P" for i in self.loads}
        self._solution = None

    # ------------------------------------------------------------------ 形
    @property
    def n_nodes(self):
        return len(self.nodes)

    def index(self, name):
        return self.names.index(name)

    def member_name(self, k):
        i, j = self.members[k]
        return self.names[i] + self.names[j]

    def member_index(self, name):
        """部材の名前（"AB" でも "BA" でも）→ 番号。"""
        s = set(name)
        for k in range(len(self.members)):
            if set(self.member_name(k)) == s:
                return k
        raise KeyError(name)

    def vector(self, k, frm=None):
        """部材 k の端 frm（既定は名前の先の端）から反対の端へのベクトル [mm]。"""
        i, j = self.members[k]
        if frm is None or frm == i:
            return self.nodes[j] - self.nodes[i]
        return self.nodes[i] - self.nodes[j]

    def length(self, k):
        return float(np.linalg.norm(self.vector(k)))

    def lengths(self):
        return np.array([self.length(k) for k in range(len(self.members))])

    def members_at(self, node):
        return [k for k, m in enumerate(self.members) if node in m]

    def other_end(self, k, node):
        i, j = self.members[k]
        return j if i == node else i

    def reaction_dofs(self):
        """反力の自由度 [(節点, 0=x / 1=y)]。"""
        out = []
        for i in sorted(self.supports):
            for d in (0, 1):
                if self.supports[i][d]:
                    out.append((i, d))
        return out

    # ------------------------------------------------------------------ つり合い
    def equilibrium_matrix(self):
        """つり合いの係数行列 C（2n 行 × (部材数＋反力数) 列）。C·[T; R] + F = 0。"""
        n, m = self.n_nodes, len(self.members)
        rdofs = self.reaction_dofs()
        C = np.zeros((2 * n, m + len(rdofs)))
        for k, (i, j) in enumerate(self.members):
            u = self.vector(k) / self.length(k)
            C[2 * i:2 * i + 2, k] += u     # 節点 i は j の向きに引かれる
            C[2 * j:2 * j + 2, k] -= u
        for c, (i, d) in enumerate(rdofs):
            C[2 * i + d, m + c] = 1.0
        return C

    def status(self):
        """"determinate"（静定）・"indeterminate"（不静定）・"unstable"（不安定）。"""
        C = self.equilibrium_matrix()
        rank = np.linalg.matrix_rank(C)
        if rank < C.shape[0]:
            return "unstable"
        if C.shape[1] > rank:
            return "indeterminate"
        return "determinate"

    def _load_vector(self, loads):
        F = np.zeros(2 * self.n_nodes)
        for i, f in loads.items():
            F[2 * i:2 * i + 2] += f
        return F

    def solve(self, loads=None):
        """荷重 loads（既定は self.loads）に対する (軸力[N] の配列, 反力[N] の配列)。静定のときだけ。"""
        if self.status() != "determinate":
            raise ValueError(f"静定でないトラス（{self.status()}）の軸力はつり合いだけでは決まらない")
        C = self.equilibrium_matrix()
        x = np.linalg.solve(C, -self._load_vector(self.loads if loads is None else loads))
        x[np.abs(x) < 1e-9 * max(1.0, np.abs(x).max())] = 0.0
        m = len(self.members)
        return x[:m], x[m:]

    def _solved(self):
        if self._solution is None:
            self._solution = self.solve()
        return self._solution

    @property
    def forces(self):
        """軸力 [N]（引張を正、部材の順）。"""
        return self._solved()[0]

    @property
    def reactions(self):
        """反力 [N]（`reaction_dofs` の順。右・上を正）。"""
        return self._solved()[1]

    def force(self, name):
        return float(self.forces[self.member_index(name)])

    def unit_forces(self, node, direction):
        """節点 node に向き direction（単位ベクトルに直す）の単位荷重 1 N を加えたときの軸力。"""
        d = np.array(direction, dtype=float)
        d /= np.linalg.norm(d)
        return self.solve({node: d})[0]

    # ------------------------------------------------------------------ 応力・エネルギー・変位
    def stresses(self, A):
        return self.forces / A

    def energy(self, A, E):
        """ひずみエネルギー U = Σ T²L/(2AE) [N·mm]。"""
        return float(np.sum(self.forces ** 2 * self.lengths()) / (2 * A * E))

    def displacement(self, node, direction, A, E):
        """節点 node の向き direction の変位 [mm]（単位荷重法）。"""
        t = self.unit_forces(node, direction)
        return float(np.sum(self.forces * t * self.lengths()) / (A * E))

    def nodal_displacements(self, A, E):
        """全節点の変位 [(dx, dy)] mm（拘束された向きは 0）。"""
        out = np.zeros((self.n_nodes, 2))
        for i in range(self.n_nodes):
            fix = self.supports.get(i, (False, False))
            for d in (0, 1):
                if not fix[d]:
                    out[i, d] = self.displacement(i, (1.0, 0.0) if d == 0 else (0.0, 1.0), A, E)
        return out

    # ------------------------------------------------------------------ 節点法の手順
    def joint_sequence(self):
        """節点法で解く順 [("reactions", None) | ("joint", 節点, [その節点で求める部材])]。

        未知の軸力が2つ以下で、反力が未知でない節点から順に解く。どこからも進めないときは、
        反力が3つなら全体のつり合いで反力を先に求めてから続ける。それでも進めなければ None。
        """
        known = set()
        reactions_known = False
        done = set()
        steps = []
        while len(known) < len(self.members):
            progress = False
            for i in range(self.n_nodes):
                if i in done:
                    continue
                if i in self.supports and not reactions_known:
                    continue
                unknown = [k for k in self.members_at(i) if k not in known]
                if 1 <= len(unknown) <= 2 and self._joint_solvable(i, unknown):
                    steps.append(("joint", i, unknown))
                    known.update(unknown)
                    done.add(i)
                    progress = True
                    break
            if progress:
                continue
            if not reactions_known and len(self.reaction_dofs()) == 3:
                steps.append(("reactions", None))
                reactions_known = True
                continue
            return None
        return steps

    def _joint_solvable(self, i, unknown):
        """節点 i の2つの式で unknown の軸力が決まるか（向きが平行な2部材は決まらない）。"""
        M = np.array([self.vector(k, frm=i) / self.length(k) for k in unknown]).T
        return np.linalg.matrix_rank(M) == len(unknown)

    def joint_forces(self, joint):
        """節点 joint に働く力 [(名前の TeX, (dx, dy) 単位ベクトル, 水平となす角[度])]（`Truss.joint_force_figure` 用）。

        部材の軸力は引張の向き（節点から部材の向こうの端へ）、荷重は実際の向き。名前が "P" の力は荷重として描かれる。
        """
        out = []
        for k in self.members_at(joint):
            v = self.vector(k, frm=joint)
            u = v / np.linalg.norm(v)
            out.append((member_tex(self.member_name(k)), (float(u[0]), float(u[1])), _acute_deg(v)))
        if joint in self.loads:
            f = self.loads[joint]
            u = f / np.linalg.norm(f)
            out.append(("P", (float(u[0]), float(u[1])), _acute_deg(f)))
        return out

    def joint_explanation_figures(self, joint, name=None):
        """節点 joint の軸力・水平方向の分力・鉛直方向の分力の3枚（`Truss` と同じ描き方）。"""
        from . import Truss as _Truss   # matplotlib を使うので、図を描くときだけ読む（sm-lab は Truss.py を持たない）
        name = name or f"節点{self.names[joint]}"
        return [_Truss.Truss.joint_force_figure(self, joint, title=f"{name}の軸力"),
                _Truss.Truss.joint_component_figure(self, joint, "x", title=f"{name}の水平方向の分力"),
                _Truss.Truss.joint_component_figure(self, joint, "y", title=f"{name}の鉛直方向の分力")]

    @staticmethod
    def _label_size(*args, **kwargs):
        from . import Truss as _Truss
        return _Truss.Truss._label_size(*args, **kwargs)

    # ------------------------------------------------------------------ 節点法の式（TeX）
    def reaction_tex(self, j, d):
        """節点 j の d 方向（0: x, 1: y）の反力の記号。ピン支点は $R_{Ax}$・$R_{Ay}$、ローラーは $R_{A}$。"""
        both = tuple(bool(v) for v in self.supports[j]) == (True, True)
        return f"R_{{\\mathrm{{{self.names[j]}}}{'x' if d == 0 else 'y'}}}" if both else f"R_{{\\mathrm{{{self.names[j]}}}}}"

    def equation_tex(self, i, axis):
        """節点 i の axis（"x"/"y"）方向の力のつり合いの式 "$…=0$"（右向き・上向きを正）。項が無ければ None。"""
        terms = []
        for k in self.members_at(i):
            coef, sign = component_coef_tex(self.vector(k, frm=i), axis)
            if sign == 0:
                continue
            terms.append((sign, (f"{coef}\\," if coef else "") + member_tex(self.member_name(k))))
        if i in self.loads:
            # 斜めの荷重は分力の係数を付ける（鉛直・水平の荷重は係数なし）
            coef, sign = component_coef_tex(self.loads[i], axis)
            if sign != 0:
                terms.append((sign, (f"{coef}\\," if coef else "") + self.load_names.get(i, "P")))
        for j, d in self.reaction_dofs():
            if j == i and d == (0 if axis == "x" else 1):
                terms.append((1, self.reaction_tex(j, d)))
        if not terms:
            return None
        body = "".join(signed_term(s, b, n == 0) for n, (s, b) in enumerate(terms))
        return f"${body}=0$"

    def joint_method_paragraphs(self, force_text):
        """節点法の手順 [(節点 or None, [行])]。None の段落は反力を先に求める段落。

        force_text: 力[N] → 表示の文字列（単位つき。例 "12.5 kN"）。
        """
        out = []
        for step in self.joint_sequence():
            if step[0] == "reactions":
                parts = [f"${self.reaction_tex(j, d)}$ = {force_text(r)}"
                         for (j, d), r in zip(self.reaction_dofs(), self.reactions)]
                out.append((None, [
                    "未知の軸力が2つ以下の節点が無くなったので，トラス全体のつり合い（ピン支点まわりのモーメント，"
                    "水平・鉛直方向の力）から支点の反力を先に求める（右向き・上向きを正）: " + "，".join(parts)]))
                continue
            _, i, ks = step
            eqs = [e for e in (self.equation_tex(i, "x"), self.equation_tex(i, "y")) if e]
            res = "，".join(f"${member_tex(self.member_name(k))}$ = {force_text(self.forces[k])}（{state_word(self.forces[k])}）"
                           for k in ks)
            lines = [f"節点{self.names[i]}のつり合い（未知の軸力は"
                     + "・".join(f"${member_tex(self.member_name(k))}$" for k in ks) + "）:",
                     "水平方向 " + eqs[0] + ("，鉛直方向 " + eqs[1] if len(eqs) > 1 else ""),
                     "これを解いて " + res]
            out.append((i, lines))
        return out

    def angles_are_nice(self):
        """すべての斜めの部材・荷重の水平となす角が 30・45・60° か（分力の図の「cos 30°」が正しく読めるか）。"""
        vs = [self.vector(k) for k in range(len(self.members))] + list(self.loads.values())
        for v in vs:
            a = np.degrees(np.arctan2(abs(v[1]), abs(v[0])))
            if min(abs(a - b) for b in (0, 90) + NICE_ANGLES) > 1e-6:
                return False
        return True

    # ------------------------------------------------------------------ 図
    def figure(self, scale=None, max_size=(210.0, 120.0), dims=True, unit_label=None):
        """問題図: 部材（白抜きの帯）・ピン（白丸）・支点・荷重の矢印・節点の名前・寸法（mm の数値）。"""
        return self.drawing(scale=scale, max_size=max_size, dims=dims).fig

    def drawing(self, scale=None, max_size=(210.0, 120.0), dims=True, bottom=None):
        """問題図の描画（`.fig` が Figure、`.p(節点)` が図の座標）。角度・記号の寸法を書き足すときに使う。

        bottom: 下の余白[pt]（書き足す寸法の分。既定は寸法の有無で決める）。
        """
        return _TrussDrawing(self, scale=scale, max_size=max_size, dims=dims, bottom=bottom)


#: sm-lab のトラス編集ページ（ハッシュの書式は sm-lab/truss/app.js の buildHash・applyHash）
SM_LAB_URL = "https://yusaku-m.github.io/sm-lab/truss/index.html"
_SM_LAB_GRIDS = (500, 250, 200, 100, 50, 25, 10)


def _num(v):
    """URL 用の短い数値（整数なら小数点なし、ほかは有効数字8桁）。"""
    v = float(v)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.10g}"


def sm_lab_url(tf, A=None, E_mpa=None, strength=None, sf=None, sym="T", show=()):
    """このトラスを sm-lab のトラス編集ページで開く URL。

    show: 最初から出す項目（"steps"・"force"・"stress"・"strength"・"energy"・"disp"。既定は全部隠す）。
    sym: 軸力の記号（"N"・"T"・"P"）。E_mpa は MPa で渡す（URL は GPa）。
    """
    sup_key = {(True, True): "p", (False, True): "r", (True, False): "w"}
    coords = [c for p in tf.nodes for c in p]
    grid = next((g for g in _SM_LAB_GRIDS if all(abs(c / g - round(c / g)) < 1e-9 for c in coords)), 100)
    parts = [
        "n=" + ";".join(f"{_num(x)},{_num(y)}" for x, y in tf.nodes),
        "b=" + ";".join(f"{i}-{j}" for i, j in tf.members),
        "s=" + (";".join(f"{i}{sup_key[tuple(f)]}" for i, f in sorted(tf.supports.items()) if any(f)) or "-"),
        "l=" + (";".join(f"{i},{_num(np.linalg.norm(f) / 1e3)},{_num(np.degrees(np.arctan2(f[1], f[0])))}"
                         for i, f in sorted(tf.loads.items())) or "-"),
        f"g={grid}",
    ]
    for key, v in (("A", A), ("E", None if E_mpa is None else E_mpa / 1e3), ("S", strength), ("f", sf)):
        if v is not None:
            parts.append(f"{key}={_num(v)}")
    if sym != "N":
        parts.append(f"sym={sym}")
    if show:
        parts.append("v=" + ",".join(show))
    return SM_LAB_URL + "#" + "&".join(parts)


def signed_term(sign, body, first):
    """式の項を符号つきでつなぐ（先頭の正の項は + を付けない）。"""
    if sign > 0:
        return body if first else f"+{body}"
    return f"-{body}"


def state_word(t):
    """軸力 t の状態（引張・圧縮・0）。"""
    if abs(t) < 1e-9:
        return "軸力の生じない部材"
    return "引張" if t > 0 else "圧縮"


def member_tex(name):
    """部材 AB の軸力の記号 $T_{\\mathrm{AB}}$ の中身。"""
    return f"T_{{\\mathrm{{{name}}}}}"


def _acute_deg(v):
    """ベクトルと水平線のなす角（0〜90°、整数に丸める）。"""
    return int(round(np.degrees(np.arctan2(abs(v[1]), abs(v[0])))))


def component_coef_tex(v, axis):
    """ベクトル v（部材の向き）の axis 方向の成分の係数の TeX と符号 (+1/-1/0)。

    角が 30・45・60° なら $\\cos 30^\\circ$ の形、そうでなく長さの比が簡単な分数なら分数（$\\frac{3}{5}$）。
    係数が 1（部材がその向きに平行）なら ""。
    """
    v = np.asarray(v, dtype=float)
    L = float(np.linalg.norm(v))
    c = v[0] / L if axis == "x" else v[1] / L
    if abs(c) < 1e-9:
        return "", 0
    sign = 1 if c > 0 else -1
    c = abs(c)
    if abs(c - 1) < 1e-9:
        return "", sign
    exact = np.degrees(np.arctan2(abs(v[1]), abs(v[0])))
    a = _acute_deg(v)
    if a in NICE_ANGLES and abs(exact - a) < 1e-6:
        # 30・45・60° の部材は角度で書く（cos 60° を 1/2 と書くと、同じ部材の sin 60° と書き方がそろわない）
        trig = "\\cos" if axis == "x" else "\\sin"
        return f"{trig}{a}^\\circ", sign
    fr = Fraction(c).limit_denominator(60)
    if abs(float(fr) - c) < 1e-9:
        return f"\\frac{{{fr.numerator}}}{{{fr.denominator}}}", sign
    trig = "\\cos" if axis == "x" else "\\sin"
    return f"{trig}{a}^\\circ", sign


# ====================================================================== 図
_BAR_W = 4.0
_PIN_R = 2.4


class _TrussDrawing:
    def __init__(self, tf, scale=None, max_size=(210.0, 120.0), dims=True, bottom=None):
        self.tf = tf
        xy = tf.nodes
        W = max(xy[:, 0].max() - xy[:, 0].min(), 1.0)
        H = max(xy[:, 1].max() - xy[:, 1].min(), 1.0)
        self.s = scale if scale is not None else min(max_size[0] / W, max_size[1] / H)
        self.dims = dims
        # 余白: 左は壁・名前、下は寸法・支点、右は縦の寸法・荷重
        wall = any(self._is_wall(i) for i in tf.supports)
        self.left = 30.0 if wall else 22.0
        self.top = 22.0
        bottom_extra = bottom if bottom is not None else (42.0 if dims else 22.0)
        right_extra = 44.0 if dims else 26.0
        self.x0, self.y_top = xy[:, 0].min(), xy[:, 1].max()
        width = W * self.s + self.left + right_extra
        height = H * self.s + self.top + bottom_extra
        # 荷重の矢印が下・右へはみ出す分
        self.fig = Figure(size=(float(width), float(height)))
        self.draw()

    def p(self, i):
        x, y = self.tf.nodes[i]
        return np.array([self.left + (x - self.x0) * self.s, self.top + (self.y_top - y) * self.s])

    def _is_wall(self, i):
        """支点が壁（左端の鉛直な壁）か。左端の x にあり、同じ x に支点が2つ以上あるもの。"""
        x = self.tf.nodes[i, 0]
        same = [j for j in self.tf.supports if abs(self.tf.nodes[j, 0] - x) < 1e-6]
        return abs(x - self.tf.nodes[:, 0].min()) < 1e-6 and len(same) >= 2

    def draw(self):
        tf, fig = self.tf, self.fig
        # 壁
        walls = [i for i in tf.supports if self._is_wall(i)]
        if walls:
            ys = [self.p(i)[1] for i in walls]
            x = self.p(walls[0])[0] - _PIN_R
            y0, y1 = min(ys) - 12, max(ys) + 12
            fig.add(fig.line((x, y0), (x, y1), stroke="black", stroke_width=1.4))
            for y in np.arange(y0 + 2, y1 - 3, 6):
                fig.add(fig.line((float(x), float(y)), (float(x - 5), float(y + 5)), stroke="black", stroke_width=0.6))
        # 部材
        for (i, j) in tf.members:
            self._bar(self.p(i), self.p(j))
        # 床の支点（ピン・ローラー）
        for i, fix in tf.supports.items():
            if i in walls:
                continue
            c = self.p(i)
            if fix == (True, True):
                fig.draw_pin_support(rod_center=tuple(c), size=_PIN_R, delta=True, circle=False)
            else:
                fig.draw_roller_support(rod_center=tuple(c), size=_PIN_R)
        for i in range(tf.n_nodes):
            c = self.p(i)
            fig.add(fig.circle(tuple(map(float, c)), _PIN_R, fill="white", stroke="black", stroke_width=1.0))
        # 荷重（節点から外へ向かう矢印。下向きなら節点の下、右向きなら右）
        self.load_dirs = {}
        for i, f in tf.loads.items():
            d = np.array([f[0], -f[1]], dtype=float)
            d /= np.linalg.norm(d)
            self.load_dirs[i] = d
            start = self.p(i) + d * (_PIN_R + 0.6)
            end = start + d * 24
            _arrow(fig, start, end)
            mid = (start + end) / 2
            n = np.array([-d[1], d[0]])
            if n[0] < 0 or (abs(n[0]) < 1e-9 and n[1] < 0):
                n = -n
            fig.draw_equation(tf.load_names.get(i, "P"), tuple(map(float, mid + n * 6)), fontsize=9,
                              halign="left" if n[0] > 0.3 else "center", valign="center")
        # 節点の名前
        for i in range(tf.n_nodes):
            self._node_label(i, walls)
        if self.dims:
            self._dimensions()

    def _bar(self, p, q):
        u = (q - p) / np.linalg.norm(q - p)
        nv = np.array([-u[1], u[0]]) * _BAR_W / 2
        self.fig.add(self.fig.polygon([tuple(map(float, v)) for v in (p + nv, q + nv, q - nv, p - nv)],
                                      fill="white", stroke="black", stroke_width=1.0))

    def _node_label(self, i, walls):
        """節点の名前を、部材・荷重・支点のない向きに置く（8方向から、ふさがった向きと最も離れたもの）。"""
        tf = self.tf
        blocked = []
        for k in tf.members_at(i):
            v = tf.vector(k, frm=i)
            blocked.append(np.arctan2(-v[1], v[0]))       # SVG の角度（y 下向き）
        if i in self.load_dirs:
            d = self.load_dirs[i]
            a = np.arctan2(d[1], d[0])
            # 荷重の矢印と、その横の荷重の名前（下向きなら右、右向きなら下）の側をふさぐ
            blocked += [a, a - 0.6 if d[1] > 0.5 else a + 0.6]
        if i in walls:
            blocked += [np.pi, np.pi * 0.75, -np.pi * 0.75]
        elif i in tf.supports:
            blocked += [np.pi / 2, np.pi / 2 - 0.5, np.pi / 2 + 0.5]   # 下（SVG の +y）
        best, best_gap = None, -1
        for a in np.radians(np.arange(0, 360, 22.5)):
            gap = min((abs((a - b + np.pi) % (2 * np.pi) - np.pi) for b in blocked), default=np.pi)
            if gap > best_gap + 1e-9:
                best, best_gap = a, gap
        pos = self.p(i) + 9.5 * np.array([np.cos(best), np.sin(best)])
        self.fig.draw_equation(f"\\mathrm{{{tf.names[i]}}}", tuple(map(float, pos)), fontsize=9,
                               halign="center", valign="center")

    def _dimensions(self):
        """下に横の寸法（x の区切りごと）、右に縦の寸法（y の区切りごと）。数値は mm。"""
        tf, fig = self.tf, self.fig
        xs = sorted({round(float(x), 6) for x in tf.nodes[:, 0]})
        ys = sorted({round(float(y), 6) for y in tf.nodes[:, 1]})
        ybot = max(self.p(i)[1] for i in range(tf.n_nodes))
        has_floor_support = any(not self._is_wall(i) for i in tf.supports)
        yd = ybot + (30 if has_floor_support else 22)
        if any(d[1] > 0.5 for d in getattr(self, "load_dirs", {}).values()):
            yd = max(yd, ybot + 34)
        for a, b in zip(xs, xs[1:]):
            xa = self.left + (a - self.x0) * self.s
            xb = self.left + (b - self.x0) * self.s
            for x in (xa, xb):
                fig.add(fig.line((float(x), float(ybot + 6)), (float(x), float(yd + 3)), stroke="black", stroke_width=0.5))
            fig.draw_arrow((float(xa), float(yd)), (float(xb), float(yd)), stroke_width=0.5, size=2.6, arrow_type="both")
            fig.draw_equation(f"{b - a:g}", (float((xa + xb) / 2), float(yd - 2)), fontsize=8,
                              halign="center", valign="bottom")
        if len(ys) >= 2:
            xr = max(self.p(i)[0] for i in range(tf.n_nodes))
            right_load = any(d[0] > 0.5 for d in getattr(self, "load_dirs", {}).values())
            xd = xr + (36 if right_load else 22)
            for a, b in zip(ys, ys[1:]):
                ya = self.top + (self.y_top - a) * self.s
                yb = self.top + (self.y_top - b) * self.s
                for y in (ya, yb):
                    # 補助線はその高さで一番右の節点から
                    xs_at = [self.p(i)[0] for i in range(tf.n_nodes) if abs(self.p(i)[1] - y) < 1e-6]
                    fig.add(fig.line((float(max(xs_at) + 6), float(y)), (float(xd + 3), float(y)),
                                     stroke="black", stroke_width=0.5))
                fig.draw_arrow((float(xd), float(ya)), (float(xd), float(yb)), stroke_width=0.5, size=2.6,
                               arrow_type="both")
                fig.draw_equation(f"{b - a:g}", (float(xd + 3), float((ya + yb) / 2)), fontsize=8,
                                  halign="left", valign="center")


def _arrow(fig, start, end, stroke_width=2.0, size=4.0):
    """荷重の矢印（先端を塗りつぶした三角形）。"""
    s, e = np.array(start, float), np.array(end, float)
    u = (e - s) / np.linalg.norm(e - s)
    n = np.array([-u[1], u[0]])
    base = e - u * size * 1.4
    fig.add(fig.line(tuple(map(float, s)), tuple(map(float, base)), stroke="black", stroke_width=stroke_width,
                     stroke_linecap="butt"))
    fig.add(fig.polygon([tuple(map(float, e)), tuple(map(float, base + n * size * 0.55)),
                         tuple(map(float, base - n * size * 0.55))],
                        fill="black", stroke="black", stroke_width=0.3, stroke_linejoin="miter"))
