# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E07: what each of the other boundary conditions changes in the matrix: first on a bar with whole numbers, then back on the chip and heat sink.

Part 1 (--part bar): the self-heating aluminum bar of E02, two elements, three nodes. Left end fixed at 20 °C; the right end in several cases:
    B0  right end also fixed at 20 °C (the E02 case)
    B1  right end insulated (given heat flow 0)         : add nothing
    B2  right end given heat flow: 40 W flowing out     : change only the last cell of the right side f
    B3  right end convection: out = h_c A (T3 - T_air)  : change the last diagonal cell of K and the last cell of f
    B4  a contact resistance R_t in the middle, right end insulated: the middle node splits in two, K gets one more row and column, plus one "spring" small table A/R_t [[1, -1], [-1, 1]]
        (contact resistance is not one more boundary condition but a coupling across an interface: the temperature can jump there, so the interface gets two sets of nodes)
Part 2 (--part edge): on the chip mesh, pick one air-cooled edge and one stretch of the chip/base interface, and print their small tables.
Part 3 (--part chip): the chip + heat sink of E06 (same mesh, materials, 65 W), three kinds of boundary:
    C0  E06: fin tips fixed at 35 °C, every other edge insulated
    C1  every surface of the fins and base exposed to air is air-cooled (convection, air at 35 °C); no fixed temperature anymore
    C2  C1 plus the contact resistance between chip and base
    Each one prints: which cells of K and f changed, the highest temperature, energy conservation, and a check by hand.
Part 4 (--part fin): one fin taken out alone and compared to the 1D fin formula (my own check).
Part 5 (--part layer): another way to model contact resistance: draw that layer as one row of very thin elements with a very small k, and compare to the two-sets-of-nodes way.

The chip mesh, the element small tables, assembly and fixed temperatures all use the E06 program directly (../E06/chip_e06.py in the same materials:
make_mesh, element_table, assemble, fix_nodes), not one line changed; E07 only adds three kinds of boundary after assembly:
    add_flux        given heat flow (Neumann): added to f only
    add_convection  convection (Robin): one part added to K, one part to f
    add_contact     contact resistance: one set of nodes on each side of the interface, joined by one small table (split_interface first copies the nodes)
Outer edges come from E06's boundary_edges; each edge's kind is in edge_tag (edge_tags decides it from the coordinates).
Units as in E06: K in W/K, f in W, T in °C; coordinates are m in the program, printed in mm. Printed nodes count from 1, numpy counts from 0.

Usage:
  python3 chip_e07.py                         run all parts (chip mesh 0.5 mm by default; C1 and C2 refined one more level for comparison)
  python3 chip_e07.py --part bar              only the bar
  python3 chip_e07.py --part chip --no-refine only the chip's three kinds of boundary (this is the command run in the video)
  python3 chip_e07.py --part chip --r-t 1e-4  no thermal paste (change it and play, README section 5)
  python3 chip_e07.py --part chip --side-flux 5   a small 5 W part attached to the left side of the base as well (given heat flow, README section 5)
NumPy and scipy.sparse only. The penalty method is in penalty_e07.py in the same folder.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "E06"))
sys.dont_write_bytecode = True
import chip_e06 as E06          # E06's program: mesh, small tables, assembly, fixed temperatures

# ---------------------------------------------------------------- parameters new in E07 (the chip's geometry, materials and power are in E06)
H_C = 250.0        # heat transfer coefficient h_c, W/(m²·K): illustrative, the top range for strong air on aluminum fins (from empirical formulas, experiments or flow simulation)
R_T = 2.0e-5       # contact resistance between chip and base (per square meter of interface), m²·K/W: illustrative, a layer of thermal paste in between
T_AIR = 35.0       # air temperature, °C (the same as the fixed fin tip temperature in E06)
SIDE_FLUX = 0.0    # heat put in by a small part attached to the left side of the base, W (default 0: none attached)

# ---------------------------------------------------------------- parameters: the bar (same as E02)
BAR_L = 0.04       # bar length, m (4 cm)
BAR_A = 1.0e-4     # cross-section area, m² (1 cm²)
BAR_K = 200.0      # thermal conductivity, W/(m·K)
BAR_P = 80.0       # heat made by the whole bar, W
BAR_T = 20.0       # fixed temperature at the left end, °C; also the right end in B0 and the air in B3
BAR_N = 2          # number of elements
BAR_OUT = 40.0     # B2: the heat prescribed to flow out at the right end, W
BAR_HA = 2.0       # B3: h_c times A, W/K (illustrative: picked to be easy to compute)
BAR_RT = 5.0e-5    # B4: contact resistance (per square meter of interface), m²·K/W; times the cross-section back: A / R_t = 2 W/K (picked to be easy to compute)


# ---------------------------------------------------------------- unit check
# Each quantity is stored as (power of W, power of m, power of K).
DIM = {"k": (1, -1, -1), "T": (0, 0, 1), "len": (0, 1, 0), "flux": (1, -2, 0), "hc": (1, -2, -1),
       "Rt": (-1, 2, 1)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(3))


def neg(u):
    return tuple(-x for x in u)


def unit_check():
    area = dmul(DIM["len"], DIM["len"])                           # one edge: L times thickness t
    neu = dmul(DIM["flux"], area)                                 # given heat flow q L t -> W
    rob = dmul(DIM["hc"], area)                                   # convection small table h_c L t -> W/K
    con = dmul(neg(DIM["Rt"]), area)                              # contact resistance small table L t / R_t -> W/K
    jump = dmul(neg(DIM["Rt"]), DIM["T"])                         # (T1 - T2) / R_t -> W/m²
    bar = dmul(DIM["hc"], area) == dmul(area, neg(DIM["Rt"])) == (1, 0, -1)  # bar: h_c A and A / R_t are both W/K
    layer = dmul(DIM["len"], neg(DIM["Rt"])) == DIM["k"]                 # k of the thin layer = delta / R_t
    ok = neu == (1, 0, 0) and rob == con == (1, 0, -1) and jump == DIM["flux"] and bar and layer
    print("units: q L t -> W; h_c L t, L t/R_t, h_c A, A/R_t -> W/K; (T1-T2)/R_t -> W/m^2; delta/R_t -> k:",
          "OK" if ok else "FAIL")                    # at most 100 characters per line (the terminal demo uses a large font, E07 11-16)
    if not ok:
        raise SystemExit("unit mismatch")


def small(v, tol=1e-9):
    """Numbers as small as rounding errors are printed only as "< 1e-9" (as in E06: on another machine or container this line is word for word the same)."""
    return f"< {tol:.0e}".replace("e-0", "e-") if v < tol else f"= {v:.1e}"


def g(v, nd=6):
    """Print a number: drop rounding noise and -0."""
    v = 0.0 if abs(v) < 1e-9 else float(v)
    return f"{v:.{nd}g}"


# ================================================================ part 1: the bar
def bar_assemble(n=BAR_N):
    """The E03 way: n elements of equal length, each element's small table kA/h [[1, -1], [-1, 1]], heat half to each end."""
    h = BAR_L / n
    kah = BAR_K * BAR_A / h
    K = np.zeros((n + 1, n + 1))
    f = np.zeros(n + 1)
    for e in range(n):
        K[e:e + 2, e:e + 2] += kah * np.array([[1.0, -1.0], [-1.0, 1.0]])
        f[e:e + 2] += BAR_P / n / 2
    x = np.linspace(0, BAR_L, n + 1)
    return x, K, f, kah


def bar_case(case, n=BAR_N):
    """Returns K0 f0 before the boundary change, K1 f1 after, Kr rhs left after fixing the left end, and the solution T. The left end is always fixed at 20 °C (E06's fix_nodes)."""
    x, K, f, kah = bar_assemble(n)
    m = n // 2
    if case == "B4":                                   # the middle node splits in two: the left element uses m, the right one m' (number m+1, the rest shift up)
        K2 = np.zeros((n + 2, n + 2))
        f2 = np.zeros(n + 2)
        for e in range(n):
            a, b = (e, e + 1) if e < m else (e + 1, e + 2)
            K2[np.ix_([a, b], [a, b])] += kah * np.array([[1.0, -1.0], [-1.0, 1.0]])
            f2[[a, b]] += BAR_P / n / 2
        x = np.concatenate([x[:m + 1], x[m:]])
        K, f = K2, f2
    K0, f0 = K.copy(), f.copy()
    last = len(f) - 1
    fixed = np.array([0, last]) if case == "B0" else np.array([0])
    if case == "B2":
        f[last] += -BAR_OUT                            # given heat flow: inflow is positive, so 40 W flowing out means adding -40
    if case == "B3":
        K[last, last] += BAR_HA                        # out = hA T3 - hA T_air: the T3 part stays on the left side
        f[last] += BAR_HA * BAR_T                      # the T_air part is known, moved to the right side
    if case == "B4":
        c = BAR_A / BAR_RT                             # one "spring" (the small table of E01): A / R_t watts cross it per 1 K of temperature difference
        K[np.ix_([m, m + 1], [m, m + 1])] += c * np.array([[1.0, -1.0], [-1.0, 1.0]])
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, BAR_T)
    T = np.full(len(f), BAR_T)
    T[free] = np.linalg.solve(Kr, rhs)
    return dict(x=x, K0=K0, f0=f0, K1=K.copy(), f1=f.copy(), Kr=Kr, rhs=rhs, free=free, T=T, fixed=fixed, kah=kah)


def bar_exact(case, xs):
    """Exact solution: -kA T'' = q, q = P/L per meter; left end T(0) = 20."""
    kA, q, L = BAR_K * BAR_A, BAR_P / BAR_L, BAR_L
    base = lambda x, C: BAR_T + C * x - q * x ** 2 / (2 * kA)       # noqa: E731
    if case == "B0":
        return base(xs, q * L / (2 * kA))
    if case == "B1":                                   # T'(L) = 0
        return base(xs, q * L / kA)
    if case == "B2":                                   # -kA T'(L) = 40
        return base(xs, (q * L - BAR_OUT) / kA)
    if case == "B3":                                   # -kA T'(L) = hA (T(L) - 20)
        C = (q * L + BAR_HA * q * L ** 2 / (2 * kA)) / (kA + BAR_HA * L)
        return base(xs, C)
    raise ValueError(case)


def show_matrix(title, a, old=None, names=None):
    """Print a matrix; cells changed compared to old get a * after them."""
    n = a.shape[0]
    names = names or [f"node{j}" for j in range(1, n + 1)]
    print(title)
    print("          " + "".join(s.rjust(9) for s in names))
    for i in range(n):
        cells = []
        for j in range(a.shape[1]):
            mark = "*" if old is not None and abs(a[i, j] - old[i, j]) > 1e-12 else " "
            cells.append((g(a[i, j]) + mark).rjust(9))
        print(f"  {names[i]:<8s}" + "".join(cells))


def show_vector(title, v, old=None, names=None):
    names = names or [f"node{j}" for j in range(1, len(v) + 1)]
    print(title)
    print("          " + "".join(s.rjust(9) for s in names))
    cells = [(g(x) + ("*" if old is not None and abs(x - old[i]) > 1e-12 else " ")).rjust(9) for i, x in enumerate(v)]
    print("          " + "".join(cells))


def report_bar():
    print("\n=== part 1: the heated bar (same as E02: L = 4 cm, A = 1 cm^2, k = 200 W/(m K), 80 W, 2 elements) ===")
    x, K, f, kah = bar_assemble()
    print(f"element small table kA/h = {g(kah)} W/K; each element makes {g(BAR_P / BAR_N)} W, half to each end")
    show_matrix("K before any boundary condition [W/K]:", K)
    show_vector("f before any boundary condition [W]:", f)
    print("row sums of K:", " ".join(g(s) for s in K.sum(axis=1)), "(a uniform temperature costs no heat)")
    titles = {
        "B0": "B0  both ends fixed at 20 °C (E02)",
        "B1": "B1  right end insulated (given heat flow 0): nothing is added",
        "B2": f"B2  right end: given heat flow, {g(BAR_OUT)} W flowing out",
        "B3": f"B3  right end: convection to 20 °C air, h_c A = {g(BAR_HA)} W/K",
        "B4": f"B4  contact resistance R_t = {g(BAR_RT)} m^2 K/W at the middle node (A / R_t = {g(BAR_A / BAR_RT)} W/K), "
              "right end insulated",
    }
    for case in ("B0", "B1", "B2", "B3", "B4"):
        r = bar_case(case)
        print(f"\n--- {titles[case]} ---")
        names = ["node1", "node2", "node2'", "node3"] if case == "B4" else None
        allnames = names or [f"node{i + 1}" for i in range(len(r["T"]))]
        if case in ("B2", "B3", "B4"):
            show_matrix("K with this boundary (* = changed by it) [W/K]:", r["K1"], old=r["K0"], names=names)
            show_vector("f with this boundary (* = changed by it) [W]:", r["f1"], old=r["f0"], names=names)
        keep = [allnames[i] for i in r["free"]]
        gone = ", ".join(allnames[i] for i in r["fixed"])
        show_matrix(f"fix {gone} at 20 °C (its column x 20 moved to the right, its row and column crossed out):",
                    r["Kr"], names=keep)
        show_vector("right side left over:", r["rhs"], names=keep)
        T = r["T"]
        resid = r["K1"] @ T - r["f1"]                  # heat still missing in the fixed-temperature row = heat sent in there (negative means flowing out)
        print("T [°C]:", "  ".join(f"{nm} {g(t)}" for nm, t in zip(allnames, T)))
        out_left = -resid[0]
        out_right = {"B0": -resid[-1], "B1": 0.0, "B2": BAR_OUT, "B3": BAR_HA * (T[-1] - BAR_T), "B4": 0.0}[case]
        print(f"heat out: left end {g(out_left)} W, right end {g(out_right)} W, total {g(out_left + out_right)} W "
              f"(made {g(BAR_P)} W) ->", "PASS" if abs(out_left + out_right - BAR_P) < 1e-9 else "FAIL")
        if case == "B4":
            jump = T[2] - T[1]
            print(f"jump across the contact: T2' - T2 = {g(jump)} K; heat crossing it from right to left "
                  f"(T2' - T2) x A / R_t = {g(jump * BAR_A / BAR_RT)} W (the right element makes {g(BAR_P / 2)} W, "
                  "all of it must go left)")
        if case in ("B1", "B2", "B3"):
            ex = bar_exact(case, r["x"])
            print("exact at the nodes:", " ".join(g(t) for t in ex), "; max |FEM - exact| at nodes",
                  small(np.abs(ex - T).max()))
    print("\nmore elements (max |FEM - exact| over the nodes, K):")
    for case in ("B1", "B2", "B3"):
        errs = []
        for n in (2, 4, 8):
            r = bar_case(case, n)
            errs.append(f"n={n} {small(np.abs(bar_exact(case, r['x']) - r['T']).max())}")
        print(f"  {case}: " + ", ".join(errs))
    errs = []
    for n in (2, 4, 8):
        r = bar_case("B4", n)
        m = n // 2
        Tl = bar_exact("B1", r["x"])
        ex = np.concatenate([Tl[:m + 1], Tl[m + 1:] + (BAR_P / 2) * BAR_RT / BAR_A])   # right of the interface everything is higher by (P/2) R_t / A
        errs.append(f"n={n} {small(np.abs(ex - r['T']).max())}")
    print("  B4: " + ", ".join(errs) + "  (exact: the B1 curve, right half lifted by (P/2) R_t / A = "
          f"{g(BAR_P / 2 * BAR_RT / BAR_A)} K)")


# ================================================================ parts 2 and 3: the chip
# Conventions set in E06 (E06 design card v0.2, "conventions for E07"): volume elements follow E06's assemble; edge terms are added
# one by one over the outer edges given by E06.boundary_edges(elems), with each edge's kind in a label array edge_tag as long as the edges; contact resistance copies the interface nodes outside make_mesh
# (the chip side keeps the old numbers, the base side gets new ones), and the interface edge pairs go in interface_pairs.
AIR_TAGS = ("fin_side", "fin_tip", "base_top", "base_left", "base_right")   # surfaces exposed to air


def split_interface(nodes, elems, elem_mat):
    """Contact resistance has to let the temperature jump at the interface: copy the nodes on the chip's top face (the line in contact with the base).
    The chip side keeps the old numbers; the base side gets new numbers appended at the end, and the base elements are pointed to the new numbers.
    Returns the new nodes, elems and interface_pairs (M, 4): for each stretch between two neighboring interface nodes, the two facing edges on the two sides
    [chip a, chip b, base a, base b], from left to right in x."""
    (cx0, cx1, _, cy1, _) = E06.chip_blocks()[0]
    xy = nodes * 1e3
    on_line = np.flatnonzero(np.isclose(xy[:, 1], cy1) & (xy[:, 0] > cx0 - 1e-9) & (xy[:, 0] < cx1 + 1e-9))
    on_line = on_line[np.argsort(xy[on_line, 0])]
    new_id = {int(a): len(nodes) + k for k, a in enumerate(on_line)}
    elems = elems.copy()
    for e in np.flatnonzero(elem_mat == E06.SINK):
        elems[e] = [new_id.get(int(a), int(a)) for a in elems[e]]
    nodes = np.vstack([nodes, nodes[on_line]])
    pairs = [(on_line[s], on_line[s + 1], new_id[int(on_line[s])], new_id[int(on_line[s + 1])])
             for s in range(len(on_line) - 1)]
    return nodes, elems, np.array(pairs, dtype=np.int64).reshape(-1, 4)


def edge_tags(nodes, edges):
    """The kind of each outer edge (as long as edges): decided from the coordinates (mm).
    fin_tip fin tips (where E06 fixes the temperature), fin_side fin sides, base_top top of the base between fins,
    base_left / base_right the two end faces of the base (the --side-flux part is attached to the left one),
    base_bottom bottom of the base on both sides of the chip, chip the chip's bottom and two sides, interface the split interface (one edge on each side)."""
    xy = nodes * 1e3
    (cx0, cx1, _, cy1, _) = E06.chip_blocks()[0]
    y_base = E06.CHIP_H + E06.BASE_H
    y_top = y_base + E06.FIN_H
    p, q = xy[edges[:, 0]], xy[edges[:, 1]]
    ymax = np.maximum(p[:, 1], q[:, 1])
    flat = np.isclose(p[:, 1], q[:, 1])
    upright = np.isclose(p[:, 0], q[:, 0])
    tag = np.full(len(edges), "fin_side", dtype=object)
    tag[flat & np.isclose(p[:, 1], y_top)] = "fin_tip"
    tag[flat & np.isclose(p[:, 1], y_base)] = "base_top"
    tag[upright & np.isclose(p[:, 0], 0) & (ymax <= y_base + 1e-9)] = "base_left"
    tag[upright & np.isclose(p[:, 0], E06.BASE_W) & (ymax <= y_base + 1e-9)] = "base_right"
    low = ymax <= cy1 + 1e-9                         # both end points no higher than the chip's top face
    inside = (np.minimum(p[:, 0], q[:, 0]) >= cx0 - 1e-9) & (np.maximum(p[:, 0], q[:, 0]) <= cx1 + 1e-9)
    tag[low] = "chip"
    tag[low & flat & np.isclose(p[:, 1], cy1) & ~inside] = "base_bottom"
    tag[low & flat & np.isclose(p[:, 1], cy1) & inside] = "interface"
    return tag.astype(str)


def edge_length(nodes, e):
    return float(np.hypot(*(nodes[e[1]] - nodes[e[0]])))


def add_flux(f, nodes, edges, q_in, t):
    """Given heat flow (Neumann): q_in (W/m²) flows in on each edge. This is the extra term from moving the derivative in the weak form; here it is a known number,
    added straight to the right side: for an edge of length L, each of its two end points gets q_in L t / 2 (W). Not one cell of K changes."""
    f = f.copy()
    for e in edges:
        f[e] += q_in * edge_length(nodes, e) * t / 2.0
    return f


def add_convection(K, f, nodes, edges, h_c, t_air, t):
    """Convection (Robin): heat leaving the surface = h_c (T - t_air). The extra term from moving the derivative contains the unknown T:
      the h_c ∫ T v part stays on the left, added into K: a 2x2 small table h_c L t / 6 [[2, 1], [1, 2]] (W/K) for the two end points of an edge;
      the h_c t_air ∫ v part is known, added to the right side: h_c t_air L t / 2 (W) at each end point."""
    rows, cols, vals = [], [], []
    f = f.copy()
    for e in edges:
        L = edge_length(nodes, e)
        ke = h_c * L * t / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])
        rows += [e[0], e[0], e[1], e[1]]
        cols += [e[0], e[1], e[0], e[1]]
        vals += list(ke.ravel())
        f[e] += h_c * t_air * L * t / 2.0
    dK = sp.coo_matrix((vals, (rows, cols)), shape=K.shape).tocsr()
    return (K + dK).tocsr(), f


CONTACT_BLOCK = np.array([[2, 1, -2, -1], [1, 2, -1, -2], [-2, -1, 2, 1], [-1, -2, 1, 2]], dtype=float)


def add_contact(K, nodes, interface_pairs, r_t, t):
    """Contact resistance: heat flow across the interface = (T_chip - T_base) / r_t (W/m²). Each side of the interface has its own set of nodes;
    each row of interface_pairs is the two facing edges [chip a, chip b, base a, base b] (length L), given one 4x4 small table:
        L t / (6 r_t) x CONTACT_BLOCK (W/K)
    Every row adds up to 0: when both sides have the same temperature, no heat needs to cross."""
    rows, cols, vals = [], [], []
    for ids in interface_pairs:
        ke = edge_length(nodes, ids[:2]) * t / (6.0 * r_t) * CONTACT_BLOCK
        for i in range(4):
            for j in range(4):
                rows.append(ids[i])
                cols.append(ids[j])
                vals.append(ke[i, j])
    dK = sp.coo_matrix((vals, (rows, cols)), shape=K.shape).tocsr()
    return (K + dK).tocsr()


def edge_integral(nodes, edges, values):
    """Integrate a piecewise linear quantity along a set of edges: L (v_a + v_b) / 2 per edge. Returns (integral, total length), in m."""
    tot, length = 0.0, 0.0
    for e in edges:
        L = edge_length(nodes, e)
        tot += L * (values[e[0]] + values[e[1]]) / 2.0
        length += L
    return tot, length


def changed_cells(A, B):
    """Cells (row, column) where the two sparse matrices A and B have different values."""
    D = (sp.csr_matrix(A) - sp.csr_matrix(B)).tocoo()
    m = np.abs(D.data) > 1e-12 * max(abs(sp.csr_matrix(A)).max(), 1.0)
    return D.row[m], D.col[m]


def nonzero_cells(A):
    """Number of nonzero cells. In E06's right-triangle mesh, the cell for the two ends of a hypotenuse comes out as 0 (only rounding error left) and is not counted."""
    A = sp.csr_matrix(A)
    return int((np.abs(A.tocoo().data) > 1e-12 * abs(A).max()).sum())


def new_cells(A_new, A_old):
    """Number of cells that were 0 and are not 0 now (extra cells the sparse matrix has to store)."""
    A_new, A_old = sp.csr_matrix(A_new), sp.csr_matrix(A_old)
    tol = 1e-12 * abs(A_new).max()
    n = A_new.tocoo()
    keep = np.abs(n.data) > tol
    vals = np.asarray(abs(A_old).tocsr()[n.row[keep], n.col[keep]]).ravel()
    return int((vals <= tol).sum())


# ---------------------------------------------------------------- one complete computation
def solve(h, case, h_c=H_C, r_t=R_T, side_flux=SIDE_FLUX, verbose=True):
    """case: 'C0' (E06: fin tips fixed), 'C1' (air-cooled), 'C2' (air-cooled + contact resistance).
    The first steps (mesh, each element's k and q, assembly) are the same as E06's solve; then add the boundaries and solve."""
    blocks = E06.chip_blocks()
    t = E06.DEPTH * 1e-3
    nodes, elems, mat = E06.make_mesh(blocks, h)
    (cx0, cx1, cy0, cy1, _) = blocks[0]
    q_chip = E06.POWER / ((cx1 - cx0) * (cy1 - cy0) * E06.DEPTH * 1e-9)
    elem_k = np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK)
    elem_q = np.where(mat == E06.CHIP, q_chip, 0.0)
    pairs = np.zeros((0, 4), dtype=np.int64)
    if case == "C2":
        nodes, elems, pairs = split_interface(nodes, elems, mat)
    K_cond, f = E06.assemble(nodes, elems, elem_k, elem_q, t)
    edges = E06.boundary_edges(elems)
    edge_tag = edge_tags(nodes, edges)
    air = np.isin(edge_tag, AIR_TAGS)
    if side_flux:                                      # the face with the small part attached is no longer air-cooled
        air &= edge_tag != "base_left"
    groups = {"air": edges[air], "tips": edges[edge_tag == "fin_tip"], "left": edges[edge_tag == "base_left"]}
    K, steps = K_cond, []
    if side_flux:                                      # given heat flow: the small part is attached to the left side of the base
        _, Lleft = edge_integral(nodes, groups["left"], np.ones(len(nodes)))
        f_new = add_flux(f, nodes, groups["left"], side_flux / (Lleft * t), t)
        steps.append(("given flux on the left side of the base", K, K, f, f_new))
        f = f_new
    if case == "C2":
        K_new = add_contact(K, nodes, pairs, r_t, t)
        steps.append(("contact resistance between chip and base", K, K_new, f, f))
        K = K_new
    T = np.full(len(nodes), np.nan)
    if case in ("C1", "C2"):
        K_new, f_new = add_convection(K, f, nodes, groups["air"], h_c, T_AIR, t)
        steps.append(("convection on the air side", K, K_new, f, f_new))
        K, f = K_new, f_new
        fixed, free = np.array([], dtype=np.int64), np.arange(len(nodes))
        Kr, rhs = K, f
        T = spla.spsolve(K.tocsc(), f)
    else:
        y_top = max(b[3] for b in blocks) * 1e-3
        fixed = np.flatnonzero(np.isclose(nodes[:, 1], y_top))
        Kr, rhs, free = E06.fix_nodes(K, f, fixed, E06.T_TIP)
        steps.append(("fixed temperature at the fin tips (E06: moved to the right, rows and columns crossed out)",
                      K, None, f, None))
        T[fixed] = E06.T_TIP
        T[free] = spla.spsolve(Kr.tocsc(), rhs)
    r = dict(h=h, case=case, nodes=nodes, elems=elems, mat=mat, pairs=pairs, edges=edges, edge_tag=edge_tag,
             elem_k=elem_k, elem_q=elem_q,
             K_cond=K_cond, K=K, f=f, Kr=Kr, rhs=rhs, T=T, fixed=fixed, free=free, groups=groups, t=t,
             q_chip=q_chip, h_c=h_c, r_t=r_t, side_flux=side_flux, steps=steps)
    if verbose:
        report_chip(r)
    return r


def report_chip(r):
    nodes, K, T, t = r["nodes"], r["K"], r["T"], r["t"]
    xy = nodes * 1e3
    n = len(nodes)
    # part 3: at most 100 characters per line (E07 11-16: the terminal demo uses a large font; one thing per line, details indented on the next line)
    title = {"C0": "C0  E06: fin tips fixed at 35 °C, every other edge insulated",
             "C1": f"C1  air side: convection, h_c = {g(r['h_c'])} W/(m^2 K), air {g(T_AIR)} °C; nothing fixed",
             "C2": f"C2  C1 + contact resistance chip/base, R_t = {g(r['r_t'])} m^2 K/W"}[r["case"]]
    print(f"\n--- {title}; mesh h = {r['h']:g} mm ---")
    print(f"nodes: {n}   elements: {len(r['elems'])}")
    if r["case"] == "C2":
        print(f"  chip top copied: {len(r['pairs']) + 1} extra nodes on the base side, "
              f"numbered {n - len(r['pairs'])} ... {n}")
    _, L_air = edge_integral(nodes, r["groups"]["air"], np.ones(n))
    print(f"edges cooled by air: {len(r['groups']['air'])}, total length {L_air * 1e3:g} mm "
          f"(x depth {E06.DEPTH:g} mm = {L_air * t * 1e4:g} cm^2)")
    print(f"  fin-tip edges: {len(r['groups']['tips'])}")
    for (name, K0, K1, f0, f1) in r["steps"]:
        print(f"{name}:")
        if K1 is None:                                 # fixed temperature: the E06 way, cross out the rows and columns directly
            print(f"  {len(r['fixed'])} rows and columns crossed out, {len(r['free'])} unknowns left")
            print(f"  nonzero cells {nonzero_cells(K0)} -> {nonzero_cells(r['Kr'])}")
            continue
        rr, _ = changed_cells(K1, K0)
        df = np.flatnonzero(np.abs(f1 - f0) > 1e-12 * max(np.abs(f1).max(), 1.0))
        print(f"  K cells changed {len(rr)} (in {len(np.unique(rr))} rows), f entries changed {len(df)}")
        print(f"  nonzero cells {nonzero_cells(K0)} -> {nonzero_cells(K1)}, "
              f"cells that were 0 before {new_cells(K1, K0)}")
    Kr = sp.csr_matrix(r["Kr"])
    sym = abs(Kr - Kr.T).max()
    print(f"K symmetric after all boundary conditions: max |K - K^T| {small(sym, 1e-12)} ->",
          "PASS" if sym < 1e-9 * abs(Kr).max() else "FAIL")
    _, f_cond = E06.assemble(nodes, r["elems"], r["elem_k"], r["elem_q"], t)
    gen = f_cond.sum()                                 # heat made by the chip (W)
    gen_all = gen + r["side_flux"]
    if r["case"] == "C0":
        resid = K @ T - r["f"]
        out = -resid[r["fixed"]].sum()
        print(f"energy: generated {gen_all:.6f} W")
        print(f"  out through the fixed fin tips {out:.6f} W, relative difference "
              f"{small(abs(out - gen_all) / gen_all)} ->", "PASS" if abs(out - gen_all) < 1e-9 * gen_all else "FAIL")
    else:
        conv, _ = edge_integral(nodes, r["groups"]["air"], r["h_c"] * (T - T_AIR))
        out = conv * t
        print(f"energy: generated {gen_all:.6f} W")
        print(f"  carried away by the air, sum h_c (T - T_air) dA = {out:.6f} W")
        print(f"  relative difference {small(abs(out - gen_all) / gen_all)} ->",
              "PASS" if abs(out - gen_all) < 1e-9 * gen_all else "FAIL")
        ts, _ = edge_integral(nodes, r["groups"]["air"], T)
        mean_s = ts / L_air
        est = gen_all / (r["h_c"] * L_air * t)
        print(f"hand estimate: mean surface temperature - air = P / (h_c A)")
        print(f"  = {g(gen_all)} / ({g(r['h_c'])} x {L_air * t:.6g}) = {est:.3f} K; FEM: {mean_s - T_AIR:.3f} K ->",
              "PASS" if abs(mean_s - T_AIR - est) < 1e-9 * est else "FAIL")
        parts = []
        for tags, name in ((("fin_side",), "fin sides"), (("fin_tip",), "fin tips"),
                           (("base_top",), "base top between fins"), (("base_left", "base_right"), "base ends")):
            sel = np.isin(r["edge_tag"], tags)
            if r["side_flux"]:
                sel &= r["edge_tag"] != "base_left"
            val, Ls = edge_integral(nodes, r["edges"][sel], r["h_c"] * (T - T_AIR))
            parts.append(f"{name} {val * t:.3f} W over {Ls * 1e3:g} mm")
        print("heat to the air by surface:")
        print("  " + "; ".join(parts[:2]))
        print("  " + "; ".join(parts[2:]))
        tt, Lt = edge_integral(nodes, r["groups"]["tips"], T)
        print(f"fin-tip mean temperature {tt / Lt:.3f} °C")
        print("  fin-root mean temperatures (left to right): " + " ".join(f"{v:.2f}" for v in fin_root_means(r)))
    if r["case"] == "C2":
        p = r["pairs"]
        chip = np.append(p[:, 0], p[-1, 1])            # chip-side nodes on the interface (left to right)
        base = np.append(p[:, 2], p[-1, 3])            # the facing base-side nodes
        jump = T[chip] - T[base]                       # chip side - base side
        xs = nodes[chip, 0]
        integ = np.sum((xs[1:] - xs[:-1]) * (jump[1:] + jump[:-1]) / 2.0)
        cross = integ / r["r_t"] * t
        mean_jump = integ / (xs[-1] - xs[0])
        est = gen * r["r_t"] / (E06.CHIP_W * 1e-3 * t)
        print(f"contact: heat crossing the interface {cross:.6f} W ->", "PASS" if abs(cross - gen) < 1e-9 * gen else "FAIL")
        print(f"  (chip makes {gen:.6f} W; its other faces are insulated, so all of it must cross)")
        print(f"temperature jump chip - base: mean {mean_jump:.4f} K")
        print(f"  hand estimate P R_t / (w t) = {est:.4f} K ->", "PASS" if abs(mean_jump - est) < 1e-9 * est else "FAIL")
        print(f"  middle {jump[len(jump) // 2]:.3f} K, ends {jump[0]:.3f} / {jump[-1]:.3f} K")
    imax = int(np.nanargmax(T))
    print(f"max temperature {np.nanmax(T):.3f} °C at node {imax + 1} (x = {xy[imax, 0]:g} mm, y = {xy[imax, 1]:g} mm)")
    print(f"  min temperature {np.nanmin(T):.3f} °C")


def fin_root_means(r):
    xy, T = r["nodes"] * 1e3, r["T"]
    y_root = E06.CHIP_H + E06.BASE_H
    pitch = (E06.BASE_W - E06.FIN_W) / (E06.FIN_N - 1)
    out = []
    for k in range(E06.FIN_N):
        x0 = k * pitch
        m = np.isclose(xy[:, 1], y_root) & (xy[:, 0] > x0 - 1e-9) & (xy[:, 0] < x0 + E06.FIN_W + 1e-9)
        o = np.argsort(xy[m, 0])
        xs, ts = xy[m, 0][o], T[m][o]
        out.append(np.sum((xs[1:] - xs[:-1]) * (ts[1:] + ts[:-1]) / 2) / E06.FIN_W)   # trapezoid rule (not np.trapezoid: that only exists from NumPy 2.0)
    return out


# ---------------------------------------------------------------- part 2: one edge, one stretch of interface
def report_edge(h):
    print(f"\n=== part 2: one boundary edge and one piece of the interface (mesh h = {h:g} mm) ===")
    t = E06.DEPTH * 1e-3
    nodes, elems, mat = E06.make_mesh(E06.chip_blocks(), h)
    nodes, elems, pairs = split_interface(nodes, elems, mat)
    xy = nodes * 1e3
    edges = E06.boundary_edges(elems)
    tips = edges[edge_tags(nodes, edges) == "fin_tip"]
    e = tips[np.argsort(xy[tips[:, 0], 0])[0]]         # first edge of the tip of the leftmost fin
    e = e[np.argsort(xy[e, 0])]
    L = edge_length(nodes, e)
    print(f"edge on the tip of the left fin: nodes {e[0] + 1} ({xy[e[0], 0]:g}, {xy[e[0], 1]:g}) and "
          f"{e[1] + 1} ({xy[e[1], 0]:g}, {xy[e[1], 1]:g}) mm, length L = {L * 1e3:g} mm, depth t = {E06.DEPTH:g} mm")
    ke = H_C * L * t / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])
    print(f"  convection: small table h_c L t / 6 x [[2, 1], [1, 2]] = [[{g(ke[0, 0], 4)}, {g(ke[0, 1], 4)}], "
          f"[{g(ke[1, 0], 4)}, {g(ke[1, 1], 4)}]] W/K")
    print(f"  convection: added to f, h_c T_air L t / 2 = {g(H_C * T_AIR * L * t / 2, 4)} W at each of the two nodes")
    print(f"  given flux q (W/m^2) instead: q L t / 2 = q x {g(L * t / 2, 4)} m^2 at each node, K unchanged")
    K_cond, _ = E06.assemble(nodes, elems, np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK), np.zeros(len(elems)), t)
    d = K_cond.diagonal()
    print(f"  conduction at these nodes: diagonal {g(d[e[0]], 4)}, {g(d[e[1]], 4)} W/K; between them "
          f"{g(K_cond[e[0], e[1]], 4)} W/K (convection adds + {g(ke[0, 1], 4)}; that cell was already stored)")
    ids = pairs[np.argmin(np.abs(xy[pairs[:, 0], 0] - E06.BASE_W / 2))]   # the stretch at the very middle of the chip (from x = 26 mm)
    Lc = edge_length(nodes, ids[:2])
    c = Lc * t / (6.0 * R_T)
    print(f"interface piece under the middle of the chip: chip-side nodes {ids[0] + 1}, {ids[1] + 1}; "
          f"base-side nodes {ids[2] + 1}, {ids[3] + 1} (same places: x = {xy[ids[0], 0]:g} and "
          f"{xy[ids[1], 0]:g} mm, y = {xy[ids[0], 1]:g} mm)")
    print(f"  contact: small table L t / (6 R_t) x [[2, 1, -2, -1], [1, 2, -1, -2], [-2, -1, 2, 1], [-1, -2, 1, 2]] "
          f"(order: chip a, chip b, base a, base b), L t / (6 R_t) = {g(c, 5)} W/K")
    print(f"  conduction diagonal there: {g(d[ids[0]], 4)} W/K (chip side), {g(d[ids[2]], 4)} W/K (base side)")


# ---------------------------------------------------------------- part 3: the three kinds of boundary together
def report_all_chip(h, refine, h_c, r_t, side_flux, save):
    print(f"\n=== part 3: chip + heat sink (E06 geometry; chip {g(E06.POWER)} W, air {g(T_AIR)} °C) ===")
    res = {case: solve(h, case, h_c, r_t, side_flux) for case in ("C0", "C1", "C2")}
    if save:
        out = {}
        for case, r in res.items():
            out[f"{case}_nodes_mm"] = (r["nodes"] * 1e3).astype(np.float32)
            out[f"{case}_elems"] = r["elems"].astype(np.int32)
            out[f"{case}_mat"] = r["mat"].astype(np.int8)
            out[f"{case}_T"] = r["T"]
            out[f"{case}_pairs"] = r["pairs"].astype(np.int32)
            out[f"{case}_edges"] = r["edges"].astype(np.int32)
            out[f"{case}_edge_tag"] = r["edge_tag"]
            out[f"{case}_fixed"] = r["fixed"].astype(np.int32)
            out[f"{case}_air_edges"] = r["groups"]["air"].astype(np.int32)
            out[f"{case}_tip_edges"] = r["groups"]["tips"].astype(np.int32)
            Kc = sp.csr_matrix(r["K_cond"]).tocoo()
            keep = np.abs(Kc.data) > 1e-12 * abs(Kc).max()
            out[f"{case}_Kcond_rows"], out[f"{case}_Kcond_cols"] = Kc.row[keep].astype(np.int32), Kc.col[keep].astype(np.int32)
            for i, (name, K0, K1, f0, f1) in enumerate(r["steps"]):
                out[f"{case}_step{i}_name"] = np.array(name)
                if K1 is None:
                    continue
                rr, cc = changed_cells(K1, K0)
                out[f"{case}_step{i}_rows"], out[f"{case}_step{i}_cols"] = rr.astype(np.int32), cc.astype(np.int32)
                out[f"{case}_step{i}_new"] = np.array(new_cells(K1, K0))
                out[f"{case}_step{i}_f"] = np.flatnonzero(np.abs(f1 - f0) > 1e-12 * max(np.abs(f1).max(), 1.0)).astype(np.int32)
        out["blocks_mm"] = np.array([b[:4] for b in E06.chip_blocks()])
        out["params"] = np.array([h, h_c, r_t, side_flux, T_AIR, E06.POWER])
        np.savez_compressed(save, **out)
        print(f"\nsaved {os.path.basename(save)}")
    print("\nsummary (mesh h = %g mm): max temperature C0 %.3f, C1 %.3f, C2 %.3f °C" %
          (h, np.nanmax(res["C0"]["T"]), res["C1"]["T"].max(), res["C2"]["T"].max()))
    print(f"  C1 - C0 = {res['C1']['T'].max() - np.nanmax(res['C0']['T']):+.3f} K; "
          f"C2 - C1 = {res['C2']['T'].max() - res['C1']['T'].max():+.3f} K")
    if refine:
        r1 = solve(h / 2, "C1", h_c, r_t, side_flux, verbose=False)
        r2 = solve(h / 2, "C2", h_c, r_t, side_flux, verbose=False)
        print(f"mesh refinement h = {h:g} -> {h / 2:g} mm: max temperature C1 {res['C1']['T'].max():.3f} -> "
              f"{r1['T'].max():.3f} °C, C2 {res['C2']['T'].max():.3f} -> {r2['T'].max():.3f} °C")
    return res


# ---------------------------------------------------------------- part 4: one fin, compared to the 1D fin formula
FIN_T_ROOT = 90.0  # fixed temperature at the root, °C (illustrative: in C1 the roots of the two middle fins are about 93 °C)


def fin_check(h, h_c=H_C):
    """One fin (FIN_W thick, FIN_H high, aluminum): root fixed at FIN_T_ROOT, both sides and the tip air-cooled. Mesh, small tables, assembly
    and fixed temperatures again use the E06 functions (blocks with one rectangle). The 1D fin formula (with convection at the tip too):
    m = sqrt(h_c P / (k A_c)), P the perimeter of the cross-section, A_c its area; in the 2D model the cross-section is FIN_W x t, and the perimeter counts only the two sides, 2 t."""
    t = E06.DEPTH * 1e-3
    blocks = [(0.0, E06.FIN_W, 0.0, E06.FIN_H, E06.SINK)]
    nodes, elems, mat = E06.make_mesh(blocks, h)
    K, f = E06.assemble(nodes, elems, np.full(len(elems), E06.K_SINK), np.zeros(len(elems)), t)
    edges = E06.boundary_edges(elems)
    p, q = nodes[edges[:, 0]], nodes[edges[:, 1]]
    root = np.isclose(p[:, 1], 0) & np.isclose(q[:, 1], 0)
    Kc, fc = add_convection(K, f, nodes, edges[~root], h_c, T_AIR, t)
    fixed = np.flatnonzero(np.isclose(nodes[:, 1], 0))
    Kr, rhs, free = E06.fix_nodes(Kc, fc, fixed, FIN_T_ROOT)
    T = np.full(len(nodes), FIN_T_ROOT)
    T[free] = spla.spsolve(Kr.tocsc(), rhs)
    q_root = (Kc @ T - fc)[fixed].sum()            # heat still missing in the rows of the root nodes = heat sent in through the root, W
    w, L, k = E06.FIN_W * 1e-3, E06.FIN_H * 1e-3, E06.K_SINK
    m = np.sqrt(h_c * 2 * t / (k * w * t))
    a = h_c / (m * k)
    th = FIN_T_ROOT - T_AIR
    q1d = np.sqrt(h_c * 2 * t * k * w * t) * th * (np.sinh(m * L) + a * np.cosh(m * L)) / (np.cosh(m * L) + a * np.sinh(m * L))
    tip1d = T_AIR + th / (np.cosh(m * L) + a * np.sinh(m * L))
    tip = T[np.isclose(nodes[:, 1], L)].mean()
    return dict(h=h, mL=m * L, q=q_root, q1d=q1d, tip=tip, tip1d=tip1d, bi=h_c * (w / 2) / k)


def report_fin(h):
    print(f"\n=== part 4: one fin alone vs the 1-D fin formula (root fixed at {g(FIN_T_ROOT)} °C, "
          f"sides and tip cooled, h_c = {g(H_C)}, air {g(T_AIR)} °C) ===")
    for hh in (h, h / 2):
        r = fin_check(hh)
        print(f"mesh h = {hh:g} mm: heat in at the root {r['q']:.4f} W, 1-D formula {r['q1d']:.4f} W, "
              f"difference {100 * (r['q'] - r['q1d']) / r['q1d']:+.3f} %; "
              f"tip temperature {r['tip']:.3f} °C, 1-D formula {r['tip1d']:.3f} °C")
    print(f"  m L = {r['mL']:.4f}; h_c (w/2) / k = {r['bi']:.5f} (small: the temperature hardly changes across "
          f"the fin's thickness, so the 1-D formula applies)")


# ---------------------------------------------------------------- part 5: another way: treat that layer as one row of very thin elements
def layer_model(delta_mm, h=None, h_c=H_C, r_t=R_T):
    """No split nodes and no interface small table: instead the layer between chip and base is really drawn as one row of elements of thickness delta, k = delta / R_t
    (the same resistance: a layer of thickness delta and conductivity k has a resistance per square meter of delta / k). Mesh: first copy the nodes as in split_interface,
    then move the whole base side (all nodes used by base elements) up by delta, and fill each stretch of the gap with two triangles."""
    h = h or E06.H_MESH
    t = E06.DEPTH * 1e-3
    blocks = E06.chip_blocks()
    nodes, elems, mat = E06.make_mesh(blocks, h)
    (cx0, cx1, cy0, cy1, _) = blocks[0]
    q_chip = E06.POWER / ((cx1 - cx0) * (cy1 - cy0) * E06.DEPTH * 1e-9)
    nodes, elems, pairs = split_interface(nodes, elems, mat)
    edges = E06.boundary_edges(elems)
    air = edges[np.isin(edge_tags(nodes, edges), AIR_TAGS)]        # first pick out the air-cooled edges from the coordinates before the move
    up = np.unique(elems[mat == E06.SINK])
    nodes = nodes.copy()
    nodes[up, 1] += delta_mm * 1e-3
    layer = [(a, b, bb) for (a, b, aa, bb) in pairs] + [(a, bb, aa) for (a, b, aa, bb) in pairs]
    elems = np.vstack([elems, np.array(layer, dtype=np.int64)])
    k_layer = delta_mm * 1e-3 / r_t
    elem_k = np.concatenate([np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK), np.full(len(layer), k_layer)])
    elem_q = np.concatenate([np.where(mat == E06.CHIP, q_chip, 0.0), np.zeros(len(layer))])
    K, f = E06.assemble(nodes, elems, elem_k, elem_q, t)
    K, f = add_convection(K, f, nodes, air, h_c, T_AIR, t)
    T = spla.spsolve(K.tocsc(), f)
    ang = E06.angles_deg(nodes, elems[len(mat):]).min()
    return dict(delta=delta_mm, k=k_layer, T=T, ang=ang, n_extra=len(layer))


def report_layer():
    print(f"\n=== part 5: the same layer drawn as a row of thin elements, k = delta / R_t (R_t = {g(R_T)} m^2 K/W) ===")
    ref = solve(E06.H_MESH, "C2", verbose=False)["T"].max()
    print(f"contact resistance with two sets of nodes (C2): max temperature {ref:.3f} °C")
    for d in (0.05, 0.005):
        r = layer_model(d)
        print(f"layer {d * 1e3:g} um thick, k = {g(r['k'], 4)} W/(m K): {r['n_extra']} extra thin triangles "
              f"({E06.H_MESH:g} mm long, {d:g} mm tall), smallest angle {r['ang']:.2f} deg; "
              f"max temperature {r['T'].max():.3f} °C (C2 {ref:.3f})")


# ---------------------------------------------------------------- main program
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "bar", "edge", "chip", "fin", "layer"], default="all")
    p.add_argument("--h", type=float, default=E06.H_MESH, help="mesh size [mm]")
    p.add_argument("--h-c", type=float, default=H_C, help="convection coefficient h_c [W/(m^2 K)]")
    p.add_argument("--r-t", type=float, default=R_T, help="contact resistance R_t [m^2 K/W]")
    p.add_argument("--side-flux", type=float, default=SIDE_FLUX, help="heat put in through the left side of the base [W]")
    p.add_argument("--no-refine", action="store_true", help="skip the finer mesh")
    p.add_argument("--save-npz", default=None, help="save the chip results here (for pictures)")
    a = p.parse_args(argv)
    unit_check()
    if a.part in ("all", "bar"):
        report_bar()
    if a.part in ("all", "edge"):
        report_edge(a.h)
    if a.part in ("all", "chip"):
        report_all_chip(a.h, not a.no_refine, a.h_c, a.r_t, a.side_flux, a.save_npz)
    if a.part in ("all", "fin"):
        report_fin(a.h)
    if a.part in ("all", "layer"):
        report_layer()


if __name__ == "__main__":
    main()
