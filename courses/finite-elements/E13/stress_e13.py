# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E13: how to read a stress plot: which numbers you can trust and which you can't (stress concentration, singularities).

The program is still episode 11's plane-problem program (../E11/elastic_e11.py, not a line changed: material matrix, assembly, edge forces,
stress of each triangle), and the cantilever beam is episode 12's (../E12/cantilever_e12.py, not a line changed). Only three things are new in this episode:
    nodal_average  nodal averaging: at each node, add up the stresses of the triangles around it and divide by how many (for drawing a "smooth" contour plot)
    hole_mesh      mesh of a plate with a hole: round hole, square hole, square hole with rounded corners; cells dense at the hole edge, sparse far from the hole
    solve_hole     plate with a hole: mesh -> big table -> pull on the right edge -> holding (as in episode 11) -> solve -> stress of each triangle

Part 1 (--part beam)  : episode 12's cantilever beam: the largest stress at the root corner vs the stress on the top face at the middle of the beam, mesh refined level by level;
                           how much the stresses of the triangles around one node differ (stress "jumps" between triangles).
Part 2 (--part holes) : the same plate, the same pull, with a round hole or a square hole in the middle, mesh refined level by level,
                           looking at the largest stress at the hole edge (the run in the video).
Part 3 (--part fillet): the four corners of the square hole rounded off, fillet radius 2, 1, 0.5 mm, compared with the sharp corner.
Part 4 (--part kirsch): self-check: with the exact "infinite plate" stress applied on the outer edges, the peak at the round hole edge should converge to exactly 3 times.
Part 5 (--part point) : self-check: a concentrated force on one node (not spread over an edge); the stress next to it keeps rising too.

Units: length mm, force N, stress MPa (= N/mm^2); the big table K is in N/mm, f in N, u in mm.
"Refining the mesh one level": the cell counts along the hole edge and along the spokes each double (4 times as many triangles), and a typical cell's side roughly halves;
cells are squeezed tighter at the square hole's corners, so the shortest side doesn't necessarily halve exactly; go by the printed h.

Usage:
  python3 stress_e13.py                    the first two parts (about 20 seconds)
  python3 stress_e13.py --part holes       round hole vs square hole (the run in the video)
  python3 stress_e13.py --part fillet      fillets (about 4 minutes; about 1 minute each at the finest level)
  python3 stress_e13.py --part fillet --rc 0.25   try it yourself: only one fillet radius (README section 5)
  python3 stress_e13.py --part kirsch      self-check: exact solution on the boundary -> exactly 3 times
  python3 stress_e13.py --save-npz F       save the meshes and stresses needed for the pictures
Uses only numpy and scipy. The meshes are computed (no random numbers), so they are the same every time.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E12"))
sys.dont_write_bytecode = True
import cantilever_e12 as E12   # noqa: E402  episode 12: cantilever beam
E11 = E12.E11                  # episode 11: D, small table, assembly, edge forces, stress of each triangle
E06 = E11.E06                  # episode 6: outer edges, handling of the held unknowns

# ---------------------------------------------------------------- parameters (change here)
PLATE_W = 100.0    # side of the square plate, mm (the hole is in the middle)
HOLE_A = 5.0       # radius of the round hole = half the side of the square hole, mm (round hole 10 mm across, square hole 10 x 10 mm)
THICK = 1.0        # plate thickness, mm (thin, plane stress)
E_AL = E11.E_AL    # 70000 MPa, the same aluminum as episodes 11 and 12 (a number picked for the demo)
NU_AL = E11.NU_AL  # 0.33
PULL = 10.0        # the right edge pulled to the right at 10 MPa per square millimeter (left edge held as in episode 11)
LEVELS = (2, 4, 8, 16, 32, 64)        # mesh levels: how many cells per 1/8 turn of the hole edge (each level twice the last)
FILLET_RC = (2.0, 1.0, 0.5)           # fillet radii of the square hole, mm (exercise: --rc 0.25)
FILLET_LEVELS = (8, 16, 32, 64, 128)
RADIAL = 2         # cells from the hole edge to the outer edge = RADIAL x cells per 1/8 turn
CLUSTER = 2.5      # square hole and rounded square hole: cells at the hole edge squeezed toward the corner (0 = even; 0 for the round hole)
BEAM_MESHES = (1, 2, 4, 8, 16, 32)    # cantilever beam: cells across the height (episode 12's meshes)
BEAM_X = 50.0      # middle of the beam: 50 mm from the wall
POINT_H = (5.0, 2.5, 1.25, 0.625)     # part 5: size of the squares, mm


# ---------------------------------------------------------------- unit check
# Each quantity is written as (power of N, power of mm).
DIM = {"E": (1, -2), "len": (0, 1), "u": (0, 1), "F": (1, 0), "stress": (1, -2)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(2))


def unit_check():
    strain = dmul(DIM["u"], (0, -1))                          # slope of displacement
    stress = dmul(DIM["E"], strain)                           # D x strain
    force = dmul(DIM["stress"], DIM["len"], DIM["len"])       # pull x edge length x thickness
    beam = dmul(DIM["F"], DIM["len"], (0, -3))                # 6 P (L - x) / (t H^2)
    ok = strain == (0, 0) and stress == DIM["stress"] and force == DIM["F"] and beam == DIM["stress"]
    print("unit check: strain = slope of u -> 1; stress = D*strain -> MPa; pull*edge*t -> N;")
    print("            beam theory 6 P (L - x) / (t H^2) -> MPa:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ======================================================= post-processing: from the stress of each triangle to a "contour plot"
def nodal_average(nodes, elems, values):
    """Nodal averaging: at each node, add up the numbers of the triangles around it and divide by how many.

    In a linear triangle the stress is the same everywhere, and neighboring triangles are usually different ("jumping" on the shared edge);
    many programs average like this before drawing a contour plot, and the picture becomes smooth. It doesn't compute anything more.
    """
    count = np.bincount(elems.ravel(), minlength=len(nodes))
    total = np.bincount(elems.ravel(), weights=np.repeat(values, 3), minlength=len(nodes))
    return total / count


def edge_jumps(elems, values):
    """For every edge shared by two triangles: how much the numbers on the two sides differ. Returns (the shared edge's two nodes, the two triangles, the difference)."""
    owner = {}
    for e, g in enumerate(elems):
        for a, b in ((g[0], g[1]), (g[1], g[2]), (g[2], g[0])):
            owner.setdefault((min(a, b), max(a, b)), []).append(e)
    pairs = np.array([v for v in owner.values() if len(v) == 2])
    return pairs, np.abs(values[pairs[:, 0]] - values[pairs[:, 1]])


def spread_at(elems, values, node):
    """The numbers of the triangles around one node: smallest, largest, how much they differ (the difference = how much it "jumps" here)."""
    around = values[np.any(elems == node, axis=1)]
    return around, around.min(), around.max(), around.max() - around.min()


# ======================================================= mesh of a plate with a hole
def hole_curve(shape, s, rc=0.0, a=HOLE_A):
    """1/8 turn of the hole edge (from straight right to 45 degrees up-right), s from 0 to 1, even in arc length; coordinates relative to the hole center.

    round: a circle of radius a; square: a square hole of side 2a (s = 1 is the corner); rounded: a square hole with corners rounded to radius rc.
    """
    s = np.asarray(s, float)
    if shape == "round":
        th = np.pi / 4 * s
        return np.column_stack([a * np.cos(th), a * np.sin(th)])
    if shape == "square":
        return np.column_stack([np.full_like(s, a), a * s])
    straight, arc = a - rc, rc * np.pi / 4              # first go straight a - rc, then turn 45 degrees along the fillet
    d = s * (straight + arc)
    out = np.zeros((len(s), 2))
    on_line = d <= straight
    out[on_line] = np.column_stack([np.full(on_line.sum(), a), d[on_line]])
    ph = (d[~on_line] - straight) / rc
    out[~on_line] = np.column_stack([a - rc + rc * np.cos(ph), a - rc + rc * np.sin(ph)])
    return out


def first_step(target):
    """How thick the first ring of cells at the hole edge is: solve b / (e^b - 1) = target (bisection); the bigger b, the denser at the hole edge."""
    if target >= 1.0:
        return 1e-6
    lo, hi = 1e-6, 60.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid / np.expm1(mid) > target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def eighth_mesh(shape, n, rc=0.0):
    """Mesh of 1/8 of the plate (from the hole center to the right edge, 0 to 45 degrees): n cells along the hole edge, RADIAL x n cells outward.

    Each "spoke" is a straight line from a point on the hole edge to a point on the outer edge; cells on a spoke are fine near the hole and get coarser outward,
    and the first ring of cells at the hole edge is about as thick as one cell along the hole edge (cells close to square). Each small quadrilateral is cut along its shorter diagonal
    into two triangles. When n doubles, the cell counts in both directions double, and all old nodes are still there (a new triangle is not necessarily exactly a quarter of an old one:
    the diagonal is picked again as the shorter one of the new cell).
    """
    m = RADIAL * n
    s = np.linspace(0.0, 1.0, n + 1)
    c = 0.0 if shape == "round" else CLUSTER
    if c == 0:
        F, dF = s, np.ones_like(s)
    else:                                               # squeeze toward the corner (s = 1)
        F = 1 - np.expm1(c * (1 - s)) / np.expm1(c)
        dF = c * np.exp(c * (1 - s)) / np.expm1(c)
    P = hole_curve(shape, F, rc)                        # points on the hole edge
    Q = np.column_stack([np.full(n + 1, PLATE_W / 2), PLATE_W / 2 * s])   # points on the outer edge
    fine = hole_curve(shape, np.linspace(0, 1, 4001), rc)
    edge_len = np.sum(np.linalg.norm(np.diff(fine, axis=0), axis=1))      # length of 1/8 turn of the hole edge
    spoke = np.linalg.norm(Q - P, axis=1)
    b = np.array([first_step(RADIAL * edge_len * dF[i] / spoke[i]) for i in range(n + 1)])
    t = np.linspace(0.0, 1.0, m + 1)
    g = np.expm1(b[None, :] * t[:, None]) / np.expm1(b[None, :])          # positions along the spoke, 0..1
    pts = ((1 - g[:, :, None]) * P[None] + g[:, :, None] * Q[None]).reshape(-1, 2)
    idx = np.arange((m + 1) * (n + 1)).reshape(m + 1, n + 1)
    tris = []
    for j in range(m):
        for i in range(n):
            p0, p1, p2, p3 = idx[j, i], idx[j, i + 1], idx[j + 1, i + 1], idx[j + 1, i]
            if np.linalg.norm(pts[p1] - pts[p3]) < np.linalg.norm(pts[p0] - pts[p2]):
                tris += [(p0, p1, p3), (p1, p2, p3)]
            else:
                tris += [(p0, p1, p2), (p0, p2, p3)]
    return pts, np.array(tris)


def hole_mesh(shape, n, rc=0.0):
    """The whole plate: flip the 1/8 piece over the 45-degree line, the x axis and the y axis to piece together 8 pieces; coinciding nodes are merged into one.

    Returns nodes (mm, the plate's bottom-left corner is (0, 0)) and elems (three node numbers per triangle, counterclockwise).
    Nodes are renumbered by (y, x), bottom to top, left to right.
    """
    pts, tris = eighth_mesh(shape, n, rc)
    pieces = []
    for p in (pts, pts[:, ::-1]):                       # 0-45 degrees, and flipped to 45-90 degrees
        for sx in (1.0, -1.0):
            for sy in (1.0, -1.0):
                pieces.append(p * np.array([sx, sy]))
    allp = np.vstack(pieces) + PLATE_W / 2
    key = np.round(allp, 7)
    order = np.lexsort((key[:, 0], key[:, 1]))          # by y first, then by x
    uniq, first, inv = np.unique(key[order][:, ::-1], axis=0, return_index=True, return_inverse=True)
    number = np.empty(len(allp), int)
    number[order] = inv.ravel()
    nodes = allp[order][first]
    elems = np.vstack([number[tris + k * len(pts)] for k in range(8)])
    xy = nodes[elems]
    area2 = (xy[:, 1, 0] - xy[:, 0, 0]) * (xy[:, 2, 1] - xy[:, 0, 1]) - \
        (xy[:, 2, 0] - xy[:, 0, 0]) * (xy[:, 1, 1] - xy[:, 0, 1])
    flip = area2 < 0                                    # the flipped pieces have their node order reversed; switch back to counterclockwise
    elems[flip] = elems[flip][:, [0, 2, 1]]
    return nodes, elems


def smallest_at_hole(nodes, elems, shape, rc=0.0):
    """The shortest segment along the hole edge (mm): how fine this mesh level is at the hole edge."""
    edges = E06.boundary_edges(elems)
    mid = nodes[edges].mean(axis=1)
    inner = np.max(np.abs(mid - PLATE_W / 2), axis=1) < PLATE_W / 2 - 1e-6
    return np.linalg.norm(nodes[edges[inner, 1]] - nodes[edges[inner, 0]], axis=1).min()


# ======================================================= plate with a hole: assembly, holding, solving (the same set as episode 11)
def solve_hole(shape, n, rc=0.0, pull=PULL, E=E_AL, nu=NU_AL):
    """The right edge pulled to the right at pull per square millimeter; every left-edge node held left-right (it can slide up and down), the bottom-left corner also held up-down (as in episode 11)."""
    nodes, elems = hole_mesh(shape, n, rc)
    D = E11.D_matrix(E, nu, "stress")
    K = E11.assemble_elastic(nodes, elems, D, THICK)
    edges = E06.boundary_edges(elems)
    right = edges[np.all(np.isclose(nodes[edges, 0], PLATE_W), axis=1)]
    f = E11.edge_load(nodes, right, (pull, 0.0), THICK)
    left = np.flatnonzero(np.isclose(nodes[:, 0], 0.0))
    corner = int(np.flatnonzero(np.isclose(nodes[:, 0], 0.0) & np.isclose(nodes[:, 1], 0.0))[0])
    fixed = np.concatenate([2 * left, [2 * corner + 1]])
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, 0.0)
    u = np.zeros(2 * len(nodes))
    u[free] = spla.spsolve(Kr.tocsc(), rhs)
    eps, sig = E11.element_stress(nodes, elems, u, D)
    sxx = sig[:, 0]
    avg = nodal_average(nodes, elems, sxx)
    react = (K @ u - f)[fixed]
    return dict(nodes=nodes, elems=elems, u=u, sig=sig, sxx=sxx, avg=avg, shape=shape, n=n, rc=rc,
                hmin=smallest_at_hole(nodes, elems, shape, rc), wall=-react[:len(left)].sum(),
                peak_elem=int(np.argmax(np.round(sxx, 6))), peak_node=int(np.argmax(np.round(avg, 6))))
    # Symmetric triangles are equally large, differing only by rounding in the last digits; round to 1e-6 first, then take the first one, so another machine picks the same one


# ================================================================ printing and self-checks (watch the output in the video; this section is not walked through)
def fmt(v, w=7, d=1):
    return f"{np.round(v, 6) + 0.0:{w}.{d}f}"


def part_beam(save=None):
    """Episode 12's cantilever beam: root corner vs top face at the middle of the beam."""
    P, L, H, t = E12.LOAD, E12.BEAM_L, E12.BEAM_H, E12.THICK
    mid_theory = 6 * P * (L - BEAM_X) / (t * H ** 2)
    root_theory = 6 * P * L / (t * H ** 2)
    print(f"\ncantilever of episode 12: {L:g} x {H:g} mm, clamped on the left, {P:g} N down on the right")
    print(f"  beam theory, top edge, 6 P (L - x) / (t H^2): root {root_theory:.0f} MPa, "
          f"middle (x = {BEAM_X:g} mm) {mid_theory:.0f} MPa")
    print(f"  sigma_xx [MPa]   root corner        middle of the top edge")
    print(f"  {'mesh':>8}   {'largest triangle':>16}   {'node average':>12}   {'triangles around':>22}")
    out = {}
    for ny in BEAM_MESHES:
        r = E12.solve_beam(ny)
        nodes, elems = r["nodes"], r["elems"]
        _, sig = E11.element_stress(nodes, elems, r["u"], r["D"])
        sxx = sig[:, 0]
        avg = nodal_average(nodes, elems, sxx)
        top = int(np.flatnonzero(np.isclose(nodes[:, 0], BEAM_X) & np.isclose(nodes[:, 1], H))[0])
        around, lo, hi, gap = spread_at(elems, sxx, top)
        nx = round(L / (H / ny))
        print(f"  {f'{nx} x {ny}':>8}   {fmt(sxx.max(), 16)}   {fmt(avg[top], 12)}   "
              f"{fmt(lo, 6)} to {fmt(hi, 6)} (gap {fmt(round(hi, 1) - round(lo, 1), 4)})")   # gap = difference of the two printed numbers
        out[ny] = dict(nodes=nodes, elems=elems, u=r["u"], sxx=sxx, avg=avg, top=top, around=around)
    r = out[4]
    print(f"  40 x 4, the {len(r['around'])} triangles around the middle top node: "
          + ", ".join(fmt(v, 4) for v in r["around"]) + f" -> average {fmt(r['avg'][r['top']], 4)}")
    if save is not None:
        for ny, r in out.items():
            for k in ("nodes", "elems", "u", "sxx", "avg"):
                save[f"beam{ny}_{k}"] = r[k]
            save[f"beam{ny}_top"] = r["top"]
    return out


def part_holes(save=None):
    print(f"\nsquare plate {PLATE_W:g} x {PLATE_W:g} mm, t = {THICK:g} mm, aluminium, pulled {PULL:g} MPa"
          f" to the right")
    print(f"  held as in episode 11; a hole in the middle: round (diameter {2 * HOLE_A:g} mm)"
          f" or square ({2 * HOLE_A:g} x {2 * HOLE_A:g} mm)")
    print(f"  one level finer: twice the cells each way, 4 x triangles; h = shortest edge on the hole")
    res = {n: (solve_hole("round", n), solve_hole("square", n)) for n in LEVELS}
    print(f"  round hole: largest sigma_xx in a triangle")
    print(f"  {'level':>5} {'triangles':>10} {'unknowns':>9} {'h [mm]':>8} {'peak [MPa]':>11}")
    for n in LEVELS:
        r1 = res[n][0]
        print(f"  {n:5d} {len(r1['elems']):10d} {2 * len(r1['nodes']):9d} {r1['hmin']:8.3f} {fmt(r1['sxx'].max(), 11)}")
    print(f"  peak / pull: " + ", ".join(f"{res[n][0]['sxx'].max() / PULL:.2f}" for n in LEVELS)
          + "  (infinite plate: 3)")
    print(f"  square hole: largest sigma_xx in a triangle (same levels)")
    print(f"  {'level':>5} {'h [mm]':>8} {'peak [MPa]':>11} {'x previous':>11}")
    prev = None
    for n in LEVELS:
        r2 = res[n][1]
        grow = "" if prev is None else f"{r2['sxx'].max() / prev:11.2f}"
        print(f"  {n:5d} {r2['hmin']:8.3f} {fmt(r2['sxx'].max(), 11)} {grow:>11}".rstrip())
        prev = r2["sxx"].max()
    print("  largest node average (what a smooth plot shows) [MPa]:")
    print("    round:  " + "  ".join(fmt(res[n][0]["avg"].max(), 6) for n in LEVELS))
    print("    square: " + "  ".join(fmt(res[n][1]["avg"].max(), 6) for n in LEVELS))
    print("  biggest jump of sigma_xx between two triangles sharing an edge [MPa]:")
    for k, tag in ((0, "round"), (1, "square")):
        print(f"    {tag + ':':8}" + "  ".join(fmt(edge_jumps(res[n][k]["elems"], res[n][k]["sxx"])[1].max(), 6)
                                         for n in LEVELS))
    print("  where the largest triangle is (centre, mm from the hole centre):")
    for n in (LEVELS[0], LEVELS[-1]):
        c = [r["nodes"][r["elems"][r["peak_elem"]]].mean(axis=0) - PLATE_W / 2 for r in res[n]]
        print(f"    level {n:2d}: round ({c[0][0]:+.2f}, {c[0][1]:+.2f}), square ({c[1][0]:+.2f}, {c[1][1]:+.2f})")
    angles = [E06.min_angle_deg(res[n][k]["nodes"], res[n][k]["elems"]) for n in LEVELS for k in (0, 1)]
    print(f"  smallest angle in any triangle, all levels: {min(angles):.1f} deg")
    r1, r2 = res[LEVELS[-1]]
    print(f"  level {LEVELS[-1]}: the wall holds {r1['wall']:.1f} N (round), {r2['wall']:.1f} N (square);"
          f" pull x edge {PULL * PLATE_W * THICK:.1f} N")
    if save is not None:
        for n, (r1, r2) in res.items():
            for tag, r in (("round", r1), ("square", r2)):
                save[f"{tag}{n}_nodes"] = r["nodes"].astype(np.float32)
                save[f"{tag}{n}_elems"] = r["elems"].astype(np.int32)
                save[f"{tag}{n}_sxx"] = r["sxx"].astype(np.float32)
                save[f"{tag}{n}_avg"] = r["avg"].astype(np.float32)
                save[f"{tag}{n}_u"] = r["u"].astype(np.float32)
    return res


def part_fillet(rcs=FILLET_RC, save=None):
    print(f"\nsquare hole {2 * HOLE_A:g} x {2 * HOLE_A:g} mm, corners rounded with radius rc; same plate, "
          f"same pull {PULL:g} MPa")
    print(f"  largest sigma_xx in a triangle [MPa]; levels {', '.join(str(n) for n in FILLET_LEVELS)}")
    table = {}
    for rc in list(rcs) + [0.0]:
        shape = "square" if rc == 0 else "rounded"
        peaks, hmins = [], []
        for n in FILLET_LEVELS:
            r = solve_hole(shape, n, rc)
            peaks.append(r["sxx"].max())
            hmins.append(r["hmin"])
            if save is not None and n == FILLET_LEVELS[-2]:
                save[f"fillet{rc:g}_nodes"] = r["nodes"].astype(np.float32)
                save[f"fillet{rc:g}_elems"] = r["elems"].astype(np.int32)
                save[f"fillet{rc:g}_sxx"] = r["sxx"].astype(np.float32)
        table[rc] = peaks
        steps = "  ".join(f"{p:6.1f}" for p in peaks)
        last = peaks[-1] - peaks[-2]
        name = "sharp (rc = 0)" if rc == 0 else f"rc = {rc:g} mm"
        print(f"  {name:>15}: {steps}   last step {np.round(last, 1) + 0.0:+.1f}   (smallest at the hole {hmins[-1]:.3f} mm)",
              flush=True)
    print(f"  peak / pull at the finest level: " +
          ", ".join(("sharp" if rc == 0 else f"rc {rc:g}") + f" {table[rc][-1] / PULL:.2f}" for rc in table))
    return table


def kirsch(xy, s0=PULL, a=HOLE_A):
    """Exact stress for an infinite plate with a round hole of radius a, pulled at s0 in x far away (Kirsch 1898). xy relative to the hole center."""
    x, y = xy[..., 0], xy[..., 1]
    r2 = x ** 2 + y ** 2
    th = np.arctan2(y, x)
    q = a ** 2 / r2
    srr = s0 / 2 * (1 - q) + s0 / 2 * (1 - 4 * q + 3 * q ** 2) * np.cos(2 * th)
    stt = s0 / 2 * (1 + q) - s0 / 2 * (1 + 3 * q ** 2) * np.cos(2 * th)
    srt = -s0 / 2 * (1 + 2 * q - 3 * q ** 2) * np.sin(2 * th)
    c, s = np.cos(th), np.sin(th)
    sxx = srr * c * c + stt * s * s - 2 * srt * s * c
    syy = srr * s * s + stt * c * c + 2 * srt * s * c
    sxy = (srr - stt) * s * c + srt * (c * c - s * s)
    return sxx, syy, sxy


def part_kirsch():
    """Pull from the exact solution applied on the four outer edges (each small edge integrated with two Gauss points); only three displacements held, to remove rigid-body motion."""
    print(f"\nself-check: round hole, the outer edges loaded with the exact infinite-plate stresses")
    print(f"  {'level':>5} {'peak sigma_xx':>14} {'/ pull':>7}")
    D = E11.D_matrix(E_AL, NU_AL, "stress")
    gp = np.array([0.5 - 0.5 / np.sqrt(3), 0.5 + 0.5 / np.sqrt(3)])
    for n in LEVELS:
        nodes, elems = hole_mesh("round", n)
        K = E11.assemble_elastic(nodes, elems, D, THICK)
        edges = E06.boundary_edges(elems)
        mid = nodes[edges].mean(axis=1) - PLATE_W / 2
        outer = edges[np.max(np.abs(mid), axis=1) > PLATE_W / 2 - 1e-6]
        f = np.zeros(2 * len(nodes))
        for a_, b_ in outer:
            pa, pb = nodes[a_], nodes[b_]
            length = np.linalg.norm(pb - pa)
            tang = (pb - pa) / length
            normal = np.array([tang[1], -tang[0]])       # walking the outer edge counterclockwise, the outward normal is on the right-hand side
            for w in gp:
                p = (1 - w) * pa + w * pb - PLATE_W / 2
                sxx, syy, sxy = kirsch(p)
                tr = np.array([sxx * normal[0] + sxy * normal[1], sxy * normal[0] + syy * normal[1]])
                for node, N in ((a_, 1 - w), (b_, w)):
                    f[2 * node:2 * node + 2] += tr * N * length * THICK / 2
        lm = int(np.flatnonzero(np.isclose(nodes[:, 0], 0) & np.isclose(nodes[:, 1], PLATE_W / 2))[0])
        rm = int(np.flatnonzero(np.isclose(nodes[:, 0], PLATE_W) & np.isclose(nodes[:, 1], PLATE_W / 2))[0])
        fixed = np.array([2 * lm, 2 * lm + 1, 2 * rm + 1])
        Kr, rhs, free = E06.fix_nodes(K, f, fixed, 0.0)
        u = np.zeros(2 * len(nodes))
        u[free] = spla.spsolve(Kr.tocsc(), rhs)
        _, sig = E11.element_stress(nodes, elems, u, D)
        print(f"  {n:5d} {fmt(sig[:, 0].max(), 14, 3)} {sig[:, 0].max() / PULL:7.3f}")
    print(f"  exact at the top of the hole: {kirsch(np.array([0.0, HOLE_A]))[0]:.3f} MPa = 3 x pull")


def part_point():
    """A 40 x 20 mm plate (episode 11's mesh), 200 N on one node at the middle of the right edge, nothing elsewhere."""
    print(f"\nself-check: plate {E11.PLATE_L:g} x {E11.PLATE_H:g} mm (episode 11 mesh), 200 N on ONE node "
          f"(middle of the right edge)")
    print(f"  {'h [mm]':>7} {'largest sigma_xx in a triangle':>31} {'x prev':>7}")
    D = E11.D_matrix(E_AL, NU_AL, "stress")
    prev = None
    for h in POINT_H:
        nodes, elems = E11.plate_mesh(h)
        K = E11.assemble_elastic(nodes, elems, D, THICK)
        f = np.zeros(2 * len(nodes))
        k = int(np.flatnonzero(np.isclose(nodes[:, 0], E11.PLATE_L) & np.isclose(nodes[:, 1], E11.PLATE_H / 2))[0])
        f[2 * k] = 200.0
        left = np.flatnonzero(np.isclose(nodes[:, 0], 0.0))
        corner = int(np.flatnonzero(np.isclose(nodes[:, 0], 0.0) & np.isclose(nodes[:, 1], 0.0))[0])
        Kr, rhs, free = E06.fix_nodes(K, f, np.concatenate([2 * left, [2 * corner + 1]]), 0.0)
        u = np.zeros(2 * len(nodes))
        u[free] = spla.spsolve(Kr.tocsc(), rhs)
        _, sig = E11.element_stress(nodes, elems, u, D)
        peak = sig[:, 0].max()
        print(f"  {h:7.3f} {fmt(peak, 28)} MPa {'' if prev is None else f'{peak / prev:7.2f}'}")
        prev = peak
    print(f"  the same 200 N spread over the whole right edge: {200.0 / (E11.PLATE_H * THICK):.1f} MPa everywhere")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "beam", "holes", "fillet", "kirsch", "point"], default="all")
    p.add_argument("--rc", type=float, default=None, help="only this corner radius [mm] (part fillet)")
    p.add_argument("--save-npz", default=None)
    a = p.parse_args()
    unit_check()
    save = {} if a.save_npz else None
    if a.part in ("all", "beam"):
        part_beam(save)
    if a.part in ("all", "holes"):
        part_holes(save)
    if a.part == "fillet":
        part_fillet((a.rc,) if a.rc is not None else FILLET_RC, save)
    if a.part == "kirsch":
        part_kirsch()
    if a.part == "point":
        part_point()
    if save is not None:
        np.savez_compressed(a.save_npz, **save)
        print(f"saved {a.save_npz}")


if __name__ == "__main__":
    main()
