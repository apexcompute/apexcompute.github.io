# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E12: finite elements for elasticity: where the small table comes from (virtual work), the three effortless motions when nothing is held,
a cantilever beam compared with beam theory, then checked once more with someone else's program (SolidsPy).

The program is episode 11's plane-problem program (../E11/elastic_e11.py, not a line changed), which in turn uses episode 6's mesh
(../E06/chip_e06.py); episode 5's quadrilateral shape functions (../E05/quad_e05.py) are only used in two places: "compared with episode 5's checkerboard"
and "switching to quadrilateral elements".

Part 1 (--part spring)  : virtual work, first tried on one spring (episode 11's rubber band): move it a small step, any step,
                             and the work done by the outside force equals the work inside the spring only for the right displacement;
                             then tried on the solution of episode 11's aluminum plate: pick any set of small moves, and the work is equal on both sides.
Part 2 (--part free)    : a beam with nothing held: move the whole beam, or turn the whole beam by a small angle, and K times it is 0,
                             u transpose K u is 0 (costs no effort); bending it does cost effort. The equations are three short.
Part 3 (--part quad)    : compared with episode 5's checkerboard: one square quadrilateral element, 2x2 integration points and 1 point,
                             how much effort a shift, a turn, and a checkerboard-style move each cost.
Part 4 (--part supports): several ways to hold it; which ones stop all three motions (the bet in the video).
Part 5 (--part beam)    : cantilever beam: the whole left edge fixed, 35 N down at the right end; meshes finer and finer, compared with beam theory
                             (the run in the video).
Part 6 (--part solidspy): the same mesh, the same force and supports, handed to SolidsPy and compared with ours node by node
                             (install SolidsPy yourself: pip install solidspy==1.1.0.post1).

Units: length mm, force N, stress MPa (= N/mm^2); the big table K is in N/mm, f in N, u in mm;
u transpose K u is in N·mm (= twice the energy stored by the deformation, mJ).
Nodes, elements and unknowns are printed counting from 1; numpy counts from 0.

Usage:
  python3 cantilever_e12.py                    runs the first five parts (part 6 needs --part solidspy added separately)
  python3 cantilever_e12.py --part beam        cantilever beam, the mesh refined level by level (the run in the video)
  python3 cantilever_e12.py --part solidspy    checked once more by SolidsPy
  python3 cantilever_e12.py --part beam --L 50 try it yourself: a beam half as long (README section 5)
  python3 cantilever_e12.py --save-npz F       save the meshes and displacements needed for the pictures
Uses only numpy and scipy (the SolidsPy part also needs SolidsPy).
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E11"))
sys.path.insert(0, os.path.join(HERE, "..", "E05"))
sys.dont_write_bytecode = True
import elastic_e11 as E11      # noqa: E402  episode 11: D, B, small table, assembly, edge forces, stress
import quad_e05 as E05         # noqa: E402  episode 5: the four shape functions on the reference square, Gauss points
E06 = E11.E06                  # episode 6: mesh, outer edges, handling of the held unknowns

# ---------------------------------------------------------------- parameters (change here)
BEAM_L = 100.0     # beam length (x direction), mm
BEAM_H = 10.0      # beam height (y direction), mm
THICK = 1.0        # thickness t (out of the picture), mm; thin, so plane stress
E_AL = E11.E_AL    # 70000 MPa, the same aluminum as episode 11 (a number picked for the demo)
NU_AL = E11.NU_AL  # 0.33
LOAD = 35.0        # downward force at the right end, N (spread evenly over the right-end edge)
MESHES = (1, 2, 4, 8, 16)   # squares across the height; along the length it is 10 times as many (the squares are square)
NY_SHOW = 4        # the mesh shown on screen: 4 squares across the height (40 x 4 squares, 320 triangles)
NY_FREE = 2        # small mesh for parts 2 and 4: 20 x 2 squares
SHIFT = 0.01       # how far to shift, mm
TURN = 1e-3        # how far to turn, rad (a small angle)
SEED = 12          # random seed for the arbitrary small moves of part 1


# ---------------------------------------------------------------- unit check
# Each quantity is written as (power of N, power of mm).
DIM = {"E": (1, -2), "len": (0, 1), "F": (1, 0), "u": (0, 1), "K": (1, -1)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(2))


def unit_check():
    beam = dmul(DIM["F"], DIM["len"], DIM["len"], DIM["len"],
                tuple(-v for v in DIM["E"]), tuple(-v for v in DIM["len"]),
                tuple(-3 * v for v in DIM["len"]))                      # 4 P L^3 / (E t H^3)
    work = dmul(DIM["F"], DIM["u"])                                      # force x move
    energy = dmul(DIM["u"], DIM["K"], DIM["u"])                          # u^T K u
    ok = beam == DIM["u"] and work == energy == (1, 1)
    print("unit check: beam 4 P L^3 / (E t H^3) -> mm; force x move -> N mm; u^T K u -> N mm:",
          "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ======================================================= cantilever beam (shown section by section in the video)
def beam_theory(P=LOAD, L=BEAM_L, H=BEAM_H, E=E_AL, t=THICK):
    """Beam theory (a slender beam, cross-sections stay flat when bent, ignoring the little deformation from shear): the right end goes down 4 P L^3 / (E t H^3)."""
    return 4 * P * L ** 3 / (E * t * H ** 3)


def beam_mesh(ny, L=BEAM_L, H=BEAM_H, quads=False):
    """The beam mesh: episode 6's make_mesh (lay out squares, cut each along the diagonal into two triangles), units changed to mm.
    quads=True: the same nodes, but each square is not cut and is used as one quadrilateral (corners 1-4 counterclockwise, as in episode 5)."""
    h = H / ny
    nodes, tris, _ = E06.make_mesh([(0.0, L, 0.0, H, 0)], h)
    nodes = nodes * 1e3
    if not quads:
        return nodes, tris
    nx = round(L / h)
    quad = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
            for j in range(ny) for i in range(nx)]
    return nodes, np.array(quad)


def quad_stiffness(xy, D, t, n=2):
    """The 8x8 small table of one quadrilateral: episode 5's reference square and Gauss points, episode 11's D. n=1 uses only the one point in the middle.
    At each point: slopes of the shape functions along x, y -> B (3x8), then add weight x scale factor x t x B^T D B."""
    ke = np.zeros((8, 8))
    for xi, eta, w in E05.points_2d(n):
        J = E05.jacobian(xi, eta, xy)                       # [[dx/dxi, dx/deta], [dy/dxi, dy/deta]]
        slopes = np.linalg.solve(J.T, E05.shape_slopes(xi, eta))   # row 0 along x, row 1 along y
        B = np.zeros((3, 8))
        B[0, 0::2] = slopes[0]
        B[1, 1::2] = slopes[1]
        B[2, 0::2] = slopes[1]
        B[2, 1::2] = slopes[0]
        ke += w * np.linalg.det(J) * t * B.T @ D @ B
    return ke


def assemble_quads(nodes, quads, D, t, n=2):
    """Add the quadrilaterals into the big table one by one (the same bookkeeping as episode 11, 8 unknowns per element)."""
    rows, cols, vals = [], [], []
    for g in quads:
        ke = quad_stiffness(nodes[g], D, t, n)
        d = E11.dofs_of(g)
        rows.append(np.repeat(d, 8))
        cols.append(np.tile(d, 8))
        vals.append(ke.ravel())
    m = 2 * len(nodes)
    return sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                         shape=(m, m)).tocsr()


def rigid_motions(nodes, center=(0.0, 0.0)):
    """The three motions that don't change the shape (two numbers per node, in one column): shift right, shift up, turn a small angle about center.
    Small angle: point (x, y) moves by (-TURN (y - yc), TURN (x - xc))."""
    n = len(nodes)
    tx = np.tile([SHIFT, 0.0], n)
    ty = np.tile([0.0, SHIFT], n)
    x, y = nodes[:, 0] - center[0], nodes[:, 1] - center[1]
    rot = np.ravel(np.column_stack([-TURN * y, TURN * x]))
    return tx, ty, rot


def clamp_left(nodes):
    """The whole left edge fixed: u_x and u_y of every left-edge node are 0 (welded to the wall)."""
    left = np.flatnonzero(np.isclose(nodes[:, 0], 0.0))
    return np.sort(np.concatenate([2 * left, 2 * left + 1]))


def tip_load(nodes, elems, P=LOAD, L=BEAM_L, H=BEAM_H, t=THICK):
    """P newtons in all, evenly downward along the right-end edge: P / (H t) per square millimeter, shared out to the nodes with episode 11's edge_load."""
    edges = E06.boundary_edges(elems) if elems.shape[1] == 3 else quad_edges(elems)
    right = edges[np.all(np.isclose(nodes[edges, 0], L), axis=1)]
    return E11.edge_load(nodes, right, (0.0, -P / (H * t)), t)


def quad_edges(quads):
    """The outer edges of a quadrilateral mesh (edges that belong to only one quadrilateral)."""
    count = {}
    for g in quads:
        for a, b in zip(g, np.roll(g, -1)):
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, []) + [(a, b)]
    return np.array([v[0] for v in count.values() if len(v) == 1])


def solve_beam(ny, quads=False, E=E_AL, nu=NU_AL, P=LOAD, L=BEAM_L):
    """Cantilever beam: mesh -> big table -> force at the right end -> left end fixed (episode 6's fix_nodes) -> solve."""
    nodes, elems = beam_mesh(ny, L, quads=quads)
    D = E11.D_matrix(E, nu, "stress")
    K = assemble_quads(nodes, elems, D, THICK) if quads else E11.assemble_elastic(nodes, elems, D, THICK)
    f = tip_load(nodes, elems, P, L)
    fixed = clamp_left(nodes)
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, 0.0)
    u = np.zeros(2 * len(nodes))
    u[free] = spla.spsolve(Kr.tocsc(), rhs)
    right = np.isclose(nodes[:, 0], L)
    tip = u[1::2][right].mean()                          # average downward move of the nodes on the right-end edge
    return dict(nodes=nodes, elems=elems, D=D, K=K, f=f, fixed=fixed, free=free, u=u, tip=tip,
                ny=ny, quads=quads, L=L, P=P, E=E, nu=nu)


# ---------------------------------------------------------------- ways to hold it: how many effortless motions are left
def leftover_motions(nodes, fixed):
    """After holding the unknowns in fixed, which combinations of shifts and turns are still unaffected.
    Returns the ones left, each written as (a, b, c): a shift right + b shift up + c turn about (0, 0)."""
    R = np.column_stack(rigid_motions(nodes))           # 2N x 3
    C = R[fixed]                                         # how much each of the three motions moves the held unknowns
    _, s, vt = np.linalg.svd(C)
    rank = int(np.sum(s > 1e-9 * max(s.max(), 1e-300))) if len(s) else 0
    return [vt[i] for i in range(rank, 3)]


def describe_motion(abc):
    a, b, c = abc
    if abs(c) > 1e-9:
        x0, y0 = -b * TURN / (c * SHIFT), a * TURN / (c * SHIFT)
        return f"turning about ({x0 + 0.0:g}, {y0 + 0.0:g}) mm"
    ang = np.degrees(np.arctan2(b, a))
    return {0: "sliding right/left", 90: "sliding up/down"}.get(int(round(ang)) % 180,
                                                              f"sliding at {ang:.0f} deg")


# ================================================================ printing (watch the output in the video; this section is not walked through)
def node_no(nodes, x, y):
    return int(np.flatnonzero(np.isclose(nodes[:, 0], x) & np.isclose(nodes[:, 1], y))[0])


def small(v, tol):
    return f"< {tol:.0e}" if abs(v) < tol else f"{v:.3g}"


def part_spring():
    # 1) One spring: episode 11's rubber band, k = 0.06 N/mm, pull 0.6 N
    E_band = (E11.BAND_F / (E11.BAND_W * E11.BAND_T)) / (E11.BAND_DL / E11.BAND_L)   # 1 MPa
    k = E_band * E11.BAND_W * E11.BAND_T / E11.BAND_L                                # E A / L
    F = E11.BAND_F
    du = 0.1
    print(f"\nvirtual work, one spring (the rubber band of episode 11): k = {k:g} N/mm, pulled with {F:g} N")
    print(f"  try a stretch u, then move a tiny extra {du:g} mm:")
    print(f"  {'u [mm]':>8} {'force x extra [N mm]':>21} {'spring k u x extra [N mm]':>26}")
    for u in (8.0, 10.0, 12.0):
        print(f"  {u:8g} {F * du:21.3f} {k * u * du:26.3f}" + ("   <- equal" if np.isclose(F, k * u) else ""))
    print(f"  equal only for u = {F / k:g} mm, i.e. k u = F: the work check gives back K u = f")
    # 2) Episode 11's aluminum plate: the solved u; pick a few sets of small moves (0 where held), and the work is equal on both sides
    r = E11.solve_plate()
    rng = np.random.default_rng(SEED)
    print(f"\nthe plate of episode 11 (solved u): pick tiny moves at random, 0 where it is held")
    print(f"  {'move':>6} {'outside forces x move [N mm]':>30} {'inside (stresses x strains) [N mm]':>36}")
    for i in range(3):
        dv = np.zeros(2 * len(r["nodes"]))
        dv[r["free"]] = rng.uniform(-1e-3, 1e-3, size=len(r["free"]))
        outside = dv @ r["f"]
        inside = 0.0
        for g in r["elems"]:                                # each triangle: thickness x area x virtual strain . stress
            B, area = E11.element_B(r["nodes"][g])
            d = E11.dofs_of(g)
            inside += E11.THICK * area * (B @ dv[d]) @ (r["D"] @ B @ r["u"][d])
        print(f"  {i + 1:6d} {outside:30.6f} {inside:36.6f}")
    print("  equal for every move: that is the same as K u = f on every unknown that is not held")


def part_free(ny=NY_FREE):
    nodes, elems = beam_mesh(ny)
    D = E11.D_matrix(E_AL, NU_AL, "stress")
    K = E11.assemble_elastic(nodes, elems, D, THICK)
    m = K.shape[0]
    print(f"\nbeam {BEAM_L:g} x {BEAM_H:g} mm, t = {THICK:g} mm, aluminium E = {E_AL:g} MPa, nu = {NU_AL:g}")
    print(f"nothing held: mesh {round(BEAM_L / (BEAM_H / ny))} x {ny} squares, {len(nodes)} nodes, "
          f"{len(elems)} triangles, {m} unknowns")
    tx, ty, rot = rigid_motions(nodes, (BEAM_L / 2, BEAM_H / 2))
    x = nodes[:, 0]
    bend = np.ravel(np.column_stack([np.zeros(len(nodes)), -SHIFT * (x / BEAM_L) ** 2]))
    print(f"  {'motion':<40} {'largest |K u| [N]':>18} {'u^T K u [N mm]':>15}")
    for name, v in ((f"whole beam {SHIFT:g} mm right", tx), (f"whole beam {SHIFT:g} mm up", ty),
                    (f"whole beam turned {TURN:g} rad", rot),
                    (f"bent: tip {SHIFT:g} mm down (u_y ~ x^2)", bend)):
        Kv = K @ v
        print(f"  {name:<40} {small(np.abs(Kv).max(), 1e-9):>18} {small(v @ Kv, 1e-9):>15}")
    rank = np.linalg.matrix_rank(K.toarray(), tol=1e-9 * abs(K).max())
    print(f"  {m} rows of K, but only {rank} carry independent information ({m - rank} short)")
    f = tip_load(nodes, elems)
    print(f"  add {LOAD:g} N at the tip, nothing held: forces add up to {f[0::2].sum() + 0.0:g} N sideways, "
          f"{f[1::2].sum():g} N up -> no balance, no answer")
    print("  (forces that do balance: any of the three motions could be added -> no unique answer)")


def part_quad():
    xy = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])   # one 10 mm square
    D = E11.D_matrix(E_AL, NU_AL, "stress")
    tx, ty, rot = rigid_motions(xy, (5.0, 5.0))
    checker = np.ravel(np.column_stack([SHIFT * np.array([1.0, -1.0, 1.0, -1.0]), np.zeros(4)]))
    stretch = np.ravel(np.column_stack([1e-3 * xy[:, 0], np.zeros(4)]))
    print(f"\none square element {10:g} x {10:g} mm (the four-corner element of episode 5), "
          f"aluminium, t = {THICK:g} mm")
    print(f"  u^T K u [N mm]{'':<26} {'2x2 points':>11} {'1 point':>9}")
    k2, k1 = quad_stiffness(xy, D, THICK, 2), quad_stiffness(xy, D, THICK, 1)
    rows = ((f"moved {SHIFT:g} mm right", tx), (f"moved {SHIFT:g} mm up", ty),
            (f"turned {TURN:g} rad", rot),
            (f"checkerboard: corners +-{SHIFT:g} mm in x", checker),
            ("stretched 0.001 along x", stretch))
    for name, v in rows:
        print(f"  {name:<40} {small(v @ k2 @ v, 1e-9):>11} {small(v @ k1 @ v, 1e-9):>9}")
    print("  moving and turning cost nothing with any number of points;")
    print("  the checkerboard costs nothing only when one point cannot see it")


def part_supports(ny=NY_FREE):
    nodes, elems = beam_mesh(ny)
    D = E11.D_matrix(E_AL, NU_AL, "stress")
    K = E11.assemble_elastic(nodes, elems, D, THICK)
    bl, br, tl = node_no(nodes, 0, 0), node_no(nodes, BEAM_L, 0), node_no(nodes, 0, BEAM_H)
    left = np.flatnonzero(np.isclose(nodes[:, 0], 0.0))
    nm = lambda n: f"node {n + 1}"          # noqa: E731
    print(f"\nwhich supports stop all three motions? beam mesh {round(BEAM_L / (BEAM_H / ny))} x {ny}, "
          f"{len(nodes)} nodes")
    print(f"  {nm(bl)} = bottom-left (0, 0), {nm(br)} = bottom-right ({BEAM_L:g}, 0), "
          f"{nm(tl)} = top-left (0, {BEAM_H:g})")
    choices = (
        ("a", "bottom-left x, y + bottom-right y", [2 * bl, 2 * bl + 1, 2 * br + 1]),
        ("b", "bottom-left x, y + top-left y", [2 * bl, 2 * bl + 1, 2 * tl + 1]),
        ("c", "bottom-left x, y + top-left x", [2 * bl, 2 * bl + 1, 2 * tl]),
        ("d", "left edge x + bottom-left y (episode 11)", list(2 * left) + [2 * bl + 1]),
        ("e", "left edge x and y (clamped, the cantilever)", list(clamp_left(nodes))),
    )
    for tag, name, fixed in choices:
        fixed = np.array(sorted(fixed))
        rest = leftover_motions(nodes, fixed)
        free = np.setdiff1d(np.arange(K.shape[0]), fixed)
        Kr = K[free][:, free].toarray()
        rank = np.linalg.matrix_rank(Kr, tol=1e-9 * abs(Kr).max())
        verdict = "all three stopped" if not rest else "still free: " + "; ".join(map(describe_motion, rest))
        print(f"  ({tag}) {name:<44} holds {len(fixed):2d}: {verdict}")
        print(f"      equations {len(free)}, independent {rank}" +
              (" -> one answer" if rank == len(free) else f" -> {len(free) - rank} short, no unique answer"))


def part_beam(L=BEAM_L, save=None):
    exact = beam_theory(L=L)
    print(f"\ncantilever {L:g} x {BEAM_H:g} mm, t = {THICK:g} mm (plane stress), E = {E_AL:g} MPa, "
          f"nu = {NU_AL:g}")
    print(f"  left edge clamped (every node: u_x = u_y = 0); right edge: {LOAD:g} N down, spread evenly")
    print(f"  beam theory: tip down 4 P L^3 / (E t H^3) = 4 x {LOAD:g} x {L:g}^3 / "
          f"({E_AL:g} x {THICK:g} x {BEAM_H:g}^3) = {exact:.3f} mm")
    print(f"  {'mesh':>9} {'nodes':>6} {'unknowns':>9} {'triangles: tip':>15} {'/ beam':>7}"
          f" {'squares (2x2 points): tip':>26} {'/ beam':>7}")
    res = {}
    for ny in MESHES:
        rt = solve_beam(ny, L=L)
        rq = solve_beam(ny, quads=True, L=L)
        res[ny] = (rt, rq)
        nx = round(L / (BEAM_H / ny))
        print(f"  {f'{nx} x {ny}':>9} {len(rt['nodes']):6d} {2 * len(rt['nodes']):9d} "
              f"{-rt['tip']:13.3f} mm {-rt['tip'] / exact:7.2f} {-rq['tip']:24.3f} mm {-rq['tip'] / exact:7.2f}")
    r = res[NY_SHOW][0] if NY_SHOW in res else None
    if r is not None:
        react = (r["K"] @ r["u"] - r["f"])[r["fixed"]]
        print(f"  mesh {round(L / (BEAM_H / NY_SHOW))} x {NY_SHOW}: wall holds {np.round(react[1::2].sum(), 6) + 0.0:.3f} N up, "
              f"{np.round(react[0::2].sum(), 6) + 0.0:.3f} N sideways")
    if save:
        out = {}
        for ny, (rt, rq) in res.items():
            out[f"tri{ny}_nodes"], out[f"tri{ny}_elems"], out[f"tri{ny}_u"] = rt["nodes"], rt["elems"], rt["u"]
            out[f"quad{ny}_elems"], out[f"quad{ny}_u"] = rq["elems"], rq["u"]
            out[f"tri{ny}_tip"], out[f"quad{ny}_tip"] = rt["tip"], rq["tip"]
        np.savez_compressed(save, **out, meshes=np.array(MESHES), exact=exact, L=L, H=BEAM_H, P=LOAD)
        print(f"saved {save}")
    return res


def part_solidspy(ny=NY_SHOW):
    try:
        import solidspy
        import solidspy.assemutil as ass
        import solidspy.postprocesor as pos
        import solidspy.solutil as sol
    except ImportError:
        print("\nSolidsPy is not installed: pip install solidspy==1.1.0.post1 (README section 1)")
        return
    from importlib.metadata import version
    print(f"\nsame cantilever, handed to SolidsPy {version('solidspy')} (someone else's program)")
    print("  same nodes, same elements, same forces on the same nodes, same clamped left edge;")
    print("  SolidsPy builds its own element tables, assembles and solves")
    for quads, etype, label in ((False, 3, "3-node triangles"), (True, 1, "4-node squares")):
        r = solve_beam(ny, quads=quads)
        nodes, elems = r["nodes"], r["elems"]
        n = len(nodes)
        sp_nodes = np.column_stack([np.arange(n), nodes])                      # number, x, y
        cons = np.zeros((n, 2), dtype=int)
        cons.ravel()[r["fixed"]] = -1                                          # -1: held
        sp_elems = np.column_stack([np.arange(len(elems)), np.full(len(elems), etype),
                                    np.zeros(len(elems), dtype=int), elems])   # number, type, material, nodes
        mats = np.array([[E_AL, NU_AL]])                                       # plane stress, thickness 1
        loaded = np.flatnonzero(np.abs(r["f"]).reshape(-1, 2).sum(axis=1) > 0)
        loads = np.column_stack([loaded, r["f"].reshape(-1, 2)[loaded]])
        assem_op, bc_array, neq = ass.DME(cons, sp_elems)
        Ksp, _ = ass.assembler(sp_elems, mats, sp_nodes, neq, assem_op)
        rhs = ass.loadasem(loads, bc_array, neq)
        usp = pos.complete_disp(bc_array, sp_nodes, sol.static_sol(Ksp, rhs))
        tip_sp = usp[np.isclose(nodes[:, 0], BEAM_L), 1].mean()
        diff = np.abs(usp.ravel() - r["u"]).max()
        print(f"  {label}, mesh {round(BEAM_L / (BEAM_H / ny))} x {ny}: {neq} equations in SolidsPy, "
              f"{len(r['free'])} in ours")
        print(f"    tip: SolidsPy {-tip_sp:.6f} mm, ours {-r['tip']:.6f} mm; "
              f"largest difference over all nodes {small(diff, 1e-9)} mm")
    print("  checked: element tables, assembly, holding, solving; not checked: mesh and nodal forces (ours)")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "spring", "free", "quad", "supports", "beam", "solidspy"],
                   default="all")
    p.add_argument("--L", type=float, default=BEAM_L, help="beam length [mm] (part beam)")
    p.add_argument("--save-npz", default=None)
    a = p.parse_args()
    unit_check()
    if a.part in ("all", "spring"):
        part_spring()
    if a.part in ("all", "free"):
        part_free()
    if a.part in ("all", "quad"):
        part_quad()
    if a.part in ("all", "supports"):
        part_supports()
    if a.part in ("all", "beam"):
        part_beam(a.L, a.save_npz)
    if a.part == "solidspy":
        part_solidspy()


if __name__ == "__main__":
    main()
