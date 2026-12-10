> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E09/).

Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
# E09 course materials: a mesh more than ten times finer, can we still solve the system? Direct method, conjugate gradient, preconditioner

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). Neither course has this episode; I wrote the script myself, and it contains no notebooks, code, data or assignments from those two courses.

[Draft] 2026-11-17, E09 production agent. The program imports `../E06/chip_e06.py` from the same course materials (the chip's geometry, materials and fixed temperatures) without changing a line, so the `E06/` and `E09/` folders must sit side by side.

One file, `solve_e09.py`, in five parts:

1. **Sweep** (default): the E06 chip, with meshes 0.5 → 0.25 → 0.125 → 0.0625 → 0.03125 mm, each half the size of the last. On each one the same system is solved two ways: the direct method (eliminate, back-substitute) and conjugate gradient (improve step by step), comparing seconds, how much extra is stored, and steps.
2. **Two unknown temperatures** (`--part bowl`): elimination step by step; the "energy" Tᵀ K T split into three squares; the "bowl"; conjugate gradient reaches the bottom of the bowl in two steps, while following only the steepest direction takes 27 steps.
3. **One cell per step** (`--part spread`): on the 0.5 mm mesh, where the temperature has moved after k steps of conjugate gradient.
4. **Preconditioner** (`--part guide`): on the finest mesh, runs all three: direct method, conjugate gradient, and preconditioned conjugate gradient.
5. **Self-checks** (`--part check`).

| Parameter | Default | Command line | Notes |
|---|---|---|---|
| Chip | E06's: 52 × 4 mm base, 16 × 2 mm chip, six 2 × 20 mm fins, 20 mm thick, silicon 150, aluminum 200 W/(m·K), 65 W, fin tops 35 °C | edit `../E06/chip_e06.py` | |
| Coarsest mesh `H_START` | 0.5 mm | edit the script | the E06 mesh |
| Finest mesh `H_MIN` | 0.03125 mm | `--h-min` | 1/16 of 0.5; on a slow machine or with little memory use `--h-min 0.0625` |
| When conjugate gradient stops `RTOL` | 1e-8 | `--rtol` | stops when the unbalanced heat ‖f − K T‖ has shrunk to this fraction of the start |
| Timing | median of 3 runs (only 1 run above 300,000 unknowns) | `--repeat` | |
| Preconditioner | coarsest 1 mm, 2 smoothing passes per level, step 0.6 | edit `H_COARSE`, `SMOOTH`, `OMEGA` in the script | see section 4 |

## 1. How to run

```bash
python3 solve_e09.py                    # the first run in the video: five meshes, a bit over a minute
python3 solve_e09.py --part guide       # the second run in the video: three solvers on the finest mesh, about a minute
python3 solve_e09.py --part bowl        # two unknown temperatures, instant
python3 solve_e09.py --part spread      # one cell per step
python3 solve_e09.py --part fill        # elimination fills in cells
python3 solve_e09.py --part check       # self-checks
```

The full output is stored in the course repository under `experiments/E09/results/` (every number in the video comes from there). **Seconds depend on the machine**: the video ran in the course container (Python 3.12.3, NumPy 1.26.4, SciPy 1.11.4, pinned to 6 cores, single thread); run directly on an ordinary laptop it may be two or three times faster, or slower. Look only at orders of magnitude and "how many times it grows per halving". "How many numbers are stored" and the conjugate gradient step counts are essentially the same on another machine.

### Sweep (default)

```text
$ python3 solve_e09.py
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
E06 chip, fin tips fixed at 35 °C, 65 W; CG starts at 35 °C
CG stops at 1e-08 of the start; time [s] = median of 3 runs
   h mm unknowns | direct  s stores    MB | CG steps     s    MB | diff K
    0.5     2247 |   0.004   2.6x   0.4 |      444   0.010   0.1 | 1e-08
   0.25     8339 |   0.023   4.2x   2.8 |      807   0.052   0.3 | 2e-08
  0.125    32043 |   0.116   6.7x  17.6 |     1576   0.381   1.0 | 6e-09
 0.0625   125531 |   0.889  10.5x 109.2 |     3072   3.745   4.0 | 3e-09
0.03125   496827 |   5.532  15.3x 635.5 |     5775    36.2  15.9 | 7e-09
stores = numbers the direct method keeps / numbers stored in K
(0.5 mm: K stores 14323 numbers, direct keeps 37180; 12 bytes each)
each halving: unknowns x 3.71 3.84 3.92 3.96
              CG steps x 1.82 1.95 1.95 1.88
max temperature (direct, finest mesh): 76.270 °C
```

- `unknowns`: the number of unknown temperatures to solve for, after striking out the nodes with fixed temperature at the fin tops. Each halving gives about 4 times as many (twice as many across, twice as many up).
- `direct`: the direct method (`direct`: SciPy's `splu` eliminates, then back-substitutes; this is what `spsolve`, used in E06, does inside, self-check line 8). `stores` is how many times more numbers must be stored after elimination (the nonzeros in the two triangular tables L and U) than in the big table; the `MB` after it is their memory, estimated at 12 bytes per number (an 8-byte number plus a 4-byte column index).
- `CG`: conjugate gradient (`cg`), starting from 35 °C everywhere. `steps` is how many steps it took; `MB` is the four extra columns of numbers it stores (T, r, p, K p).
- `diff K`: the largest difference in temperature between the two solvers, in kelvin. All around 10⁻⁸ K: same answer, different route.

## 2. Two unknown temperatures (`--part bowl`)

```text
$ python3 solve_e09.py --part bowl
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
two unknown temperatures: three equal pieces, 1 W/K each, both ends fixed at 0; 3 W into node 1
  K = [[2, -1], [-1, 2]] W/K, f = [3, 0] W
elimination: row 1 says T1 = (3 + T2) / 2; put it into row 2: -(3 + T2)/2 + 2 T2 = 0
  -> times 2: 3 T2 = 3, T2 = 1; back to row 1: T1 = 2   (np.linalg.solve: 2, 1)
T K T = 2 T1^2 - 2 T1 T2 + 2 T2^2 = T1^2 + (T1 - T2)^2 + T2^2
  = squared temperature differences across the 3 pieces, times 1 W/K
  T = (1, 0): T K T = 2
  T = (1, 1): T K T = 2
  T = (1, -1): T K T = 6
  T = (2, 1): T K T = 6
  T = (0.001, 0.002): T K T = 6e-06
bowl E(T) = T K T / 2 - f T: its slope is K T - f, so the bottom (slope 0) is the solution
  E at (0, 0) = 0; at the solution (2, 1) = -3; at (2.5, 1) = -2.75
  steepest / flattest curvature of the bowl (eigenvalues of K): 3 / 1 -> condition number 3
CG from (0, 0): (0, 0) -> (1.5, 0) -> (2, 1)   2 steps
  step 1: along r0 = (3, 0), a = 0.5; unbalanced heat r1 = (0, 1.5)
  step 2: beta = |r1|^2 / |r0|^2 = 0.25; p1 = r1 + beta r0 = (0.75, 1.5), a = 0.6667; p0 K p1 = 0
steepest only (no old dir.): (0, 0) -> (1.5, 0) -> (1.5, 0.75) -> (1.875, 0.75) -> (1.875, 0.9375)
  ... 27 steps to the same accuracy
not a bowl: K = [[1, 2], [2, 1]], T = (1, -1): T K T = -2 < 0 (a saddle, no lowest point)
```

A bar in three pieces, each conducting 1 W/K (small table 1 × [[1, −1], [−1, 1]]), both ends fixed at 0 °C, 3 W into node 1. Assemble as in E03 and strike out the two ends, leaving the two middle nodes:

```text
 2 T1 −   T2 = 3
−  T1 + 2 T2 = 0
```

- **Direct method**: row 1 says T1 = (3 + T2)/2; put it into row 2, −(3 + T2)/2 + 2 T2 = 0, multiply both sides by 2: 3 T2 = 3, T2 = 1; back-substitute T1 = 2.
- **Energy**: Tᵀ K T = 2 T1² − 2 T1 T2 + 2 T2² = T1² + (T1 − T2)² + T2², exactly the squares of the temperature difference across each of the three pieces (times 1 W/K). It is never below 0, and it is 0 only when none of the three pieces has a temperature difference; with both ends pinned at 0 °C, that leaves only T1 = T2 = 0. For the springs of E01, uᵀ K u is twice the elastic energy; for heat conduction it measures how much the temperature varies (E05). That is why it is often called the "energy" for this kind of equation.
- **Bowl**: E(T) = Tᵀ K T / 2 − fᵀ T, drawn over the (T1, T2) plane, is a bowl. Its derivative with respect to T1, T2 (when K is symmetric) is K T − f, so the bottom of the bowl (derivative 0) is the solution of K T = f, (2, 1), with E = −3. The steepest way down is f − K T, which is the heat not yet balanced at each node.
- **Following only the steepest direction** (steepest descent): (0, 0) → (1.5, 0) → (1.5, 0.75) → (1.875, 0.75) → (1.875, 0.9375) → ... zigzagging back and forth; it takes 27 steps to be as accurate as below.
- **Conjugate gradient**: the first step is the same, going along r₀ = (3, 0) by a = r₀·r₀ / (r₀·K r₀) = 9 / 18 = 0.5, to (1.5, 0). The unbalanced heat is now r₁ = (0, 1.5). The second direction uses not just r₁ but adds β = r₁·r₁ / r₀·r₀ = 2.25 / 9 = 0.25 times the old direction: p₁ = (0, 1.5) + 0.25 × (3, 0) = (0.75, 1.5); going along it by a = 2.25 / 3.375 = 2/3 lands exactly on (2, 1). Two unknowns, two steps to the bottom. "Conjugate" means that p₀ and p₁ satisfy p₀·K p₁ = 0: while going along p₁, the p₀ direction is already at its lowest and doesn't get spoiled. With N unknowns and no rounding it reaches the bottom in at most N steps; in practice it is accurate enough long before N steps, so it stops on `RTOL`.
- **Not a bowl**: with K = [[1, 2], [2, 1]], T = (1, −1) gives Tᵀ K T = −2 < 0; the surface is a saddle with no lowest point, and conjugate gradient has nowhere to go.

## 2b. Elimination fills in cells (`--part fill`)

```text
$ python3 solve_e09.py --part fill
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
four equal pieces, 1 W/K each, both ends fixed: three unknowns T1 T2 T3
  K = [[2, -1, 0], [-1, 2, -1], [0, -1, 2]] W/K; cell (1, 3) = 0: nodes 1 and 3 share no piece
eliminate T2 first: row 2 says T2 = (... + T1 + T3) / 2; put it into rows 1 and 3
  row 1 becomes 1.5 T1 - 0.5 T3 = ...; cell (1, 3): 0 -> -0.5 (filled in)
chip mesh h = 0.5 mm, a node in the middle of the base (x = 26 mm, y = 4 mm):
  its row of K stores 7 cells: itself and 6 neighbours; 4 of them hold a nonzero number
  (left, right, up, down; the 2 diagonal ones are stored but exactly 0, as in E06)
  pairs among those 4: 0 of 6 linked before, 6 of 6 after eliminating the node
  -> 6 new pairs = 12 cells that were 0 now hold a number
```

A bar in four pieces, three unknowns: nodes 1 and 3 are not on the same piece, so cell (1, 3) of the big table is 0. Eliminate the middle T2 first: row 2 says T2 = (... + T1 + T3)/2; put it into row 1, and row 1 gains a T3 term: cell (1, 3) goes from 0 to −0.5. A node in the middle of the chip mesh is the same: the neighbors with numbers in its row are the 4 above, below, left and right (the 2 diagonal cells are stored but exactly 0, the "perpendicular zeros" of E06); eliminate it and those 4 neighbors are linked pairwise, 6 pairs, two cells each by symmetry, so 12 cells that were 0 now hold numbers.

## 3. One cell per step (`--part spread`)

```text
$ python3 solve_e09.py --part spread
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
mesh h = 0.5 mm: 2247 unknowns; start: 35 °C everywhere, so the only unbalanced heat is
  the chip's 65 W, at 165 nodes. farthest node from the chip: 83 hops
  (one hop = one stored cell of K = two nodes in the same triangle)
  after k steps: how many nodes have moved from 35 °C, the farthest of them, max temperature
    k =    1:   165 of 2247 moved, farthest   0 hops, max  35.667 °C
    k =   10:   529 of 2247 moved, farthest   9 hops, max  39.774 °C
    k =   40:  1527 of 2247 moved, farthest  39 hops, max  55.878 °C
    k =   80:  2227 of 2247 moved, farthest  79 hops, max  68.012 °C
    k =  160:  2247 of 2247 moved, farthest  83 hops, max  76.088 °C
  done after 444 steps: max 76.108 °C (direct 76.108 °C)
  after k steps nothing farther than k - 1 hops has moved: each step multiplies by K once,
  and K only links nodes that share a triangle
```

Starting from 35 °C everywhere there are no temperature differences, so no heat is flowing; the only unbalanced heat is the 65 W from the chip. Each step of conjugate gradient multiplies by the big table K only once, and K only links nodes in the same triangle (E06), so with each step the "moved region" grows outward by just one hop: after k steps, not a single node more than k − 1 hops from the chip has moved (assuming: the temperature rise starts from 0, the fixed temperature is also 35 °C, the right-hand side is only on the chip, and ignoring rounding; then the temperature rise at step k is a combination of r₀, K r₀, ..., K^(k−1) r₀). This is how far a change can reach in the program, not how fast heat really travels in time (time only comes in E10). On the 0.5 mm mesh the node farthest from the chip is 83 hops away. Halve the mesh and the same distance takes twice as many hops, so the steps also roughly double.

It only shows that distant nodes cannot move before enough steps have been taken; it gives the intuition that "steps grow with cells per direction". In practice, getting down to 10⁻⁸ takes several times more steps than hops (444 steps vs 83 hops); in this example both roughly double with each halving of the mesh.

## 4. Preconditioner (`--part guide`)

```text
$ python3 solve_e09.py --part guide
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
mesh 0.03125 mm: 496827 unknowns; K stores 3455023 numbers (43.4 MB)
  direct:          6.245 s, keeps 52957150 numbers (635.5 MB)
  CG:               37.1 s, 5775 steps, diff 7e-09 K
  CG + precond.:   0.870 s, 12 steps, diff 9e-10 K
    (setup included; coarser meshes down to 1 mm; extra 49.6 MB)
```

The level with two million unknowns (`--part guide --h 0.015625 --with-cg`, a few minutes, a few GB of memory):

```text
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
mesh 0.015625 mm: 1976699 unknowns; K stores 13791343 numbers (173.4 MB)
  direct:           46.5 s, keeps 293360192 numbers (3520.3 MB)
  CG:              263.4 s, 10874 steps, diff 4e-09 K
  CG + precond.:   2.909 s, 13 steps, diff 1e-09 K
    (setup included; coarser meshes down to 1 mm; extra 196.4 MB)
```

**How it works** (the video only shows the effect): at each step, conjugate gradient gets the "unbalanced heat" r; instead of using it directly as the direction, it first hands it to a function M and uses z = M(r) (`guide` in the code). M has to be cheap, symmetric and positive (zᵀ r > 0), and the more it is like "really solving with K once", the better. Here M is **one V-cycle of geometric multigrid**:

1. "Smooth" twice on the current mesh (damped Jacobi: each node takes away a bit of its unbalanced heat according to its own diagonal number; step 0.6). Smoothing removes the part of the error that goes up and down quickly.
2. The error that is left, which varies slowly, varies quickly when seen on a mesh twice as coarse: hand the unbalanced heat to the coarse mesh with the transpose of `prolong`, and do the same there (coarser level by level, down to the 1 mm level, which is solved directly).
3. Interpolate back up level by level (`prolong`: in E06 every square is cut along the same diagonal, so each coarse triangle is made of exactly 4 fine triangles, and a linear temperature on the coarse mesh is reproduced exactly on the fine mesh), then smooth twice again.

The big table on the coarse mesh is not assembled again; it is computed directly as Pᵀ K P (P is `prolong`). With the same number of smoothing passes before and after, M is symmetric; self-check line 10 checks that it is symmetric and positive.

**Effect**: on the finest mesh, 5775 steps → 12 steps; from 0.5 mm to 0.03125 mm the step count stays around ten (`hist` in `experiments/E09/results/extra_e09.json`).

**Conditions and exceptions**: this kind of geometric multigrid needs meshes that nest level by level (here, regular squares cut into triangles); for general meshes, use **algebraic multigrid** (it looks only at the numbers in K and finds its own "coarse mesh"), or an **incomplete factorization** (keeping only some of the cells filled in by elimination). Step counts that hardly change with the mesh hold in this example; very different materials, very flat elements or a non-symmetric problem all need separate tuning.

## 5. Conditions and exceptions

In the video each conclusion carries only its main condition; the rest are here.

- **What the direct method is**: `splu` does an LU factorization: it writes K as a lower-triangular table L times an upper-triangular table U, and the process is elimination; it also reorders the unknowns first (COLAMD by default) and picks pivots during elimination. A symmetric K with positive energy can also use a Cholesky factorization (K = L Lᵀ, storing only half). Rounding errors are amplified with the condition number, but in this example the two solvers differ by 10⁻⁸ K.
- **"Filling in cells"**: eliminating a node means using its row to change the row of each of its neighbors, so those neighbors all become linked to each other, and cells that were 0 are filled with numbers (this is called fill-in). Which node is eliminated first makes a big difference to how many cells get filled: with the default ordering here, the stored numbers grow from 2.6 times the big table to 15.3 times; better orderings (for example nested dissection) on a regular 2D mesh make the stored numbers grow about as N log N and the time about as N^1.5; in 3D about as N^(4/3) and N² (N is the number of unknowns). These are general results, not each measured here.
- **3D comparison** (only to see that "3D is much worse"; it uses five-point / seven-point grid stencils instead of finite element matrices, a stand-in case, not the chip): 2D 181 × 181 (32761 unknowns, 163081 numbers in the big table) stores 2704796 numbers after elimination, 16.6 times the big table; 3D 32 × 32 × 32 (32768 unknowns, 223232 numbers in the big table) stores 32088298 numbers, 143.7 times the big table. With about the same number of unknowns, 3D stores about 12 times as many numbers as 2D (`cube` in `extra_e09.json`; time 0.23 s vs 13.5 s, in the course container).
- **Energy is always positive**: in heat conduction, Tᵀ K T = the sum over elements of k t × area × slope² (E05), which is never below 0, and is 0 only when the temperature is the same everywhere. Once the nodes with fixed temperature are struck out, "the same everywhere" leaves only all zeros, so it is strictly positive (self-check line 6: smallest eigenvalue > 0). A fully insulated part, elements like E05's with only one integration point, and an elastic body that isn't held in place all have "directions with zero energy"; equations with a convection term, or non-symmetric ones, may give an energy that isn't symmetric or isn't positive. These either need the problem to be completed first, or a different iterative method (for example GMRES, not covered in this course).
- **Condition number**: K's largest eigenvalue divided by its smallest; you can think of it as "how many times harder the stiffest direction is than the softest". In this example on 0.5, 0.25, 0.125, 0.0625 mm it is 20.3 thousand, 77.1 thousand, 299.5 thousand, 1.179 million (`cond` in `extra_e09.json`, largest and smallest eigenvalues computed with `eigsh`), about 4 times larger per halving (on regular meshes with well-shaped elements, the condition number is roughly ∝ 1/h²). For conjugate gradient without a preconditioner, shrinking the error by the same factor takes, in the worst case, roughly ∝ √(condition number) ∝ 1/h steps; "one cell per step" also suggests 1/h. Both agree with what this example measured (steps × 1.82–1.95 per halving), but that is not a proof. The stopping rule, starting value and mesh quality change the constant in front.
- **Timing**: single thread in the course container. Multithreaded BLAS and other direct solvers (UMFPACK, PARDISO, MUMPS, etc.) are much faster, and conjugate gradient can also run in parallel on many cores. In 2D, up to 500,000 unknowns, SciPy's direct method is faster than conjugate gradient without a preconditioner; this is not a general rule, and with another machine, library or problem the crossover point moves.
- **Memory**: `extra MB` is estimated as "numbers stored × 12 bytes" and does not include SuperLU's workspace. The true peak was also measured in a fresh process (`rss_mb` in `extra_e09.json`: assemble first, reset the peak record, then only eliminate and back-substitute, and see how much the process's peak grew over the start): on 0.125, 0.0625, 0.03125 mm the direct method used about 25, 170, 1185 MB more, about 1.4–1.9 times the estimate from the stored numbers (SuperLU's workspace during elimination); the extra memory of conjugate gradient was too small to measure (below the 1 MB resolution; estimated 1–16 MB), and the preconditioner used about 26 MB more on 0.03125 mm.
- **Stopping rule**: `RTOL = 1e-8` was chosen for this episode; it is not the same thing as how accurate the temperature is. The exercise loosens it to 1e-4 to see how much changes.
- **Fast mesh and assembly**: `fast_mesh` and `fast_assemble` do it all at once with numpy; on 0.5 and 0.25 mm they match E06's `make_mesh` and `assemble` digit for digit (self-check lines 3–4). The E06 version loops one element at a time, and with over a million elements at 0.03125 mm it takes a minute or two.

## 6. Try it yourself

**Exercise: loosen the stopping rule.** `python3 solve_e09.py --h-min 0.125 --rtol 1e-4`. Think first: how many fewer steps does conjugate gradient take? What will the last column, the difference between the two solvers, become?

<details><summary>Check your answer</summary>

```text
$ python3 solve_e09.py --h-min 0.125 --rtol 1e-4
units: K T [W/K x K = W] matches f [W]; r = f - K T is heat: OK
E06 chip, fin tips fixed at 35 °C, 65 W; CG starts at 35 °C
CG stops at 0.0001 of the start; time [s] = median of 3 runs
   h mm unknowns | direct  s stores    MB | CG steps     s    MB | diff K
    0.5     2247 |   0.006   2.6x   0.4 |      259   0.008   0.1 | 4e-04
   0.25     8339 |   0.029   4.2x   2.8 |      496   0.038   0.3 | 1e-04
  0.125    32043 |   0.138   6.7x  17.6 |      976   0.274   1.0 | 5e-05
stores = numbers the direct method keeps / numbers stored in K
(0.5 mm: K stores 14323 numbers, direct keeps 37180; 12 bytes each)
each halving: unknowns x 3.71 3.84
              CG steps x 1.92 1.97
max temperature (direct, finest mesh): 76.248 °C
```

The steps drop from 444, 807, 1576 to 259, 496, 976, about 40% fewer; the temperature difference between the two solvers goes from around 10⁻⁸ K to 4 × 10⁻⁴, 1 × 10⁻⁴, 5 × 10⁻⁵ K. Loosening the stopping rule ten thousand times saves only about 40% of the steps: in the later steps of conjugate gradient, each step pushes the unbalanced heat down by roughly the same ratio. A temperature difference of 10⁻⁴ K is already accurate enough for this chip (compared with the error of the mesh itself, E08), so in real use the stopping rule should be set together with the mesh error. The direct method's column doesn't change.

</details>

## 7. Where the original courses cover it

- EAFIT (the more hands-on one): `00b_springs.ipynb`, `13_truss_elements.ipynb`, `14_frame_elements.ipynb` treat the stiffness matrix as a full table and solve it with one NumPy `linalg.solve` line; `10_solution_and_postprocess.ipynb` and `12_solidspy.ipynb` hand it to SolidsPy's solver function. The notes have no part devoted to solvers.
- Imperial (the more theory- and implementation-minded one): the hint in chapter 6 of the implementation part, `6_finite_element_problems.rst` (use `scipy.sparse`, don't switch to full tables); the end of the convergence lecture, `L5_convergence.rst`, lists "solvers whose iteration counts don't change with the mesh size" as a research direction.

## 8. Dependencies

- The frozen output was produced in the course container `course-base:v0.2` (Python 3.12.3, NumPy 1.26.4, SciPy 1.11.4) (2026-11-17). Uses `coo_matrix` and `csr_matrix` from `scipy.sparse`, and `splu`, `spsolve`, `eigsh` (self-checks) from `scipy.sparse.linalg`; conjugate gradient is written by hand, not SciPy's `cg` (its parameters were renamed in 1.12 and 1.14).
- The finest level (about 500,000 unknowns) needs about 1 GB of memory; two million unknowns (`--part guide --h 0.015625`) need a few GB and a few minutes.
- No plots.
