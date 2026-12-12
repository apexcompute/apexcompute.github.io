# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E10: the chip suddenly runs at full power; how long until the temperature rises? Mass matrix, explicit and implicit time stepping.

The equation (temperature T is a column of node temperatures that changes with time):

    M dT/dt + K T = f

    M  mass matrix (in a heat problem, the "heat capacity" term, J/K): each cell = ∫ ρc N_i N_j dV
    K  big table (W/K): E06's conduction + E07's air cooling (convection)
    f  right-hand side (W): heat from the chip + the known part of the air cooling, h_c T_air

Cut time into steps of Δt seconds each (Tⁿ is the temperature at step n):

    explicit (explicit Euler): M (Tⁿ⁺¹ - Tⁿ) / Δt = f - K Tⁿ        the change uses the temperature at the start of the step
    implicit (implicit Euler): (M + Δt K) Tⁿ⁺¹ = M Tⁿ + Δt f         the change uses the temperature at the end of the step; one system solved per step

Part 1 (--part bar): the bar from E02 and E07, two elements. First see what M looks like (next to K), then fix both ends at 20 °C,
    leaving one middle node, and take a few explicit and implicit steps by hand with integers: explicit blows up once the step exceeds 2 τ; implicit doesn't blow up, but a big step isn't accurate.
Part 2 (--part chip): the E07 chip + heat sink (C1: air cooling on every surface open to the air, h_c = 250, air 35 °C),
    all at 35 °C at first; at t = 0 the chip suddenly runs at full power, 65 W. Implicit Δt = 1 s for 120 s: how the hottest point and the surface average rise;
    energy conservation (heat made = heat stored + heat carried off by the air); compared with the hand estimate τ = C / (h_c A) that treats the whole block as one temperature.
Part 3 (--part crit): the largest step explicit can use (the critical step): computed once each on 1, 0.5, 0.25 mm meshes;
    then on the 0.5 mm mesh, 2000 steps each with a step slightly below and slightly above critical, to see whether it stays stable (the run in the video).
Part 4 (--part accuracy): implicit doesn't blow up, but is it accurate with big steps? Δt = 0.1, 1, 5, 20 s compared; explicit (with a stable step) for reference.
Part 5 (--part pulse): a power pulse: 65 W on for only 5 seconds; how hot does the chip get at most? What happens when the step is longer than the pulse?
Part 6 (--part lumped, course-materials extra): lumped mass (add up each row of M and put it on the diagonal) vs consistent mass: critical step, temperatures.

The program uses E06 (mesh, small tables, assembly, outer edges) and E07 (edge types, air cooling) from the same course materials directly, without changing a line:
    ../E06/chip_e06.py, ../E07/chip_e07.py. So the E06, E07 and E10 folders must sit side by side.
Functions new in this episode: mass_table, assemble_mass, lump, chip_system, step_implicit, step_explicit, critical_step.
Units: M in J/K, K in W/K, f in W, T in °C, time in s; coordinates are m in the program and printed as mm.

Usage:
  python3 transient_e10.py                      runs all six parts (about half a minute)
  python3 transient_e10.py --part bar           only the bar (the hand-computed steps)
  python3 transient_e10.py --part crit          critical step (the run in the video's terminal)
  python3 transient_e10.py --part chip --dt 5   try it yourself: implicit step changed to 5 s (README section 5)
  python3 transient_e10.py --save-npz F         save the curves and temperature fields needed for the pictures
Uses only numpy and scipy.sparse; no random numbers.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E06"))
sys.path.insert(0, os.path.join(HERE, "..", "E07"))
sys.dont_write_bytecode = True
import chip_e06 as E06          # noqa: E402  mesh, small tables, assembly, outer edges
import chip_e07 as E07          # noqa: E402  edge types, air cooling (convection)

# ---------------------------------------------------------------- parameters: new in E10 (geometry, k, 65 W, h_c, air temperature as in E06, E07)
# Volumetric heat capacity ρc (density × specific heat), J/(m^3 K). A typical handbook value [to be verified: primary source], for illustration.
RHO_C_CHIP = 2330.0 * 700.0    # silicon: density about 2330 kg/m^3, specific heat about 700 J/(kg K)
RHO_C_SINK = 2700.0 * 900.0    # aluminum alloy: density about 2700 kg/m^3, specific heat about 900 J/(kg K)
T_START = 35.0                 # at first the whole block is at air temperature (chip off), °C
DT_IMPLICIT = 0.1              # implicit step for part 2, s (part 4 compares 0.01–20 s specifically)
T_END = 120.0                  # how many seconds to march
PULSE_S = 5.0                  # part 5: how many seconds full power stays on
N_TRIAL = 2000                 # part 3: how many steps to take when trying a step size

# Bar (the one from E02 and E07, two elements): heat capacity chosen as integers so the hand calculation is just adding and subtracting (illustration, a bit larger than real aluminum)
BAR_CE = 6.0                   # heat capacity of each element ρc A h, J/K (equivalent to ρc = 3e6 J/(m^3 K))


# ---------------------------------------------------------------- unit check
# Each quantity is written as (power of J, power of s, power of m, power of K); W = J/s.
DIM = {"rho_c": (1, 0, -3, -1), "vol": (0, 0, 3, 0), "W": (1, -1, 0, 0), "T": (0, 0, 0, 1),
       "dt": (0, 1, 0, 0), "WK": (1, -1, 0, -1)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(4))


def unit_check():
    neg = lambda u: tuple(-x for x in u)                                      # noqa: E731
    M = dmul(DIM["rho_c"], DIM["vol"])                                        # ρc × volume -> J/K
    rate = dmul(M, DIM["T"], neg(DIM["dt"]))                                  # M dT/dt -> W
    KT = dmul(DIM["WK"], DIM["T"])                                            # K T -> W
    eff = dmul(DIM["WK"], DIM["dt"])                                          # Δt K -> J/K, same units as M
    tau = dmul(M, neg(DIM["WK"]))                                             # C / (h_c A) -> s
    ok = M == (1, 0, 0, -1) and rate == KT == DIM["W"] and eff == M and tau == DIM["dt"]
    print("unit check: M = rho c x volume -> J/K; M dT/dt -> W = K T; dt K -> J/K (same as M); "
          "C/(h_c A) -> s:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


def g(v, nd=6):
    v = 0.0 if abs(v) < 1e-9 else float(v)
    return f"{v:.{nd}g}"


def small(v, tol=1e-9):
    return f"< {tol:.0e}".replace("e-0", "e-") if v < tol else f"= {v:.1e}"


# ======================================================= the finite element part new in this episode
def mass_table(xy, rho_c, t):
    """3x3 mass small table of a linear triangle (J/K): ρc t × area / 12 × [[2, 1, 1], [1, 2, 1], [1, 1, 2]].

    Each cell = ∫ ρc N_i N_j dV: a hat times itself gives area/6, two neighbors give area/12 (multiply the three hats in the triangle pairwise and integrate).
    The nine cells add up to ρc × area × t = this element's heat capacity."""
    x, y = xy[:, 0], xy[:, 1]
    area = 0.5 * ((x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]))
    return rho_c * t * area / 12.0 * np.array([[2.0, 1.0, 1.0], [1.0, 2.0, 1.0], [1.0, 1.0, 2.0]])


def assemble_mass(nodes, elems, elem_rc, t):
    """Same bookkeeping as E06's assemble: element by element, add the 3x3 mass small table into the big M (a sparse matrix)."""
    rows, cols, vals = [], [], []
    for e in range(len(elems)):
        gl = elems[e]
        me = mass_table(nodes[gl], elem_rc[e], t)
        for i in range(3):
            for j in range(3):
                rows.append(gl[i])
                cols.append(gl[j])
                vals.append(me[i, j])
    n = len(nodes)
    return sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()


def lump(M):
    """Lumped mass: add up each row of M and put it on the diagonal (returns the column of numbers on the diagonal). An explicit step then needs only a division."""
    return np.asarray(M.sum(axis=1)).ravel()


def chip_system(h, h_c=E07.H_C, power=E06.POWER):
    """E07's C1 (air cooling, no fixed temperature): K (conduction + air cooling), f (heat source + the known part of the air cooling), M (mass matrix).
    Mesh, small tables, assembly from E06, edge types and air cooling from E07, without changing a line. f_heat is the part with only the chip's heat (for switching the pulse)."""
    blocks = E06.chip_blocks()
    t = E06.DEPTH * 1e-3
    nodes, elems, mat = E06.make_mesh(blocks, h)
    (cx0, cx1, cy0, cy1, _) = blocks[0]
    q_chip = power / ((cx1 - cx0) * (cy1 - cy0) * E06.DEPTH * 1e-9)
    elem_k = np.where(mat == E06.CHIP, E06.K_CHIP, E06.K_SINK)
    elem_q = np.where(mat == E06.CHIP, q_chip, 0.0)
    elem_rc = np.where(mat == E06.CHIP, RHO_C_CHIP, RHO_C_SINK)
    K_cond, f_heat = E06.assemble(nodes, elems, elem_k, elem_q, t)
    edges = E06.boundary_edges(elems)
    tag = E07.edge_tags(nodes, edges)
    air = edges[np.isin(tag, E07.AIR_TAGS)]
    K, f_full = E07.add_convection(K_cond, f_heat, nodes, air, h_c, E07.T_AIR, t)
    f_air = f_full - f_heat                            # the known part of the air cooling, h_c T_air
    M = assemble_mass(nodes, elems, elem_rc, t)
    _, L_air = E07.edge_integral(nodes, air, np.ones(len(nodes)))
    return dict(h=h, nodes=nodes, elems=elems, mat=mat, t=t, K=K.tocsr(), K_cond=K_cond, M=M,
                f_heat=f_heat, f_air=f_air, air=air, A_air=L_air * t, h_c=h_c, power=power, elem_rc=elem_rc)


def step_implicit(M, K, dt):
    """Implicit: each step solves (M + Δt K) Tⁿ⁺¹ = M Tⁿ + Δt f. With a fixed step the table on the left doesn't change, so factor it once and only back-substitute each step."""
    lu = spla.splu((M + dt * K).tocsc())
    return lambda T, f: lu.solve(M @ T + dt * f)


def step_explicit(ML, K, dt):
    """Explicit (lumped mass): Tⁿ⁺¹ = Tⁿ + Δt (f - K Tⁿ) / ML. Multiply by K once, then divide each node by its own heat capacity."""
    return lambda T, f: T + dt * (f - K @ T) / ML


def critical_step(ML, K):
    """The largest step explicit can use = 2 / λ_max, where λ_max is the largest λ of K x = λ ML x (how fast the fastest kind of change is).
    ML is diagonal, so take the largest eigenvalue of D^(-1/2) K D^(-1/2) instead, found with scipy's eigsh."""
    d = 1.0 / np.sqrt(ML)
    S = sp.diags(d) @ K @ sp.diags(d)
    lam = spla.eigsh(S, k=1, which="LA", return_eigenvectors=False, tol=1e-10, v0=np.ones(len(ML)))[0]
    return 2.0 / lam


def run(stepper, T0, f_of_t, dt, n_steps, every=None, probe=None):
    """March n_steps steps from T0 (f_of_t(t) gives the right-hand side at the end time of step n+1). Returns the time of each step and probe(T)."""
    T = T0.copy()
    times, vals, keep = [0.0], [probe(T) if probe else None], {}
    for n in range(n_steps):
        tn1 = (n + 1) * dt
        T = stepper(T, f_of_t(tn1))
        times.append(tn1)
        vals.append(probe(T) if probe else None)
        if every and (n + 1) % every == 0:
            keep[round(tn1, 9)] = T.copy()
    return np.array(times), vals, T, keep


# ================================================================ part 1: the bar
def bar_matrices(n=2):
    """The bar from part 1 of E07: K (kA/h = 1 W/K per element), M (heat capacity BAR_CE per element, small table BAR_CE/6 [[2, 1], [1, 2]])."""
    kah = E07.BAR_K * E07.BAR_A / (E07.BAR_L / n)
    K = np.zeros((n + 1, n + 1))
    M = np.zeros((n + 1, n + 1))
    f = np.zeros(n + 1)
    for e in range(n):
        K[e:e + 2, e:e + 2] += kah * np.array([[1.0, -1.0], [-1.0, 1.0]])
        M[e:e + 2, e:e + 2] += BAR_CE / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])
        f[e:e + 2] += E07.BAR_P / n / 2
    return K, M, f


def show_matrix(title, a):
    n = a.shape[0]
    print(title)
    print("          " + "".join(f"node{j}".rjust(8) for j in range(1, n + 1)))
    for i in range(n):
        print(f"  node{i + 1:<4d}" + "".join(g(a[i, j]).rjust(8) for j in range(n)))


def report_bar():
    print("\n=== part 1: the bar of E02 / E07 (2 elements, kA/h = 1 W/K, 80 W) ===")
    K, M, f = bar_matrices()
    print(f"each element: heat capacity rho c A h = {g(BAR_CE)} J/K (picked for easy arithmetic)")
    print(f"  small mass table {g(BAR_CE)}/6 x [[2, 1], [1, 2]] = [[2, 1], [1, 2]] J/K")
    show_matrix("K [W/K]:", K)
    show_matrix("M [J/K]:", M)
    nzK, nzM = np.abs(K) > 1e-12, np.abs(M) > 1e-12
    print("cells stored: K", int(nzK.sum()), " M", int(nzM.sum()), " same cells ->",
          "PASS" if (nzK == nzM).all() else "FAIL")
    print("row sums of M:", " ".join(g(s) for s in M.sum(axis=1)),
          "J/K (each node's share of the heat capacity)")
    print(f"  all cells added: {g(M.sum())} J/K = whole bar {g(2 * BAR_CE)} J/K ->",
          "PASS" if abs(M.sum() - 2 * BAR_CE) < 1e-12 else "FAIL")
    print("row sums of K:", " ".join(g(s) for s in K.sum(axis=1)), "W/K (a uniform temperature costs no heat)")

    # Both ends fixed at 20 °C, leaving one unknown in the middle: row 2 of M is [1, 4, 1]; the ends don't move, so the two 1 cells multiply 0
    m22, k22 = M[1, 1], K[1, 1]
    rhs = f[1] - K[1, 0] * E07.BAR_T - K[1, 2] * E07.BAR_T     # 40 + 20 + 20
    tau = m22 / k22
    T_inf = rhs / k22
    print(f"\nboth ends fixed at {g(E07.BAR_T)} °C, bar starts at {g(E07.BAR_T)} °C, heat switched on at t = 0:")
    print(f"  only node 2 is unknown:  {g(m22)} dT2/dt + {g(k22)} T2 = {g(rhs)}"
          f"   (row 2 of M is 1, 4, 1; the ends do not move)")
    print(f"  steady: T2 = {g(rhs)}/{g(k22)} = {g(T_inf)} °C;  tau = {g(m22)}/{g(k22)} = {g(tau)} s;"
          f"  exact: T2 = {g(T_inf)} - {g(T_inf - E07.BAR_T)} exp(-t/{g(tau)})")
    exact = lambda tt: T_inf - (T_inf - E07.BAR_T) * np.exp(-tt / tau)     # noqa: E731
    for name, dt in (("explicit", 1.0), ("explicit", 2 * tau), ("explicit", 3 * tau),
                     ("implicit", 1.0), ("implicit", 3 * tau)):
        T, seq = E07.BAR_T, [E07.BAR_T]
        for _ in range(4):
            if name == "explicit":
                T = T + dt / m22 * (rhs - k22 * T)
            else:
                T = (m22 * T + dt * rhs) / (m22 + dt * k22)
            seq.append(T)
        fac = (1 - dt / tau) if name == "explicit" else 1 / (1 + dt / tau)
        print(f"  {name:8s} dt = {g(dt)} s: T2 = " + ", ".join(g(v, 5) for v in seq)
              + f"   (gap to {g(T_inf)} x {g(fac, 4)} each step)")
        print("    exact at the same times: " + ", ".join(g(exact(k * dt), 5) for k in range(5)))
    print(f"  explicit is stable only if dt <= 2 tau = {g(2 * tau)} s; implicit never blows up, "
          "but a long step lags behind")


# ================================================================ part 2: the chip suddenly at full power
def heat_capacity_hand():
    """By hand: heat capacity of the whole block = Σ ρc × volume."""
    vol_chip = E06.CHIP_W * E06.CHIP_H * E06.DEPTH * 1e-9
    vol_sink = (E06.BASE_W * E06.BASE_H + E06.FIN_N * E06.FIN_W * E06.FIN_H) * E06.DEPTH * 1e-9
    return RHO_C_CHIP * vol_chip + RHO_C_SINK * vol_sink, vol_chip, vol_sink


def probes(s):
    """The numbers to watch: the hottest point, the middle of the chip's bottom face, the area-averaged surface temperature."""
    nodes, air = s["nodes"], s["air"]
    L = s["A_air"] / s["t"]
    xy = nodes * 1e3
    centre = int(np.argmin(np.hypot(xy[:, 0] - E06.BASE_W / 2, xy[:, 1])))

    def probe(T):
        ts, _ = E07.edge_integral(nodes, air, T)
        return (float(T.max()), float(T[centre]), ts / L)
    return probe, centre


def report_chip(h, dt, t_end, h_c=E07.H_C, save=None):
    print(f"\n=== part 2: the chip suddenly at full power (E07 C1: air side cooled, h_c = {g(h_c)}, "
          f"air {g(E07.T_AIR)} °C) ===")
    s = chip_system(h, h_c=h_c)
    M, K, n = s["M"], s["K"], len(s["nodes"])
    print(f"mesh h = {g(h)} mm: {n} nodes, {len(s['elems'])} elements")
    print(f"rho c: chip {g(RHO_C_CHIP)}, sink {g(RHO_C_SINK)} J/(m^3 K)")
    kc, mc = s["K_cond"].tocoo(), M.tocoo()
    nzK, nzM = set(zip(kc.row, kc.col)), set(zip(mc.row, mc.col))
    print(f"M stores {len(nzM)} cells, K (E06) stores {len(nzK)}; same cells ->", "PASS" if nzK == nzM else "FAIL")
    sym = abs(M - M.T).max()
    print(f"M symmetric: max |M - M^T| {small(sym, 1e-15)} ->", "PASS" if sym < 1e-12 * abs(M).max() else "FAIL")
    C_hand, vc, vs = heat_capacity_hand()
    C = float(M.sum())
    print(f"all cells of M added: {C:.4f} J/K")
    print(f"  hand: {g(RHO_C_CHIP)} x {vc * 1e6:g} cm^3 + {g(RHO_C_SINK)} x {vs * 1e6:g} cm^3 = {C_hand:.4f} J/K ->",
          "PASS" if abs(C - C_hand) < 1e-9 * C_hand else "FAIL")
    G = s["h_c"] * s["A_air"]
    tau = C / G
    print(f"whole block as one temperature: C = {C:.2f} J/K, h_c A = {g(s['h_c'])} x {s['A_air']:.4g} = {G:.4g} W/K")
    print(f"  tau = C / (h_c A) = {tau:.2f} s; final rise P/(h_c A) = {s['power'] / G:.3f} K")

    # implicit marching
    T0 = np.full(n, T_START)
    f_on = s["f_heat"] + s["f_air"]
    probe, centre = probes(s)
    nsteps = int(round(t_end / dt))
    times, vals, T_end_, keep = run(step_implicit(M, K, dt), T0, lambda tt: f_on, dt, nsteps,
                                    every=max(1, int(round(1.0 / dt))), probe=probe)
    vals = np.array(vals)
    print(f"\nimplicit, dt = {g(dt)} s, from {g(T_START)} °C everywhere, 65 W from t = 0:")
    print("    t [s]   hottest [°C]   surface mean [°C]   surface mean rise / final")
    final = s["power"] / G
    for tt in (1, 2, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 300):
        if tt > t_end + 1e-9:
            continue
        i = int(np.argmin(np.abs(times - tt)))
        if abs(times[i] - tt) > 1e-9:
            continue
        print(f"  {tt:7g}   {vals[i, 0]:12.2f}   {vals[i, 2]:17.2f}   {(vals[i, 2] - T_START) / final:8.3f}")
    # The time at which the surface average reaches 63.2 % (when the whole block is treated as one temperature, this is τ)
    def crossing(series, level):                      # the first time level is reached (linear interpolation between neighboring steps)
        k = int(np.argmax(series >= level))
        if series[k] < level or k == 0:
            return None
        return times[k - 1] + (level - series[k - 1]) / (series[k] - series[k - 1]) * dt

    t63 = crossing((vals[:, 2] - T_START) / final, 1 - np.exp(-1))
    txt = "not reached" if t63 is None else f"t = {t63:.1f} s"
    print(f"surface mean reaches 63.2 % of its final rise at {txt} (one-temperature estimate {tau:.1f} s)")
    # When the hottest point reaches half and 90 % of its final rise
    ss = chip_steady(s)
    rise = ss.max() - T_START
    for p in (0.5, 0.9):
        tk = crossing(vals[:, 0] - T_START, p * rise)
        txt = f"not reached in {g(t_end)} s" if tk is None else f"t = {tk:.1f} s"
        print(f"hottest point reaches {int(p * 100)} % of its final rise ({ss.max():.3f} °C) at {txt}")
    print(f"  steady state: {ss.max():.3f} °C; after {g(t_end)} s: {vals[-1, 0]:.3f} °C")
    # Energy: heat made = heat stored + heat carried off by the air (holds exactly at every step of implicit Euler)
    gen = s["f_heat"].sum() * t_end
    stored = float(np.ones(n) @ (M @ (T_end_ - T0)))
    out = 0.0
    T = T0.copy()
    stepper = step_implicit(M, K, dt)
    for _ in range(nsteps):
        T = stepper(T, f_on)
        conv, _ = E07.edge_integral(s["nodes"], s["air"], s["h_c"] * (T - E07.T_AIR))
        out += conv * s["t"] * dt
    print(f"energy over {g(t_end)} s: made {gen:.4f} J = stored {stored:.4f} J + to the air {out:.4f} J")
    print(f"  relative difference {small(abs(gen - stored - out) / gen)} ->",
          "PASS" if abs(gen - stored - out) < 1e-9 * gen else "FAIL")
    if save is not None:
        save["chip_times"] = times
        save["chip_vals"] = vals
        save["chip_nodes"] = s["nodes"]
        save["chip_elems"] = s["elems"]
        save["chip_mat"] = s["mat"]
        save["chip_steady"] = ss
        ks = sorted(keep)
        save["field_times"] = np.array(ks)
        save["fields"] = np.array([keep[k] for k in ks])
        save["chip_centre"] = centre
        save["tau_lump"] = tau
        save["C_total"] = C
    return s, vals, times


def chip_steady(s):
    return spla.spsolve(s["K"].tocsc(), s["f_heat"] + s["f_air"])


# ================================================================ part 3: the critical step of explicit
def report_crit(save=None):
    print("\n=== part 3: explicit steps - how long can one step be? (lumped M) ===")
    rows = []
    for h in (1.0, 0.5, 0.25):
        s = chip_system(h)
        ML = lump(s["M"])
        dtc = critical_step(ML, s["K"])
        hand = RHO_C_CHIP * (h * 1e-3) ** 2 / (4 * E06.K_CHIP)     # one node in the chip: ρc t h² / (4 k t)
        rows.append((h, len(s["nodes"]), dtc, hand))
    print("  mesh h   nodes   critical dt   smaller by   hand: rho c h^2/(4k), chip   steps for 60 s")
    for i, (h, n, dtc, tn) in enumerate(rows):
        ratio = "" if i == 0 else f"{rows[i - 1][2] / dtc:5.2f}x"
        print(f"  {h:4g} mm  {n:6d}   {dtc * 1e3:7.4f} ms   {ratio:>9s}   {tn * 1e3:17.4f} ms"
              f"        {int(np.ceil(60 / dtc)):7d}")
    print("  (critical dt = 2 / the fastest rate; hand: one chip node = its heat capacity / its 4 neighbours)")
    # Try on 0.5 mm: slightly below and slightly above critical
    s = chip_system(0.5)
    ML = lump(s["M"])
    dtc = rows[1][2]
    T0 = np.full(len(s["nodes"]), T_START)
    f_on = s["f_heat"] + s["f_air"]
    print(f"\ntry on the 0.5 mm mesh, {N_TRIAL} explicit steps from {g(T_START)} °C:")
    trial = {}
    for fac in (0.98, 1.02):
        dt = fac * dtc
        stepper = step_explicit(ML, s["K"], dt)
        T = T0.copy()
        hist = []
        with np.errstate(over="ignore", invalid="ignore"):
            for k in range(N_TRIAL):
                T = stepper(T, f_on)
                hist.append(float(np.max(np.abs(T))))
        big = hist[-1]
        verdict = "blew up" if not np.isfinite(big) or big > 1e3 else "stable"
        print(f"  dt = {fac:.2f} x critical = {dt * 1e3:.4f} ms (t = {N_TRIAL * dt:.3f} s): "
              f"max |T| = {big:.4g} °C -> {verdict}")
        trial[fac] = np.array(hist)
    if save is not None:
        save["crit_rows"] = np.array(rows)
        save["trial_098"] = trial[0.98]
        save["trial_102"] = trial[1.02]
    return rows


# ================================================================ part 4: is implicit accurate with big steps?
def report_accuracy(save=None):
    print("\n=== part 4: implicit never blows up - but is a long step accurate? (0.5 mm mesh) ===")
    s = chip_system(0.5)
    M, K, n = s["M"], s["K"], len(s["nodes"])
    T0 = np.full(n, T_START)
    f_on = s["f_heat"] + s["f_air"]
    probe, _ = probes(s)
    curves = {}
    for dt in (0.01, 0.1, 1.0, 5.0, 20.0):
        times, vals, _, _ = run(step_implicit(M, K, dt), T0, lambda tt: f_on, dt, int(round(60 / dt)), probe=probe)
        curves[dt] = (times, np.array(vals)[:, 0])
    ref_t, ref_v = curves[0.01]
    ref = lambda tt: float(np.interp(tt, ref_t, ref_v))     # noqa: E731
    print("  hottest point [°C] at   t = 5 s   t = 20 s   t = 60 s")
    for dt, (tt, vv) in curves.items():
        cells = []
        for t_at in (5, 20, 60):
            i = np.flatnonzero(np.isclose(tt, t_at))
            cells.append(f"{vv[i[0]]:8.2f}" if len(i) else "       -")
        print(f"  implicit dt = {dt:4g} s   " + "   ".join(cells))
    # Explicit (with a stable step) for reference: 0.9 times critical, marching 60 s
    ML = lump(M)
    dtc = critical_step(ML, K)
    dt_e = 0.9 * dtc
    n_e = int(np.ceil(60 / dt_e))
    dt_e = 60 / n_e
    T = T0.copy()
    stepper = step_explicit(ML, K, dt_e)
    marks = {int(round(5 / dt_e)): 5, int(round(20 / dt_e)): 20, n_e: 60}
    got = {}
    ex_t, ex_v = [0.0], [T.max()]
    for k in range(1, n_e + 1):
        T = stepper(T, f_on)
        if k in marks:
            got[marks[k]] = T.max()
        if k % 500 == 0 or k == n_e:
            ex_t.append(k * dt_e)
            ex_v.append(T.max())
    print(f"  explicit dt = {dt_e * 1e3:.4f} ms ({n_e} steps)   "
          + "   ".join(f"{got[t_at]:8.2f}" for t_at in (5, 20, 60)))
    print("  error of the hottest point against implicit dt = 0.01 s [K]:")
    for dt in (0.1, 1.0, 5.0, 20.0):
        tt, vv = curves[dt]
        errs = []
        for t_at in (5, 20, 60):
            i = np.flatnonzero(np.isclose(tt, t_at))
            errs.append(f"{vv[i[0]] - ref(t_at):+8.2f}" if len(i) else "       -")
        print(f"  implicit dt = {dt:4g} s   " + "   ".join(errs))
    print(f"  explicit dt = {dt_e * 1e3:.4f} ms "
          + "   ".join(f"{got[t_at] - ref(t_at):+8.2f}" for t_at in (5, 20, 60))
          + "   (lumped M)")
    if save is not None:
        for dt, (tt, vv) in curves.items():
            save[f"acc_t_{dt:g}"] = tt
            save[f"acc_v_{dt:g}"] = vv
        save["acc_explicit_t"] = np.array(ex_t)
        save["acc_explicit_v"] = np.array(ex_v)
    return curves


# ================================================================ part 5: power pulse
def report_pulse(pulse_s=PULSE_S, save=None):
    print(f"\n=== part 5: a power pulse - 65 W for only {g(pulse_s)} s, then off (0.5 mm mesh) ===")
    s = chip_system(0.5)
    M, K, n = s["M"], s["K"], len(s["nodes"])
    T0 = np.full(n, T_START)
    probe, _ = probes(s)
    f_on = s["f_heat"] + s["f_air"]
    f_off = s["f_air"]
    out = {}
    for dt in (0.1, 1.0, 5.0, 10.0):
        f_of_t = lambda tt: f_on if tt <= pulse_s + 1e-9 else f_off     # noqa: E731
        times, vals, _, _ = run(step_implicit(M, K, dt), T0, f_of_t, dt, int(round(30 / dt)), probe=probe)
        hot = np.array(vals)[:, 0]
        k = int(np.argmax(hot))
        out[dt] = (times, hot)
        note = "  (one step = the whole pulse)" if dt >= pulse_s else ""
        note = "  (the pulse is shorter than one step)" if dt > pulse_s else note
        print(f"  implicit dt = {dt:4g} s: hottest {hot[k]:.2f} °C at t = {times[k]:g} s{note}")
    ss = chip_steady(s).max()
    print(f"  steady state at 65 W (E07 C1): {ss:.2f} °C")
    if save is not None:
        for dt, (tt, vv) in out.items():
            save[f"pulse_t_{dt:g}"] = tt
            save[f"pulse_v_{dt:g}"] = vv
    return out


# ================================================================ part 6: lumped mass vs consistent mass (extra)
def report_lumped():
    print("\n=== part 6 (extension): lumped M vs the full (consistent) M ===")
    print("  mesh h   critical dt lumped   critical dt full M   ratio")
    for h in (1.0, 0.5):
        s = chip_system(h)
        ML = lump(s["M"])
        dl = critical_step(ML, s["K"])
        lam = spla.eigsh(s["K"], k=1, M=s["M"], which="LM", return_eigenvectors=False, tol=1e-10,
                         v0=np.ones(len(ML)))[0]
        dc = 2.0 / lam
        print(f"  {h:4g} mm   {dl * 1e3:12.4f} ms   {dc * 1e3:14.4f} ms     {dl / dc:5.2f}")
    s = chip_system(0.5)
    T0 = np.full(len(s["nodes"]), T_START)
    f_on = s["f_heat"] + s["f_air"]
    ML = sp.diags(lump(s["M"])).tocsr()
    for name, MM in (("full M  ", s["M"]), ("lumped M", ML)):
        _, vals, _, _ = run(step_implicit(MM, s["K"], 0.1), T0, lambda tt: f_on, 0.1, 600,
                            probe=lambda T: float(T.max()))
        v = np.array(vals)
        print(f"  implicit dt = 0.1 s, {name}: hottest at t = 1, 5, 20, 60 s: "
              + ", ".join(f"{v[int(round(t_at / 0.1))]:.3f}" for t_at in (1, 5, 20, 60)))


# ================================================================
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "bar", "chip", "crit", "accuracy", "pulse", "lumped"], default="all")
    p.add_argument("--h", type=float, default=E06.H_MESH, help="mesh size for part 2 [mm]")
    p.add_argument("--dt", type=float, default=DT_IMPLICIT, help="implicit time step for part 2 [s]")
    p.add_argument("--t-end", type=float, default=T_END, help="how long to march in part 2 [s]")
    p.add_argument("--h-c", type=float, default=E07.H_C, help="convection coefficient h_c for part 2 [W/(m^2 K)]")
    p.add_argument("--pulse", type=float, default=PULSE_S, help="pulse length for part 5 [s]")
    p.add_argument("--save-npz", default=None, help="save curves and fields here (for pictures)")
    a = p.parse_args(argv)
    unit_check()
    save = {} if a.save_npz else None
    if a.part in ("all", "bar"):
        report_bar()
    if a.part in ("all", "chip"):
        report_chip(a.h, a.dt, a.t_end, a.h_c, save)
    if a.part in ("all", "crit"):
        report_crit(save)
    if a.part in ("all", "accuracy"):
        report_accuracy(save)
    if a.part in ("all", "pulse"):
        report_pulse(a.pulse, save)
    if a.part in ("all", "lumped"):
        report_lumped()
    if a.save_npz:
        np.savez_compressed(a.save_npz, **save)


if __name__ == "__main__":
    main()
