# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E07 extra: another way to fix a temperature, the penalty method. The video only mentions it; here you can see it run.

Elimination (used in E06, E07): the known temperature times its column moves to the right side; those rows and columns are zeroed, with 1 on the diagonal.
Penalty: no cell of the matrix is crossed out; only the diagonal cell of the fixed node gets a very large number beta added, and the right side gets beta x the known temperature:
    (K_ii + beta) T_i + ... = f_i + beta T_fixed
The larger beta, the closer this row gets to "T_i = T_fixed". Think of it as tying that node to the known temperature with a very stiff spring
(that is, a convection boundary with a huge h_c, which is why it looks exactly like Robin).
Upside: only the diagonal and the right side change; the matrix keeps its shape and symmetry, and the program is easy to write.
Cost: with beta too small, the fixed temperature "isn't held" and is a little off; with beta large, a few cells of the matrix are huge, and the condition number (how hard the system is to solve,
covered in episode 9) grows with it. This small problem is solved with a direct solver (spsolve), and however large beta gets the answer stays fine; switch to an iterative solver that approaches step by step
(conjugate gradient, episode 9), and its "when to stop" test is set by the size of the right side; beta x 35 makes the right side huge,
so the iterative solver thinks it is done after a step or two, while the temperature is wildly wrong. The two parts below run all of this.

    python3 penalty_e07.py
NumPy and SciPy only, plus the functions of chip_e07.py in the same folder.
"""
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import chip_e07 as C      # noqa: E402
E06 = C.E06               # E06's program (mesh, assembly, fixed temperatures), already imported by chip_e07


def add_penalty(K, f, fixed, t_fixed, beta):
    """Penalty: diagonal cell + beta, right side + beta x the known temperature. No other cell changes."""
    d = np.zeros(K.shape[0])
    d[fixed] = beta
    f = f.copy()
    f[fixed] += beta * np.asarray(t_fixed)
    return (K + sp.diags(d)).tocsr(), f


def part_bar():
    print("=== 1. the E02 bar, both ends fixed at 20 °C (2 elements; elimination gives T = 20, 40, 20) ===")
    x, K, f, kah = C.bar_assemble()
    Ks = sp.csr_matrix(K)
    fixed, tf = np.array([0, 2]), np.array([20.0, 20.0])
    print(f"{'beta [W/K]':>12s} {'beta/max diag':>14s} {'T1':>12s} {'T2':>12s} {'T3':>12s} {'cond(K+beta)':>14s}")
    for beta in (1e0, 1e1, 1e2, 1e4, 1e8, 1e12, 1e16):
        Kp, fp = add_penalty(Ks, f, fixed, tf, beta)
        T = spla.spsolve(Kp.tocsc(), fp)
        print(f"{beta:12.0e} {beta / K.diagonal().max():14.0e} {T[0]:12.6f} {T[1]:12.6f} {T[2]:12.6f} "
              f"{np.linalg.cond(Kp.toarray()):14.2e}")
    print("small beta: the ends are not held at 20 °C; large beta: right answer, but the matrix gets harder to solve")


def part_chip(h):
    print(f"\n=== 2. chip + heat sink, E06 case (fin tips fixed at 35 °C), mesh h = {h:g} mm ===")
    blocks = E06.chip_blocks()
    nodes, elems, mat = E06.make_mesh(blocks, h)
    t = E06.DEPTH * 1e-3
    q_chip = E06.POWER / (E06.CHIP_W * E06.CHIP_H * E06.DEPTH * 1e-9)
    K, f = E06.assemble(nodes, elems, np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK),
                        np.where(mat == E06.CHIP, q_chip, 0.0), t)
    y_top = max(b[3] for b in blocks) * 1e-3
    fixed = np.flatnonzero(np.isclose(nodes[:, 1], y_top))
    Kb, rhs, free = E06.fix_nodes(K, f, fixed, E06.T_TIP)          # elimination (the E06 way)
    T_el = np.full(len(nodes), E06.T_TIP)
    T_el[free] = spla.spsolve(Kb.tocsc(), rhs)
    dmax = K.diagonal().max()
    dense = len(nodes) <= 1500
    c_el = np.linalg.cond(Kb.toarray()) if dense else float("nan")
    print(f"nodes {len(nodes)}; elimination: max temperature {T_el.max():.6f} °C" +
          (f", condition number {c_el:.2e}" if dense else ""))
    it, _, err = cg_run(Kb, rhs, T_el[free])
    print(f"elimination solved by conjugate gradients (rtol 1e-8): {it} steps, max |T - direct| = {err:.1e} K")
    print(f"{'beta/max diag':>14s} {'max T [°C]':>12s} {'max |T - elim| [K]':>19s} {'tips mean [°C]':>15s}"
          + (f" {'cond':>9s}" if dense else "") + f" {'CG steps':>9s} {'CG max |T - elim| [K]':>22s}")
    for ratio in (1e0, 1e2, 1e4, 1e6, 1e8, 1e12, 1e16):
        Kp, fp = add_penalty(K, f, fixed, np.full(len(fixed), E06.T_TIP), ratio * dmax)
        T = spla.spsolve(Kp.tocsc(), fp)
        line = f"{ratio:14.0e} {T.max():12.6f} {np.abs(T - T_el).max():19.3e} {T[fixed].mean():15.6f}"
        if dense:
            line += f" {np.linalg.cond(Kp.toarray()):9.2e}"
        it, _, err = cg_run(Kp, fp, T_el)
        line += f" {it:9d} {err:22.3e}"
        print(line)
    print("direct solver: the error shrinks about in proportion to 1/beta and stays small for huge beta;")
    print("the condition number grows in proportion to beta; conjugate gradients with the usual stopping rule")
    print("(residual below 1e-8 of the right side) stops early and is badly wrong once beta is large.")
    print("so: elimination when you can; with a penalty, pick beta only as large as the accuracy you need")


def cg_run(A, b, ref):
    """Conjugate gradient (covered in episode 9); stops when residual < 1e-8 x the size of the right side (the kind of relative test SciPy uses by default)."""
    count = [0]

    def cb(_):
        count[0] += 1
    try:
        x, info = spla.cg(A, b, rtol=1e-8, maxiter=20000, callback=cb)
    except TypeError:                                   # before SciPy 1.12 this argument was called tol
        x, info = spla.cg(A, b, tol=1e-8, maxiter=20000, callback=cb)
    return count[0], info, float(np.abs(x - ref).max())


if __name__ == "__main__":
    part_bar()
    part_chip(1.0)
