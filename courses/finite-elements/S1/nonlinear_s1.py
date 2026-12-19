# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""S1 (optional): thermal conductivity that changes with temperature: what to do when the equations are no longer linear? Guess and re-solve repeatedly (Picard), or follow the tangent (Newton)?

    20 °C |o-----o-----o-----o-----o| 20 °C        (n = 4: nodes 1 ... 5, elements 1 ... 4, the midpoint is node 3)
         x = 0                    x = L = 4 cm

The same bar geometry as E03: length L = 4 cm, cross-section A = 1 cm², both ends fixed at 20 °C, uniform heat throughout.
This episode changes two things:
  1. The material becomes "silicon-like": thermal conductivity drops with temperature, approximated by a straight line
         k(T) = K20 - SLOPE * (T - 20)      K20 = 150 W/(m·K), SLOPE = 0.4 W/(m·K) per K
     (150 at 20 °C, about 98 around 150 °C; this line is an illustration, only silicon-like below two hundred degrees, see README section 3)
  2. The heat is raised to 4 times E03's: P = 320 W for the whole bar (q = 8000 W/m per meter), so the middle gets above a hundred degrees.
The equation (1D steady heat conduction, insulated sides):
    -(k(T) A T')' = q      0 < x < L,      T(0) = T(L) = 20 °C
k changes with T, so the big table K changes with the temperature: K(T) T = f. This is called nonlinear.

An element's k is computed from the average temperature of its two ends (when k is a straight line, this is exactly k integrated along the element divided by its length).
The program comes in several pieces, explained one by one in the video:
  element_k       one element's k: the average temperature of its two ends put into the straight line
  assemble_K      compute each element's k from the current temperature and assemble the big table K(T) (E03's small table and assembly, only k differs per element)
  heat_balance    the heat balance at each middle node: K(T) T - f (heat flowing out minus heat produced, W); when solved correctly every cell is 0
  tangent         the tangent table J: when each temperature moves a little, how much the heat balance changes (K(T) plus the "k changes with temperature" piece)
  picard_step     compute k from the previous step's temperature, solve one linear system, get the new temperature
  newton_step     take one step along the tangent: J dT = -(heat balance)
  exact_T         this example has an exact answer that can be written down (README section 3), used to measure how many degrees each step is still off

Numbering: nodes and elements count from 0 in the program, plus 1 when printed.
Usage:
  python3 nonlinear_s1.py                     default: everything (k table, the answer with room-temperature k, one unknown, Picard, Newton, side by side, starting guess, Picard isn't guaranteed either)
  python3 nonlinear_s1.py --part compare      Picard and Newton side by side: the midpoint temperature at each step, how many degrees still off (the terminal demo in the video)
  python3 nonlinear_s1.py --part start --start 500     starting guess of 500 °C (the second terminal demo in the video)
  python3 nonlinear_s1.py --part one          only one unknown (two elements, split as in E02): Newton and Picard for a function of one variable
  python3 nonlinear_s1.py --n 40 --part compare        switch to 40 elements
Uses only numpy, and ../E03/bar_e03.py from the same course materials (mesh and element small table, not a line changed).
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E03"))
sys.dont_write_bytecode = True
import bar_e03 as E03           # noqa: E402  episode 3: make_mesh (mesh), element_table (kA/h times [[1, -1], [-1, 1]])

# ---------------------------------------------------------------- parameters (change here)
L_CM = 4.0            # bar length, cm (same as E03)
A_CM2 = 1.0           # cross-sectional area, cm² (same as E03)
K20 = 150.0           # thermal conductivity at 20 °C, W/(m·K) (the size for silicon, illustration)
SLOPE = 0.4           # how much the thermal conductivity drops per 1 K hotter, W/(m·K) per K (illustration)
POWER = 320.0         # heat produced in the whole bar, W (4 times E03's)
T_END = 20.0          # fixed temperature at both ends, °C
N_SHOW = 4            # number of elements
T_START = 20.0        # starting guess: what temperature the middle nodes start at
TOL = 1e-8            # stopping rule: the temperature change in this step is below it (K)
MAXIT = 30            # at most how many steps
FAST_ALPHA = 0.1      # part 8 "Picard isn't guaranteed either": k = K20·exp(FAST_ALPHA·(T - 20)) (a made-up material)

# ---------------------------------------------------------------- unit check
# Dimensions written as exponents of (W, m, K)
DIM = {"k": (1, -1, -1), "A": (0, 2, 0), "h": (0, 1, 0), "T": (0, 0, 1), "q": (1, -1, 0), "slope": (1, -1, -2)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(3))


def unit_check():
    inv_h = tuple(-x for x in DIM["h"])
    kk = dmul(DIM["slope"], DIM["T"])                 # SLOPE × temperature difference -> same units as k
    table = dmul(DIM["k"], DIM["A"], inv_h)            # the number in the small table kA/h -> W/K
    lhs = dmul(table, DIM["T"])                        # small table times temperature -> W
    rhs = dmul(DIM["q"], DIM["h"])                     # heat in one element q h -> W
    jac = dmul(DIM["slope"], DIM["A"], inv_h, DIM["T"])   # the extra piece of the tangent table: SLOPE·A/h·temperature difference -> W/K
    ok = kk == DIM["k"] and table == (1, 0, -1) and lhs == rhs == (1, 0, 0) and jac == table
    print("unit check: SLOPE*(T-20) -> W/(m K); kA/h -> W/K; (kA/h) T and q h -> W; tangent extra -> W/K:",
          "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ---------------------------------------------------------------- material: how thermal conductivity changes with temperature
def k_line(T, p):
    """The silicon-like straight line: k = K20 - SLOPE (T - 20), W/(m·K)."""
    return p["k20"] - p["slope"] * (T - 20.0)


def dk_line(T, p):
    """The slope of this line, dk/dT (per K), the same everywhere."""
    return -p["slope"] + 0.0 * T


def k_fast(T, p):
    """The made-up material of part 8: the hotter, the better it conducts, and it rises fast."""
    return p["k20"] * np.exp(p["alpha"] * (T - 20.0))


def dk_fast(T, p):
    return p["alpha"] * k_fast(T, p)


# ================================================================ finite elements: the big table changes with temperature
def element_k(Ti, Tj, p):
    """One element's k: the average temperature of its two ends put into the material formula."""
    return p["k"](0.5 * (Ti + Tj), p)


def assemble_K(x, elems, T, p):
    """Assemble the big table K(T) (W/K) and the right-hand side f (W) with the current temperature T.

    The same as E03's assembly, element by element; only each element's k is set by the temperatures at its two ends.
    f doesn't change with temperature: each element's heat q h is shared half and half between its two end nodes.
    """
    K = np.zeros((len(x), len(x)))
    f = np.zeros(len(x))
    for (i, j) in elems:
        h = x[j] - x[i]
        ke = E03.element_table(element_k(T[i], T[j], p) * p["A"], h)
        K[np.ix_([i, j], [i, j])] += ke
        f[[i, j]] += p["q"] * h / 2
    return K, f


def heat_balance(x, elems, T, p):
    """The heat balance at each node: K(T) T - f, in W. At the middle nodes it is 0 when solved correctly; the two end cells are the heat flowing away at the ends."""
    K, f = assemble_K(x, elems, T, p)
    return K @ T - f


def tangent(x, elems, T, p):
    """The tangent table J (W/K): column j is "how much the heat balance at each node changes when node j's temperature rises 1 K".

    One element's heat balance is (k A / h)(Ti - Tj); its derivative with respect to Ti, Tj has two parts:
      k A / h times [[1, -1], [-1, 1]]          -- the same piece as in K(T) (k treated as constant first)
      (dk/dT)(1/2)(A / h)(Ti - Tj) times [[1, 1], [-1, -1]]   -- the piece from k changing with the two end temperatures (not symmetric)
    """
    J = np.zeros((len(x), len(x)))
    for (i, j) in elems:
        h = x[j] - x[i]
        Tm = 0.5 * (T[i] + T[j])
        k = p["k"](Tm, p)
        dk = p["dk"](Tm, p)
        d = T[i] - T[j]
        je = k * p["A"] / h * np.array([[1.0, -1.0], [-1.0, 1.0]])
        je += dk * 0.5 * p["A"] / h * d * np.array([[1.0, 1.0], [-1.0, -1.0]])
        J[np.ix_([i, j], [i, j])] += je
    return J


def picard_step(x, elems, T, p):
    """Picard: k computed from the previous step's temperature and treated as constant; solve a linear system like E03's."""
    K, f = assemble_K(x, elems, T, p)
    Kr, fr = E03.fix_ends(K, f, p["t_end"], p["t_end"])
    Tn = T.copy()
    Tn[1:-1] = np.linalg.solve(Kr, fr)
    return Tn


def newton_step(x, elems, T, p):
    """Newton: draw the tangent at the current temperature (tangent table J) and go to where the tangent says the heat balance is 0."""
    R = heat_balance(x, elems, T, p)
    J = tangent(x, elems, T, p)
    Tn = T.copy()
    Tn[1:-1] += np.linalg.solve(J[1:-1, 1:-1], -R[1:-1])   # the two end temperatures are known and don't move
    return Tn


def iterate(method, x, elems, p, t_start, tol=TOL, maxit=MAXIT, steps=None):
    """Step by step, starting from "all middle nodes at t_start".

    Returns for each step (temperature, the largest heat balance at the middle nodes in W, the largest change in this step in K).
    steps can be written as ['picard', 'picard', 'newton', ...]: Picard for the first few steps, then Newton.
    """
    T = np.full(len(x), float(t_start))
    T[0] = T[-1] = p["t_end"]
    hist = [(T.copy(), np.max(np.abs(heat_balance(x, elems, T, p)[1:-1])), np.nan)]
    for it in range(maxit):
        m = method if steps is None else (steps[it] if it < len(steps) else steps[-1])
        with np.errstate(over="ignore", invalid="ignore"):
            Tn = picard_step(x, elems, T, p) if m == "picard" else newton_step(x, elems, T, p)
            dT = np.max(np.abs(Tn - T))
            r = np.max(np.abs(heat_balance(x, elems, Tn, p)[1:-1]))
        T = Tn
        hist.append((T.copy(), r, dT))
        if not np.isfinite(dT) or dT < tol:
            break
    return hist


# ---------------------------------------------------------------- exact answer (only when k is a straight line)
def exact_T(xs, p, branch=-1):
    """The exact temperature at the nodes when k = K20 - SLOPE (T - 20) (README section 3).

    Write s = T - 20, θ = K20 s - (SLOPE/2) s² (k integrated from 20 °C to T). θ satisfies a linear equation:
        θ(x) = K20 · u0(x),  u0(x) = q x (L - x) / (2 K20 A) (the temperature rise if k stayed at K20)
    Solve the quadratic: s = (K20 ∓ sqrt(K20² - 2 SLOPE K20 u0)) / SLOPE.
    branch = -1 takes the minus sign (the physical one, smaller s); +1 takes the plus sign (an algebraic root in the region where the model fails, not physical).
    The two end temperatures are the given 20 °C; whichever branch is taken, both ends stay at 20 °C.
    """
    xs = np.atleast_1d(xs)
    u0 = p["q"] * xs * (p["L"] - xs) / (2 * p["k20"] * p["A"])
    disc = p["k20"] ** 2 - 2 * p["slope"] * p["k20"] * u0
    if np.any(disc < 0):
        raise ValueError("no steady solution for this power (README section 3)")
    s = (p["k20"] + branch * np.sqrt(disc)) / p["slope"]
    s = np.where(u0 == 0, 0.0, s)          # both ends fixed
    return p["t_end"] + s


def max_power(p):
    """The largest power that still has a steady solution with this straight-line k (README section 3)."""
    u0_max_per_watt = (1 / p["L"]) * (p["L"] / 2) ** 2 / (2 * p["k20"] * p["A"])
    return p["k20"] / (2 * p["slope"]) / u0_max_per_watt


# ================================================================ printing
def g(v, nd=6):
    if v != 0 and abs(v) < 1e-9:
        return "0"
    return f"{v:.{nd}g}"


def e(v):
    """Errors, heat balances: small numbers written like 1.2e-03."""
    if not np.isfinite(v):
        return "nan"
    if abs(v) < 1e-12:
        return "0"
    return f"{v:.1e}" if abs(v) < 0.01 else f"{v:.3g}"


def mid(T):
    return T[len(T) // 2]


def part_k(p):
    print("\n=== 1. the material: k drops as the bar gets hotter (a straight line, silicon-like) ===")
    print("   T [°C]    k [W/(m K)]")
    for T in (20, 50, 100, 150, 200, 395):
        print(f"   {T:6g}    {g(k_line(T, p), 4):>11}")
    print(f"   k = 0 at T = {g(20 + p['k20'] / p['slope'], 4)} °C; the line is only meant for T below about 200 °C")


def part_linear(p, x, elems):
    print("\n=== 2. if k stayed at its 20 °C value (one linear solve, like E03) ===")
    q = dict(p)
    q["k"] = lambda T, pp: pp["k20"] + 0.0 * T
    Tlin = picard_step(x, elems, np.full(len(x), p["t_end"]), q)
    Tex = exact_T(x, p)
    print("   node   x [cm]   k = 150 kept [°C]   k(T) exact [°C]")
    for i in range(len(x)):
        print(f"   {i + 1:4d}   {x[i] * 100:6g}   {g(Tlin[i]):>17}   {g(Tex[i]):>15}")
    print(f"   middle: {g(mid(Tlin))} vs {g(mid(Tex))} °C -> keeping k = 150 is {g(mid(Tex) - mid(Tlin), 4)} K too low")
    print(f"   k at the middle, exact: {g(k_line(mid(Tex), p), 4)} W/(m K)")
    # Nonlinear: 4 times the heat, but not 4 times the temperature rise
    p80 = dict(p)
    p80["q"] = p["q"] / 4
    r80 = mid(exact_T(x, p80)) - p["t_end"]
    r320 = mid(Tex) - p["t_end"]
    print(f"   rise at the middle: {g(p['q'] * p['L'] / 4, 4)} W -> {g(r80, 4)} K;  {g(p['q'] * p['L'], 4)} W -> "
          f"{g(r320, 5)} K  (x{g(r320 / r80, 3)}, not x4)")


def one_unknown(p):
    """Two elements: only one unknown temperature T in the middle. Its heat balance is a function of one variable
        g(T) = 2 · (k(T_avg) A / h) · (T - 20) - q h      (heat flowing away - heat produced, W)
    when k is a straight line, g(T) = 1.5 s - 0.002 s² - 160 (s = T - 20)."""
    x, elems = E03.make_mesh(p["L"], 2)
    return x, elems


def part_one(p):
    print("\n=== 3. one unknown (2 elements): the heat balance of the middle node is a function g(T) ===")
    x, elems = one_unknown(p)
    h = x[1] - x[0]
    a1 = 2 * p["k20"] * p["A"] / h
    a2 = 2 * p["slope"] / 2 * p["A"] / h
    qh = p["q"] * h
    print(f"   g(T) = {g(a1, 4)} s - {g(a2, 4)} s^2 - {g(qh, 4)}   [W],  s = T - 20")
    Tex = mid(exact_T(x, p))
    for method in ("newton", "picard"):
        hist = iterate(method, x, elems, p, p["t0"], maxit=8 if method == "picard" else MAXIT)
        print(f"   {method}:  step   T [°C]          g(T) [W]    slope g' [W/K]   T - answer [K]")
        for it, (T, r, _) in enumerate(hist):
            s = mid(T) - 20
            gT = a1 * s - a2 * s * s - qh
            gp = a1 - 2 * a2 * s
            print(f"   {'':8}{it:4d}   {mid(T):<14.10g}  {e(gT):>9}   {g(gp, 4):>14}   {e(mid(T) - Tex):>12}")
    print(f"   answer: T = {g(Tex, 10)} °C (g = 0); the other root of g: {g(mid(exact_T(x, p, +1)), 6)} °C")


def table(hist, Tex, label):
    print(f"   {label}: step   T middle [°C]   max |T - answer| [K]   max |heat balance| [W]")
    for it, (T, r, _) in enumerate(hist):
        print(f"   {'':{len(label)}}  {it:4d}   {mid(T):13.6f}   {e(np.max(np.abs(T - Tex))):>20}   {e(r):>22}")


def part_iter(p, x, elems, method):
    n = len(elems)
    title = {"picard": "4. Picard: use the old k, solve a linear system, repeat",
             "newton": "5. Newton: follow the tangent table J"}[method]
    print(f"\n=== {title} (n = {n}, start {g(p['t0'])} °C) ===")
    Tex = exact_T(x, p)
    hist = iterate(method, x, elems, p, p["t0"])
    table(hist, Tex, method)
    if method == "newton":
        T1 = hist[1][0]
        K, _ = assemble_K(x, elems, T1, p)
        J = tangent(x, elems, T1, p)
        np.set_printoptions(precision=4, suppress=True, linewidth=100)
        print(f"   at step 1 (middle {g(mid(T1))} °C), inner rows/columns {2}..{n}:")
        print("   K(T) [W/K]:\n" + "\n".join("     " + str(r) for r in K[1:-1, 1:-1]))
        print("   J = K(T) + (k changes with T) [W/K]:\n" + "\n".join("     " + str(r) for r in J[1:-1, 1:-1]))
        asym = np.max(np.abs(J[1:-1, 1:-1] - J[1:-1, 1:-1].T))
        print(f"   J is not symmetric: max |J - J^T| = {g(asym, 4)} W/K")
    return hist


def part_compare(p, x, elems):
    n = len(elems)
    print(f"\n=== 6. side by side (n = {n}, start {g(p['t0'])} °C; answer at the middle "
          f"{g(mid(exact_T(x, p)), 9)} °C) ===")
    Tex = exact_T(x, p)
    hp = iterate("picard", x, elems, p, p["t0"])
    hn = iterate("newton", x, elems, p, p["t0"])
    print("   step   Picard: T middle   off by [K]   |   Newton: T middle   off by [K]")
    for it in range(max(len(hp), len(hn))):
        a = hp[it] if it < len(hp) else None
        b = hn[it] if it < len(hn) else None
        sa = f"{mid(a[0]):16.6f}   {e(np.max(np.abs(a[0] - Tex))):>10}" if a else " " * 29
        sb = f"{mid(b[0]):16.6f}   {e(np.max(np.abs(b[0] - Tex))):>10}" if b else ""
        print(f"   {it:4d}   {sa}   |   {sb}")
    print(f"   stopped when a step changed T by less than {g(TOL)} K: Picard {len(hp) - 1} steps, Newton {len(hn) - 1} steps")
    return hp, hn


def physical(T, x, elems, p):
    ks = [element_k(T[i], T[j], p) for (i, j) in elems]
    return min(ks), all(k > 0 for k in ks)


def part_start(p, x, elems):
    n = len(elems)
    t0 = p["t0"]
    print(f"\n=== 7. a bad first guess: every inner node starts at {g(t0)} °C (n = {n}) ===")
    Tex = exact_T(x, p)
    runs = (("newton", "newton", None), ("picard", "picard", None),
            ("picard x2, then newton", "picard", ["picard", "picard", "newton"]))
    for name, method, steps in runs:
        hist = iterate(method, x, elems, p, t0, steps=steps)
        mids = "  ".join(f"{mid(T):.1f}" for (T, _, _) in hist[: 9])
        T, r, dT = hist[-1]
        kmin, ok = physical(T, x, elems, p)
        pad = " " * 6
        print(f"   {name}:")
        print(f"{pad}T middle  {mids}{'  ...' if len(hist) > 9 else ''}")
        print(f"{pad}stopped after {len(hist) - 1} steps at {g(mid(T), 7)} °C; max |heat balance| {e(r)} W")
        print(f"{pad}smallest k in an element: {g(kmin, 4)} W/(m K) -> {'physical' if ok else 'NOT physical (k < 0)'}")
    print(f"   the answer is {g(mid(Tex), 7)} °C; the equations also hold at {g(mid(exact_T(x, p, +1)), 7)} °C, where k < 0")


def part_fast(p, x, elems):
    n = len(elems)
    q = dict(p)
    q["k"], q["dk"] = k_fast, dk_fast
    print(f"\n=== 8. Picard is not guaranteed either (n = {n}, start {g(p['t_end'])} °C) ===")
    print(f"   made-up material: k = {g(p['k20'])} exp({g(p['alpha'])} (T - 20)), conducts better and better when hot")
    for method in ("picard", "newton"):
        hist = iterate(method, x, elems, q, p["t_end"], maxit=MAXIT)
        mids = "  ".join(f"{mid(T):.1f}" for (T, _, _) in hist[: 11])
        T, r, _ = hist[-1]
        print(f"   {method}: T middle  {mids}{'  ...' if len(hist) > 11 else ''}")
        print(f"   {'':{len(method)}}  after {len(hist) - 1} steps: middle {g(mid(T), 7)} °C, max |heat balance| {e(r)} W")


PARTS = ("k", "linear", "one", "picard", "newton", "compare", "start", "fast")


def params_from_args(argv=None):
    ap = argparse.ArgumentParser(description="S1: heat conduction with k depending on T; Picard vs Newton")
    ap.add_argument("--part", choices=PARTS + ("all",), default="all")
    ap.add_argument("--n", type=int, default=N_SHOW, help="number of elements")
    ap.add_argument("--start", type=float, default=T_START, help="first guess for the inner nodes [°C]")
    ap.add_argument("--power", type=float, default=POWER, help="heat made in the whole bar [W]")
    ap.add_argument("--k20", type=float, default=K20, help="k at 20 °C [W/(m K)]")
    ap.add_argument("--slope", type=float, default=SLOPE, help="how much k drops per K [W/(m K) per K]")
    ap.add_argument("--alpha", type=float, default=FAST_ALPHA, help="part 8 only: k grows like exp(alpha (T - 20))")
    a = ap.parse_args(argv)
    if a.n < 2:
        raise SystemExit("need at least 2 elements (one inner node)")
    L = L_CM / 100
    p = dict(L=L, A=A_CM2 * 1e-4, k20=a.k20, slope=a.slope, q=a.power / L, t_end=T_END, t0=a.start,
             alpha=a.alpha, k=k_line, dk=dk_line)
    return a, p


def main(argv=None):
    a, p = params_from_args(argv)
    unit_check()
    print(f"bar: L = {g(L_CM)} cm, A = {g(A_CM2)} cm^2, ends at {g(T_END)} °C, heat {g(a.power)} W "
          f"(q = {g(p['q'])} W/m), {a.n} elements")
    print(f"k(T) = {g(p['k20'])} - {g(p['slope'])} (T - 20) W/(m K); k of an element from its mean temperature")
    x, elems = E03.make_mesh(p["L"], a.n)
    want = PARTS if a.part == "all" else (a.part,)
    if "k" in want:
        part_k(p)
    if "linear" in want:
        part_linear(p, x, elems)
    if "one" in want:
        part_one(p)
    if "picard" in want:
        part_iter(p, x, elems, "picard")
    if "newton" in want:
        part_iter(p, x, elems, "newton")
    if "compare" in want:
        part_compare(p, x, elems)
    if "start" in want:
        q = dict(p)
        if a.part == "all":
            q["t0"] = 500.0
        part_start(q, x, elems)
    if "fast" in want:
        part_fast(p, x, elems)
    if a.part == "all":
        print(f"\nno steady answer above {g(max_power(p), 5)} W for this straight-line k (README section 3)")


if __name__ == "__main__":
    main()
