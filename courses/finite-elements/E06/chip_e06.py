# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E06: 2D steady heat conduction in a heated chip + heat sink, linear triangle elements, fixed temperatures only.

    y ^        fin tips: fixed temperature T_TIP (a simplification in E06; E07 replaces it with convection)
      |   ||    ||    ||    ||    ||    ||      <- 6 fins (aluminum)
      |   ||    ||    ||    ||    ||    ||
      |  ==================================     <- base (aluminum)
      |              [ chip ]                   <- chip (silicon), heats evenly inside
      +-------------------------------------> x
    All the other outer edges are insulated (no heat in or out).

2D model = this cross-section stretched by DEPTH (thickness t) perpendicular to the picture.
The chip's power becomes a volume heat source q = POWER / (chip width x chip height x t), in W/m^3;
heat made in one element = q x area x t, in W. The big table K is in W/K, the right side f in W, the temperature T in °C.

Five steps as in E03; the core is the six functions below (step 2 has two), each covered in its own part of the video:
  1. make_mesh        mesh: node table nodes, element table elems, each element's material
  2. element_table    3x3 small table of one triangle element
     element_heat     heat made in one element, shared to its three corners
  3. assemble         add each element into the big table K (a sparse matrix) and the right side f
  4. fix_nodes        nodes with known temperature: known columns times T move right, then cross out those rows and columns
  5. solve            solve the system that is left and put the known temperatures back

What the program stores (the topic of E06):
  nodes    node table, row n is the (x, y) of node n, in m
  elems    element table, row e is the three node numbers of element e: local 1, 2, 3 (program index 0, 1, 2) -> global node numbers, counterclockwise
  elem_k   each element's own thermal conductivity (chip elements are silicon, the rest aluminum)
  elem_q   each element's own volume heat source (nonzero only in chip elements)
  K        sparse matrix (scipy.sparse), stores only the cells where "two nodes share some element"
Numbering: in the program nodes and elements are counted from 0 (the Python habit); printed +1.

Usage:
  python3 chip_e06.py                   default: compute once on a 0.5 mm mesh, then refine to 0.25 mm and compare
  python3 chip_e06.py --no-refine       only the 0.5 mm pass (this is the command run in the video)
  python3 chip_e06.py --part tiny       two small squares, four triangles: the node table, element table and big table grow one element at a time
  python3 chip_e06.py --part bad        bad elements: a flipped triangle, a too-flat triangle, a quadrilateral with corners out of order
  python3 chip_e06.py --k-chip 1        change it and play: a chip made of a very poor conductor (README section 4)
  python3 chip_e06.py --save-npz F      save the mesh and temperatures of the 0.5 mm pass (for pictures)
NumPy and scipy.sparse only; the mesh is generated here (no meshing software).
"""
import argparse

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

# ---------------------------------------------------------------- parameters (change them here)
# Geometry, in mm (converted to m in make_mesh). All must be whole multiples of the mesh size.
BASE_W = 52.0      # base width
BASE_H = 4.0       # base thickness
CHIP_W = 16.0      # chip width (centered, attached under the base)
CHIP_H = 2.0       # chip thickness (for illustration: real silicon dies are mostly 0.3–0.8 mm; thicker here so it shows in the picture)
FIN_N = 6          # number of fins (the two outer ones line up with the base edges, evenly spaced)
FIN_W = 2.0        # thickness of each fin
FIN_H = 20.0       # fin height
DEPTH = 20.0       # thickness t: length perpendicular to the picture, mm (the chip counts as 16 mm x 20 mm)
# Materials, power, temperatures
K_CHIP = 150.0     # thermal conductivity of silicon, W/(m·K)
K_SINK = 200.0     # thermal conductivity of aluminum alloy, W/(m·K)
POWER = 65.0       # total heat made by the chip, W
T_TIP = 35.0       # fixed temperature at the fin tips, °C
H_MESH = 0.5       # mesh size, mm (each small square is cut into two triangles)

CHIP, SINK = 0, 1  # material numbers
MAT_NAME = {CHIP: "chip", SINK: "sink"}


# ---------------------------------------------------------------- unit check
# Each quantity is stored as (power of W, power of m, power of K). Temperature differences are in K (1 °C apart is 1 K apart).
DIM = {"k": (1, -1, -1), "t": (0, 1, 0), "slope": (0, -1, 0), "area": (0, 2, 0),
       "T": (0, 0, 1), "P": (1, 0, 0), "len": (0, 1, 0), "q": (1, -3, 0)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(3))


def unit_check():
    inv_len = tuple(-x for x in DIM["len"])
    q = dmul(DIM["P"], inv_len, inv_len, inv_len)                       # q = P / (width x height x thickness)
    table = dmul(DIM["k"], DIM["t"], DIM["area"], DIM["slope"], DIM["slope"])   # small table: k t x area x slope x slope
    heat = dmul(DIM["q"], DIM["area"], DIM["t"])                        # heat of one element: q x area x thickness
    ok = q == DIM["q"] and table == (1, 0, -1) and dmul(table, DIM["T"]) == heat == (1, 0, 0)
    print("unit check: q = P/(w*h*t) -> W/m^3; table k*t*area*slope*slope -> W/K; "
          "table * T -> W; q*area*t -> W:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ---------------------------------------------------------------- geometry
def chip_blocks():
    """Chip, base, fins: a list of rectangles (x0, x1, y0, y1, material), in mm. The chip's bottom face is at y = 0."""
    cx0 = (BASE_W - CHIP_W) / 2
    out = [(cx0, cx0 + CHIP_W, 0.0, CHIP_H, CHIP),
           (0.0, BASE_W, CHIP_H, CHIP_H + BASE_H, SINK)]
    pitch = (BASE_W - FIN_W) / (FIN_N - 1)
    y0 = CHIP_H + BASE_H
    for n in range(FIN_N):
        out.append((n * pitch, n * pitch + FIN_W, y0, y0 + FIN_H, SINK))
    return out


def tiny_blocks():
    """--part tiny: two 1 mm squares, the left one chip (silicon), the right one aluminum."""
    return [(0.0, 1.0, 0.0, 1.0, CHIP), (1.0, 2.0, 0.0, 1.0, SINK)]


# ======================================================= the five steps of finite elements (shown one by one in the video)
# 1. mesh
def make_mesh(blocks, h):
    """Lay down h x h graph paper, keep the squares inside the parts, cut each one along a diagonal into two triangles.

    nodes: row n is the (x, y) of node n, in m; numbered bottom to top, left to right within a row.
    elems: row e is the three node numbers of element e (local 1, 2, 3, counterclockwise).
    elem_mat: each element's material (CHIP or SINK).
    """
    squares = []                     # squares kept: (column, row, material)
    for (x0, x1, y0, y1, m) in blocks:
        for j in range(round(y0 / h), round(y1 / h)):
            for i in range(round(x0 / h), round(x1 / h)):
                squares.append((i, j, m))
    squares.sort(key=lambda s: (s[1], s[0]))          # bottom to top, left to right
    corners = sorted({(j + dj, i + di) for (i, j, _) in squares
                      for dj in (0, 1) for di in (0, 1)})
    number = {c: n for n, c in enumerate(corners)}    # grid point -> node number
    nodes = np.array([(i * h, j * h) for (j, i) in corners]) * 1e-3
    elems, elem_mat = [], []
    for (i, j, m) in squares:
        a, b = number[(j, i)], number[(j, i + 1)]          # bottom left, right
        c, d = number[(j + 1, i + 1)], number[(j + 1, i)]  # top right, left
        elems += [(a, b, c), (a, c, d)]                    # split on diagonal
        elem_mat += [m, m]
    return nodes, np.array(elems), np.array(elem_mat)


# 2. one element
def element_table(xy, k, t):
    """3x3 small table of a linear triangle, W/K; xy: corner coords (m).

    All three shape functions are flat tilted planes, same slope everywhere,
    so each small-table cell = k t x area x (dot product of two slopes).
    """
    x, y = xy[:, 0], xy[:, 1]
    # area: positive when the corners go counterclockwise
    area = 0.5 * ((x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]))
    # x and y slopes of the three shape functions
    sx = np.array([y[1] - y[2], y[2] - y[0], y[0] - y[1]]) / (2 * area)
    sy = np.array([x[2] - x[1], x[0] - x[2], x[1] - x[0]]) / (2 * area)
    ke = k * t * area * (np.outer(sx, sx) + np.outer(sy, sy))
    return ke, area


def element_heat(area, q, t):
    """Heat made in one element, q x area x t (W), a third per corner."""
    return np.full(3, q * area * t / 3)


# 3. assembly
def assemble(nodes, elems, elem_k, elem_q, t, show=None):
    """One element at a time: compute its small table and log its 3x3 = nine numbers onto rows and columns of the big table.

    Most cells of the big table are always 0, so instead of laying out a big table full of zeros first, we keep a log:
    each entry records (row, column, how much); at the end scipy gets the log, and entries in the same cell
    add up. Only cells that appear in the log are stored: that is a sparse matrix.
    """
    n = len(nodes)
    rows, cols, vals = [], [], []
    f = np.zeros(n)
    for e in range(len(elems)):
        g = elems[e]                 # local 1, 2, 3 -> 3 global node numbers
        ke, area = element_table(nodes[g], elem_k[e], t)
        for i in range(3):
            for j in range(3):
                rows.append(g[i])    # row g[i]
                cols.append(g[j])    # column g[j]
                vals.append(ke[i, j])    # add small table row i, column j
        f[g] += element_heat(area, elem_q[e], t)
        if show:                     # prints in the demo only
            show(e, g, ke, rows, cols, vals, n)
    # entries in the same cell add up here
    K = sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    return K, f


# 4. nodes with known temperature
def fix_nodes(K, f, fixed, t_fixed):
    """Known-T columns times T go right; then cross out their rows and columns.

    t_fixed is one number (all equally hot) or one number per node.
    Crossed-out rows miss "heat taken out there"; get it later from f - K T.
    """
    free = np.setdiff1d(np.arange(K.shape[0]), fixed)
    t_fixed = np.broadcast_to(np.asarray(t_fixed, float), (len(fixed),))
    rhs = f[free] - K[free][:, fixed] @ t_fixed
    return K[free][:, free], rhs, free


# 5. solve
def solve(h, k_chip=K_CHIP, power=POWER, blocks=None):
    """The five steps: mesh, k and q per element, assemble, fix, solve."""
    blocks = chip_blocks() if blocks is None else blocks
    t = DEPTH * 1e-3
    nodes, elems, mat = make_mesh(blocks, h)
    (cx0, cx1, cy0, cy1, _) = blocks[0]
    q_chip = power / ((cx1 - cx0) * (cy1 - cy0) * DEPTH * 1e-9)    # W/m^3
    elem_k = np.where(mat == CHIP, k_chip, K_SINK)    # each element's own k
    elem_q = np.where(mat == CHIP, q_chip, 0.0)       # each element's own q
    K, f = assemble(nodes, elems, elem_k, elem_q, t)
    y_top = max(b[3] for b in blocks) * 1e-3
    fixed = np.flatnonzero(np.isclose(nodes[:, 1], y_top))    # fin tips
    Kr, rhs, free = fix_nodes(K, f, fixed, T_TIP)
    T = np.full(len(nodes), T_TIP)
    T[free] = spla.spsolve(Kr.tocsc(), rhs)          # solve the sparse system
    return dict(h=h, nodes=nodes, elems=elems, mat=mat, elem_k=elem_k,
                elem_q=elem_q, K=K, f=f, fixed=fixed, free=free, Kr=Kr, T=T,
                q_chip=q_chip, t=t, power=power, k_chip=k_chip, blocks=blocks)


# ================================================================ printing and self-checks (the video looks at the output, not this code)
def mm(v):
    return v * 1e3


def num(v, w=6):
    """For printing: drop the minus sign of -0.00."""
    return f"{np.round(v, 9) + 0.0:{w}.2f}"


def boundary_edges(elems):
    """Outer edges: edges that belong to only one triangle; returns (M, 2) node numbers (each edge in its triangle's counterclockwise direction). Used for pictures and for the edge terms in E07."""
    count = {}
    for g in elems:
        for a, b in ((g[0], g[1]), (g[1], g[2]), (g[2], g[0])):
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, []) + [(a, b)]
    return np.array([v[0] for v in count.values() if len(v) == 1])


def angles_deg(nodes, elems):
    p = nodes[elems]                                     # (E, 3, 2)
    out = []
    for i in range(3):
        u = p[:, (i + 1) % 3] - p[:, i]
        v = p[:, (i + 2) % 3] - p[:, i]
        c = (u * v).sum(1) / np.linalg.norm(u, axis=1) / np.linalg.norm(v, axis=1)
        out.append(np.degrees(np.arccos(np.clip(c, -1, 1))))
    return np.array(out).T                               # (E, 3)


def min_angle_deg(nodes, elems):
    return angles_deg(nodes, elems).min()


def fin_root_estimate(r):
    """Rough estimate: with the fin sides insulated and the tip temperature fixed, a fin's "temperature averaged across its width" is a straight line in height,
    so average temperature rise at the root = heat carried by this fin x FIN_H / (k w t). The 6 fins together carry the total power,
    so the mean of the 6 average root rises = P FIN_H / (N k w t)."""
    nodes, T = mm(r["nodes"]), r["T"]
    y_root = CHIP_H + BASE_H
    pitch = (BASE_W - FIN_W) / (FIN_N - 1)
    rises = []
    for n in range(FIN_N):
        x0 = n * pitch
        m = np.isclose(nodes[:, 1], y_root) & (nodes[:, 0] > x0 - 1e-9) & (nodes[:, 0] < x0 + FIN_W + 1e-9)
        order = np.argsort(nodes[m, 0])
        xs, ts = nodes[m, 0][order], T[m][order]
        mean = np.sum((ts[1:] + ts[:-1]) / 2 * np.diff(xs)) / FIN_W     # average across the width (trapezoid rule)
        rises.append(mean - T_TIP)
    est = r["power"] * FIN_H * 1e-3 / (FIN_N * K_SINK * FIN_W * 1e-3 * r["t"])
    return np.array(rises), est


def node_in_chip(p, blocks):
    (x0, x1, y0, y1, _) = blocks[0]
    return x0 - 1e-9 <= p[0] <= x1 + 1e-9 and y0 - 1e-9 <= p[1] <= y1 + 1e-9


def small(v, tol):
    """For printing: rounding errors smaller than tol are written only as "< tol" (the last digits differ between machines)."""
    return f"< {tol:.0e}" if v < tol else f"= {v:.1e}"


def report(r):
    nodes, elems, mat, K, f, T, fixed = r["nodes"], r["elems"], r["mat"], r["K"], r["f"], r["T"], r["fixed"]
    n, ne = len(nodes), len(elems)
    print(f"\n--- mesh h = {r['h']:g} mm ---")
    print(f"nodes: {n}   elements (triangles): {ne}   "
          f"chip elements: {(mat == CHIP).sum()}   sink elements: {(mat == SINK).sum()}")
    print("node table (first 3 rows): node, x [mm], y [mm]")
    for i in range(3):
        print(f"  {i + 1:6d} {mm(nodes[i, 0]):8.2f} {mm(nodes[i, 1]):8.2f}")
    print("element table (first 3 rows): element, global node of local 1 2 3, material, k [W/(m K)]")
    for e in range(3):
        g = elems[e] + 1
        print(f"  {e + 1:6d}  {g[0]:6d} {g[1]:6d} {g[2]:6d}   {MAT_NAME[int(mat[e])]:<5s} {r['elem_k'][e]:g}")
    e_sink = int(np.flatnonzero(mat == SINK)[0])
    g = elems[e_sink] + 1
    print(f"first sink element: {e_sink + 1}, local 1 2 3 -> global {g[0]} {g[1]} {g[2]}, "
          f"k = {r['elem_k'][e_sink]:g}")

    nnz = K.nnz
    per_row = np.diff(K.indptr)
    Kc = K.tocoo()
    rr, cc = Kc.row, Kc.col
    n_zero = int(np.count_nonzero(np.abs(Kc.data) < 1e-12 * abs(K.diagonal()).max()))
    print(f"sparse matrix K: {n} x {n} = {n * n} cells, stored {nnz} "
          f"({100.0 * nnz / n ** 2:.2f} %), at most {per_row.max()} per row")
    print(f"  stored cells per row: " + ", ".join(f"{c} rows have {v}"
                                                   for v, c in sorted(zip(*np.unique(per_row, return_counts=True)),
                                                                      key=lambda x: -x[0])))
    print(f"  {n_zero} of them come out exactly 0 (both ends of a square's diagonal); "
          f"nonzero numbers: {nnz - n_zero}")
    print(f"  farthest stored cell from the diagonal: {np.abs(rr - cc).max()} columns")
    print(f"  memory: sparse about {(K.data.nbytes + K.indices.nbytes + K.indptr.nbytes) / 1e6:.2f} MB, "
          f"full table would be {8.0 * n * n / 1e6:.1f} MB")
    print(f"heat source in the chip: q = {r['q_chip']:.4e} W/m^3; sum of f = {f.sum():.6f} W")
    print(f"fixed-temperature nodes (fin tips at {T_TIP:g} °C): {len(fixed)}; unknowns left: {len(r['free'])}")

    # self-check
    print("checks:")
    areas = np.array([element_table(nodes[g], 1.0, 1.0)[1] for g in elems])
    amin, ang = areas.min(), min_angle_deg(nodes, elems)
    print(f"  every triangle counter-clockwise (area > 0), smallest {amin * 1e6:.4f} mm^2; "
          f"smallest angle {ang:.1f} deg ->", "PASS" if amin > 0 else "FAIL")
    asym = abs(K - K.T).max()
    rowsum = np.abs(K @ np.ones(n)).max() / abs(K.diagonal()).max()
    print(f"  K symmetric (max |K - K^T| = {asym:.1e}); every row adds up to 0 "
          f"(max |row sum| / max diagonal {small(rowsum, 1e-12)}) ->", "PASS" if asym == 0 and rowsum < 1e-12 else "FAIL")
    gen = f.sum()
    print(f"  heat generated: sum(f) = {gen:.6f} W (chip power {r['power']:g} W) ->",
          "PASS" if abs(gen - r["power"]) < 1e-9 * r["power"] else "FAIL")
    resid = K @ T - f                    # "heat still missing" at each node: nonzero only at nodes with fixed temperature
    out = -resid[fixed].sum()
    rel = abs(out - gen) / gen
    print(f"  heat out through the fin tips: {out:.6f} W, generated {gen:.6f} W, "
          f"relative difference {small(rel, 1e-9)} ->", "PASS" if rel < 1e-9 else "FAIL")
    print(f"  no node colder than the fin tips: min T = {T.min():.4f} °C ->",
          "PASS" if T.min() >= T_TIP - 1e-9 else "FAIL")
    rises, est = fin_root_estimate(r)
    rel_f = abs(rises.mean() - est) / est
    print(f"  fin roots: mean rise over {FIN_N} fins {rises.mean():.3f} K, by hand "
          f"P*H_fin/(N*k*w*t) = {est:.3f} K, rel. diff. {small(rel_f, 1e-9)} ->",
          "PASS" if rel_f < 0.02 else "FAIL")
    print("  fin root rises, left to right [K]: " + " ".join(f"{x:.2f}" for x in rises))

    imax = int(np.argmax(T))
    where = "chip" if node_in_chip(mm(nodes[imax]), r["blocks"]) else "not in the chip"
    print(f"max temperature {T.max():.3f} °C at node {imax + 1} (x = {mm(nodes[imax, 0]):g} mm, "
          f"y = {mm(nodes[imax, 1]):g} mm, {where})")
    print(f"min temperature {T.min():.3f} °C (fin tips)")


def far_reach(r):
    """K only links neighboring nodes, yet the solved temperature links everything: make one chip node produce 1 W more and see how much each node changes."""
    nodes, free = r["nodes"], r["free"]
    (cx0, cx1, cy0, cy1, _) = r["blocks"][0]
    p = np.array([cx0, cy0]) * 1e-3                                   # chip's bottom-left corner
    i0 = int(np.argmin(np.linalg.norm(nodes - p, axis=1)))
    df = np.zeros(len(free))
    df[np.flatnonzero(free == i0)[0]] = 1.0
    dT = np.zeros(len(nodes))
    dT[free] = spla.spsolve(r["Kr"].tocsc(), df)
    row = r["K"][i0]
    print(f"\nreach: row {i0 + 1} of K (node {i0 + 1}, chip corner) has {row.nnz} stored cells; "
          f"1 W more at node {i0 + 1} warms {np.count_nonzero(dT[free] > 0)} of {len(free)} free nodes")
    print(f"  smallest rise {dT[free].min():.2e} K, largest {dT.max():.4f} K (node {i0 + 1}); "
          f"fin-tip nodes stay at {T_TIP:g} °C")


# ---------------------------------------------------------------- --part tiny
def show_tiny(e, g, ke, rows, cols, vals, n):
    print(f"\nelement {e + 1}: local 1 2 3 -> global {g[0] + 1} {g[1] + 1} {g[2] + 1}; its 3x3 table [W/K]:")
    for i in range(3):
        print("   " + " ".join(num(v) for v in ke[i]) + f"     row {g[i] + 1}")
    K = sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).toarray()
    seen = sp.coo_matrix((np.ones(len(vals)), (rows, cols)), shape=(n, n)).toarray() > 0
    print(f"  big table after element {e + 1} ('.' = nothing added yet):")
    for i in range(n):
        print("   " + " ".join(num(K[i, j]) if seen[i, j] else "     ." for j in range(n)))


def part_tiny():
    t = DEPTH * 1e-3
    blocks = tiny_blocks()
    nodes, elems, mat = make_mesh(blocks, 1.0)
    elem_k = np.where(mat == CHIP, K_CHIP, K_SINK)
    print(f"tiny example: two 1 mm squares, left one chip (k = {K_CHIP:g}), right one sink (k = {K_SINK:g}); "
          f"depth t = {DEPTH:g} mm, so k*t = {K_CHIP * t:g} and {K_SINK * t:g} W/K")
    print("node table: node, x [mm], y [mm]")
    for i, (x, y) in enumerate(nodes):
        print(f"  {i + 1:3d} {mm(x):6.1f} {mm(y):6.1f}")
    print("element table: element, global node of local 1 2 3, material, k [W/(m K)]")
    for e, g in enumerate(elems):
        print(f"  {e + 1:3d}   {g[0] + 1:3d} {g[1] + 1:3d} {g[2] + 1:3d}   {MAT_NAME[int(mat[e])]:<5s} {elem_k[e]:g}")
    a = ", ".join(f"({x:g}, {y:g})" for x, y in mm(nodes[elems[0]]))
    print(f"slopes of the three shape functions in element 1 (corners {a} mm), per mm:")
    ke, area = element_table(nodes[elems[0]], 1.0, 1.0)
    x, y = nodes[elems[0], 0], nodes[elems[0], 1]
    sx = np.array([y[1] - y[2], y[2] - y[0], y[0] - y[1]]) / (2 * area) * 1e-3
    sy = np.array([x[2] - x[1], x[0] - x[2], x[1] - x[0]]) / (2 * area) * 1e-3
    for i in range(3):
        print(f"  N{i + 1}: ({sx[i]:+.0f}, {sy[i]:+.0f})")
    print(f"  area {area * 1e6:g} mm^2; table = k*t x area x (slope . slope)")
    K, f = assemble(nodes, elems, elem_k, np.zeros(len(elems)), t, show=show_tiny)
    D = K.toarray()
    print("\nrow sums: " + " ".join(num(s, 4) for s in D.sum(1)))
    print(f"stored cells: {K.nnz} of {D.size}; cells never touched (always 0): {D.size - K.nnz}")
    Kc = K.tocoo()
    zero_stored = [(i + 1, j + 1) for i, j in zip(Kc.row, Kc.col) if abs(D[i, j]) < 1e-12 and i < j]
    print("stored but exactly 0 (both ends of a diagonal, right-angle triangles): "
          + ", ".join(f"({i}, {j})" for i, j in zero_stored))


# ---------------------------------------------------------------- --part bad
def part_bad():
    t = DEPTH * 1e-3
    kt = K_SINK * t
    print(f"bad elements (aluminium, k*t = {kt:g} W/K); corners in mm")

    def tri(name, pts):
        xy = np.array(pts, float) * 1e-3
        ke, area = element_table(xy, K_SINK, t)
        print(f"\n{name}: corners {pts}; area {area * 1e6:+.3f} mm^2")
        for i in range(3):
            print("   " + " ".join(num(v, 7) for v in ke[i]))
        return ke, area

    tri("normal triangle (counter-clockwise)", [(0, 0), (1, 0), (1, 1)])
    ke, area = tri("flipped: same triangle, corners listed clockwise", [(0, 0), (1, 1), (1, 0)])
    print(f"  area < 0 -> every number changes sign (same pair of corners); corner (0, 0): {ke[0, 0]:.2f} "
          f"instead of 2.00 (the program's area check would say FAIL)")
    ke, area = tri("flat triangle", [(0, 0), (1, 0), (0.5, 0.05)])
    ang = angles_deg(np.array([(0, 0), (1, 0), (0.5, 0.05)], float), np.array([[0, 1, 2]]))[0]
    print(f"  angles {ang[0]:.1f}, {ang[1]:.1f}, {ang[2]:.1f} deg; largest number {np.abs(ke).max():.1f} W/K "
          f"(normal triangle: {2 * kt / 2:.1f}); cell (1, 2) = {ke[0, 1]:+.2f} > 0")

    # the quadrilateral from last episode, with corners 3 and 4 swapped
    good = np.array([(0, 0), (4, 0), (5, 4), (0, 2)], float)
    swapped = good[[0, 1, 3, 2]]
    for name, P in (("E05 quadrilateral", good), ("same corners, 3 and 4 swapped", swapped)):
        dets = []
        for (a, b) in ((0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)):
            dxa = (1 - b) * (P[1] - P[0]) + b * (P[2] - P[3])     # one step across on the reference square
            dxb = (1 - a) * (P[3] - P[0]) + a * (P[2] - P[1])     # one step up
            dets.append(dxa[0] * dxb[1] - dxb[0] * dxa[1])
        print(f"\n{name}: corners {[tuple(int(v) for v in p) for p in P]}")
        print("  magnification (det J) at corners 1 2 3 4: " + " ".join(f"{d:g}" for d in dets[:4])
              + f"; centre {dets[4]:g}")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "tiny", "bad"], default="all")
    p.add_argument("--h", type=float, default=H_MESH, help="mesh size [mm]")
    p.add_argument("--k-chip", type=float, default=K_CHIP, help="chip thermal conductivity [W/(m K)]")
    p.add_argument("--power", type=float, default=POWER, help="chip power [W]")
    p.add_argument("--no-refine", action="store_true", help="skip the second, finer mesh")
    p.add_argument("--save-npz", default=None, help="save the first mesh and its temperatures here")
    args = p.parse_args()

    unit_check()
    if args.part == "tiny":
        part_tiny()
        return
    if args.part == "bad":
        part_bad()
        return
    print(f"geometry [mm]: base {BASE_W:g} x {BASE_H:g}, chip {CHIP_W:g} x {CHIP_H:g} (centred under the base), "
          f"{FIN_N} fins {FIN_W:g} x {FIN_H:g}, fin pitch {(BASE_W - FIN_W) / (FIN_N - 1):g}; "
          f"depth t = {DEPTH:g}")
    print(f"materials: chip k = {args.k_chip:g}, sink k = {K_SINK:g} W/(m K); chip power {args.power:g} W; "
          f"fin tips fixed at {T_TIP:g} °C; every other edge insulated")

    r1 = solve(args.h, args.k_chip, args.power)
    report(r1)
    far_reach(r1)
    if args.save_npz:
        np.savez_compressed(args.save_npz, nodes_mm=mm(r1["nodes"]).astype(np.float32),
                            elems=r1["elems"].astype(np.int32), mat=r1["mat"].astype(np.int8), T=r1["T"],
                            fixed=r1["fixed"].astype(np.int32),
                            blocks_mm=np.array([b[:4] for b in r1["blocks"]]),
                            h_mm=args.h, t_amb=T_TIP, power=args.power, k_chip=args.k_chip, k_sink=K_SINK)
        print(f"\nsaved {args.save_npz}")
    if args.no_refine:
        return
    r2 = solve(args.h / 2, args.k_chip, args.power)
    report(r2)
    t1, t2 = r1["T"].max(), r2["T"].max()
    print(f"\nmesh refinement: h = {args.h:g} -> {args.h / 2:g} mm, "
          f"nodes {len(r1['nodes'])} -> {len(r2['nodes'])}, stored cells {r1['K'].nnz} -> {r2['K'].nnz}")
    print(f"  max temperature {t1:.3f} -> {t2:.3f} °C, change {t2 - t1:+.3f} K "
          f"({100 * (t2 - t1) / (t2 - T_TIP):+.2f} % of the rise above the fin tips)")


if __name__ == "__main__":
    main()
