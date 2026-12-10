# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E09: a mesh more than ten times finer: can we still solve the system? Direct method vs conjugate gradient, same chip.

Chip + heat sink are exactly the ones from E06 (same geometry, materials, 65 W, heat-sink top fixed at 35 °C);
the mesh, small tables, assembly and fixed temperatures all use the E06 program (../E06/chip_e06.py in the same course materials).
E09 only replaces "the last step: solving the system":
    direct      direct method: eliminate and back-substitute, as for two equations in two unknowns (this is what spsolve, used in E06, does inside)
    cg          conjugate gradient: start from a guessed temperature and improve it step by step, until the heat at every node is nearly balanced
    make_guide  a "preconditioner" for conjugate gradient (first get a rough answer on coarser meshes); the video only shows its effect, the method is in README section 4

Usage:
  python3 solve_e09.py                     meshes 0.5 -> 0.03125 mm, each half the size of the last, both solvers (the run in the video)
  python3 solve_e09.py --part bowl         small example with two unknown temperatures: elimination, "energy", conjugate gradient to the bottom in two steps
  python3 solve_e09.py --part fill         why elimination fills in cells that were 0 (a bar, and one node of the chip mesh)
  python3 solve_e09.py --part spread       on the 0.5 mm mesh: where the temperature has moved after k steps of conjugate gradient
  python3 solve_e09.py --part guide        preconditioned conjugate gradient on the finest mesh
  python3 solve_e09.py --part check        self-checks: fast assembly identical to E06, K symmetric, energy positive, the two solvers agree
  python3 solve_e09.py --h-min 0.0625      only go down to 0.0625 mm (for a slow machine or little memory)
  python3 solve_e09.py --part guide --h 0.015625   two million unknowns (needs a few GB of memory, a few minutes)
Timings only show orders of magnitude and trends: on another machine or version the seconds change; "how many numbers are stored" and the step counts hardly change.
Uses only numpy and scipy.sparse. Units as in E06: K in W/K, f in W, T in °C; nodes are printed counting from 1.
"""
import argparse
import os
import sys
import time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "E06"))
sys.dont_write_bytecode = True
import chip_e06 as E06          # noqa: E402  the E06 program: geometry, materials, small tables, assembly, fixed temperatures

# ---------------------------------------------------------------- parameters (change here)
H_START = 0.5      # coarsest mesh, mm (the E06 mesh)
H_MIN = 0.03125    # finest mesh, mm: 0.5 halved, halved again ... 5 levels in all (0.5 / 16)
RTOL = 1e-8        # when conjugate gradient stops: unbalanced heat down to one hundred millionth of the start
H_COARSE = 1.0     # coarsest mesh in the preconditioner, mm (solved directly there)
SMOOTH = 2         # how many "smoothing" passes per level in the preconditioner
OMEGA = 0.6        # how big a step each smoothing pass takes
BYTES = 12         # one number stored sparsely: the number itself 8 bytes + its column index 4 bytes


# ---------------------------------------------------------------- unit check
def unit_check():
    # (power of W, power of m, power of K). K is W/K, T is K, f is W: K T and f have the same units, and so r = f - K T is W too.
    K, T, f = (1, 0, -1), (0, 0, 1), (1, 0, 0)
    KT = tuple(a + b for a, b in zip(K, T))
    energy = tuple(a + 2 * b for a, b in zip(K, T))     # T K T: W/K x K x K = W K
    ok = KT == f and energy == (1, 0, 1)
    print("units: K T [W/K x K = W] matches f [W]; r = f - K T is heat:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ================================================================ the two solvers (shown section by section in the video)
def direct(K, f):
    """Direct method: eliminate, then back-substitute, as spsolve in E06 does.

    Elimination splits K into triangular L, U (K = L U); zeros get filled,
    so L, U hold more numbers than K. Back-substitution goes row by row.
    """
    lu = spla.splu(K.tocsc())            # elimination: K = L U
    T = lu.solve(f)                      # back-substitute
    stored = lu.L.nnz + lu.U.nnz         # numbers stored after elimination
    return T, stored


def cg(K, f, T, rtol=None, guide=None, snap=None):
    """Conjugate gradient: start from the guessed temperature T and improve it step by step.

    r = f - K T is the heat not yet balanced at each node (W); when everything balances (r = 0), that is the solution.
    Each step goes some way along a direction p, to the point on that line where the "energy" is lowest;
    next direction = the new r, plus a little of the old direction (so it doesn't spoil what earlier steps got right).
    guide is the preconditioner (optional): it first turns r into a "better direction" before it is used.
    """
    rtol = RTOL if rtol is None else rtol
    T = T.copy()
    r = f - K @ T                        # heat not yet balanced
    z = r if guide is None else guide(r)
    p = z.copy()                         # first direction
    rz = r @ z
    stop = rtol * np.linalg.norm(r)      # stop at rtol times the start
    steps = 0
    while np.linalg.norm(r) > stop:
        Kp = K @ p                       # 1 table multiply per step
        a = rz / (p @ Kp)                # go to the lowest point on this line
        T += a * p
        r -= a * Kp
        z = r if guide is None else guide(r)
        rz_new = r @ z
        p = z + (rz_new / rz) * p        # next direction
        rz = rz_new
        steps += 1
        if snap is not None:
            snap(steps, T)
    return T, steps


# ================================================================ mesh and assembly (same as E06, just written to run faster; not walked through in the video)
def fast_mesh(blocks, h):
    """Exactly the same mesh as E06's make_mesh (same node and element numbers), built in one go with numpy."""
    sq = []
    for (x0, x1, y0, y1, m) in blocks:
        ii, jj = np.meshgrid(np.arange(round(x0 / h), round(x1 / h)), np.arange(round(y0 / h), round(y1 / h)))
        sq.append(np.c_[ii.ravel(), jj.ravel(), np.full(ii.size, m)])
    sq = np.vstack(sq)
    sq = sq[np.lexsort((sq[:, 0], sq[:, 1]))]          # bottom to top, left to right (as in E06)
    i, j, m = sq.T
    W = int(i.max()) + 2
    keys = np.unique(np.concatenate([(j + dj) * W + (i + di) for dj in (0, 1) for di in (0, 1)]))
    nodes = np.c_[(keys % W) * h, (keys // W) * h] * 1e-3

    def num(jj, ii):
        return np.searchsorted(keys, jj * W + ii)
    a, b, c, d = num(j, i), num(j, i + 1), num(j + 1, i + 1), num(j + 1, i)
    elems = np.empty((2 * len(sq), 3), dtype=np.int64)
    elems[0::2] = np.c_[a, b, c]
    elems[1::2] = np.c_[a, c, d]
    return nodes, elems, np.repeat(m, 2)


def fast_assemble(nodes, elems, elem_k, elem_q, t):
    """The same K, f as E06's assemble: all small tables computed at once, then added up together."""
    p = nodes[elems]
    x, y = p[:, :, 0], p[:, :, 1]
    area = 0.5 * ((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0]))
    sx = np.stack([y[:, 1] - y[:, 2], y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]], 1) / (2 * area[:, None])
    sy = np.stack([x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]], 1) / (2 * area[:, None])
    ke = (elem_k * t * area)[:, None, None] * (sx[:, :, None] * sx[:, None, :] + sy[:, :, None] * sy[:, None, :])
    rows = np.repeat(elems, 3, axis=1).ravel()
    cols = np.tile(elems, (1, 3)).ravel()
    n = len(nodes)
    K = sp.coo_matrix((ke.ravel(), (rows, cols)), shape=(n, n)).tocsr()
    f = np.bincount(elems.ravel(), weights=np.repeat(elem_q * area * t / 3, 3), minlength=n)
    return K, f


def chip_problem(h, fast=True):
    """The E06 chip: mesh, k and q of each element, assembly, heat-sink top fixed at 35 °C. Returns K, f with the fixed nodes struck out."""
    blocks = E06.chip_blocks()
    t = E06.DEPTH * 1e-3
    nodes, elems, mat = (fast_mesh if fast else E06.make_mesh)(blocks, h)
    (cx0, cx1, cy0, cy1, _) = blocks[0]
    q_chip = E06.POWER / ((cx1 - cx0) * (cy1 - cy0) * E06.DEPTH * 1e-9)
    elem_k = np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK)
    elem_q = np.where(mat == E06.CHIP, q_chip, 0.0)
    K, f = (fast_assemble if fast else E06.assemble)(nodes, elems, elem_k, elem_q, t)
    y_top = max(b[3] for b in blocks) * 1e-3
    fixed = np.flatnonzero(np.isclose(nodes[:, 1], y_top))
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, E06.T_TIP)
    return dict(h=h, nodes=nodes, elems=elems, mat=mat, K_full=K, f_full=f, fixed=fixed, free=free,
                K=Kr.tocsr(), f=rhs, blocks=blocks)


# ================================================================ preconditioner: first a rough answer on coarser meshes (the video only shows its effect)
def prolong(fine, coarse):
    """Coarse-mesh temperature -> fine-mesh temperature: each fine node averages two (or one) corners of the coarse triangle it lies in.
    In E06 every square is cut along the same diagonal, so each coarse triangle is exactly 4 fine triangles and this interpolation is exact."""
    hf = fine["h"] * 1e-3

    def ij(xy):
        return np.rint(xy / hf).astype(np.int64)
    ci = ij(coarse["nodes"])
    W = int(ci[:, 0].max()) + 3
    ckeys = ci[:, 1] * W + ci[:, 0]
    order = np.argsort(ckeys)
    col_of = -np.ones(len(ckeys), dtype=np.int64)
    col_of[coarse["free"]] = np.arange(len(coarse["free"]))      # fixed nodes of the coarse mesh are not unknowns
    fi = ij(fine["nodes"][fine["free"]])
    I, J = fi[:, 0], fi[:, 1]
    rows, cols, vals = [], [], []
    for sel, offs, w in (((I % 2 == 0) & (J % 2 == 0), [(0, 0)], 1.0),          # exactly a coarse node
                         ((I % 2 == 1) & (J % 2 == 0), [(-1, 0), (1, 0)], 0.5),  # midpoint of a horizontal edge
                         ((I % 2 == 0) & (J % 2 == 1), [(0, -1), (0, 1)], 0.5),  # midpoint of a vertical edge
                         ((I % 2 == 1) & (J % 2 == 1), [(-1, -1), (1, 1)], 0.5)):  # midpoint of a diagonal
        r = np.flatnonzero(sel)
        for (di, dj) in offs:
            k = (J[r] + dj) * W + (I[r] + di)
            pos = np.searchsorted(ckeys[order], k)
            assert np.all(ckeys[order][np.minimum(pos, len(order) - 1)] == k), "coarse node missing"
            c = col_of[order[pos]]
            ok = c >= 0
            rows.append(r[ok])
            cols.append(c[ok])
            vals.append(np.full(ok.sum(), w))
    return sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                         shape=(len(fi), len(coarse["free"])))


def make_guide(prob, h_coarse=H_COARSE, nu=SMOOTH, omega=OMEGA):
    """Preconditioner: each time it gets the "unbalanced heat" r, it smooths a few passes on the current mesh, hands what is left to a mesh twice as coarse for a rough answer,
    and so on down to the coarsest level, which is solved directly; then it interpolates back up level by level, smoothing a few passes again. Returns a function r -> a better direction.
    It is symmetric (nu smoothing passes before and after), so it still works with conjugate gradient."""
    hs = [prob["h"]]
    while hs[-1] * 2 <= h_coarse + 1e-12:
        hs.append(hs[-1] * 2)
    levels = [prob] + [coarse_nodes(x) for x in hs[1:]]
    As, Ps = [prob["K"]], []
    for a, b in zip(levels[:-1], levels[1:]):
        P = prolong(a, b)
        Ps.append(P)
        As.append((P.T @ As[-1] @ P).tocsr())          # big table on the coarse mesh: computed from the fine mesh's big table
    Ds = [A.diagonal() for A in As]
    bottom = spla.splu(As[-1].tocsc())

    def vcycle(lv, r):
        if lv == len(As) - 1:
            return bottom.solve(r)
        A, D = As[lv], Ds[lv]
        x = omega * r / D
        for _ in range(nu - 1):
            x += omega * (r - A @ x) / D
        x += Ps[lv] @ vcycle(lv + 1, Ps[lv].T @ (r - A @ x))
        for _ in range(nu):
            x += omega * (r - A @ x) / D
        return x
    stored = sum(A.nnz for A in As[1:]) + sum(P.nnz for P in Ps) + bottom.L.nnz + bottom.U.nnz
    info = dict(hs=hs, sizes=[A.shape[0] for A in As], stored=stored)
    return (lambda r: vcycle(0, r)), info


def coarse_nodes(h):
    """The preconditioner only needs the coarse mesh's nodes (where they are, which are fixed); no assembly."""
    blocks = E06.chip_blocks()
    nodes, elems, mat = fast_mesh(blocks, h)
    y_top = max(b[3] for b in blocks) * 1e-3
    fixed = np.flatnonzero(np.isclose(nodes[:, 1], y_top))
    return dict(h=h, nodes=nodes, free=np.setdiff1d(np.arange(len(nodes)), fixed))


# ================================================================ printing (watch the output in the video)
def mb(n_numbers):
    return n_numbers * BYTES / 1e6


def k_mb(K):
    return (K.data.nbytes + K.indices.nbytes + K.indptr.nbytes) / 1e6


def timed(fn, *args, repeat=1, **kw):
    """Run repeat times; return the last result and the median time over the runs (seconds)."""
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        out = fn(*args, **kw)
        ts.append(time.perf_counter() - t0)
    return out, float(np.median(ts))


def secs(t):
    return f"{t:7.3f}" if t < 10 else f"{t:7.1f}"


def part_sweep(h_start, h_min, repeat):
    """Each line ≤ 72 columns: the terminal demo uses a large font and has a figure on the right (E09 split screen)."""
    print(f"E06 chip, fin tips fixed at {E06.T_TIP:g} °C, 65 W; CG starts at {E06.T_TIP:g} °C")
    print(f"CG stops at {RTOL:g} of the start; time [s] = median of {repeat} runs")
    print("   h mm unknowns | direct  s stores    MB | CG steps     s    MB | diff K")
    h = h_start
    rows = []
    while h >= h_min - 1e-12:
        pr = chip_problem(h)
        K, f, n = pr["K"], pr["f"], pr["K"].shape[0]
        rep = repeat if n < 300000 else 1
        (Td, stored), td = timed(direct, K, f, repeat=rep)
        (Tc, steps), tc = timed(cg, K, f, np.full(n, E06.T_TIP), repeat=rep)
        diff = np.abs(Tc - Td).max()
        cg_mb = 4 * n * 8 / 1e6                       # four columns of numbers: T, r, p, K p
        print(f"{h:7.4g} {n:8d} | {secs(td)} {stored / K.nnz:5.1f}x {mb(stored):5.1f} | "
              f"{steps:8d} {secs(tc)} {cg_mb:5.1f} | {diff:.0e}", flush=True)
        rows.append((h, n, steps, stored / K.nnz, K.nnz, stored))
        h /= 2
    print("stores = numbers the direct method keeps / numbers stored in K")
    print(f"({rows[0][0]:g} mm: K stores {rows[0][4]} numbers, direct keeps {rows[0][5]}; "
          f"{BYTES} bytes each)")
    if len(rows) > 1:
        print("each halving: unknowns x " + " ".join(f"{b[1] / a[1]:.2f}" for a, b in zip(rows, rows[1:])))
        print("              CG steps x " + " ".join(f"{b[2] / a[2]:.2f}" for a, b in zip(rows, rows[1:])))
    print(f"max temperature (direct, finest mesh): {Td.max():.3f} °C")


def part_guide(h, repeat, with_cg=False):
    pr = chip_problem(h)
    K, f, n = pr["K"], pr["f"], pr["K"].shape[0]
    print(f"mesh {h:g} mm: {n} unknowns; K stores {K.nnz} numbers ({k_mb(K):.1f} MB)")
    rep = repeat if n < 300000 else 1
    (Td, stored), td = timed(direct, K, f, repeat=rep)
    print(f"  direct:        {secs(td)} s, keeps {stored} numbers ({mb(stored):.1f} MB)")
    T0 = np.full(n, E06.T_TIP)
    if n < 1000000 or with_cg:
        (Tc, steps), tc = timed(cg, K, f, T0, repeat=rep)
        print(f"  CG:            {secs(tc)} s, {steps} steps, diff {np.abs(Tc - Td).max():.0e} K")
    else:
        print("  CG:            skipped on this mesh (minutes); see README")

    def with_guide():
        guide, info = make_guide(pr)
        return cg(K, f, T0, guide=guide), info
    ((Tg, steps_g), info), tg = timed(with_guide, repeat=rep)
    print(f"  CG + precond.: {secs(tg)} s, {steps_g} steps, diff {np.abs(Tg - Td).max():.0e} K")
    print(f"    (setup included; coarser meshes down to {info['hs'][-1]:g} mm; "
          f"extra {mb(info['stored']) + 6 * n * 8 / 1e6:.1f} MB)")


# ---------------------------------------------------------------- --part bowl: two unknown temperatures
BOWL_K = np.array([[2.0, -1.0], [-1.0, 2.0]])      # three equal pieces of bar, 1 W/K each, both ends fixed at 0 (temperature rise)
BOWL_F = np.array([3.0, 0.0])                      # only node 1 gets 3 W


def energy(T, K=BOWL_K, f=BOWL_F):
    return 0.5 * T @ K @ T - f @ T


def part_bowl():
    K, f = BOWL_K, BOWL_F
    print("two unknown temperatures: three equal pieces, 1 W/K each, both ends fixed at 0; 3 W into node 1")
    print("  K = [[2, -1], [-1, 2]] W/K, f = [3, 0] W")
    print("elimination: row 1 says T1 = (3 + T2) / 2; put it into row 2: -(3 + T2)/2 + 2 T2 = 0")
    T2 = 3.0 / 3.0
    T1 = (3.0 + T2) / 2
    print(f"  -> times 2: 3 T2 = 3, T2 = {T2:g}; back to row 1: T1 = {T1:g}   (np.linalg.solve: "
          f"{np.linalg.solve(K, f)[0]:g}, {np.linalg.solve(K, f)[1]:g})")
    print("T K T = 2 T1^2 - 2 T1 T2 + 2 T2^2 = T1^2 + (T1 - T2)^2 + T2^2")
    print("  = squared temperature differences across the 3 pieces, times 1 W/K")
    for T in ([1, 0], [1, 1], [1, -1], [2, 1], [0.001, 0.002]):
        T = np.array(T, float)
        print(f"  T = ({T[0]:g}, {T[1]:g}): T K T = {T @ K @ T:g}")
    print("bowl E(T) = T K T / 2 - f T: its slope is K T - f, so the bottom (slope 0) is the solution")
    print(f"  E at (0, 0) = {energy(np.zeros(2)):g}; at the solution (2, 1) = {energy(np.array([2.0, 1.0])):g}; "
          f"at (2.5, 1) = {energy(np.array([2.5, 1.0])):g}")
    lam = np.linalg.eigvalsh(K)
    print(f"  steepest / flattest curvature of the bowl (eigenvalues of K): {lam[-1]:g} / {lam[0]:g} -> "
          f"condition number {lam[-1] / lam[0]:g}")
    path = []
    cg(sp.csr_matrix(K), f, np.zeros(2), rtol=1e-12, snap=lambda k, T: path.append(T.copy()))
    print("CG from (0, 0): " + " -> ".join(f"({p[0]:.4g}, {p[1]:.4g})" for p in [np.zeros(2)] + path)
          + f"   {len(path)} steps")
    r0 = f.copy()
    a0 = (r0 @ r0) / (r0 @ K @ r0)
    r1 = f - K @ (a0 * r0)
    beta = (r1 @ r1) / (r0 @ r0)
    p1 = r1 + beta * r0
    a1 = (r1 @ r1) / (p1 @ K @ p1)
    print(f"  step 1: along r0 = ({r0[0]:g}, {r0[1]:g}), a = {a0:g}; unbalanced heat r1 = ({r1[0]:g}, {r1[1]:g})")
    print(f"  step 2: beta = |r1|^2 / |r0|^2 = {beta:g}; p1 = r1 + beta r0 = ({p1[0]:g}, {p1[1]:g}), "
          f"a = {a1:.4g}; p0 K p1 = {r0 @ K @ p1:g}")
    T = np.zeros(2)
    sd = [T.copy()]
    for _ in range(60):                                # only follow the steepest direction (no old direction added)
        r = f - K @ T
        if np.linalg.norm(r) < 1e-8 * 3:
            break
        T = T + (r @ r) / (r @ K @ r) * r
        sd.append(T.copy())
    print("steepest only (no old dir.): " + " -> ".join(f"({p[0]:.4g}, {p[1]:.4g})" for p in sd[:5]))
    print(f"  ... {len(sd) - 1} steps to the same accuracy")
    S = np.array([[1.0, 2.0], [2.0, 1.0]])
    print(f"not a bowl: K = [[1, 2], [2, 1]], T = (1, -1): T K T = {np.array([1, -1]) @ S @ np.array([1, -1]):g} "
          "< 0 (a saddle, no lowest point)")


# ---------------------------------------------------------------- --part fill: why elimination fills in cells
def part_fill():
    K3 = np.array([[2.0, -1.0, 0.0], [-1.0, 2.0, -1.0], [0.0, -1.0, 2.0]])
    print("four equal pieces, 1 W/K each, both ends fixed: three unknowns T1 T2 T3")
    print("  K = [[2, -1, 0], [-1, 2, -1], [0, -1, 2]] W/K; cell (1, 3) = 0: nodes 1 and 3 share no piece")
    keep = [0, 2]
    S = K3[np.ix_(keep, keep)] - np.outer(K3[keep, 1], K3[1, keep]) / K3[1, 1]
    print("eliminate T2 first: row 2 says T2 = (... + T1 + T3) / 2; put it into rows 1 and 3")
    print(f"  row 1 becomes {S[0, 0]:g} T1 - {-S[0, 1]:g} T3 = ...; cell (1, 3): 0 -> {S[0, 1]:g} (filled in)")
    pr = chip_problem(H_START)
    K = pr["K"].tocsr()
    nodes = pr["nodes"][pr["free"]] * 1e3
    target = np.array([26.0, 4.0])                       # middle of the base (far from the edges)
    c = int(np.argmin(np.linalg.norm(nodes - target, axis=1)))
    nb = [j for j in K[c].indices if j != c]
    live = [j for j in nb if K[c, j] != 0]               # the two diagonal ones are stored but exactly 0 (E06: right triangles)
    before = sum(1 for a in range(len(live)) for b in range(a + 1, len(live)) if K[live[a], live[b]] != 0)
    kc = np.array([K[j, c] for j in live])
    Kn = K[live][:, live].toarray()
    Sn = Kn - np.outer(kc, kc) / K[c, c]
    after = sum(1 for a in range(len(live)) for b in range(a + 1, len(live)) if abs(Sn[a, b]) > 1e-12)
    pairs = len(live) * (len(live) - 1) // 2
    print(f"chip mesh h = {H_START:g} mm, a node in the middle of the base (x = {nodes[c, 0]:g} mm, "
          f"y = {nodes[c, 1]:g} mm):")
    print(f"  its row of K stores {K[c].nnz} cells: itself and {len(nb)} neighbours; {len(live)} of them "
          f"hold a nonzero number")
    print(f"  (left, right, up, down; the 2 diagonal ones are stored but exactly 0, as in E06)")
    print(f"  pairs among those {len(live)}: {before} of {pairs} linked before, {after} of {pairs} after "
          f"eliminating the node")
    print(f"  -> {after - before} new pairs = {2 * (after - before)} cells that were 0 now hold a number")


# ---------------------------------------------------------------- --part spread: one cell per step
def hop_distance(K, start):
    """Starting from the nodes in start, walking along nonzero cells of the big table: the fewest steps to reach each node."""
    n = K.shape[0]
    dist = np.full(n, -1)
    dist[start] = 0
    front = np.zeros(n, bool)
    front[start] = True
    d = 0
    A = (K != 0).astype(np.int8).tocsr()
    while front.any():
        d += 1
        nxt = (A @ front.astype(np.int8)) > 0
        nxt &= dist < 0
        dist[nxt] = d
        front = nxt
    return dist


def part_spread(h=H_START, marks=(1, 10, 40, 80, 160)):
    pr = chip_problem(h)
    K, n = pr["K"], pr["K"].shape[0]
    heat = pr["f_full"][pr["free"]]          # unbalanced heat when it is 35 °C everywhere: only the heat from the chip
    src = np.flatnonzero(heat > 0)
    dist = hop_distance(K, src)
    print(f"mesh h = {h:g} mm: {n} unknowns; start: {E06.T_TIP:g} °C everywhere, so the only unbalanced heat is")
    print(f"  the chip's {heat.sum():.0f} W, at {len(src)} nodes. farthest node from the chip: {dist.max()} hops")
    print("  (one hop = one stored cell of K = two nodes in the same triangle)")
    Td, _ = direct(K, pr["f"])
    moved = {}

    def snap(k, rise):
        if k in marks:
            m = rise != 0
            moved[k] = (np.count_nonzero(m), int(dist[m].max()), E06.T_TIP + rise.max())
    rise, steps = cg(K, heat, np.zeros(n), snap=snap)    # solve for "how much above 35 °C": the same thing as solving for T directly
    print("  after k steps: how many nodes have moved from 35 °C, the farthest of them, max temperature")
    for k in marks:
        if k in moved:
            c, far, tmax = moved[k]
            print(f"    k = {k:4d}: {c:5d} of {n} moved, farthest {far:3d} hops, max {tmax:7.3f} °C")
    print(f"  done after {steps} steps: max {E06.T_TIP + rise.max():.3f} °C (direct {Td.max():.3f} °C)")
    print("  after k steps nothing farther than k - 1 hops has moved: each step multiplies by K once,")
    print("  and K only links nodes that share a triangle")


# ---------------------------------------------------------------- --part check
def part_check():
    print("checks:")
    for h in (0.5, 0.25):
        a, b = chip_problem(h, fast=False), chip_problem(h, fast=True)
        same = all(np.array_equal(a[k], b[k]) for k in ("nodes", "elems", "mat")) and \
            (a["K_full"] != b["K_full"]).nnz == 0 and np.array_equal(a["f_full"], b["f_full"])
        print(f"  h = {h:g} mm: fast mesh + assembly identical to E06 make_mesh + assemble ->",
              "PASS" if same else "FAIL")
    pr = chip_problem(0.5)
    K, f = pr["K"], pr["f"]
    asym = abs(K - K.T).max()
    lam = np.linalg.eigvalsh(K.toarray())
    print(f"  h = 0.5 mm, K after fixing the fin tips: symmetric (max |K - K^T| = {asym:.0e}) ->",
          "PASS" if asym == 0 else "FAIL")
    print(f"  T K T > 0 for every T that is not all 0: smallest eigenvalue {lam[0]:.3e} W/K > 0 ->",
          "PASS" if lam[0] > 0 else "FAIL")
    print(f"  condition number (largest / smallest eigenvalue) at h = 0.5 mm: {lam[-1] / lam[0]:.0f}")
    Td, _ = direct(K, f)
    Ts = spla.spsolve(K.tocsc(), f)
    print(f"  direct (splu) vs E06 spsolve: max diff {np.abs(Td - Ts).max():.0e} K ->",
          "PASS" if np.abs(Td - Ts).max() < 1e-9 else "FAIL")
    Tc, steps = cg(K, f, np.full(K.shape[0], E06.T_TIP))
    print(f"  CG ({steps} steps) vs direct: max diff {np.abs(Tc - Td).max():.0e} K ->",
          "PASS" if np.abs(Tc - Td).max() < 1e-3 else "FAIL")
    guide, info = make_guide(pr)
    rng = np.random.default_rng(0)
    u, v = rng.standard_normal((2, K.shape[0]))
    sym = abs(u @ guide(v) - v @ guide(u)) / abs(u @ guide(u))
    pos = min(w @ guide(w) for w in rng.standard_normal((5, K.shape[0])))
    print(f"  preconditioner symmetric (rel. {sym:.0e}) and positive (min r M r = {pos:.3g}) ->",
          "PASS" if sym < 1e-9 and pos > 0 else "FAIL")


def main():
    global RTOL
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["sweep", "bowl", "fill", "spread", "guide", "check"], default="sweep")
    p.add_argument("--h-min", type=float, default=H_MIN, help="finest mesh in the sweep [mm]")
    p.add_argument("--h", type=float, default=H_MIN, help="mesh for --part guide [mm]")
    p.add_argument("--repeat", type=int, default=3, help="timing: median of this many runs")
    p.add_argument("--rtol", type=float, default=RTOL, help="CG stops when the unbalanced heat is this fraction of the start")
    p.add_argument("--with-cg", action="store_true", help="--part guide: also run plain CG on very big meshes")
    args = p.parse_args()
    RTOL = args.rtol
    unit_check()
    if args.part == "sweep":
        part_sweep(H_START, args.h_min, args.repeat)
    elif args.part == "bowl":
        part_bowl()
    elif args.part == "fill":
        part_fill()
    elif args.part == "spread":
        part_spread()
    elif args.part == "guide":
        part_guide(args.h, args.repeat, args.with_cg)
    else:
        part_check()


if __name__ == "__main__":
    main()
