# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E11: from temperature to displacement: the linear triangle element for plane problems (two displacements per node), uniform stretch by hand vs the program.

Temperature is one number at each point; displacement at each point is a small arrow, needing two numbers (u_x, u_y). This episode goes only as far as writing down the plane problem:
    strain  epsilon = (eps_xx, eps_yy, gamma_xy): what fraction it stretched, how much a right angle changed (dimensionless)
    stress  sigma   = (s_xx, s_yy, s_xy)       : force per square millimeter on a cut (N/mm^2 = MPa)
    material sigma = D epsilon                   : D is the 3x3 material (constitutive) matrix, set by Young's modulus E and Poisson's ratio nu
    two kinds of D: plane stress (thin plate, s_zz = 0) and plane strain (something very long, eps_zz = 0)

Part 1 (--part band): a rubber band: strain, stress, Young's modulus, Poisson's ratio by hand, and the spring k = E A / L of episode 1.
Part 2 (--part D)    : the two kinds of D for aluminum; multiply the uniform-stretch strains by D and get back 70 MPa.
Part 3 (--part one)  : one triangle element: slopes of the three shape functions (same as E06), B (3x6), 6x6 small table;
                          the same recipe for a 1D bar gives the spring small table of episode 1.
Part 4 (--part plate): an aluminum plate under uniform stretch (the run in the video), compared with the hand calculation:
                          P1 plane stress, regular mesh; P2 plane stress, deliberately messy mesh; P3 plane strain, regular mesh.

The program is E06's 2D triangle program, with each node going from one temperature to two displacements:
  the mesh make_mesh, and fix_nodes for the unknowns whose values are known, come straight from E06 (../E06/chip_e06.py, not a line changed;
  fix_nodes used to take "node numbers" and now takes "unknown numbers"; the function itself needs no change). Newly written:
    D_matrix           material matrix (plane stress / plane strain)
    element_B          one triangle: the 3x6 table from node displacements -> strains (using E06's three slopes)
    element_stiffness  the 6x6 small table of one triangle = thickness x area x B^T D B
    dofs_of            the numbers of one element's 6 unknowns in the big table: node n's u_x is 2n, u_y is 2n+1 (counting from 0)
    assemble_elastic   adds element by element into the big table K (a 2N x 2N sparse matrix)
    edge_load          pull per square millimeter on an edge, shared out to the nodes at the edge's two ends (like heat flux on an edge in E07, half each)
    element_stress     strains and stresses of each element (the same everywhere inside a linear triangle)
    solve_plate        strings these steps together: mesh, assembly, pull, supports, solve

Units: length mm, force N, stress MPa (= N/mm^2); the big table K is in N/mm (like the spring k of episode 1), f in N, u in mm.
Nodes, elements and unknowns are printed counting from 1; numpy counts from 0.

Usage:
  python3 elastic_e11.py                      runs all four parts
  python3 elastic_e11.py --part plate         the three aluminum plate cases (the run in the video)
  python3 elastic_e11.py --part one           B and the 6x6 small table of one triangle
  python3 elastic_e11.py --part plate --nu 0  try it yourself: Poisson's ratio set to 0 (README section 5)
  python3 elastic_e11.py --part plate --plane strain --nu 0.45   README section 5
  python3 elastic_e11.py --save-npz F         save the mesh, displacements and stresses of the three plate cases (for pictures)
Uses only numpy and scipy.sparse. The messy mesh uses a fixed random seed, so it is the same every time.
"""
import argparse
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "E06"))
sys.dont_write_bytecode = True
import chip_e06 as E06          # noqa: E402  the E06 program: mesh, handling of known values (and the heat small table, for comparison)

# ---------------------------------------------------------------- parameters (change here)
# Aluminum plate (uniform stretch)
PLATE_L = 40.0     # plate length (x direction), mm
PLATE_H = 20.0     # plate width (y direction), mm
THICK = 1.0        # plate thickness t (out of the picture), mm
E_AL = 70000.0     # Young's modulus of aluminum, MPa (= 70 GPa; a number picked for the demo, alloys differ)
NU_AL = 0.33       # Poisson's ratio of aluminum (a number picked for the demo)
PULL = 70.0        # pull per square millimeter on the right edge, MPa
H_PLATE = 5.0      # mesh size, mm (each small square cut into two triangles along the diagonal, as in E06)
MESSY = 0.3        # messy mesh: each interior node moved randomly by up to MESSY x h in x and in y
SEED = 11          # random seed for the messy mesh

# Rubber band (illustration: picked to be easy to compute)
BAND_L = 100.0     # original length, mm
BAND_DL = 10.0     # how much it is stretched, mm
BAND_W = 6.0       # width, mm
BAND_T = 1.0       # thickness, mm
BAND_F = 0.6       # pull, N
BAND_NU = 0.5      # Poisson's ratio of rubber (about 0.5: volume barely changes; an idealized number)


# ---------------------------------------------------------------- unit check
# Each quantity is written as (power of N, power of mm). MPa = N/mm^2; strain has no units.
DIM = {"E": (1, -2), "len": (0, 1), "area": (0, 2), "slope": (0, -1), "u": (0, 1), "F": (1, 0),
       "strain": (0, 0), "stress": (1, -2)}


def dmul(*terms):
    return tuple(sum(t[i] for t in terms) for i in range(2))


def unit_check():
    strain = dmul(DIM["slope"], DIM["u"])                                  # slope x displacement
    stress = dmul(DIM["E"], strain)                                        # D x strain
    table = dmul(DIM["len"], DIM["area"], DIM["slope"], DIM["E"], DIM["slope"])   # t x area x B^T D B
    load = dmul(DIM["stress"], DIM["len"], DIM["len"])                     # pull x edge length x thickness
    ok = strain == (0, 0) and stress == DIM["stress"] and table == (1, -1) and \
        dmul(table, DIM["u"]) == load == DIM["F"]
    print("unit check: strain = slope*u -> 1; stress = D*strain -> MPa; table t*area*B^T D B -> N/mm;")
    print("            table*u -> N; edge load MPa*mm*mm -> N:", "OK" if ok else "FAIL")
    if not ok:
        raise SystemExit("unit mismatch")


# ======================================================= finite elements for plane problems (shown section by section in the video)
def D_matrix(E, nu, plane="stress"):
    """Material matrix D (3x3, MPa): sigma = D epsilon, epsilon = (eps_xx, eps_yy, gamma_xy).

    Plane stress (s_zz = 0): first write "strains from known stresses":
        eps_xx = (s_xx - nu s_yy) / E,  eps_yy = (s_yy - nu s_xx) / E,  gamma_xy = s_xy / G
    then solve back for the stresses, which gives the D below. G = E / (2 (1 + nu)).
    Plane strain (eps_zz = 0): z is held and not allowed to change, s_zz = nu (s_xx + s_yy); put that into the 3D formulas and solve back.
    """
    if plane == "stress":
        c = E / (1 - nu ** 2)
        return c * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    if plane == "strain":
        c = E / ((1 + nu) * (1 - 2 * nu))
        return c * np.array([[1 - nu, nu, 0], [nu, 1 - nu, 0], [0, 0, (1 - 2 * nu) / 2]])
    raise ValueError(plane)


def element_B(xy):
    """One triangle: 6 node displacements (u_x1, u_y1, u_x2, u_y2, u_x3, u_y3) -> 3 strains. Units 1/mm.

    The three shape functions are all flat slopes (E06), with slopes sx, sy the same everywhere in the element, the same set as E06's element_table:
        eps_xx   = slope of u_x along x = sum sx_i u_xi
        eps_yy   = slope of u_y along y = sum sy_i u_yi
        gamma_xy = slope of u_x along y + slope of u_y along x = sum (sy_i u_xi + sx_i u_yi)
    """
    x, y = xy[:, 0], xy[:, 1]
    area = 0.5 * ((x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]))   # positive when counterclockwise
    sx = np.array([y[1] - y[2], y[2] - y[0], y[0] - y[1]]) / (2 * area)
    sy = np.array([x[2] - x[1], x[0] - x[2], x[1] - x[0]]) / (2 * area)
    B = np.zeros((3, 6))
    B[0, 0::2] = sx            # eps_xx uses only u_x
    B[1, 1::2] = sy            # eps_yy uses only u_y
    B[2, 0::2] = sy            # gamma_xy: slope of u_x along y
    B[2, 1::2] = sx            #          + slope of u_y along x
    return B, area


def element_stiffness(xy, D, t):
    """The 6x6 small table of one triangle (N/mm) = thickness x area x B^T D B.

    Compare E06's 3x3 heat small table = thickness x area x (slopes)^T k (slopes): the material goes from one number k to the 3x3 D,
    and the slope table goes from 2x3 to 3x6 (B). B and D are the same everywhere in the element, so the integral is just times the area.
    """
    B, area = element_B(xy)
    return t * area * B.T @ D @ B, area


def dofs_of(g):
    """The three node numbers g of an element -> the numbers of 6 unknowns: node n's u_x is 2n, u_y is 2n+1 (counting from 0)."""
    g = np.asarray(g)
    return np.ravel(np.column_stack([2 * g, 2 * g + 1]))


def assemble_elastic(nodes, elems, D, t):
    """Element by element: compute its 6x6 small table and record the 36 numbers at the rows and columns of the big table (the same bookkeeping as E06's assemble).

    D can be one 3x3 (one material for the whole body) or one per element (E, 3, 3).
    """
    n = 2 * len(nodes)
    D = np.asarray(D, float)
    rows, cols, vals = [], [], []
    for e in range(len(elems)):
        ke, _ = element_stiffness(nodes[elems[e]], D if D.ndim == 2 else D[e], t)
        d = dofs_of(elems[e])
        rows.append(np.repeat(d, 6))
        cols.append(np.tile(d, 6))
        vals.append(ke.ravel())
    K = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(n, n)).tocsr()
    return K


def edge_load(nodes, edges, traction, t):
    """Pull per square millimeter on an edge, traction = (p_x, p_y) (MPa), shared out to the two end nodes of each edge: an edge of length l
    carries p l t newtons in all, half to each end (displacement along an edge is a straight line, like heat flux on an edge in E07). Returns f (2N, N)."""
    f = np.zeros(2 * len(nodes))
    for a, b in edges:
        length = np.linalg.norm(nodes[b] - nodes[a])
        for node in (a, b):
            f[2 * node] += traction[0] * length * t / 2
            f[2 * node + 1] += traction[1] * length * t / 2
    return f


def element_stress(nodes, elems, u, D):
    """Strains and stresses of each element: eps = B u_e, sigma = D eps (the same everywhere inside a linear triangle). Returns (E,3), (E,3)."""
    D = np.asarray(D, float)
    eps = np.array([element_B(nodes[g])[0] @ u[dofs_of(g)] for g in elems])
    if D.ndim == 2:
        return eps, eps @ D.T
    return eps, np.einsum("eij,ej->ei", D, eps)


def plate_mesh(h, messy=0.0, seed=SEED):
    """The plate mesh: E06's make_mesh (units m) converted to mm; when messy > 0, the interior nodes are moved randomly a little."""
    nodes, elems, _ = E06.make_mesh([(0.0, PLATE_L, 0.0, PLATE_H, 0)], h)
    nodes = nodes * 1e3
    if messy > 0:
        rng = np.random.default_rng(seed)
        x, y = nodes[:, 0], nodes[:, 1]
        inside = (x > 1e-9) & (x < PLATE_L - 1e-9) & (y > 1e-9) & (y < PLATE_H - 1e-9)
        nodes = nodes.copy()
        nodes[inside] += rng.uniform(-messy * h, messy * h, size=(inside.sum(), 2))
    return nodes, elems


def solve_plate(h=H_PLATE, E=E_AL, nu=NU_AL, plane="stress", messy=0.0, pull=PULL, seed=SEED):
    """Aluminum plate under uniform stretch: the left edge only held in x (it can slide up and down), the bottom-left corner also held in y; the right edge pulled at pull per square millimeter."""
    nodes, elems = plate_mesh(h, messy, seed)
    D = D_matrix(E, nu, plane)
    K = assemble_elastic(nodes, elems, D, THICK)
    edges = E06.boundary_edges(elems)
    right = edges[np.all(np.isclose(nodes[edges, 0], PLATE_L), axis=1)]
    f = edge_load(nodes, right, (pull, 0.0), THICK)
    left = np.flatnonzero(np.isclose(nodes[:, 0], 0.0))
    corner = int(np.flatnonzero(np.isclose(nodes[:, 0], 0.0) & np.isclose(nodes[:, 1], 0.0))[0])
    fixed = np.concatenate([2 * left, [2 * corner + 1]])        # u_x on the left edge, u_y at the bottom-left corner
    Kr, rhs, free = E06.fix_nodes(K, f, fixed, 0.0)             # E06's function: takes unknown numbers, not a line changed
    u = np.zeros(2 * len(nodes))
    u[free] = spla.spsolve(Kr.tocsc(), rhs)
    eps, sig = element_stress(nodes, elems, u, D)
    return dict(nodes=nodes, elems=elems, D=D, K=K, f=f, fixed=fixed, free=free, u=u, eps=eps,
                sig=sig, left=left, corner=corner, right=right, E=E, nu=nu, plane=plane, h=h,
                messy=messy, pull=pull)


def hand_uniform(E, nu, plane, pull):
    """Uniform stretch by hand: s_xx = pull, s_yy = s_xy = 0. Returns eps_xx, eps_yy, s_zz, eps_zz."""
    if plane == "stress":                       # s_zz = 0
        exx, eyy, szz = pull / E, -nu * pull / E, 0.0
        ezz = -nu * pull / E
    else:                                       # eps_zz = 0 -> s_zz = nu s_xx
        szz = nu * pull
        exx = (pull - nu * szz) / E
        eyy = (-nu * pull - nu * szz) / E
        ezz = 0.0
    return exx, eyy, szz, ezz


# ================================================================ printing and self-checks (watch the output in the video; this section is not walked through)
def num(v, w=8, d=0):
    return f"{np.round(v, 9) + 0.0:{w}.{d}f}"


def small(v, tol):
    """For printing: rounding errors smaller than tol are written only as "< tol" (the last few digits differ between machines)."""
    return f"< {tol:.0e}" if v < tol else f"= {v:.1e}"


def part_band():
    eps = BAND_DL / BAND_L
    area = BAND_W * BAND_T
    sig = BAND_F / area
    E = sig / eps
    dw = -BAND_NU * eps * BAND_W
    k = E * area / BAND_L
    print(f"\nrubber band: {BAND_L:g} mm long, {BAND_W:g} mm wide, {BAND_T:g} mm thick; "
          f"pulled with {BAND_F:g} N, {BAND_DL:g} mm longer")
    print(f"  strain    = {BAND_DL:g} / {BAND_L:g} = {eps:g}   (every mm got {eps:g} mm longer)")
    print(f"  stress    = {BAND_F:g} N / {area:g} mm^2 = {sig:g} N/mm^2 = {sig:g} MPa")
    print(f"  E         = stress / strain = {E:g} MPa")
    print(f"  Poisson   nu = {BAND_NU:g}: width strain {-BAND_NU * eps:g}, width {BAND_W:g} -> "
          f"{BAND_W + dw:g} mm")
    print(f"  as a spring: k = E A / L = {E:g} x {area:g} / {BAND_L:g} = {k:g} N/mm; "
          f"k x {BAND_DL:g} mm = {k * BAND_DL:g} N")
    print(f"  twice as long ({2 * BAND_L:g} mm), same {BAND_F:g} N: {2 * BAND_DL:g} mm longer, "
          f"strain still {2 * BAND_DL / (2 * BAND_L):g}")
    print(f"  twice as wide ({2 * BAND_W:g} mm), {BAND_DL:g} mm longer: needs {2 * BAND_F:g} N, "
          f"stress still {2 * BAND_F / (2 * area):g} MPa")


def part_D(E=E_AL, nu=NU_AL, pull=PULL):
    print(f"\nconstitutive matrix D [MPa], aluminium E = {E:g} MPa, nu = {nu:g}; "
          f"G = E / (2 (1 + nu)) = {E / (2 * (1 + nu)):.0f}")
    for plane in ("stress", "strain"):
        D = D_matrix(E, nu, plane)
        exx, eyy, szz, ezz = hand_uniform(E, nu, plane, pull)
        print(f"  plane {plane}:" + ("  (s_zz = 0)" if plane == "stress" else "  (eps_zz = 0)"))
        for i in range(3):
            print("    " + " ".join(num(v) for v in D[i]))
        e = np.array([exx, eyy, 0.0])
        s = D @ e
        print(f"    pulled {pull:g} MPa along x: strains ({exx:.8f}, {eyy:.8f}, 0)")
        print(f"      D x strains = ({s[0]:.3f}, {s[1] + 0.0:.3f}, {s[2] + 0.0:.3f}) MPa; "
              f"s_zz = {szz:.3f} MPa; eps_zz = {ezz + 0.0:.8f}")


def part_one(E=E_AL, nu=NU_AL):
    nodes, elems = plate_mesh(H_PLATE)
    g = elems[0]
    xy = nodes[g]
    D = D_matrix(E, nu, "stress")
    B, area = element_B(xy)
    corners = ", ".join(f"({x:g}, {y:g})" for x, y in xy)
    print(f"\none triangle: element 1 of the plate mesh, corners {corners} mm")
    print(f"  area {area:g} mm^2, t = {THICK:g} mm")
    sx, sy = B[0, 0::2], B[1, 1::2]
    print("  slopes of the three shape functions (same as E06), per mm:")
    for i in range(3):
        print(f"    N{i + 1}: ({sx[i]:+.1f}, {sy[i]:+.1f})")
    print("  B (3 x 6): rows eps_xx, eps_yy, gamma_xy; columns u_x1 u_y1 u_x2 u_y2 u_x3 u_y3")
    for i in range(3):
        print("    " + " ".join(f"{v + 0.0:6.1f}" for v in B[i]))
    ke, _ = element_stiffness(xy, D, THICK)
    print("  6 x 6 table = t x area x B^T D B [N/mm] (plane stress):")
    names = ["u_x1", "u_y1", "u_x2", "u_y2", "u_x3", "u_y3"]
    for i in range(6):
        print("    " + " ".join(num(v, 7) for v in ke[i]) + f"   {names[i]}")
    print(f"  symmetric: {bool(np.allclose(ke, ke.T))}; the heat table of this triangle is 3 x 3,")
    print("    here each of its cells became a 2 x 2 block (x with x, x with y, y with x, y with y)")
    xy_cells = np.abs(ke[0::2, 1::2]) > 1e-9 * np.abs(ke).max()
    print(f"  cells pairing a u_x with a u_y: 18 of 36, {2 * int(xy_cells.sum())} of them not 0 "
          f"(the heat table has no such cells)")
    print(f"    e.g. row u_x2, column u_y2 = {ke[2, 3]:.0f}: lift node 2 by 1 mm (others held)")
    print(f"    and node 2 also needs {ke[2, 3]:.0f} N along x")
    shift = np.tile([1.0, 0.0], 3)
    theta = 1e-3
    spin = np.ravel(np.column_stack([-theta * xy[:, 1], theta * xy[:, 0]]))
    print(f"  strains of a 1 mm shift right: {small(np.abs(B @ shift).max(), 1e-12)}; "
          f"of a {theta:g} rad turn: {small(np.abs(B @ spin).max(), 1e-12)}")
    # 1D bar: the same recipe, B = [-1/L, 1/L], D = E, area A
    Lb, Ab, Eb = BAND_L, BAND_W * BAND_T, (BAND_F / (BAND_W * BAND_T)) / (BAND_DL / BAND_L)
    Bb = np.array([[-1 / Lb, 1 / Lb]])
    kb = Ab * Lb * Bb.T @ (Eb * Bb)
    print(f"  1D bar (the rubber band), same recipe A x L x B^T E B:")
    print(f"    [[{kb[0, 0]:g}, {kb[0, 1]:g}], [{kb[1, 0]:g}, {kb[1, 1]:g}]] N/mm "
          f"= E A / L x [[1, -1], [-1, 1]]  (episode 1's spring)")


def report_plate(tag, r):
    nodes, u, sig = r["nodes"], r["u"], r["sig"]
    E, nu, pull, plane = r["E"], r["nu"], r["pull"], r["plane"]
    exx, eyy, szz, ezz = hand_uniform(E, nu, plane, pull)
    ux, uy = u[0::2], u[1::2]
    right = np.isclose(nodes[:, 0], PLATE_L)
    top = np.isclose(nodes[:, 1], PLATE_H)
    ex_ux, ex_uy = exx * nodes[:, 0], eyy * nodes[:, 1]
    err = max(np.abs(ux - ex_ux).max(), np.abs(uy - ex_uy).max())
    hand_dl, hand_dw = exx * PLATE_L, eyy * PLATE_H
    print(f"\n{tag}: plane {plane}" + (", messy mesh" if r["messy"] > 0 else ", regular mesh"))
    z = lambda v: np.round(v, 9) + 0.0          # noqa: E731  for printing: drop the minus sign of -0.000000
    print(f"  right edge moves {z(ux[right].min()):.6f} to {z(ux[right].max()):.6f} mm "
          f"(hand: {z(exx):.8f} x {PLATE_L:g} = {z(hand_dl):.6f})")
    print(f"  top edge moves   {z(uy[top].min()):+.6f} to {z(uy[top].max()):+.6f} mm "
          f"(hand: {z(eyy):.8f} x {PLATE_H:g} = {z(hand_dw):+.6f})")
    print(f"  stress in all {len(sig)} triangles [MPa]: s_xx {sig[:, 0].min():.3f} to {sig[:, 0].max():.3f}")
    print(f"    |s_yy| {small(np.abs(sig[:, 1]).max(), 1e-9)}, |s_xy| {small(np.abs(sig[:, 2]).max(), 1e-9)}")
    if plane == "stress":
        print(f"  thickness strain eps_zz = -nu (s_xx + s_yy) / E = {z(ezz):.8f} "
              f"(t = {THICK:g} mm -> {z(THICK * ezz):+.6f} mm)")
    else:
        print(f"  z held: s_zz = nu (s_xx + s_yy) = {szz:.3f} MPa")
    react = (r["K"] @ u - r["f"])[2 * r["left"]].sum()
    ok = err < 1e-9 and np.abs(sig[:, 0] - pull).max() < 1e-6
    print(f"  every node vs hand (u_x = eps_xx x, u_y = eps_yy y): max difference {small(err, 1e-12)} mm")
    print(f"  left edge holds {react:.3f} N ->", "PASS" if ok else "FAIL")
    return ok


def part_plate(E=E_AL, nu=NU_AL, plane=None, h=H_PLATE, save=None):
    nodes, elems = plate_mesh(h)
    n = len(nodes)
    print(f"\naluminium plate {PLATE_L:g} x {PLATE_H:g} mm, t = {THICK:g} mm, E = {E:g} MPa, nu = {nu:g}")
    print(f"  right edge pulled {PULL:g} MPa: total {PULL:g} x {PLATE_H:g} x {THICK:g} = "
          f"{PULL * PLATE_H * THICK:g} N")
    print("  left edge: u_x = 0 (free to slide in y); corner (0, 0): also u_y = 0")
    print(f"mesh h = {h:g} mm: {n} nodes, {len(elems)} triangles; unknowns: 2 per node = {2 * n}")
    r1 = solve_plate(h, E, nu, plane or "stress")
    Kh, _ = E06.assemble(nodes * 1e-3, elems, np.ones(len(elems)), np.zeros(len(elems)), 1.0)
    K = r1["K"]
    print(f"  big table K: {2 * n} x {2 * n}, stored {K.nnz} cells")
    print(f"    heat on the same mesh: {n} x {n}, stored {Kh.nnz} cells (x {K.nnz / Kh.nnz:g})")
    print(f"  loads: {len(r1['right'])} right-edge pieces, sum of f = {r1['f'].sum():.3f} N")
    rn = np.flatnonzero(np.isclose(nodes[:, 0], PLATE_L))
    rn = rn[np.argsort(nodes[rn, 1])]
    print("    right-edge nodes, bottom to top, get [N]: " + ", ".join(f"{r1['f'][2 * i]:g}" for i in rn))
    print(f"  fixed unknowns: {len(r1['fixed'])} ({len(r1['left'])} u_x on the left + 1 u_y)")
    sym = abs(K - K.T).max()
    tx = np.abs(K @ np.tile([1.0, 0.0], n)).max() / abs(K.diagonal()).max()
    print(f"  K symmetric: max |K - K^T| {small(sym, 1e-9)} N/mm")
    print(f"  whole plate 1 mm right, nothing held: |K x shift| / max diagonal {small(tx, 1e-12)}")
    oks = []
    if plane in (None, "stress"):
        oks.append(report_plate("P1", r1))
        r2 = solve_plate(h, E, nu, "stress", MESSY)
        p = r2["nodes"]
        areas = np.array([element_B(p[g])[1] for g in elems])
        moved = int(np.sum(np.any(np.abs(p - nodes) > 1e-12, axis=1)))
        print(f"\nmessy mesh: {moved} inside nodes moved up to {MESSY:g} x h in x and y (seed {SEED})")
        print(f"  smallest angle {E06.min_angle_deg(p, elems):.1f} deg; every area > 0: {bool(areas.min() > 0)}")
        oks.append(report_plate("P2", r2))
    else:
        r2 = None
    r3 = solve_plate(h, E, nu, "strain") if plane in (None, "strain") else None
    if r3 is not None:
        oks.append(report_plate("P3", r3))
    if plane is None:
        d1 = r1["u"][0::2][np.isclose(nodes[:, 0], PLATE_L)].mean()
        d3 = r3["u"][0::2][np.isclose(nodes[:, 0], PLATE_L)].mean()
        w1 = r1["u"][1::2][np.isclose(nodes[:, 1], PLATE_H)].mean()
        w3 = r3["u"][1::2][np.isclose(nodes[:, 1], PLATE_H)].mean()
        print(f"\nplane strain vs plane stress: {d3:.6f} vs {d1:.6f} mm longer (x {d3 / d1:.4f} = 1 - nu^2)")
        print(f"  {-w3:.6f} vs {-w1:.6f} mm narrower")
    print("\nall plate checks:", "PASS" if all(oks) else "FAIL")
    if save:
        out = {}
        for tag, r in (("P1", r1), ("P2", r2), ("P3", r3)):
            if r is None:
                continue
            out[f"{tag}_nodes"] = r["nodes"]
            out[f"{tag}_u"] = r["u"]
            out[f"{tag}_sig"] = r["sig"]
            out[f"{tag}_eps"] = r["eps"]
        out["elems"] = elems
        out["K_spy_rows"], out["K_spy_cols"] = r1["K"].nonzero()
        hc = Kh.tocoo()
        out["Kheat_rows"], out["Kheat_cols"] = hc.row, hc.col
        np.savez_compressed(save, **out, E=E, nu=nu, pull=PULL, L=PLATE_L, H=PLATE_H, t=THICK, h=h)
        print(f"saved {save}")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "band", "D", "one", "plate"], default="all")
    p.add_argument("--E", type=float, default=E_AL, help="Young's modulus [MPa]")
    p.add_argument("--nu", type=float, default=NU_AL, help="Poisson's ratio")
    p.add_argument("--plane", choices=["stress", "strain"], default=None,
                   help="plate: only this one (default: both)")
    p.add_argument("--h", type=float, default=H_PLATE, help="mesh size [mm]")
    p.add_argument("--save-npz", default=None)
    a = p.parse_args()
    if not (-1.0 < a.nu < 0.5):
        raise SystemExit("nu must be between -1 and 0.5")
    unit_check()
    if a.part in ("all", "band"):
        part_band()
    if a.part in ("all", "D"):
        part_D(a.E, a.nu)
    if a.part in ("all", "one"):
        part_one(a.E, a.nu)
    if a.part in ("all", "plate"):
        part_plate(a.E, a.nu, a.plane, a.h, a.save_npz)


if __name__ == "__main__":
    main()
