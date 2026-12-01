# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E05: one slanted quadrilateral element: how to integrate over it, and what happens with too few integration points.

One quadrilateral element of an aluminum plate, four corners (mm, counterclockwise): 1 (0,0)  2 (4,0)  3 (5,4)  4 (0,2).
Edge 1-2 is horizontal, edge 4-1 vertical, edges 2-3 and 3-4 slanted; no two of the four edges are parallel, so it is "slanted".

Aluminium plate: thermal conductivity k = 200 W/(m·K), thickness t = 5 mm, so k t = 1 W/K (the unit of the small table in a 2D problem).
2D steady heat conduction, no heat source: each cell of the small table = k t ∫ (slope of N_i) · (slope of N_j) dA, integrated over the whole element.

Five steps, each covered in its own part of the video:
  1. the area first, by hand: cut along diagonal 1-3 into two triangles, 8 + 5 = 13 mm²
  2. reference element: a square of side 1, coordinates (ξ, η) both from 0 to 1; four shape functions carry it onto the slanted element
  3. Jacobian: one small step on the reference square, how far on the slanted element; its determinant = area growth factor
  4. Gauss quadrature: take values at a few points only, times weights, added up; the area and the small table are both computed this way
  5. too few integration points: with only the one point at the very middle, the "checkerboard" temperature (1, −1, 1, −1) needs no heat
Finally, solve the temperature once on a whole trapezoidal aluminum plate, comparing 1 point with 2×2 points.

Numbering: in the program corners and nodes are counted from 0 (the Python habit); printed +1.

Usage:
  python3 quad_e05.py                       default: the five steps of one element + a whole plate
  python3 quad_e05.py --part element        only the five steps of one element
  python3 quad_e05.py --part area           only up to the area (half of the first four steps; the video runs this one first)
  python3 quad_e05.py --part plate          only the whole plate
  python3 quad_e05.py --one-point 0.25,0.25 change it and play: the single integration point away from the middle (README section 4)
  python3 quad_e05.py --part plate --spread heat enters evenly along a piece of the top edge (README section 3: the checkerboard is much weaker)
All parameters are in the "parameters" block below; they can also be changed on the command line (python3 quad_e05.py --help). NumPy only.
"""
import argparse

import numpy as np

# ---------------------------------------------------------------- parameters (change them here)
CORNERS_MM = ((0.0, 0.0), (4.0, 0.0), (5.0, 4.0), (0.0, 2.0))   # corners 1–4, counterclockwise
K_COND = 200.0       # thermal conductivity, W/(m·K) (order of magnitude for aluminum alloy)
THICK_MM = 5.0       # plate thickness, mm
CHECKER = (1.0, -1.0, 1.0, -1.0)   # "checkerboard" temperature: 1 above some temperature, 1 below, 1 above, 1 below
RULES = (1, 2, 3, 10)              # integration points per direction (1 means 1×1, 2 means 2×2)
# A whole plate (trapezoid): the bottom edge sits on a cold plate, a small part at the middle of the top edge puts heat in, the other edges are insulated
PLATE_BOTTOM_MM = 24.0   # bottom edge width
PLATE_TOP_MM = 16.0      # top edge width (centered)
PLATE_HEIGHT_MM = 24.0   # height
PLATE_N = 6              # elements per direction
PLATE_HEAT = 2.0         # heat put in at the node at the middle of the top edge, W
PLATE_T_BOTTOM = 20.0    # bottom edge temperature, °C


# ---------------------------------------------------------------- unit check
# Each quantity is stored as (power of W, power of m, power of K).
DIM = {"k": (1, -1, -1), "t": (0, 1, 0), "slope": (0, -1, 0), "area": (0, 2, 0), "T": (0, 0, 1)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(3))


def unit_check():
    kt = dmul(DIM["k"], DIM["t"])                                   # unit of the small table
    cell = dmul(kt, DIM["slope"], DIM["slope"], DIM["area"])        # k t × slope × slope × area
    heat = dmul(cell, DIM["T"])                                     # small table times temperature
    ok = kt == cell == (1, 0, -1) and heat == (1, 0, 0)
    print("unit check: k t [W/K]; k t * slope * slope * area -> W/K; table * T -> W:",
          "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ================================================================ reference element and mapping
def shapes(xi, eta):
    """The four shape functions N1…N4 on the reference square (1 at their own corner, 0 at the others)."""
    return np.array([(1 - xi) * (1 - eta), xi * (1 - eta), xi * eta, (1 - xi) * eta])


def shape_slopes(xi, eta):
    """Slopes of the four shape functions on the reference square: row 0 along ξ, row 1 along η."""
    return np.array([[-(1 - eta), 1 - eta, eta, -eta],
                     [-(1 - xi), -xi, xi, 1 - xi]])


def to_element(xi, eta, P):
    """Carry the point (ξ, η) on the reference square onto the slanted element: x = Σ N_a x_a, y = Σ N_a y_a."""
    return shapes(xi, eta) @ P


def jacobian(xi, eta, P):
    """2x2: column 1 is the (dx, dy) on the slanted element for one step along ξ, column 2 for one step along η."""
    return (shape_slopes(xi, eta) @ P).T


# ================================================================ Gauss quadrature
def gauss_rule(n):
    """n Gauss points and weights on [0, 1] (the weights add up to 1).
    n = 1: the middle 0.5, weight 1; n = 2: 0.5 ± 0.5/√3, 0.5 each."""
    if n == 1:
        return np.array([0.5]), np.array([1.0])
    if n == 2:
        d = 0.5 / np.sqrt(3.0)
        return np.array([0.5 - d, 0.5 + d]), np.array([0.5, 0.5])
    g, w = np.polynomial.legendre.leggauss(n)        # more points: numpy's ready-made table, moved from [-1, 1] to [0, 1]
    return (g + 1) / 2, w / 2


def points_2d(n, one_point=None):
    """n×n points: (ξ, η, weight). one_point is only for the exercise: the single point placed elsewhere."""
    if one_point is not None:
        return [(one_point[0], one_point[1], 1.0)]
    g, w = gauss_rule(n)
    return [(a, b, wa * wb) for b, wb in zip(g, w) for a, wa in zip(g, w)]


def element_area(P, n, one_point=None):
    """Area = growth factor at each point × weight, added up (the reference square has area 1)."""
    return sum(wt * np.linalg.det(jacobian(a, b, P)) for a, b, wt in points_2d(n, one_point))


def element_table(P_m, kt, n, one_point=None):
    """4x4 small table of one quadrilateral element, in W/K. At each integration point:
    the shape functions' slopes on the reference square are turned by the Jacobian into x and y slopes on the slanted element,
    dotted pairwise, times k t, the growth factor and the weight, and added up."""
    K = np.zeros((4, 4))
    for a, b, wt in points_2d(n, one_point):
        J = jacobian(a, b, P_m)
        G = np.linalg.solve(J.T, shape_slopes(a, b))   # row 0: slopes along x; row 1: along y
        K += wt * np.linalg.det(J) * kt * (G.T @ G)
    return K


def slope_at(xi, eta, P_m, T):
    """Slopes of the temperature along x and y at a point (ξ, η) of the element, K/m."""
    J = jacobian(xi, eta, P_m)
    return np.linalg.solve(J.T, shape_slopes(xi, eta) @ T)


# ================================================================ a whole trapezoidal aluminum plate
def make_plate(n, bottom, top, height):
    """n×n quadrilateral elements. nodes: (x, y) in m; elems: four node numbers per element (counterclockwise)."""
    nodes = []
    for j in range(n + 1):
        y = height * j / n
        width = bottom + (top - bottom) * j / n
        x0 = (bottom - width) / 2
        for i in range(n + 1):
            nodes.append((x0 + width * i / n, y))
    nid = lambda i, j: j * (n + 1) + i                     # noqa: E731
    elems = [(nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1))
             for j in range(n) for i in range(n)]
    return np.array(nodes), np.array(elems), nid


def solve_plate(p, n_rule):
    """Assembly (as in E03, adding elements one at a time into the big table), bottom edge temperature known, solve."""
    n = p["plate_n"]
    nodes, elems, nid = make_plate(n, p["bottom"], p["top"], p["height"])
    K = np.zeros((len(nodes), len(nodes)))
    for e in elems:
        K[np.ix_(e, e)] += element_table(nodes[e], p["kt"], n_rule)
    f = np.zeros(len(nodes))
    if p["spread"]:                       # heat enters evenly along the stretch of the top edge over the two middle elements: each edge piece shares half to each end
        for i in (n // 2 - 1, n // 2):
            f[nid(i, n)] += p["heat"] / 4
            f[nid(i + 1, n)] += p["heat"] / 4
    else:                                 # default: heat enters at the one node at the middle of the top edge
        f[nid(n // 2, n)] = p["heat"]
    fixed = np.array([nid(i, 0) for i in range(n + 1)])
    free = np.setdiff1d(np.arange(len(nodes)), fixed)
    T = np.full(len(nodes), p["t_bottom"])
    rhs = f[free] - K[np.ix_(free, fixed)] @ T[fixed]          # the known columns times the temperature move to the right side
    T[free] = np.linalg.solve(K[np.ix_(free, free)], rhs)
    return {"nodes": nodes, "elems": elems, "T": T, "n": n, "K": K, "f": f, "fixed": fixed}


# ================================================================ printing
def g(v, digits=4):
    v = float(v)
    if abs(v) < 1e-9:
        return "0"
    return f"{v:.{digits}g}"


def show_matrix(title, a, digits=4):
    print(title)
    print("          " + "".join(f"corner{j + 1}".rjust(10) for j in range(a.shape[1])))
    for i, row in enumerate(a):
        print(f"  corner{i + 1} " + "".join(g(v, digits).rjust(10) for v in row))


def rule_name(n, one_point=None):
    if one_point is not None:
        return f"1 point at ({g(one_point[0])}, {g(one_point[1])})"
    return "1 point (center)" if n == 1 else f"{n}x{n} points"


def report_element(p, one_point=None, part="element"):
    P = p["P_mm"]
    P_m = P / 1000.0
    kt = p["kt"]
    print("\n" + "=" * 72)
    print("one quadrilateral element of an aluminium plate")
    print("=" * 72)
    print("corners [mm]: " + "  ".join(f"{i + 1}:({g(x)}, {g(y)})" for i, (x, y) in enumerate(P)))
    print(f"k = {g(p['k'])} W/(m K), t = {g(p['t_mm'])} mm  ->  k t = {g(kt)} W/K")

    print("\nstep 1: area by hand, cut along the diagonal 1-3 into two triangles")
    a1 = 0.5 * (P[1, 0] - P[0, 0]) * (P[2, 1] - P[0, 1])
    a2 = 0.5 * (P[3, 1] - P[0, 1]) * (P[2, 0] - P[0, 0])
    print(f"  triangle 1-2-3: base 1-2 = {g(P[1, 0] - P[0, 0])} mm, height = {g(P[2, 1])} mm -> {g(a1)} mm^2")
    print(f"  triangle 1-3-4: base 1-4 = {g(P[3, 1] - P[0, 1])} mm, height = {g(P[2, 0])} mm -> {g(a2)} mm^2")
    print(f"  area = {g(a1)} + {g(a2)} = {g(a1 + a2)} mm^2")

    print("\nstep 2: reference square, 0 <= xi <= 1, 0 <= eta <= 1, area 1")
    print("  shape functions N1 = (1-xi)(1-eta), N2 = xi(1-eta), N3 = xi eta, N4 = (1-xi) eta")
    for (a, b) in ((0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5), (0.5, 0)):
        x, y = to_element(a, b, P)
        print(f"  (xi, eta) = ({g(a)}, {g(b)}) -> (x, y) = ({g(x)}, {g(y)}) mm")

    print("\nstep 3: Jacobian = how far one small step on the square goes on the element")
    print("  columns: a step along xi, a step along eta;  det = area magnification")
    for i, (a, b) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        J = jacobian(a, b, P)
        print(f"  corner {i + 1}: J = [[{g(J[0, 0])}, {g(J[0, 1])}], [{g(J[1, 0])}, {g(J[1, 1])}]],"
              f"  det = {g(J[0, 0])}*{g(J[1, 1])} - {g(J[0, 1])}*{g(J[1, 0])} = {g(np.linalg.det(J))}")
    J = jacobian(0.5, 0.5, P)
    print(f"  center:   J = [[{g(J[0, 0])}, {g(J[0, 1])}], [{g(J[1, 0])}, {g(J[1, 1])}]],  det = {g(np.linalg.det(J))}")
    print("  (det changes linearly across the square, so its average = its value at the center)")

    print("\nstep 4: Gauss points on [0, 1] (weights add up to 1)")
    for n in (1, 2):
        gp, w = gauss_rule(n)
        print(f"  {n} point{'s' if n > 1 else ''}: at " + ", ".join(g(v) for v in gp)
              + "  weight " + ", ".join(g(v) for v in w))
    print("  test on one line:   exact     1 point   2 points")
    for k in (1, 2, 3, 4):
        r = [float(sum(w * gp ** k)) for gp, w in (gauss_rule(1), gauss_rule(2))]
        print(f"    integral of xi^{k}: {g(1 / (k + 1)):>7} {g(r[0]):>9} {g(r[1]):>10}")
    print("  2x2 points on the square, det at each point:")
    for a, b, wt in points_2d(2):
        print(f"    (xi, eta) = ({g(a)}, {g(b)})  weight {g(wt)}  det = {g(np.linalg.det(jacobian(a, b, P)))}")
    for n in (1, 2):
        print(f"  area with {rule_name(n)}: {g(element_area(P, n), 6)} mm^2")
    if part == "area":
        return

    print("\nstep 4b: the element's 4x4 small table K [W/K]")
    tables = {n: element_table(P_m, kt, n) for n in p["rules"]}
    show_matrix("  with 2x2 points:", tables[2])
    ones = np.ones(4)
    print("  every row adds up to 0 (all corners at the same temperature -> no heat):",
          "PASS" if np.abs(tables[2] @ ones).max() < 1e-12 else "FAIL")
    lin = P[:, 0].copy()                                   # temperature rises 1 degree per millimeter along x
    print("  temperature rising 1 K per mm along x, T = x [mm] at the corners: " + ", ".join(g(v) for v in lin))
    for n in (1, 2):
        KT = tables[n] @ lin
        print(f"    {rule_name(n):>17}: K T [W] = " + ", ".join(g(v) for v in KT)
              + f"   T.(K T) = {g(lin @ KT, 6)} W K")

    print("\nstep 5: the 'checkerboard' temperature T = " + ", ".join(g(v) for v in p["checker"])
          + " K (corners 1 and 3 up, 2 and 4 down)")
    T = p["checker"]
    s = slope_at(0.5, 0.5, P_m, T)
    print(f"  slope at the center: dT/dx = {g(s[0])}, dT/dy = {g(s[1])} K/m")
    for n in p["rules"]:
        KT = tables[n] @ T
        print(f"    {rule_name(n):>17}: K T [W] = " + ", ".join(g(v).rjust(7) for v in KT)
              + f"   T.(K T) = {g(T @ KT, 4)} W K")
    show_matrix("  with 1 point (center):", tables[1])
    ref = tables[max(p["rules"])]
    for n in p["rules"][:-1]:
        d = np.abs(tables[n] - ref).max() / np.abs(ref).max()
        print(f"  {rule_name(n):>17} vs {rule_name(max(p['rules']))}: largest difference in K = {100 * d:.3g} %"
              " of the largest entry")
    sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]) * 4e-3
    print("  a 4 mm square instead: T.(K T) = " + ", ".join(
        f"{g(T @ element_table(sq, kt, n) @ T, 4)} ({rule_name(n)})" for n in (1, 2, 3)))
    # slope conversion (the solve line in element_table): at the very middle, T = x
    Jc = jacobian(0.5, 0.5, P)
    sr = shape_slopes(0.5, 0.5) @ lin                          # on the square: degrees risen per 1 step along ξ, along η
    sx = np.linalg.solve(Jc.T, sr)                             # on the element: degrees risen per millimeter
    print(f"  slope conversion at the center, T = x: on the square dT/dxi = {g(sr[0])}, dT/deta = {g(sr[1])} K")
    print(f"    {g(Jc[0, 0])} dT/dx + {g(Jc[1, 0])} dT/dy = {g(sr[0])},  {g(Jc[0, 1])} dT/dx + {g(Jc[1, 1])} dT/dy"
          f" = {g(sr[1])}  ->  dT/dx = {g(sx[0])}, dT/dy = {g(sx[1])} K/mm")

    if one_point is not None:
        print("\nyour own rule: " + rule_name(1, one_point))
        Kp = element_table(P_m, kt, 1, one_point)
        print(f"  area = {g(element_area(P, 1, one_point), 6)} mm^2   (exact {g(element_area(P, 2), 6)})")
        print(f"  checkerboard: T.(K T) = {g(T @ Kp @ T, 4)} W K   (2x2: {g(T @ tables[2] @ T, 4)})")
        print(f"  T = x: T.(K T) = {g(lin @ Kp @ lin, 6)} W K   (2x2: {g(lin @ tables[2] @ lin, 6)})")


def report_plate(p):
    print("\n" + "=" * 72)
    print(f"a whole trapezoid plate, {p['plate_n']}x{p['plate_n']} elements: bottom {g(p['bottom'] * 1e3)} mm,"
          f" top {g(p['top'] * 1e3)} mm, height {g(p['height'] * 1e3)} mm")
    where = ("spread over the middle two elements of the top edge" if p["spread"]
             else "at the middle node of the top edge")
    print(f"bottom edge at {g(p['t_bottom'])} °C; {g(p['heat'])} W goes in {where};"
          " other edges insulated")
    print("=" * 72)
    res = {n: solve_plate(p, n) for n in (1, 2, 3)}
    n = p["plate_n"]
    for r in (1, 2):
        T = res[r]["T"].reshape(n + 1, n + 1)
        print(f"\nT [°C] with {rule_name(r)}, top row first:")
        for row in T[::-1]:
            print("  " + "".join(f"{v:8.2f}" for v in row))
        print(f"  highest {T.max():.2f} °C")
    d = np.abs(res[3]["T"] - res[2]["T"]).max()
    print(f"\n2x2 vs 3x3 points: largest difference in T = {d:.1e} K")
    d1 = np.abs(res[1]["T"] - res[2]["T"]).max()
    print(f"1 point vs 2x2 points: largest difference in T = {d1:.2f} K")
    for r in (1, 2):
        out = -(res[r]["K"] @ res[r]["T"] - res[r]["f"])[res[r]["fixed"]].sum()
        print(f"  heat out through the bottom with {rule_name(r)}: {g(out)} W")
    cb = np.array([(-1.0) ** (i + j) for j in range(n + 1) for i in range(n + 1)])
    for r in (1, 2):
        print(f"  whole plate, checkerboard +1/-1 on every node, {rule_name(r)}: T.(K T) = "
              f"{g(cb @ res[r]['K'] @ cb, 4)} W K")


def params_from_args(argv=None):
    ap = argparse.ArgumentParser(description="E05: one slanted quadrilateral, Gauss points, checkerboard")
    ap.add_argument("--part", choices=("all", "element", "area", "plate"), default="all")
    ap.add_argument("--one-point", default=None, help="xi,eta of a single integration point (exercise)")
    ap.add_argument("--k", type=float, default=K_COND)
    ap.add_argument("--thick", type=float, default=THICK_MM, help="plate thickness, mm")
    ap.add_argument("--plate-n", type=int, default=PLATE_N)
    ap.add_argument("--spread", action="store_true", help="heat enters along a piece of the top edge")
    a = ap.parse_args(argv)
    p = {"P_mm": np.array(CORNERS_MM), "k": a.k, "t_mm": a.thick, "kt": a.k * a.thick / 1000.0,
         "checker": np.array(CHECKER), "rules": RULES, "plate_n": a.plate_n,
         "bottom": PLATE_BOTTOM_MM / 1000, "top": PLATE_TOP_MM / 1000, "height": PLATE_HEIGHT_MM / 1000,
         "heat": PLATE_HEAT, "t_bottom": PLATE_T_BOTTOM, "spread": a.spread}
    one = tuple(float(v) for v in a.one_point.split(",")) if a.one_point else None
    return a, p, one


def main(argv=None):
    a, p, one = params_from_args(argv)
    unit_check()
    if a.part in ("all", "element", "area"):
        report_element(p, one, a.part)
    if a.part in ("all", "plate"):
        report_plate(p)


if __name__ == "__main__":
    main()
