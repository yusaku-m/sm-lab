"""一問一答の図（SVG の文字列）。標準ライブラリだけ。文字は斜体のセリフ（数式の記号）で、KaTeX は通さない。"""
from __future__ import annotations

import math
from typing import Callable, List, Sequence, Tuple

INK = "#1d2932"
MUTED = "#627078"
BLUE = "#245b8d"
RED = "#bd442c"


def _f(v: float) -> str:
    return f"{v:.1f}"


def svg(w: float, h: float, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_f(w)} {_f(h)}" '
            f'class="drill-fig" role="img">{body}</svg>')


def text(x, y, s, size=14, anchor="middle", color=INK, italic=True) -> str:
    st = ' font-style="italic"' if italic else ""
    return (f'<text x="{_f(x)}" y="{_f(y)}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
            f'font-family="Georgia, \'Times New Roman\', serif"{st}>{s}</text>')


def line(x1, y1, x2, y2, color=INK, w=1.5, dash="") -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{_f(x1)}" y1="{_f(y1)}" x2="{_f(x2)}" y2="{_f(y2)}" stroke="{color}" stroke-width="{w}"{d}/>'


def arrow(x1, y1, x2, y2, color=INK, w=1.5, head=7) -> str:
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    bx, by = x2 - ux * head, y2 - uy * head
    hw = head * 0.45
    return (line(x1, y1, bx, by, color, w) +
            f'<polygon points="{_f(x2)},{_f(y2)} {_f(bx - uy * hw)},{_f(by + ux * hw)} '
            f'{_f(bx + uy * hw)},{_f(by - ux * hw)}" fill="{color}"/>')


def plot(funcs: Sequence[Tuple[Callable[[float], float], str]], x0=-2.5, x1=2.5, y_lim=None,
         w=220, h=160) -> str:
    """関数のグラフ（座標軸つき）。funcs = [(f, 色)]。y_lim を揃えると選択肢どうしを比べられる。"""
    xs = [x0 + (x1 - x0) * i / 120 for i in range(121)]
    if y_lim is None:
        y_lim = max(1.0, max(abs(f(x)) for f, _ in funcs for x in xs)) * 1.1
    pad = 14
    sx = lambda x: pad + (x - x0) / (x1 - x0) * (w - 2 * pad)
    sy = lambda y: h / 2 - y / y_lim * (h / 2 - pad)
    body = arrow(pad - 6, h / 2, w - 4, h / 2, MUTED, 1.2, 6) + arrow(sx(0), h - 4, sx(0), 4, MUTED, 1.2, 6)
    body += text(w - 8, h / 2 + 15, "x", 13, color=MUTED) + text(sx(0) + 10, 14, "y", 13, color=MUTED)
    body += text(sx(0) - 7, h / 2 + 14, "O", 11, color=MUTED)
    for k in (-2, -1, 1, 2):
        if x0 < k < x1:
            body += line(sx(k), h / 2 - 3, sx(k), h / 2 + 3, MUTED, 1) + text(sx(k), h / 2 + 14, str(k), 10, color=MUTED, italic=False)
    for f, color in funcs:
        pts, seg = [], []
        for x in xs:
            y = f(x)
            if abs(y) <= y_lim:
                seg.append(f"{_f(sx(x))},{_f(sy(y))}")
            elif seg:
                pts.append(seg); seg = []
        if seg:
            pts.append(seg)
        for s in pts:
            body += f'<polyline points="{" ".join(s)}" fill="none" stroke="{color}" stroke-width="2.4"/>'
    return svg(w, h, body)


def dim(x1, x2, y, label, color=INK) -> str:
    """水平の寸法線。"""
    return (arrow((x1 + x2) / 2, y, x1, y, color, 1, 6) + arrow((x1 + x2) / 2, y, x2, y, color, 1, 6) +
            line(x1, y - 6, x1, y + 6, color, 0.8) + line(x2, y - 6, x2, y + 6, color, 0.8) +
            text((x1 + x2) / 2, y - 5, label, 13, color=color))


def vdim(x, y1, y2, label, color=INK) -> str:
    return (arrow(x, (y1 + y2) / 2, x, y1, color, 1, 6) + arrow(x, (y1 + y2) / 2, x, y2, color, 1, 6) +
            line(x - 6, y1, x + 6, y1, color, 0.8) + line(x - 6, y2, x + 6, y2, color, 0.8) +
            text(x - 8, (y1 + y2) / 2 + 5, label, 13, anchor="end", color=color))


def polygon(pts: List[Tuple[float, float]], fill="#fff", stroke=INK, w=1.6) -> str:
    p = " ".join(f"{_f(x)},{_f(y)}" for x, y in pts)
    return f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'
