# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E15: the chip warps as soon as it heats up: compute the temperature first, then feed it to the structure as "thermal strain" (one-way coupling).

Things get longer when heated: each millimeter grows by alpha_T x temperature difference (alpha_T is the thermal expansion coefficient, 1/K). This "strain it wants by itself" is called thermal strain:
    eps_th = alpha_T (T - T_REF)          T_REF: the temperature with no stress (when the two layers were glued)
Stress only depends on how far "the actual strain" is from "the thermal strain it wants":
    sigma = D (eps - eps_th)              in plane stress, eps_th = alpha_T dT (1, 1, 0)
Put into finite elements, thermal strain becomes a set of forces on the nodes (t x area x B^T D eps_th for each triangle), added to the right-hand side like outside forces:
    K u = f_th                            K is episode 11's big table, without a single number changed

Part 1 (--part expand): a 40 mm aluminum strip and a silicon strip heated by 100 K: how much each grows (by hand).
Part 2 (--part one)   : one triangle (aluminum, 1 mm) heated by 100 K: the thermal strain gives its three nodes six forces, which add up to 0.
Part 3 (--part plate) : a whole 40 x 2 mm aluminum strip heated by 100 K (the first run in the video):
                           (F) left free (only three held, stopping the three effortless motions): it only gets longer, stress is 0;
                           (H) both ends held so it can't get longer: stress -E alpha_T dT, compared with the hand calculation.
Part 4 (--part strip) : 1 mm of silicon on top, 1 mm of aluminum below, glued together at 25 °C, the whole strip raised to 125 °C (the second run in the video):
                           stress across the middle section, the resultant force of each layer, how much the two ends curl up; compared with the bimetal strip formula (Timoshenko 1925);
                           meshes refined one after another.
Part 5 (--part chip)  : the same strip, with the middle 8 mm of the silicon layer powered and making 1 W of heat, air cooling on the bottom face (episode 7's convection), the rest insulated
                           (the third run in the video): first solve for the temperature with the heat program, then hand each node's temperature unchanged to the structural program (same mesh),
                           and compute the warping; compared with "the whole strip uniformly raised by 100 K".

The program uses only what earlier episodes built: mesh make_mesh, handling of known values fix_nodes, heat assembly assemble (../E06/chip_e06.py),
convection add_convection (../E07/chip_e07.py), material matrix D_matrix, B, small table, assembly assemble_elastic, stress (../E11/elastic_e11.py),
all imported without changing a line. Newly written:
    strip_mesh       the two-layer mesh (aluminum below, silicon above; the two layers share the nodes on the interface = glued solid, no adhesive layer modeled)
    thermal_load     thermal strain -> forces f_th on the nodes (t x area x B^T D eps_th for each triangle, using the average of the three corner temperatures)
    hold_three       when left free, only three unknowns are held: u_x, u_y at the middle of the bottom edge, u_x at the middle of the top edge
    solve_thermal    temperature -> thermal strain -> f_th -> solve K u = f_th -> stress D (B u - eps_th)
    heat_chip        the temperature field of part 5 (episode 6's heat program + episode 7's convection)
    timoshenko       the bimetal strip formula: radius of the circle it bends into

Units: the structure uses mm, N, MPa (= N/mm^2), K in N/mm, f in N, u in mm; temperature °C, temperature differences K (a difference of 1 °C is a difference of 1 K);
the heat program uses m, W, W/K as in episodes 6 and 7. Nodes and elements are printed counting from 1; numpy counts from 0.

Usage:
  python3 thermal_e15.py                     runs all five parts (about 10 seconds)
  python3 thermal_e15.py --part plate        one piece of aluminum: left free vs both ends held (the first run in the video)
  python3 thermal_e15.py --part strip        silicon + aluminum, compared with the bimetal strip formula (the second run in the video)
  python3 thermal_e15.py --part chip         temperature first, then warping (the third run in the video)
  python3 thermal_e15.py --part strip --t-ref 125 --t-hot 25   exercise: glued at 125 °C, cooled to 25 °C (README section 3)
  python3 thermal_e15.py --part strip --t-si 0.5               exercise: silicon layer half as thick
  python3 thermal_e15.py --save-npz F        save the mesh, temperature, displacement and stress needed for the pictures
Uses only numpy and scipy.sparse.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E11"))
sys.path.insert(0, os.path.join(HERE, "..", "E07"))
sys.dont_write_bytecode = True
import elastic_e11 as E11      # noqa: E402  episode 11: D, B, small table, assembly, stress
import chip_e07 as E07         # noqa: E402  episode 7: convection boundary
E06 = E11.E06                  # episode 6: mesh, heat assembly, outer edges, fix_nodes
assert E07.E06 is E06

# ---------------------------------------------------------------- parameters (change here)
STRIP_L = 40.0     # strip length, mm
T_AL = 1.0         # thickness of the aluminum layer below, mm
T_SI = 1.0         # thickness of the silicon layer on top, mm
THICK = 1.0        # width t out of the picture, mm (a narrow strip, so plane stress)
T_REF = 25.0       # stress-free temperature, °C (the two layers were glued at this temperature)
T_HOT = 125.0      # temperature it is uniformly raised to, °C (a rise of 100 K)

# Materials (numbers picked for the demo; real materials vary with alloy, crystal orientation and temperature)
E_AL, NU_AL = E11.E_AL, E11.NU_AL   # aluminum 70000 MPa, 0.33 (the same as episodes 11 and 12)
A_AL = 23e-6       # thermal expansion coefficient of aluminum, 1/K
K_AL = E06.K_SINK  # thermal conductivity of aluminum 200 W/(m·K) (episode 6's heat sink)
E_SI = 130000.0    # Young's modulus of silicon, MPa (single-crystal silicon is about 130-190 GPa depending on orientation; the low end is taken)
NU_SI = 0.28       # Poisson's ratio of silicon
A_SI = 2.6e-6      # thermal expansion coefficient of silicon, 1/K
K_SI = E06.K_CHIP  # thermal conductivity of silicon 150 W/(m·K) (episode 6's chip)

H_MESH = 0.0625    # square side of the main mesh, mm (640 x 32 squares)
MESHES = (0.5, 0.25, 0.125, 0.0625)   # part 4 refines one after another
H_SHOW = 0.25      # the one drawn with mesh lines on screen

# Part 5: powered, making heat
SPOT_W = 8.0       # width of the heated stretch in the middle of the silicon layer, mm
POWER = 1.0        # heat made, W (for this 1 mm wide strip)
H_C = E07.H_C      # heat transfer coefficient of the air cooling on the bottom face, 250 W/(m²·K) (episode 7's illustrative value)
T_AIR = T_REF      # air temperature, °C

AL, SI = 0, 1      # material numbers
NAME = {AL: "aluminium", SI: "silicon"}


# ---------------------------------------------------------------- unit check
# Each quantity is written as (power of N, power of mm, power of K).
DIM = {"alpha": (0, 0, -1), "dT": (0, 0, 1), "E": (1, -2, 0), "len": (0, 1, 0), "area": (0, 2, 0),
       "slope": (0, -1, 0)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(3))


def unit_check():
    eth = dmul(DIM["alpha"], DIM["dT"])                                       # alpha_T x temperature difference
    sig = dmul(DIM["E"], eth)                                                 # E x strain
    fth = dmul(DIM["len"], DIM["area"], DIM["slope"], DIM["E"], eth)          # t x area x B^T D eps_th
    inv_r = dmul(eth, tuple(-v for v in DIM["len"]))                          # formula: dalpha dT / thickness
    bow = dmul(DIM["len"], DIM["len"], inv_r)                                 # bow height L^2 / (8 R)
    ok = eth == (0, 0, 0) and sig == (1, -2, 0) and fth == (1, 0, 0) and inv_r == (0, -1, 0) and bow == (0, 1, 0)
    print("unit check: alpha_T*dT -> 1; E*strain -> MPa; t*area*B^T D eps_th -> N;")
    print("            dalpha*dT/thickness -> 1/mm (1/radius); L^2/(8 R) -> mm:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ======================================================= thermal strain into finite elements (shown section by section in the video)
def strip_mesh(h, t_al=None, t_si=None, L=STRIP_L, spot=None, one=None):
    """The two-layer mesh: episode 6's make_mesh (lay out squares, cut each into two triangles along the diagonal), units changed to mm.
    Aluminum below, y from 0 to t_al; silicon above, from t_al to t_al + t_si; the nodes on the interface are shared by both layers (glued solid).
    spot: width of the heated stretch in the middle of the silicon layer (only used to tell the heat program which elements make heat); one: the whole block is this one material."""
    t_al, t_si = t_al or T_AL, t_si or T_SI
    blocks = [(0.0, L, 0.0, t_al, AL)]
    if spot:
        a, b = (L - spot) / 2, (L + spot) / 2
        blocks += [(0.0, a, t_al, t_al + t_si, SI), (a, b, t_al, t_al + t_si, SI + 10),
                   (b, L, t_al, t_al + t_si, SI)]
    else:
        blocks += [(0.0, L, t_al, t_al + t_si, SI)]
    nodes, elems, mat = E06.make_mesh(blocks, h)
    hot = mat == SI + 10
    mat = np.where(hot, SI, mat)
    if one is not None:
        mat = np.full(len(elems), one)
    return nodes * 1e3, elems, mat, hot


def materials(mat):
    """Each element's own D and alpha_T (like each element's own k in episode 6): returns (E, 3, 3) and (E,)."""
    D = np.where((mat == SI)[:, None, None], E11.D_matrix(E_SI, NU_SI), E11.D_matrix(E_AL, NU_AL))
    alpha = np.where(mat == SI, A_SI, A_AL)
    return D, alpha


def thermal_load(nodes, elems, D, alpha, dT_node, t=THICK):
    """Thermal strain -> forces on the nodes (N). One triangle:
        temperature difference dT_e = average of the three corners' differences (temperature is a flat slope in a triangle, so the average is the exact integral)
        thermal strain eps_th = alpha_T dT_e (1, 1, 0) (plane stress: expands by alpha_T dT in both x and y, no skew)
        six forces on the three corners = t x area x B^T D eps_th
    These six forces are "this triangle wants to expand and pushes its neighbors"; two neighboring triangles push in opposite directions at a shared node."""
    f = np.zeros(2 * len(nodes))
    for e, g in enumerate(elems):
        B, area = E11.element_B(nodes[g])
        eth = alpha[e] * dT_node[g].mean() * np.array([1.0, 1.0, 0.0])
        fe = t * area * B.T @ D[e] @ eth
        f[2 * g] += fe[0::2]          # x direction at the three corners
        f[2 * g + 1] += fe[1::2]      # y direction at the three corners
    return f


def node_at(nodes, x, y):
    return int(np.flatnonzero(np.isclose(nodes[:, 0], x) & np.isclose(nodes[:, 1], y))[0])


def hold_three(nodes, L=STRIP_L):
    """Left free: only three unknowns held, exactly stopping the three effortless motions (episode 12), not one more.
    u_x, u_y at the middle of the bottom edge, u_x at the middle of the top edge (stops turning). Held at the middle, so it is left-right symmetric and both ends curl up equally high."""
    top = nodes[:, 1].max()
    b, c = node_at(nodes, L / 2, 0.0), node_at(nodes, L / 2, top)
    return np.array([2 * b, 2 * b + 1, 2 * c])


def hold_ends(nodes, L=STRIP_L):
    """Both ends held so it can't get longer: u_x = 0 at every node on the left and right edges, plus u_y held at the middle of the bottom edge (it can still expand freely up and down)."""
    ends = np.flatnonzero(np.isclose(nodes[:, 0], 0.0) | np.isclose(nodes[:, 0], L))
    return np.sort(np.concatenate([2 * ends, [2 * node_at(nodes, L / 2, 0.0) + 1]]))


def solve_thermal(nodes, elems, mat, dT_node, fixed, t=THICK, K=None):
    """Temperature -> thermal strain -> forces f_th -> solve K u = f_th (episode 11's big table, episode 6's fix_nodes) -> stress.
    Stress = D (actual strain B u - thermal strain). K depends only on the mesh and materials, not on the temperature: once given, it is used directly."""
    D, alpha = materials(mat)
    if K is None:
        K = E11.assemble_elastic(nodes, elems, D, t)
    f = thermal_load(nodes, elems, D, alpha, dT_node, t)
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, 0.0)
    u = np.zeros(2 * len(nodes))
    u[free] = spla.spsolve(Kr.tocsc(), rhs)
    eps, _ = E11.element_stress(nodes, elems, u, D)
    dT_e = dT_node[elems].mean(axis=1)
    eth = np.outer(alpha * dT_e, [1.0, 1.0, 0.0])
    sig = np.einsum("eij,ej->ei", D, eps - eth)
    react = K @ u - f                                    # how much force the wall (or support) must give at the held unknowns
    return dict(nodes=nodes, elems=elems, mat=mat, D=D, alpha=alpha, K=K, f=f, u=u, eps=eps, eth=eth,
                sig=sig, fixed=fixed, react=react, dT=dT_node)


def bow_of(r, L=STRIP_L):
    """How much it curls up: the average upward move of the two ends of the bottom edge, minus the upward move of the middle of the bottom edge (held at the middle, so 0). Positive = ends up (middle low)."""
    n, u = r["nodes"], r["u"]
    a, b, c = node_at(n, 0.0, 0.0), node_at(n, L, 0.0), node_at(n, L / 2, 0.0)
    return 0.5 * (u[2 * a + 1] + u[2 * b + 1]) - u[2 * c + 1]


def timoshenko(dT, t_al=None, t_si=None):
    """The bimetal strip formula (Timoshenko 1925): two layers glued solid, slender, uniformly heated, bend into a circular arc of radius R:
        1/R = 6 (a2 - a1) dT (1 + m)^2 / ( h [ 3 (1 + m)^2 + (1 + m n)(m^2 + 1/(m n)) ] )
        m = thickness ratio of the two layers, n = ratio of their Young's moduli, h = total thickness. For m = 1 it simplifies to 24 (a2 - a1) dT / ( h (14 + n + 1/n) ).
    Returns 1/R (1/mm). Positive = bending toward the layer that expands less (silicon)."""
    t_al, t_si = t_al or T_AL, t_si or T_SI
    m, n, h = t_si / t_al, E_SI / E_AL, t_al + t_si
    return 6 * (A_AL - A_SI) * dT * (1 + m) ** 2 / (h * (3 * (1 + m) ** 2 + (1 + m * n) * (m * m + 1 / (m * n))))


def heat_chip(h, power=POWER, spot=SPOT_W, h_c=H_C, t_air=T_AIR, t_al=None, t_si=None):
    """Temperature for part 5: episode 6's heat program (each element's own k and q, assembly), episode 7's convection added on the bottom face, the other outer edges insulated.
    The same mesh (node numbering the same as the structural program); returns each node's temperature in °C."""
    t_al, t_si = t_al or T_AL, t_si or T_SI
    nodes, elems, mat, hot = strip_mesh(h, t_al, t_si, spot=spot)
    t = THICK * 1e-3
    k = np.where(mat == SI, K_SI, K_AL)
    q = np.where(hot, power / (spot * t_si * THICK * 1e-9), 0.0)        # W/m^3
    K, f = E06.assemble(nodes * 1e-3, elems, k, q, t)
    edges = E06.boundary_edges(elems)
    bottom = edges[np.all(np.isclose(nodes[edges, 1], 0.0), axis=1)]
    K, f = E07.add_convection(K, f, nodes * 1e-3, bottom, h_c, t_air, t)
    T = spla.spsolve(K.tocsc(), f)
    out = E07.edge_integral(nodes * 1e-3, bottom, h_c * (T - t_air))[0] * t
    return dict(nodes=nodes, elems=elems, mat=mat, hot=hot, T=T, out=out, power=power, bottom=bottom)


# ================================================================ printing and self-checks (watch the output in the video; this section is not walked through)
def small(v, tol):
    """For printing: rounding errors smaller than tol are written only as "< tol" (the last few digits differ between machines)."""
    return f"< {tol:.0e}" if abs(v) < tol else f"= {v:.1e}"


def z(v):
    return np.round(v, 9) + 0.0


def part_expand(dT=T_HOT - T_REF):
    print(f"\nthermal expansion: a {STRIP_L:g} mm bar warmed from {T_REF:g} to {T_REF + dT:g} °C (dT = {dT:g} K)")
    for name, a in (("aluminium", A_AL), ("silicon", A_SI)):
        e = a * dT
        print(f"  {name:9s}: alpha_T = {a * 1e6:g}e-6 /K; alpha_T x dT = {e:.6f}; "
              f"{STRIP_L:g} mm -> {e * STRIP_L:.4f} mm longer")
    print(f"  aluminium wants {A_AL / A_SI:.1f} x as much as silicon")
    print(f"  held at both ends (cannot get longer): stress = -E x alpha_T x dT")
    for name, E, a in (("aluminium", E_AL, A_AL), ("silicon", E_SI, A_SI)):
        print(f"    {name:9s}: -{E:g} x {a * dT:.6f} = {-E * a * dT:.1f} MPa (pressed)")


def part_one(dT=T_HOT - T_REF):
    xy = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]])
    D = E11.D_matrix(E_AL, NU_AL)
    B, area = E11.element_B(xy)
    eth = A_AL * dT * np.array([1.0, 1.0, 0.0])
    fe = THICK * area * B.T @ D @ eth
    print(f"\none triangle, aluminium, corners (0, 0), (1, 0), (1, 1) mm, t = {THICK:g} mm, warmed {dT:g} K")
    print(f"  thermal strain eps_th = alpha_T dT (1, 1, 0) = ({eth[0]:.4f}, {eth[1]:.4f}, 0)")
    print(f"  D eps_th = ({(D @ eth)[0]:.3f}, {(D @ eth)[1]:.3f}, {(D @ eth)[2] + 0.0:.3f}) MPa  "
          f"(= E alpha_T dT / (1 - nu) in x and y)")
    print("  forces on the corners f_th = t x area x B^T D eps_th [N]:")
    for i in range(3):
        print(f"    node {i + 1} ({xy[i, 0]:g}, {xy[i, 1]:g}): ({z(fe[2 * i]):+.3f}, {z(fe[2 * i + 1]):+.3f})")
    print(f"  sum: ({small(fe[0::2].sum(), 1e-9)}, {small(fe[1::2].sum(), 1e-9)}) N -> pushes outward, no net push")
    ke, _ = E11.element_stiffness(xy, D, THICK)
    u = np.ravel(A_AL * dT * xy)                           # free expansion: u = alpha_T dT (x, y)
    print(f"  6 x 6 table x free expansion u = alpha_T dT (x, y): matches f_th, difference "
          f"{small(np.abs(ke @ u - fe).max(), 1e-9)} N")


def report_holds(r, tag):
    rc = r["react"][r["fixed"]]
    print(f"  {tag}: forces at the held unknowns {small(np.abs(rc).max(), 1e-6)} N" if np.abs(rc).max() < 1e-6
          else f"  {tag}: held unknowns carry up to {np.abs(rc).max():.3f} N")


def part_plate(dT=T_HOT - T_REF, h=H_SHOW):
    nodes, elems, _, _ = strip_mesh(h, one=AL)
    mat = np.full(len(elems), AL)
    top = T_AL + T_SI
    print(f"\none aluminium strip {STRIP_L:g} x {top:g} mm (t = {THICK:g} mm), warmed {T_REF:g} -> {T_REF + dT:g} °C")
    print(f"mesh {h:g} mm: {len(nodes)} nodes, {len(elems)} triangles, {2 * len(nodes)} unknowns")
    dTn = np.full(len(nodes), dT)
    D, alpha = materials(mat)
    f = thermal_load(nodes, elems, D, alpha, dTn)
    edge = np.isclose(nodes[:, 0], 0) | np.isclose(nodes[:, 0], STRIP_L) | np.isclose(nodes[:, 1], 0) | \
        np.isclose(nodes[:, 1], top)
    fx = np.hypot(f[0::2], f[1::2])
    out = np.einsum("ij,ij->i", f.reshape(-1, 2), nodes - [STRIP_L / 2, top / 2])
    print(f"  thermal loads f_th: inside nodes {small(fx[~edge].max(), 1e-9)} N")
    print(f"    edge nodes up to {fx[edge].max():.3f} N, "
          + ("all pointing out" if np.all(out[edge] > 0) else "NOT all pointing out"))
    print(f"  sum of f_th: ({small(f[0::2].sum(), 1e-9)}, {small(f[1::2].sum(), 1e-9)}) N")
    ux_hand = A_AL * dT * STRIP_L
    # (F) left free
    rF = solve_thermal(nodes, elems, mat, dTn, hold_three(nodes))
    ux, uy = rF["u"][0::2], rF["u"][1::2]
    L_now = ux[np.isclose(nodes[:, 0], STRIP_L)].mean() - ux[np.isclose(nodes[:, 0], 0)].mean()
    print(f"\n(F) free: held only 3 unknowns (bottom middle u_x, u_y; top middle u_x)")
    print(f"  gets longer by {L_now:.6f} mm (hand: alpha_T dT L = {ux_hand:.6f})")
    print(f"  thicker by {uy[np.isclose(nodes[:, 1], top)].mean():.6f} mm (hand {A_AL * dT * top:.6f})")
    err = np.abs(rF["u"] - np.ravel(A_AL * dT * (nodes - [STRIP_L / 2, 0.0]))).max()
    print(f"  every node vs hand u = alpha_T dT (x - L/2, y): differ {small(err, 1e-9)} mm")
    print(f"  stress in all {len(elems)} triangles: |s_xx|, |s_yy|, |s_xy| {small(np.abs(rF['sig']).max(), 1e-6)} MPa")
    report_holds(rF, "the 3 holds")
    # (H) both ends held
    rH = solve_thermal(nodes, elems, mat, dTn, hold_ends(nodes))
    sxx = rH["sig"][:, 0]
    print(f"\n(H) both ends held: left and right edges u_x = 0 (bottom middle u_y = 0)")
    print(f"  s_xx in all {len(elems)} triangles: {sxx.min():.3f} to {sxx.max():.3f} MPa")
    print(f"    hand: -E alpha_T dT = {-E_AL * A_AL * dT:.3f}")
    print(f"  |s_yy|, |s_xy| {small(np.abs(rH['sig'][:, 1:]).max(), 1e-6)} MPa")
    uyH = rH["u"][1::2][np.isclose(nodes[:, 1], top)].mean()
    print(f"  thicker by {uyH:.6f} mm (hand: (1 + nu) alpha_T dT x {top:g} = {(1 + NU_AL) * A_AL * dT * top:.6f})")
    wall = rH["react"][2 * np.flatnonzero(np.isclose(nodes[:, 0], STRIP_L))].sum()
    print(f"  right wall pushes back {-wall:.3f} N (= {E_AL * A_AL * dT:.1f} MPa x {top:g} mm x {THICK:g} mm)")
    ok = err < 1e-9 and np.abs(rF["sig"]).max() < 1e-6 and np.abs(sxx + E_AL * A_AL * dT).max() < 1e-6
    print("\nplate checks:", "PASS" if ok else "FAIL")
    return rF, rH


def mid_profile(r, L=STRIP_L, h=None):
    """s_xx from bottom to top across the middle section (the column of triangles just left of x = L/2). Returns [(y center, s_xx)]."""
    n, el = r["nodes"], r["elems"]
    c = n[el].mean(axis=1)
    h = h or (n[:, 1][n[:, 1] > 1e-12].min())
    col = (c[:, 0] > L / 2 - h) & (c[:, 0] < L / 2)
    idx = np.flatnonzero(col)
    idx = idx[np.argsort(c[idx, 1])]
    return c[idx, 1], r["sig"][idx, 0]


def layer_forces(r, L=STRIP_L):
    """Average stress along x and resultant force (N) of each layer over the middle stretch (within L/4 of each end)."""
    n, el, mat, sig = r["nodes"], r["elems"], r["mat"], r["sig"]
    c = n[el].mean(axis=1)
    mid = np.abs(c[:, 0] - L / 2) < L / 4
    out = {}
    for m, th in ((AL, T_AL), (SI, T_SI)):
        s = mid & (mat == m)
        x = n[el[s]]
        a = 0.5 * np.abs((x[:, 1, 0] - x[:, 0, 0]) * (x[:, 2, 1] - x[:, 0, 1]) -
                         (x[:, 2, 0] - x[:, 0, 0]) * (x[:, 1, 1] - x[:, 0, 1]))
        mean = (sig[s, 0] * a).sum() / a.sum()
        out[m] = (mean, mean * th * THICK)
    return out


def strip_case(h, dT):
    nodes, elems, mat, _ = strip_mesh(h)
    r = solve_thermal(nodes, elems, mat, np.full(len(nodes), dT), hold_three(nodes))
    r["h"] = h
    return r


def part_strip(t_ref=T_REF, t_hot=T_HOT):
    dT = t_hot - t_ref
    print(f"\nstrip {STRIP_L:g} mm long: silicon {T_SI:g} mm on top of aluminium {T_AL:g} mm, t = {THICK:g} mm")
    print(f"  glued at {t_ref:g} °C, {'warmed' if dT > 0 else 'cooled'} to {t_hot:g} °C (dT = {dT:g} K)")
    print(f"  aluminium E {E_AL:g} MPa, nu {NU_AL:g}, alpha_T {A_AL * 1e6:g}e-6 /K")
    print(f"  silicon   E {E_SI:g} MPa, nu {NU_SI:g}, alpha_T {A_SI * 1e6:g}e-6 /K")
    print("  free: held only 3 unknowns (bottom middle u_x, u_y; top middle u_x)")
    rs = {h: strip_case(h, dT) for h in MESHES}
    r = rs[H_MESH]
    n = r["nodes"]
    print(f"\nmesh {H_MESH:g} mm: {len(n)} nodes, {len(r['elems'])} triangles, {2 * len(n)} unknowns")
    report_holds(r, "the 3 holds")
    ys, sx = mid_profile(r, h=H_MESH)
    print("  s_xx across the middle (x = 20 mm), bottom to top [MPa]:")
    for lab, yv in (("aluminium bottom", 0.0), ("aluminium top", T_AL), ("silicon bottom", T_AL),
                    ("silicon top", T_AL + T_SI)):
        below = lab.startswith("aluminium")
        pick = ys < T_AL if below else ys > T_AL
        k = np.argmin(np.abs(ys[pick] - yv))
        print(f"    {lab:17s} y = {ys[pick][k]:.4f}: {sx[pick][k]:+8.2f}")
    lf = layer_forces(r)
    print(f"  middle half, mean s_xx: aluminium {lf[AL][0]:+.2f} MPa, silicon {lf[SI][0]:+.2f} MPa")
    print(f"    x thickness x t: aluminium {lf[AL][1]:+.2f} N, silicon {lf[SI][1]:+.2f} N, "
          f"sum {lf[AL][1] + lf[SI][1] + 0.0:+.2f} N")
    b = bow_of(r)
    inv_r = timoshenko(dT)
    print(f"  bends: both ends go {'up' if b > 0 else 'down'} by {abs(b):.4f} mm (middle held)")
    print(f"\nbimetal formula (Timoshenko 1925), m = {T_SI / T_AL:g}, n = E_si / E_al = {E_SI / E_AL:.4f}:")
    if np.isclose(T_SI, T_AL):
        print(f"  1/R = 24 (a_al - a_si) dT / (h (14 + n + 1/n)) = {inv_r:.6e} /mm, R = {1 / abs(inv_r):.1f} mm")
    else:
        print("  1/R = 6 (a_al - a_si) dT (1 + m)^2 / (h (3 (1 + m)^2 + (1 + m n)(m^2 + 1/(m n))))")
        print(f"      = {inv_r:.6e} /mm, R = {1 / abs(inv_r):.1f} mm")
    print(f"  ends go {'up' if inv_r > 0 else 'down'} by L^2 / (8 R) = {STRIP_L ** 2 * abs(inv_r) / 8:.4f} mm")
    print("\n  mesh [mm]  nodes  unknowns   ends up [mm]   / formula" + ("   (negative = down)" if dT < 0 else ""))
    for h, rr in rs.items():
        bb = bow_of(rr)
        print(f"  {h:8.4f} {len(rr['nodes']):6d} {2 * len(rr['nodes']):9d}   {bb:10.4f}   {bb / (STRIP_L ** 2 * inv_r / 8):9.3f}")
    ok = abs(b / (STRIP_L ** 2 * inv_r / 8) - 1) < 0.01 and abs(lf[AL][1] + lf[SI][1]) < 1e-2 * abs(lf[AL][1])
    print("\nstrip checks:", "PASS" if ok else "FAIL")
    return rs


def part_chip(h=H_MESH, dT_uniform=T_HOT - T_REF):
    print(f"\nthe same strip, powered: the middle {SPOT_W:g} mm of the silicon makes {POWER:g} W")
    print(f"  bottom cooled by air ({T_AIR:g} °C, h_c = {H_C:g} W/(m^2 K)); other sides insulated")
    hr = heat_chip(h)
    T, n = hr["T"], hr["nodes"]
    print(f"step 1, heat (episodes 6-7): mesh {h:g} mm, {len(n)} nodes = {len(n)} unknown temperatures")
    print(f"  temperature {T.min():.2f} to {T.max():.2f} °C, mean of the nodes {T.mean():.2f}")
    print(f"  hottest: top middle {T[node_at(n, STRIP_L / 2, T_AL + T_SI)]:.2f}; coolest: bottom ends "
          f"{T[node_at(n, 0, 0)]:.2f}")
    print(f"  heat out through the bottom {hr['out']:.6f} W (in: {POWER:g} W)")
    print(f"step 2, structure (episode 11's program): the same {len(n)} nodes, {2 * len(n)} unknowns")
    print(f"  dT = T - {T_REF:g} at every node, handed over as it is")
    r = solve_thermal(n, hr["elems"], hr["mat"], T - T_REF, hold_three(n))
    b = bow_of(r)
    ru = solve_thermal(n, hr["elems"], hr["mat"], np.full(len(n), dT_uniform), hold_three(n), K=r["K"])
    bu = bow_of(ru)
    report_holds(r, "the 3 holds")
    print(f"  both ends go {'up' if b > 0 else 'down'} by {abs(b):.4f} mm")
    print(f"  the whole strip at a uniform {T_REF + dT_uniform:g} °C (same mesh): {bu:.4f} mm")
    print(f"    powered / uniform = {b / bu:.3f}")
    # Curvature along the length: fit a parabola to the bottom edge in 5 mm pieces
    x = n[:, 0]
    bot = np.flatnonzero(np.isclose(n[:, 1], 0))
    bot = bot[np.argsort(x[bot])]
    def bend(rr, x0, x1):
        s = bot[(x[bot] >= x0 - 1e-9) & (x[bot] <= x1 + 1e-9)]
        return 2 * np.polyfit(x[s], rr["u"][2 * s + 1], 2)[0]
    print(f"  how sharply it bends, 1/R [1/mm]: middle (16-24 mm) {bend(r, 16, 24):.3e}, "
          f"4-12 mm {bend(r, 4, 12):.3e}")
    print(f"    uniform {T_REF + dT_uniform:g} °C, middle (16-24 mm): {bend(ru, 16, 24):.3e}")
    print("  the structure did not send anything back to the heat solve (one-way)")
    return hr, r, ru


def main():
    global T_SI
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "expand", "one", "plate", "strip", "chip"], default="all")
    p.add_argument("--t-ref", type=float, default=T_REF, help="glued (no stress) at this temperature [°C]")
    p.add_argument("--t-hot", type=float, default=T_HOT, help="uniform temperature [°C]")
    p.add_argument("--t-si", type=float, default=T_SI, help="silicon layer thickness [mm]")
    p.add_argument("--save-npz", default=None)
    a = p.parse_args()
    T_SI = a.t_si
    dT = a.t_hot - a.t_ref
    unit_check()
    if a.part in ("all", "expand"):
        part_expand(dT)
    if a.part in ("all", "one"):
        part_one(dT)
    if a.part in ("all", "plate"):
        rF, rH = part_plate(dT)
    if a.part in ("all", "strip"):
        rs = part_strip(a.t_ref, a.t_hot)
    if a.part in ("all", "chip"):
        hr, rc, ru = part_chip()
    if a.save_npz:
        if a.part != "all":
            raise SystemExit("--save-npz needs all parts")
        out = dict(L=STRIP_L, t_al=T_AL, t_si=T_SI, t_ref=T_REF, t_hot=T_HOT, h_main=H_MESH)
        for tag, r in (("F", rF), ("H", rH)):
            out[f"{tag}_u"], out[f"{tag}_sig"] = r["u"], r["sig"]
        out["plate_nodes"], out["plate_elems"], out["plate_f"] = rF["nodes"], rF["elems"], rF["f"]
        for h, r in rs.items():
            k = f"S{round(h * 1e4)}"
            out[f"{k}_nodes"], out[f"{k}_elems"], out[f"{k}_mat"] = r["nodes"], r["elems"], r["mat"]
            out[f"{k}_u"], out[f"{k}_sig"], out[f"{k}_f"] = r["u"], r["sig"], r["f"]
        out["C_T"], out["C_u"], out["C_sig"], out["C_hot"] = hr["T"], rc["u"], rc["sig"], hr["hot"]
        out["U_u"] = ru["u"]
        np.savez_compressed(a.save_npz, **out)
        print(f"saved {a.save_npz}")


if __name__ == "__main__":
    main()
