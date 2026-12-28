"""Rebuild standalone SVG outlines with matplotlib 3.10 (development only)."""

from pathlib import Path

import matplotlib as mpl
from matplotlib.textpath import TextPath

OUT = Path(__file__).resolve().parents[1] / "equations"
EQUATIONS = {
    "update": (
        r"Q_{\rm new}(s,a)",
        r"= Q(s,a)+\alpha\left[ r + \gamma\max_{a'} Q(s',a') - Q(s,a) \right]",
    ),
    "teacher": (r"r_{\rm teacher}", r"= h - \lambda\, (n-h)"),
    "pupil": (r"r_{\rm student}", r"= S_{t+1} - S_t"),
    "forecast": (r"\widehat{p}", r"=\frac{H+1}{C+2}"),
    "epsilon": (r"\varepsilon(k)", r"= \max\left(0.05,\; 0.32\,e^{-k/75}\right)"),
    "signal": (r"c", r"=\min\left(1,\;\max\left(0,\;p+\eta\right)\right)"),
    "return": (r"G_0", r"=\sum_{t=0}^{T-1}\gamma^t\,r_t"),
}


def outline(path):
    parts = []
    for xy, code in path.iter_segments(curves=True, simplify=False):
        if code == path.CLOSEPOLY:
            parts.append("Z")
        else:
            parts.append(
                {1: "M", 2: "L", 3: "Q", 4: "C"}[code]
                + " ".join(f"{n:.3f}" for n in xy)
            )
    return "".join(parts)


def render(name, lhs, rhs):
    a = TextPath((0, 0), f"${lhs}$", size=32)
    b = TextPath((a.get_extents().xmax + 7, 0), f"${rhs}$", size=32)
    x0, y0, x1, y1 = mpl.transforms.Bbox.union(
        [a.get_extents(), b.get_extents()]
    ).extents
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0 - 2:.3f} {-y1 - 2:.3f} {x1 - x0 + 4:.3f} {y1 - y0 + 4:.3f}">\n'
    for path, color in [(a, "#78efd4"), (b, "#f1f0ff")]:
        svg += f'<path fill="{color}" transform="scale(1,-1)" d="{outline(path)}"/>\n'
    (OUT / f"{name}.svg").write_text(svg + "</svg>\n", encoding="utf-8")


if __name__ == "__main__":
    mpl.rcParams["mathtext.fontset"] = "stix"
    OUT.mkdir(exist_ok=True)
    for name, pair in EQUATIONS.items():
        render(name, *pair)
