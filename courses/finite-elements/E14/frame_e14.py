# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E14: bars and beams for slender parts: a ruler lying flat vs standing on edge (second moment of area), the cube in beam theory,
bars that only take tension and compression (truss), beams with rotation added (frame), and finally a two-link robot arm, compared with episode 12's 2D solid program.

Part 1 (--part ruler): the same 10 x 1 mm cross-section, bent once lying flat and once standing on edge: how much the second moment of area differs;
                          then adding strips one by one, to see where b h^3 / 12 comes from.
Part 2 (--part one)  : episode 12's cantilever beam with just one beam element: remove the wall end, leaving 2 unknowns
                          (how far the end goes down, how much it turns); the 2 x 2 system can be solved by hand; compared with episode 12's solid mesh.
Part 3 (--part truss): bar elements (tension and compression only, 2 unknowns u, v per node): a triangular bracket on a wall;
                          then the two-link arm treated as bars too (shoulder and elbow both hinges): what the program says.
Part 4 (--part arm)  : the two-link arm with beam elements (3 unknowns per node, u, v, rotation; the elbow is welded):
                          how far the end goes down, how much each link contributes; the same arm handed to episode 12's 2D solid program, comparing unknowns and results
                          (the run in the video).

Units: length mm, force N, Young's modulus MPa (= N/mm^2); cross-sectional area A in mm^2, second moment of area I in mm^4;
rotation in rad (radians), moment in N mm. Nodes and elements are printed counting from 1; numpy counts from 0.

Usage:
  python3 frame_e14.py                  runs all four parts (about 10 seconds, most of it the fine meshes of part 4)
  python3 frame_e14.py --part arm       two-link arm: beam elements vs episode 12's solid program (the run in the video)
  python3 frame_e14.py --part truss     bar elements: the triangular bracket, the two-link arm as bars
  python3 frame_e14.py --part arm --L2 150   try it yourself: forearm lengthened to 150 mm (README section 5)
  python3 frame_e14.py --save-npz F     save the nodes and displacements needed for the pictures
Uses only numpy and scipy; part 4 imports episode 12's course materials (which in turn import episodes 11, 6 and 5),
so the E05, E06, E11, E12 and E14 folders must sit side by side.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E12"))
sys.dont_write_bytecode = True
import cantilever_e12 as E12   # noqa: E402  episode 12: cantilever beam, quadrilateral elements, force at the right end
E11, E06 = E12.E11, E12.E06    # episode 11: D, triangle small table, assembly, edge forces; episode 6: mesh, fix_nodes

# ---------------------------------------------------------------- parameters (change here)
E_AL = E12.E_AL    # 70000 MPa, the same aluminum as episodes 11 and 12 (a number picked for the demo)
NU_AL = E12.NU_AL  # 0.33 (only the solid program needs it)
SEC_H = 10.0       # cross-section height (in the picture, the direction it bends), mm, the same as episode 12's beam
SEC_T = 1.0        # cross-section thickness (out of the picture), mm
L1 = 100.0         # upper arm: up from the shoulder, mm (length of the center line, shoulder to elbow)
L2 = 100.0         # forearm: forward from the elbow, mm (elbow to end)
LOAD = 10.0        # downward force at the end, N (a teaching number, not a safe load)
BEAM_P = E12.LOAD  # part 2: the 35 N of episode 12's beam
BEAM_L = E12.BEAM_L
PER_LINK = (1, 2, 4, 8)        # beam elements: how many pieces per link
SOLID_NY = (2, 4, 8, 16)       # solid: cells across the cross-section height (square side 10 / ny mm)
STRIPS = (1, 2, 10, 100)       # part 1: how many strips the cross-section is cut into
STIFF = 1e6                    # "how much each link contributes": how many times stiffer the other link is made


def area(h=SEC_H, t=SEC_T):
    return h * t


def inertia(h=SEC_H, t=SEC_T):
    """Second moment of area: bending about the cross-section's center line, I = thickness x height^3 / 12 (height = the direction it bends)."""
    return t * h ** 3 / 12


# ---------------------------------------------------------------- unit check
# Each quantity is written as (power of N, power of mm).
DIM = {"E": (1, -2), "len": (0, 1), "F": (1, 0), "A": (0, 2), "I": (0, 4)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(2))


def inv(d):
    return tuple(-v for v in d)


def unit_check():
    L = DIM["len"]
    bar = dmul(DIM["E"], DIM["A"], inv(L))                         # E A / L -> N/mm
    bend = dmul(DIM["E"], DIM["I"], inv(L), inv(L), inv(L))         # 12 E I / L^3 -> N/mm
    turn = dmul(DIM["E"], DIM["I"], inv(L))                         # 4 E I / L -> N mm (per radian)
    drop = dmul(DIM["F"], L, L, L, inv(DIM["E"]), inv(DIM["I"]))    # P L^3 / (E I) -> mm
    ok = bar == bend == (1, -1) and turn == (1, 1) and drop == L
    print("unit check: E A / L and E I / L^3 -> N/mm; E I / L -> N mm; P L^3 / (E I) -> mm:",
          "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ======================================================= the two kinds of small table (shown section by section in the video)
def bar_table(xy, E, A):
    """Bar element (tension and compression only): episode 1's spring k = E A / L, turned to the bar's direction.
    A bar only feels stretch along its own direction: the part of (u2 - u1) along the bar direction (c, s).
    Order of unknowns: u, v of node 1, u, v of node 2 (4 x 4)."""
    d = xy[1] - xy[0]
    L = np.hypot(*d)
    c, s = d / L
    k = E * A / L
    n = np.array([-c, -s, c, s])           # stretch = n . (u1, v1, u2, v2)
    return k * np.outer(n, n)


def frame_table(xy, E, A, I):
    """Beam element (for frames): three unknowns per node, u, v, rotation (6 x 6).
    First write it in the beam's own direction (along the beam = tension and compression, as for a bar; across + rotation = bending, the set with coefficient E I / L^3),
    then turn it to x, y: as for the bar; rotation needs no turning."""
    d = xy[1] - xy[0]
    L = np.hypot(*d)
    c, s = d / L
    a = E * A / L
    b = E * I / L ** 3
    k = np.array([
        [a, 0, 0, -a, 0, 0],
        [0, 12 * b, 6 * b * L, 0, -12 * b, 6 * b * L],
        [0, 6 * b * L, 4 * b * L * L, 0, -6 * b * L, 2 * b * L * L],
        [-a, 0, 0, a, 0, 0],
        [0, -12 * b, -6 * b * L, 0, 12 * b, -6 * b * L],
        [0, 6 * b * L, 2 * b * L * L, 0, -6 * b * L, 4 * b * L * L]])
    R = np.zeros((6, 6))
    for i in (0, 3):
        R[i:i + 3, i:i + 3] = [[c, s, 0], [-s, c, 0], [0, 0, 1]]
    return R.T @ k @ R


def assemble(nodes, elems, table, per_node):
    """Add element by element into the big table (the bookkeeping of episodes 1 and 6); per_node = unknowns per node."""
    m = per_node * len(nodes)
    K = np.zeros((m, m))
    for e, (i, j) in enumerate(elems):
        d = np.r_[per_node * i + np.arange(per_node), per_node * j + np.arange(per_node)]
        K[np.ix_(d, d)] += table(e, nodes[[i, j]])
    return K


def solve_held(K, f, held):
    """Hold the unknowns in held (equal to 0) and solve for the rest; first count whether there are enough independent equations."""
    free = np.setdiff1d(np.arange(K.shape[0]), held)
    Kr = K[np.ix_(free, free)]
    d = np.sqrt(np.abs(np.diag(Kr)))                       # scale by the diagonal first (rotations and displacements differ in size a lot), then count
    d[d == 0] = 1.0
    S = Kr / np.outer(d, d)
    rank = np.linalg.matrix_rank(S, tol=1e-9 * np.abs(S).max())
    u = np.zeros(K.shape[0])
    if rank == len(free):
        u[free] = np.linalg.solve(Kr, f[free])
    return u, free, rank


# ======================================================= the two-link arm
def arm_nodes(n, l1=L1, l2=L2):
    """Shoulder (0, 0) -> elbow (0, l1) -> end (l2, l1), each link split into n pieces, nodes along the center line."""
    up = [(0.0, l1 * i / n) for i in range(n + 1)]
    fore = [(l2 * i / n, l1) for i in range(1, n + 1)]
    nodes = np.array(up + fore)
    elems = [(i, i + 1) for i in range(2 * n)]
    return nodes, elems


def solve_arm_frame(n, l1=L1, l2=L2, P=LOAD, stiff_up_bend=1.0, stiff_up_squeeze=1.0, stiff_fore=1.0):
    """The arm with beam elements: shoulder held in u, v, rotation (motor locked, base not moving), elbow welded (the two links share one rotation), P down at the end.
    stiff_* are only for "how much each link contributes": how many times stiffer the upper arm's bending, the upper arm's tension and compression, or the whole forearm is made."""
    nodes, elems = arm_nodes(n, l1, l2)
    A, I = area(), inertia()

    def table(e, xy):
        if e < n:                                                    # upper arm
            return frame_table(xy, E_AL, A * stiff_up_squeeze, I * stiff_up_bend)
        return frame_table(xy, E_AL, A * stiff_fore, I * stiff_fore)  # forearm
    K = assemble(nodes, elems, table, 3)
    f = np.zeros(K.shape[0])
    f[3 * (len(nodes) - 1) + 1] = -P
    u, free, rank = solve_held(K, f, np.array([0, 1, 2]))
    return dict(nodes=nodes, elems=elems, K=K, f=f, u=u, free=free, rank=rank,
                tip=-u[3 * (len(nodes) - 1) + 1], tip_x=u[3 * (len(nodes) - 1)],
                tip_turn=u[3 * (len(nodes) - 1) + 2], elbow_x=u[3 * n], elbow_turn=u[3 * n + 2])


def arm_formula(l1=L1, l2=L2, P=LOAD):
    """Slender beam formulas (the same assumptions as part 2): the forearm itself bends P l2^3 / (3 E I);
    the upper arm is bent by the moment P l2, the elbow turns P l2 l1 / (E I), the forearm turns with it, and the end goes down l2 times that much more; the upper arm is shortened by compression P l1 / (E A)."""
    EI, EA = E_AL * inertia(), E_AL * area()
    fore = P * l2 ** 3 / (3 * EI)
    up = P * l2 * l1 / EI * l2
    squeeze = P * l1 / EA
    return fore, up, squeeze


def solid_arm(ny, quads, l1=L1, l2=L2, P=LOAD):
    """The same arm as a 2D solid (episode 12's program): two rectangles pieced into an L shape, center lines aligned with the beam elements':
    upper arm x in [-H/2, H/2], y from 0 to l1 + H/2; forearm x from H/2 to l2, y in l1 +- H/2;
    the shoulder edge (y = 0) welded; P down in all, evenly over the end edge (x = l2). Plane stress, thickness t."""
    h, H = SEC_H / ny, SEC_H
    blocks = [(-H / 2, H / 2, 0.0, l1 + H / 2, 0), (H / 2, l2, l1 - H / 2, l1 + H / 2, 0)]
    nodes, tris, _ = E06.make_mesh(blocks, h)
    nodes = nodes * 1e3
    D = E11.D_matrix(E_AL, NU_AL, "stress")
    if quads:   # the same nodes, each square not cut (episode 6's mesh with each pair of triangles pieced back into one square)
        elems = np.column_stack([tris[0::2, 0], tris[0::2, 1], tris[0::2, 2], tris[1::2, 2]])
        K = E12.assemble_quads(nodes, elems, D, SEC_T)
    else:
        elems = tris
        K = E11.assemble_elastic(nodes, elems, D, SEC_T)
    f = E12.tip_load(nodes, elems, P=P, L=l2, H=SEC_H, t=SEC_T)
    shoulder = np.flatnonzero(np.isclose(nodes[:, 1], 0.0))
    held = np.sort(np.r_[2 * shoulder, 2 * shoulder + 1])
    Kr, rhs, free = E06.fix_nodes(K, f, held, 0.0)
    u = np.zeros(2 * len(nodes))
    u[free] = spla.spsolve(Kr.tocsc(), rhs)
    tip = -u[1::2][np.isclose(nodes[:, 0], l2)].mean()
    return dict(nodes=nodes, elems=elems, u=u, tip=tip, unknowns=2 * len(nodes), held=len(held))


# ================================================================ printing (watch the output in the video; this section is not walked through)
def part_ruler():
    print(f"\na narrow ruler: section {SEC_H:g} mm x {SEC_T:g} mm (the same as the beam of episode 12)")
    print(f"  {'bent across':<22} {'width b':>8} {'height h':>9} {'I = b h^3 / 12 [mm^4]':>23}")
    flat, edge = inertia(SEC_T, SEC_H), inertia(SEC_H, SEC_T)
    print(f"  {'lying flat (h = ' + f'{SEC_T:g})':<22} {SEC_H:8g} {SEC_T:9g} {flat:23.3f}")
    print(f"  {'on its edge (h = ' + f'{SEC_H:g})':<22} {SEC_T:8g} {SEC_H:9g} {edge:23.3f}")
    print(f"  on its edge / lying flat = {edge / flat:.0f} = ({SEC_H:g} / {SEC_T:g})^2: same area, further from the middle")
    print(f"  strip by strip (on its edge): each strip adds width x thickness x (distance to middle)^2")
    print(f"  {'strips':>8} {'sum [mm^4]':>12}")
    for n in STRIPS:
        dy = SEC_H / n
        y = -SEC_H / 2 + dy * (np.arange(n) + 0.5)
        print(f"  {n:8d} {np.sum(SEC_T * dy * y ** 2):12.3f}")
    print(f"  {'exact':>8} {edge:12.3f}")


def part_one():
    EI = E_AL * inertia()
    L, P = BEAM_L, BEAM_P
    a, b, c = 12 * EI / L ** 3, 6 * EI / L ** 2, 4 * EI / L
    print(f"\nthe cantilever of episode 12 ({L:g} x {SEC_H:g} x {SEC_T:g} mm, {P:g} N down at the tip), ONE beam element")
    print(f"  E I = {E_AL:g} x {inertia():.3f} = {EI:.4g} N mm^2")
    print(f"  wall end held (u_x, u_y, turn = 0); 2 unknowns left: tip u_y [mm], tip turn [rad]")
    print(f"   [ {a:9.1f}  {-b:9.1f} ] [ u_y  ]   [ {-P:g} ]")
    print(f"   [ {-b:9.1f}  {c:9.1f} ] [ turn ] = [ 0 ]")
    print(f"   (12 E I / L^3, -6 E I / L^2; -6 E I / L^2, 4 E I / L)")
    det = a * c - b * b
    v = -P * c / det
    th = -P * b / det
    print(f"  second row: turn = (6 / (4 L)) u_y = 1.5 u_y / L; into the first: (12 - 9) E I / L^3 x u_y = -P")
    print(f"  tip down {-v:.3f} mm, tip turned {-th:.4f} rad clockwise")
    print(f"  beam theory P L^3 / (3 E I) = 4 P L^3 / (E t H^3) = {P * L ** 3 / (3 * EI):.3f} mm")
    r = E12.solve_beam(16)
    print(f"  episode 12, 2-D solid, 160 x 16 squares cut into triangles: {2 * len(r['nodes'])} unknowns, "
          f"tip {-r['tip']:.3f} mm")
    print(f"  L = 50, 100, 200 mm: tip " +
          ", ".join(f"{P * l ** 3 / (3 * EI):g}" for l in (50.0, 100.0, 200.0)) + " mm (x 8 each time L doubles)")


def part_truss():
    A = area()
    print(f"\ntruss: bars only get longer or shorter (2 unknowns per node: u_x, u_y)")
    print(f"  bar table = the spring of episode 1 with k = E A / L, turned to the bar's direction")
    # (1) Triangular bracket on a wall: a horizontal bar on top, a diagonal brace below, both hung on the wall with hinges
    nodes = np.array([[0.0, 0.0], [0.0, L1], [L2, L1]])
    elems = [(1, 2), (0, 2)]
    K = assemble(nodes, elems, lambda e, xy: bar_table(xy, E_AL, A), 2)
    f = np.zeros(6)
    f[5] = -LOAD
    u, free, rank = solve_held(K, f, np.array([0, 1, 2, 3]))
    print(f"(1) wall bracket: top bar (0, {L1:g})-({L2:g}, {L1:g}), brace (0, 0)-({L2:g}, {L1:g})")
    print(f"    both pinned to the wall; {LOAD:g} N down at the tip")
    print(f"    equations {len(free)}, independent {rank} -> one answer")
    for (i, j), name in zip(elems, ("top bar", "brace")):
        d = nodes[j] - nodes[i]
        L = np.hypot(*d)
        stretch = (u[2 * j:2 * j + 2] - u[2 * i:2 * i + 2]) @ d / L
        force = E_AL * A / L * stretch
        print(f"    {name:<8} {L:6.1f} mm long: " +
              (f"pulled {force:5.1f} N" if force > 0 else f"pushed {-force:5.1f} N"))
    print(f"    tip down {-u[5]:.4f} mm")
    # (2) The two-link arm treated as bars too: shoulder and elbow both hinges
    nodes, elems = arm_nodes(1)
    K = assemble(nodes, elems, lambda e, xy: bar_table(xy, E_AL, A), 2)
    f = np.zeros(6)
    f[5] = -LOAD
    u, free, rank = solve_held(K, f, np.array([0, 1]))
    print(f"(2) the two-link arm as bars: shoulder (0, 0), elbow (0, {L1:g}), tip ({L2:g}, {L1:g})")
    print(f"    pin at the shoulder, pin at the elbow; {LOAD:g} N down at the tip")
    print(f"    equations {len(free)}, independent {rank}" +
          (" -> one answer" if rank == len(free) else f" -> {len(free) - rank} short, no unique answer"))
    # Which moves cost no effort: the forearm turning about the elbow (the end moves vertically), the whole arm turning about the shoulder (the elbow moves sideways, the end follows)
    Kr = K[np.ix_(free, free)]
    swing_fore = np.array([0.0, 0.0, 0.0, 1.0])       # elbow still, end moves up: the forearm turns about the elbow
    swing_all = np.array([-1.0, 0.0, -1.0, L2 / L1])  # turn a small angle about the shoulder: elbow to the left, end to the left and up
    for name, v in (("forearm swings about the elbow", swing_fore),
                    ("whole arm swings about the shoulder", swing_all)):
        print(f"    {name:<38} largest |K u| {E12.small(np.abs(Kr @ v).max(), 1e-9)} N")
    print(f"    a bar cannot resist being turned: nothing holds the forearm up")


def part_arm(l2=L2, save=None):
    A, I = area(), inertia()
    print(f"\ntwo-link arm: upper arm {L1:g} mm straight up from the shoulder, forearm {l2:g} mm forward")
    print(f"  section {SEC_H:g} mm high x {SEC_T:g} mm thick (A = {A:g} mm^2, I = {I:.2f} mm^4), "
          f"aluminium E = {E_AL:g} MPa")
    print(f"  shoulder held (u_x = u_y = turn = 0), elbow welded, {LOAD:g} N down at the tip")
    print(f"frame: beam elements, 3 unknowns per node (u_x, u_y, turn)")
    print(f"  {'per link':>8} {'nodes':>6} {'unknowns':>9} {'held':>5} {'tip down [mm]':>14}")
    res = {}
    for n in PER_LINK:
        r = solve_arm_frame(n, l2=l2)
        res[n] = r
        print(f"  {n:8d} {len(r['nodes']):6d} {3 * len(r['nodes']):9d} {3:5d} {r['tip']:14.3f}")
    fore, up, squeeze = arm_formula(l2=l2)
    print(f"  slender-beam formula: {fore + up + squeeze:.3f} mm")
    print(f"where the {res[1]['tip']:.4f} mm comes from (one part at a time, the rest {STIFF:.0e} x stiffer):")
    only_fore = solve_arm_frame(1, l2=l2, stiff_up_bend=STIFF, stiff_up_squeeze=STIFF)["tip"]
    only_up = solve_arm_frame(1, l2=l2, stiff_up_squeeze=STIFF, stiff_fore=STIFF)["tip"]
    print(f"  forearm bends        {only_fore:7.4f} mm   (formula P L2^3 / (3 E I) = {fore:.4f})")
    print(f"  upper arm bends      {only_up:7.4f} mm   (formula P L2 L1 / (E I) x L2 = {up:.4f})")
    print(f"  upper arm squeezed   {res[1]['tip'] - only_fore - only_up:7.4f} mm   (formula P L1 / (E A) = {squeeze:.4f})")
    print(f"the same arm as a 2-D solid (episode 12's program)")
    print(f"  shoulder edge welded, {LOAD:g} N spread on the tip edge")
    print(f"  {'square [mm]':>11} {'unknowns':>9} {'triangles: tip':>15} {'squares: tip':>13}")
    solids = {}
    for ny in SOLID_NY:
        rt, rq = solid_arm(ny, False, l2=l2), solid_arm(ny, True, l2=l2)
        solids[ny] = (rt, rq)
        print(f"  {SEC_H / ny:11.3f} {rt['unknowns']:9d} {rt['tip']:12.3f} mm {rq['tip']:10.3f} mm")
    if save:
        out = {}
        for n, r in res.items():
            out[f"frame{n}_nodes"], out[f"frame{n}_u"] = r["nodes"], r["u"]
        for ny, (rt, rq) in solids.items():
            out[f"tri{ny}_nodes"], out[f"tri{ny}_elems"], out[f"tri{ny}_u"] = rt["nodes"], rt["elems"], rt["u"]
            out[f"quad{ny}_elems"], out[f"quad{ny}_u"] = rq["elems"], rq["u"]
        np.savez_compressed(save, **out, per_link=np.array(PER_LINK), solid_ny=np.array(SOLID_NY),
                            L1=L1, L2=l2, H=SEC_H, P=LOAD, only_fore=only_fore, only_up=only_up)
        print(f"saved {save}")
    return res, solids


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "ruler", "one", "truss", "arm"], default="all")
    p.add_argument("--L2", type=float, default=L2, help="forearm length [mm] (part arm)")
    p.add_argument("--save-npz", default=None)
    a = p.parse_args()
    unit_check()
    if a.part in ("all", "ruler"):
        part_ruler()
    if a.part in ("all", "one"):
        part_one()
    if a.part in ("all", "truss"):
        part_truss()
    if a.part in ("all", "arm"):
        part_arm(a.L2, a.save_npz)


if __name__ == "__main__":
    main()
