# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E08: how do you know it's right? The books, a manufactured solution, mesh refinement, order of convergence.

Part 1 (--part ledger): the chip + heat sink of E07 (air-cooled, C1). E07 checked it with two "books": heat carried away by the air = 65 W,
    surface on average P / (h_c A) = 43.333 K above the air. Here it is computed once more with "every conduction small table only half its right value" (a pretend bug),
    and both checks still PASS while the maximum temperature differs: the books can't catch an error in the small table.
Part 2 (--part answer): make up an answer. An aluminum plate (40 mm x 20 mm, 20 mm thick, k = 200), bottom edge at a fixed temperature,
    top edge air-cooled (h_c = 250, air 35 °C, as in E07), left and right edges insulated. First make up a temperature field, then work back to the heat source and the bottom edge temperature:
        T(x, y) = 35 + 30 cos(pi x / a) (1 + (h_c / k)(b - y)), a = 40 mm, b = 20 mm
        heat source q = -k (d2T/dx2 + d2T/dy2) = k (pi / a)^2 (T - 35)
    This answer has zero slope on the left and right edges (insulated) and exactly satisfies the air-cooling condition on the top edge (heat conducted out = h_c (T - 35)).
Part 3 (--part plate): hand the heat source and bottom edge temperature to the program (E06's mesh, small tables, assembly, fixed temperatures and E07's add_convection,
    not one line changed), compute on 4, 2, 1, 0.5, 0.25 mm meshes, and compare to the made-up answer over the whole plate:
        overall temperature error = sqrt(average over the whole plate of (T_FEM - T_answer)^2), in K
        overall heat flow error = the same average, comparing the heat flow -k grad T, in W/m^2
    Each time the mesh is halved, each error drops by some factor; log2(that factor) is the order of convergence.
    --bug f-sign: deliberately write the += of the f line in add_convection as -= (the known part of convection with the wrong sign), and compute again.
    --bug k-sign: write the sign of the K part wrong (the README exercise).
Part 4 (--part air0): the same method, but the made-up answer has the air at 0 °C. Then the f part is 0 to begin with, and the f-sign error can't be seen at all:
    a manufactured solution has to give every term some work to do.

Mesh, small tables, assembly and fixed temperatures use ../E06/chip_e06.py directly, convection uses add_convection from ../E07/chip_e07.py (none changed);
the three folders have to stay together. Units as in E06: K in W/K, f in W, T in °C; coordinates are m in the program, printed in mm.

Usage:
  python3 mms_e08.py                          run all four parts
  python3 mms_e08.py --part plate             the correct program: mesh refinement, error table (this is the command run in the video)
  python3 mms_e08.py --part plate --bug f-sign  the program with one sign written wrong
  python3 mms_e08.py --part plate --bug f-sign --h-c 25   less air (README exercise)
  python3 test_e08.py                         "is the order of convergence right" as an automatic test (same folder)
NumPy and scipy.sparse only. No random numbers.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E07"))
sys.dont_write_bytecode = True
import chip_e07 as E07          # E07's program: the convection boundary add_convection (it imports E06 itself)
E06 = E07.E06                   # E06's program: mesh, small tables, assembly, fixed temperatures

# ---------------------------------------------------------------- parameters (change them here)
PLATE_A = 40.0      # plate width a, mm
PLATE_B = 20.0      # plate height b, mm
K_PLATE = 200.0     # thermal conductivity of aluminum, W/(m·K) (the same aluminum as in E06, E07)
H_C = 250.0         # heat transfer coefficient of the top edge, W/(m²·K) (as in E07)
T_AIR = 35.0        # air temperature, °C (as in E07)
AMP = 30.0          # amplitude of the made-up answer, K
MESHES = (4.0, 2.0, 1.0, 0.5, 0.25)   # mesh sizes, mm: halved each time
LEDGER_SCALE = 0.5  # part 1: the pretend "every conduction small table is only this many times its right value"

# ---------------------------------------------------------------- unit check
# Each quantity is stored as (power of W, power of m, power of K).
DIM = {"k": (1, -1, -1), "T": (0, 0, 1), "len": (0, 1, 0), "hc": (1, -2, -1)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(3))


def neg(u):
    return tuple(-x for x in u)


def unit_check():
    inv_len2 = neg(dmul(DIM["len"], DIM["len"]))
    q = dmul(DIM["k"], inv_len2, DIM["T"])                   # k (pi/a)^2 (T - 35) -> W/m^3
    beta = dmul(DIM["hc"], neg(DIM["k"]))                    # h_c / k -> 1/m
    qflux = dmul(DIM["k"], DIM["T"], neg(DIM["len"]))        # -k dT/dx -> W/m^2
    ok = q == (1, -3, 0) and beta == (0, -1, 0) and qflux == (1, -2, 0)
    print("units: k (pi/a)^2 (T - 35) -> W/m^3; h_c / k -> 1/m; -k grad T -> W/m^2:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ======================================================= part 1: E07's two checks on the books
def ledger_case(scale):
    """C1 of E07 (air-cooled), except that the assembled conduction big table is multiplied by scale (scale = 1 is E07 itself).
    The checks are written as in E07: heat carried away by the air, average surface temperature rise = P / (h_c A)."""
    blocks = E06.chip_blocks()
    t = E06.DEPTH * 1e-3
    nodes, elems, mat = E06.make_mesh(blocks, E06.H_MESH)
    (cx0, cx1, cy0, cy1, _) = blocks[0]
    q_chip = E06.POWER / ((cx1 - cx0) * (cy1 - cy0) * E06.DEPTH * 1e-9)
    elem_k = np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK)
    elem_q = np.where(mat == E06.CHIP, q_chip, 0.0)
    K_cond, f = E06.assemble(nodes, elems, elem_k, elem_q, t)
    K_cond = scale * K_cond                          # the pretend bug: every conduction small table multiplied by scale
    edges = E06.boundary_edges(elems)
    air = edges[np.isin(E07.edge_tags(nodes, edges), E07.AIR_TAGS)]
    K, f = E07.add_convection(K_cond, f, nodes, air, E07.H_C, E07.T_AIR, t)
    T = spla.spsolve(K.tocsc(), f)
    rows = np.asarray(sp.csr_matrix(K_cond).sum(axis=1)).ravel()
    conv, L_air = E07.edge_integral(nodes, air, E07.H_C * (T - E07.T_AIR))
    ts, _ = E07.edge_integral(nodes, air, T)
    return dict(T=T, nodes=nodes, elems=elems, mat=mat, out=conv * t, gen=f.sum() - E07.H_C * E07.T_AIR * L_air * t,
                mean=ts / L_air - E07.T_AIR, est=E06.POWER / (E07.H_C * L_air * t),
                rowsum=np.abs(rows).max() / np.abs(K_cond.diagonal()).max())


def report_ledger(save=None):
    print(f"\n=== part 1: the two ledger checks of E07 (chip + heat sink, air side cooled, "
          f"h = {E06.H_MESH:g} mm) ===")
    print(f"chip {E06.POWER:g} W; air {E07.T_AIR:g} °C, h_c = {E07.H_C:g} W/(m^2 K)")
    res = {}
    for scale, name in ((1.0, "correct (E07 C1)"), (LEDGER_SCALE, f"every table x {LEDGER_SCALE:g}")):
        r = ledger_case(scale)
        res[scale] = r
        ok1 = abs(r["out"] - E06.POWER) < 1e-9 * E06.POWER
        ok2 = abs(r["mean"] - r["est"]) < 1e-9 * r["est"]
        print(f"{name}:")
        print(f"  conduction rows add up to 0: max |row sum| / max diagonal "
              f"{E07.small(r['rowsum'], 1e-12)}")
        print(f"  air carries {r['out']:.6f} W -> {'PASS' if ok1 else 'FAIL'};  surface mean - air "
              f"{r['mean']:.3f} K, P/(h_c A) {r['est']:.3f} K -> {'PASS' if ok2 else 'FAIL'}")
        imax = int(np.argmax(r["T"]))
        xy = r["nodes"][imax] * 1e3
        print(f"  max temperature {r['T'].max():.3f} °C at (x = {xy[0]:g}, y = {xy[1]:g}) mm; "
              f"min {r['T'].min():.3f} °C")
    d = res[LEDGER_SCALE]["T"].max() - res[1.0]["T"].max()
    print(f"both pass both checks; max temperature differs by {d:+.3f} K")
    if save:
        np.savez_compressed(save, nodes_mm=(res[1.0]["nodes"] * 1e3).astype(np.float32),
                            elems=res[1.0]["elems"].astype(np.int32), mat=res[1.0]["mat"].astype(np.int8),
                            T_correct=res[1.0]["T"], T_half=res[LEDGER_SCALE]["T"])
    return res


# ======================================================= part 2: make up an answer
def make_answer(t_air=T_AIR, amp=AMP, h_c=H_C, k=K_PLATE, a_mm=PLATE_A, b_mm=PLATE_B):
    """The made-up answer and what is worked back from it. All are functions of x, y (m)."""
    a, b = a_mm * 1e-3, b_mm * 1e-3
    beta = h_c / k                                     # 1/m: makes the top edge satisfy the air-cooling condition exactly

    def T(x, y):
        return t_air + amp * np.cos(np.pi * x / a) * (1 + beta * (b - y))

    def grad(x, y):                                    # (dT/dx, dT/dy)
        gx = -amp * np.pi / a * np.sin(np.pi * x / a) * (1 + beta * (b - y))
        gy = -amp * np.cos(np.pi * x / a) * beta * np.ones_like(y)
        return gx, gy

    def q(x, y):                                       # heat source = -k (d2T/dx2 + d2T/dy2); d2T/dy2 = 0
        return k * (np.pi / a) ** 2 * (T(x, y) - t_air)

    return dict(T=T, grad=grad, q=q, a=a, b=b, beta=beta, k=k, h_c=h_c, t_air=t_air, amp=amp)


def report_answer(ans):
    a, b, k, h_c = ans["a"], ans["b"], ans["k"], ans["h_c"]
    print(f"\n=== part 2: a made-up answer on an aluminium plate "
          f"({a * 1e3:g} mm x {b * 1e3:g} mm, depth {E06.DEPTH:g} mm, k = {k:g} W/(m K)) ===")
    print(f"bottom: fixed temperature; top: air {ans['t_air']:g} °C, h_c = {h_c:g} W/(m^2 K); "
          f"left, right: nothing written")
    print(f"made-up answer: T(x, y) = {ans['t_air']:g} + {ans['amp']:g} cos(pi x / a) (1 + (h_c / k)(b - y))")
    print(f"  h_c / k = {ans['beta']:g} 1/m: the second factor is {1 + ans['beta'] * b:g} at the bottom, "
          f"1 at the top")
    c = k * (np.pi / a) ** 2
    print(f"heat source from the answer: q = -k (d2T/dx2 + d2T/dy2) = k (pi / a)^2 (T - {ans['t_air']:g})")
    print(f"  k (pi / a)^2 = {c:.4e} W/(m^3 K)")
    print(f"  q at the bottom-left corner {ans['q'](0.0, 0.0):.4e} W/m^3, "
          f"bottom-right {ans['q'](a, 0.0):.4e} W/m^3")
    xs = np.linspace(0, a, 401)
    ys = np.linspace(0, b, 201)
    X, Y = np.meshgrid(xs, ys)
    tot = np.trapezoid(np.trapezoid(ans["q"](X, Y), xs, axis=1), ys) if hasattr(np, "trapezoid") else \
        np.trapz(np.trapz(ans["q"](X, Y), xs, axis=1), ys)
    print(f"  heat made by the whole plate: {tot * E06.DEPTH * 1e-3 + 0.0:.3f} W "
          f"(left half heats, right half cools)")
    xe = np.linspace(0, a, 9)
    ye = np.linspace(0, b, 9)
    gx_l, _ = ans["grad"](np.zeros(9), ye)
    gx_r, _ = ans["grad"](np.full(9, a), ye)
    side = max(np.abs(gx_l).max(), np.abs(gx_r).max())
    print(f"check the edges (9 points on each):")
    print(f"  left, right: slope dT/dx = 0 (insulated): max |dT/dx| {E07.small(side, 1e-9)} K/m -> "
          f"{'PASS' if side < 1e-9 else 'FAIL'}")
    _, gy = ans["grad"](xe, np.full(9, b))
    out_cond = -k * gy                                 # heat conducted out of the top edge (+y), W/m^2
    out_conv = h_c * (ans["T"](xe, np.full(9, b)) - ans["t_air"])
    dtop = np.abs(out_cond - out_conv).max()
    print(f"  top: conducted out -k dT/dy = h_c (T - {ans['t_air']:g}): max difference "
          f"{E07.small(dtop, 1e-9)} W/m^2 -> {'PASS' if dtop < 1e-9 else 'FAIL'}")
    print(f"     e.g. at x = 0: {out_cond[0]:.1f} W/m^2 both")
    print(f"  bottom: fixed, T(x, 0) = {ans['t_air']:g} + {ans['amp'] * (1 + ans['beta'] * b):g} cos(pi x / a) "
          f"(given to the program from the answer)")


# ======================================================= part 3: hand it to the program, refine, compare errors
def add_convection_bug(K, f, nodes, edges, h_c, t_air, t, bug):
    """A copy of E07's add_convection with one sign deliberately wrong (bug = 'f-sign' or 'k-sign'); everything else word for word the same."""
    rows, cols, vals = [], [], []
    f = f.copy()
    s_k = -1.0 if bug == "k-sign" else 1.0
    for e in edges:
        L = E07.edge_length(nodes, e)
        ke = s_k * h_c * L * t / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])
        rows += [e[0], e[0], e[1], e[1]]
        cols += [e[0], e[1], e[0], e[1]]
        vals += list(ke.ravel())
        if bug == "f-sign":
            f[e] -= h_c * t_air * L * t / 2.0          # wrong: E07 has +=
        else:
            f[e] += h_c * t_air * L * t / 2.0
    dK = sp.coo_matrix((vals, (rows, cols)), shape=K.shape).tocsr()
    return (K + dK).tocsr(), f


# 6-point rule on a triangle (exact for degree-4 polynomials): area coordinates, weights
_QA, _QB = 0.445948490915965, 0.091576213509771
QP = np.array([[1 - 2 * _QA, _QA, _QA], [_QA, 1 - 2 * _QA, _QA], [_QA, _QA, 1 - 2 * _QA],
               [1 - 2 * _QB, _QB, _QB], [_QB, 1 - 2 * _QB, _QB], [_QB, _QB, 1 - 2 * _QB]])
QW = np.array([0.223381589678011] * 3 + [0.109951743655322] * 3)


def plate_solve(h, ans, bug=None):
    """One plate, one mesh: E06's five steps + E07's air cooling, with the heat source and bottom edge temperature from the made-up answer."""
    t = E06.DEPTH * 1e-3
    a_mm, b_mm = ans["a"] * 1e3, ans["b"] * 1e3
    nodes, elems, mat = E06.make_mesh([(0.0, a_mm, 0.0, b_mm, E06.SINK)], h)
    centre = nodes[elems].mean(axis=1)
    elem_k = np.full(len(elems), ans["k"])
    elem_q = ans["q"](centre[:, 0], centre[:, 1])     # each element takes the heat source at its center (E06's assemble takes one number per element)
    K, f = E06.assemble(nodes, elems, elem_k, elem_q, t)
    edges = E06.boundary_edges(elems)
    p, r = nodes[edges[:, 0]], nodes[edges[:, 1]]
    top = edges[np.isclose(p[:, 1], ans["b"]) & np.isclose(r[:, 1], ans["b"])]
    if bug:
        K, f = add_convection_bug(K, f, nodes, top, ans["h_c"], ans["t_air"], t, bug)
    else:
        K, f = E07.add_convection(K, f, nodes, top, ans["h_c"], ans["t_air"], t)
    fixed = np.flatnonzero(np.isclose(nodes[:, 1], 0.0))
    t_fixed = ans["T"](nodes[fixed, 0], nodes[fixed, 1])
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, t_fixed)
    T = np.empty(len(nodes))
    T[fixed] = t_fixed
    T[free] = spla.spsolve(Kr.tocsc(), rhs)
    return dict(h=h, nodes=nodes, elems=elems, T=T, n_top=len(top), n_fixed=len(fixed))


def plate_errors(r, ans):
    """Overall error: average (T_FEM - T_answer)^2 over the whole plate and take the square root; the same for heat flow (|q_FEM - q_answer|^2).
    Each triangle uses 6 integration points. Also returns each element's own temperature error (for the error picture)."""
    nodes, elems, T = r["nodes"], r["elems"], r["T"]
    P = nodes[elems]                                  # (E, 3, 2)
    x, y = P[:, :, 0], P[:, :, 1]
    area = 0.5 * ((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0]))
    sx = np.stack([y[:, 1] - y[:, 2], y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]], 1) / (2 * area[:, None])
    sy = np.stack([x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]], 1) / (2 * area[:, None])
    Te = T[elems]                                     # (E, 3)
    gxh, gyh = (sx * Te).sum(1), (sy * Te).sum(1)     # linear triangles: the slope is one number in each element
    qx_h, qy_h = -ans["k"] * gxh, -ans["k"] * gyh
    Xq = QP @ x.T                                     # (6, E)
    Yq = QP @ y.T
    Th = QP @ Te.T
    gx, gy = ans["grad"](Xq, Yq)
    dT2 = (Th - ans["T"](Xq, Yq)) ** 2
    dq2 = (qx_h[None, :] + ans["k"] * gx) ** 2 + (qy_h[None, :] + ans["k"] * gy) ** 2
    A = area.sum()
    eT = np.sqrt((QW[:, None] * dT2).sum(0) @ area / A)
    eq = np.sqrt((QW[:, None] * dq2).sum(0) @ area / A)
    elem_eT = np.sqrt((QW[:, None] * dT2).sum(0))     # root-mean-square temperature error in each element
    node_err = np.abs(T - ans["T"](nodes[:, 0], nodes[:, 1])).max()
    return eT, eq, elem_eT, node_err


def convergence(ans, bug=None, meshes=MESHES):
    rows = []
    for h in meshes:
        r = plate_solve(h, ans, bug)
        eT, eq, elem_eT, node_err = plate_errors(r, ans)
        rows.append(dict(h=h, n=len(r["nodes"]), ne=len(r["elems"]), eT=eT, eq=eq, node=node_err,
                         elem_eT=elem_eT, r=r))
    return rows


def order(e_coarse, e_fine):
    """How many times the error dropped when the mesh was halved, and the matching order of convergence log2(factor)."""
    ratio = e_coarse / e_fine
    return ratio, float(np.round(np.log2(ratio), 2)) + 0.0          # + 0.0: don't print -0.00


def print_table(rows):
    print("  h mm   nodes   T error K   down x  order   q error kW/m^2   down x  order")
    for i, w in enumerate(rows):
        s = f"{w['h']:6.2f} {w['n']:7d}   {w['eT']:9.5f}"
        if i:
            rt, pt = order(rows[i - 1]["eT"], w["eT"])
            s += f"   {rt:6.2f}  {pt:5.2f}"
        else:
            s += "        -      -"
        s += f"   {w['eq'] / 1e3:14.2f}"
        if i:
            rq, pq = order(rows[i - 1]["eq"], w["eq"])
            s += f"   {rq:6.2f}  {pq:5.2f}"
        else:
            s += "        -      -"
        print(s)


BUG_LINE = {None: "f[e] += h_c * t_air * L * t / 2.0      (E07 add_convection, unchanged)",
            "f-sign": "f[e] -= h_c * t_air * L * t / 2.0      (wrong: += in E07)",
            "k-sign": "ke = -h_c * L * t / 6.0 * [[2, 1], [1, 2]]   (wrong: + in E07)"}


def report_plate(ans, bug=None, save=None):
    title = "the program as it is" if bug is None else f"one sign written wrong ({bug})"
    print(f"\n=== part 3: refine the mesh, compare with the made-up answer: {title} ===")
    print(f"convection line: {BUG_LINE[bug]}")
    print(f"errors over the whole plate (root mean square); q = heat flux -k grad T")
    rows = convergence(ans, bug)
    print_table(rows)
    w = rows[-1]
    print(f"finest mesh: {w['ne']} triangles; top edge {rows[-1]['r']['n_top']} convection edges, "
          f"bottom {rows[-1]['r']['n_fixed']} fixed nodes")
    print(f"largest nodal temperature error on the finest mesh: {w['node']:.5f} K")
    r = rows[3]["r"]                                   # 0.5 mm: the same as the chip meshes of E06, E07
    t = E06.DEPTH * 1e-3
    K_cond, _ = E06.assemble(r["nodes"], r["elems"], np.full(len(r["elems"]), ans["k"]),
                             np.zeros(len(r["elems"])), t)
    top_mid = int(np.argmin(np.abs(r["nodes"][:, 0] - ans["a"] / 2) + np.abs(r["nodes"][:, 1] - ans["b"])))
    edges = E06.boundary_edges(r["elems"])
    pe, re_ = r["nodes"][edges[:, 0]], r["nodes"][edges[:, 1]]
    top = edges[np.isclose(pe[:, 1], ans["b"]) & np.isclose(re_[:, 1], ans["b"])]
    zero = sp.csr_matrix(K_cond.shape)
    dK, df = E07.add_convection(zero, np.zeros(K_cond.shape[0]), r["nodes"], top, ans["h_c"], ans["t_air"], t)
    print(f"h = {rows[3]['h']:g} mm, a node in the middle of the top edge (two convection edges meet there):")
    print(f"  conduction diagonal {K_cond[top_mid, top_mid]:.4g} W/K; convection adds {dK[top_mid, top_mid]:.4g} W/K "
          f"to it; f gets {df[top_mid]:.4g} W")
    if bug == "f-sign":
        dq = 2 * ans["h_c"] * ans["t_air"]
        print(f"the wrong sign: f gets {-df[top_mid]:.4g} W there instead, as if the air were {-ans['t_air']:g} °C;")
        print(f"  the right-hand side of the top edge is off by 2 h_c T_air = {dq:g} W/m^2, "
              f"{dq * ans['a'] * t:g} W in all, on every mesh")
    if save:
        out = {"h": np.array([v["h"] for v in rows]), "eT": np.array([v["eT"] for v in rows]),
               "eq": np.array([v["eq"] for v in rows]), "node": np.array([v["node"] for v in rows])}
        for v in rows:
            if v["h"] in (4.0, 2.0, 0.5):
                key = f"{v['h']:g}".replace(".", "p")
                out[f"nodes_{key}"] = (v["r"]["nodes"] * 1e3).astype(np.float32)
                out[f"elems_{key}"] = v["r"]["elems"].astype(np.int32)
                out[f"T_{key}"] = v["r"]["T"]
                out[f"elem_eT_{key}"] = v["elem_eT"]
        np.savez_compressed(save, **out)
    return rows


def report_air0():
    print("\n=== part 4: the same check, but the made-up problem has air at 0 °C ===")
    ans0 = make_answer(t_air=0.0)
    print(f"made-up answer: T(x, y) = 0 + {AMP:g} cos(pi x / a) (1 + (h_c / k)(b - y))")
    print("  so the known part of the convection, h_c x T_air, is 0")
    good = convergence(ans0, None)
    bad = convergence(ans0, "f-sign")
    print("  h mm   T error K, as it is   T error K, f-sign wrong   same?")
    for g_, b_ in zip(good, bad):
        same = abs(g_["eT"] - b_["eT"]) <= 1e-12 * max(g_["eT"], 1e-30)
        print(f"{g_['h']:6.2f}   {g_['eT']:19.5f}   {b_['eT']:23.5f}   {'same' if same else 'different'}")
    print("with air at 0 °C the wrong sign multiplies 0: this made-up answer cannot see it")
    return good, bad


# ---------------------------------------------------------------- main program
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "ledger", "answer", "plate", "air0"], default="all")
    p.add_argument("--bug", choices=["f-sign", "k-sign"], default=None,
                   help="write one sign wrong in the convection (part 3 only)")
    p.add_argument("--h-c", type=float, default=H_C,
                   help="convection coefficient on the plate's top edge [W/(m^2 K)] (parts 2-3)")
    p.add_argument("--save-npz", default=None, help="save numbers for pictures (prefix)")
    a = p.parse_args(argv)
    unit_check()
    ans = make_answer(h_c=a.h_c)
    if a.part in ("all", "ledger"):
        report_ledger(a.save_npz and a.save_npz + "_ledger.npz")
    if a.part in ("all", "answer"):
        report_answer(ans)
    if a.part in ("all", "plate"):
        tag = a.bug or "ok"
        report_plate(ans, a.bug, a.save_npz and f"{a.save_npz}_plate_{tag}.npz")
        if a.part == "all" and a.bug is None:
            report_plate(ans, "f-sign", a.save_npz and f"{a.save_npz}_plate_f-sign.npz")
    if a.part in ("all", "air0"):
        report_air0()


if __name__ == "__main__":
    main()
