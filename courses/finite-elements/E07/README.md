> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E07/).

# E07 materials: a chip on a heat sink, air on the sides: what each of the other boundary conditions changes in the matrix

Finite Elements from Scratch (I used two open courses, from EAFIT and Imperial College London, as references; not affiliated with the authors of those courses, see `../NOTICE.md`). I wrote the script myself; it contains no notebooks, code, data or assignments from those two courses; the mesh, data structures and function interfaces are my own.

The program imports `../E06/chip_e06.py` from the same materials directly (mesh, small tables, assembly, fixed temperatures and outer edges, not one line changed), and after assembly adds two boundary conditions (given heat flow, convection) and one interface (contact resistance); fixed temperatures follow E06: the known columns times the temperature move to the right side, then those rows and columns are crossed out. So the `E06/` and `E07/` folders have to stay together.

Two parts:

1. **A bar** (the one from E02: aluminum alloy, 4 cm long, cross-section 1 cm², k = 200 W/(m·K), making 80 W itself, two elements). The left end is always fixed at 20 °C; the right end goes through several cases, and each prints which cells of K and f changed (marked `*`), solves, and compares to the exact solution. The numbers are picked so that the hand calculation is only additions and subtractions.
2. **Chip + heat sink** (the one from E06: same mesh, materials, 65 W):
   - C0: the E06 case, fin tips fixed at 35 °C, every other edge insulated;
   - C1: every surface of the fins and base exposed to air is air-cooled (air at 35 °C, heat transfer coefficient h_c = 250 W/(m²·K)); no fixed temperature anymore;
   - C2: C1 plus the contact resistance between chip and base (R_t = 2×10⁻⁵ m²·K/W, illustrative: a layer of thermal paste in between).

| Parameter | Default | Command line | Source |
|---|---|---|---|
| Heat transfer coefficient `H_C` | 250 W/(m²·K) | `--h-c` | illustrative: the top range for strong air on aluminum fins. Textbooks often give 25–250 W/(m²·K) for "forced convection, gases" [to be checked: a primary handbook source]. Real h_c values come from empirical formulas, experiments or flow simulation; a conduction program can't compute them itself |
| Contact resistance `R_T` (per square meter) | 2×10⁻⁵ m²·K/W | `--r-t` | illustrative: a pressed layer with thermal paste [to be checked: typical values for thermal interface materials are around 10⁻⁵; dry contact is one to two orders of magnitude larger, depending on pressure and surface roughness] |
| Air temperature `T_AMB` | 35 °C | edit the script | the same as the fixed fin tip temperature in E06 (the air inside a computer case, illustrative) |
| Heat put in at the left side of the base `SIDE_FLUX` | 0 W | `--side-flux` | for the exercise: a small part attached to the left side of the base |
| Bar: given heat flow at the right end, h_c A, contact resistance in the middle | 40 W out, 2 W/K, 5×10⁻⁵ m²·K/W | edit the script | picked to be easy to compute (illustrative, not compared with real devices) |
| Mesh size | 0.5 mm | `--h` | as in E06 |

## 1. How to run

```bash
python3 chip_e07.py
```

It finishes in a few seconds. `--part bar` runs only the bar, `--part edge` only prints the small tables of one edge and one stretch of interface, `--part chip` runs only the chip, `--part fin` runs only "one fin vs the 1D formula", and `--part layer` runs only "draw that layer as a row of thin elements". The full output is kept in the course repository at `experiments/E07/results/chip_e07.txt` (every number in the video comes from there).

### The bar: five cases (the left end always fixed at 20 °C)

| Case | Right end | Cells changed | Solved temperatures T1, T2, T3 |
|---|---|---|---|
| B0 | also fixed at 20 °C (E02) | rows and columns 1 and 3 (elimination) | 20, 40, 20 |
| B1 | insulated (given heat flow 0) | nothing added | 20, 80, 100 |
| B2 | given heat flow: 40 W flowing out | cell 3 of f: 20 → −20 | 20, 40, 20 (the same as B0: in B0 exactly 40 W flows out at the right end) |
| B3 | convection: out = h_c A (T3 − 20), h_c A = 2 W/K | K at (3, 3): 1 → 3; cell 3 of f: 20 → 60 | 20, 48, 36 |
| B4 | insulated; the bar is cut in the middle with a layer in between, contact resistance R_t = 5×10⁻⁵ m²·K/W (A/R_t = 2 W/K) | node 2 splits into 2 and 2′ (same position), one more row and column; (2, 2), (2, 2′), (2′, 2), (2′, 2′) get the E01 spring small table A/R_t × [[1, −1], [−1, 1]] added | 20, 80 ∣ 100, 120 (everything right of the interface is 20 K higher: 40 W ÷ 2 W/K) |

Each case prints: the heat leaving through the two ends adds up to 80 W (PASS), and the nodes match the exact solution (a property of 1D with even heating and constant k; also true with 4 and 8 elements).

### The chip: three kinds of boundary

The last parts of the output should be:

```text
summary (mesh h = 0.5 mm): max temperature C0 76.108, C1 98.859, C2 102.793 °C
  C1 - C0 = +22.751 K; C2 - C1 = +3.934 K
mesh refinement h = 0.5 -> 0.25 mm: max temperature C1 98.859 -> 98.939 °C, C2 102.793 -> 102.861 °C
```

Each case prints how many cells of K and f changed and in how many rows, plus a few self-checks:

- **The matrix is still symmetric**: the small tables added by the three new boundaries are all symmetric themselves.
- **Energy conservation**: in C0, 65 W flows out through the fixed-temperature nodes; in C1 and C2, the heat carried away by the air ∫ h_c (T − T_air) dA = 65 W. The relative differences are all around 1e-12. This checks how assembly and the boundaries are implemented, not whether h_c is chosen right.
- **Check by hand (convection)**: the air-cooled surfaces are 300 mm long in all (fin sides 240 mm, tips 12 mm, top of the base between fins 40 mm, the two ends of the base 8 mm); times the 20 mm thickness that is 60 cm². All 65 W has to leave through there, so **the surface on average is P / (h_c A) = 65 / (250 × 0.006) = 43.3 K above the air**. The program's value is exactly the same (this is energy conservation said another way). In other words, the surface alone averages about 78 °C, hotter than the hottest spot of the chip in E06: E06 set the fin tips equal to the air temperature, which amounts to assuming infinitely strong cooling there.
- **Check by hand (contact resistance)**: the other three faces of the chip are insulated, so all 65 W has to cross the chip's top face, 16 mm × 20 mm. On average, the temperature difference across the interface = P R_t / (w t) = 65 × 2×10⁻⁵ / (0.016 × 0.02) = 4.0625 K, and the program agrees. It is about 3.45 K at the very middle of the chip and about 6.3 K at its two ends: the base spreads the heat sideways, so more heat crosses near the chip's ends.
- **How much hotter this layer makes the chip**: with the same air cooling, without the layer (C1) the maximum is 98.86 °C, with the thermal paste layer (C2) 102.79 °C, 3.93 K higher. With a worse interface (R_t 5 times larger, an illustrative "effective contact resistance"): an average jump of 20.31 K and a maximum of 118.79 °C, 19.93 K above C1 (`experiments/E07/results/chip_e07_dry.txt`; run it yourself with `--part chip --no-refine --r-t 1e-4`). Note that the average jump (the temperature difference across the interface) and how much the maximum rises are not the same quantity: the first is averaged over the length of the interface, the second is at the single point at the middle of the chip's bottom face.

### One fin vs the 1D formula (`--part fin`, my own check)

One fin (2 mm × 20 mm, aluminum) taken out alone: root fixed at 90 °C, both sides and the tip air-cooled. The heat entering through the root computed by 2D finite elements differs by about 0.03% from the textbook 1D fin formula with a convective tip; the tip temperature differs by less than 0.003 K. The fin is very thin (h_c × half thickness / k = 0.00125), so the temperature hardly changes across its thickness, which is exactly the case the 1D formula is written for. The remaining 0.03% is the approximation in the 1D formula itself and does not go away with mesh refinement (`experiments/E07/results/checks_e07.txt` line 6).

### Another way to model contact resistance: draw it as a row of thin elements (`--part layer`)

No copied nodes and no interface small table: instead the layer between chip and base is really drawn, as a row of triangles of thickness δ and conductivity k = δ / R_t (a layer of thickness δ and conductivity k has a resistance per square meter of exactly δ / k). The program first copies the nodes as in `split_interface`, then moves the whole base side up by δ, and fills each stretch of the gap with two triangles.

```text
layer 50 um thick, k = 2.5 W/(m K): 64 extra thin triangles (0.5 mm long, 0.05 mm tall), smallest angle 5.71 deg; max temperature 102.791 °C (C2 102.793)
layer 5 um thick, k = 0.25 W/(m K): 64 extra thin triangles (0.5 mm long, 0.005 mm tall), smallest angle 0.57 deg; max temperature 102.791 °C (C2 102.793)
```

The result is almost the same as with two sets of nodes. The trouble is the mesh: this row of elements is 0.5 mm long and 0.05 mm tall, with a smallest angle of 5.7°, as flat as the flat triangle in that minute of E06; the thinner the layer, the flatter. It still computes correctly here because the mesh is neat: this row is all right triangles (the one in E06 also had a 168.6° obtuse angle), and k shrinks along with δ, so the numbers in the small table are not blown up. With an irregular mesh from meshing software, drawing a layer tens of microns thick inside a part means either very flat, very obtuse elements, or covering the area near the layer with very small elements. The two-sets-of-nodes way doesn't need to draw the layer.

## 2. The penalty method (extra script `penalty_e07.py`)

The video only mentions it: there is another way to fix a temperature, called the penalty method: cross out no rows or columns, only add a very large number β to that node's diagonal cell, and β × the known temperature to the right side. Think of it as a very stiff spring tying the node to the known temperature, that is, a convection boundary with a huge h_c.

```bash
python3 penalty_e07.py
```

It prints two parts:

1. The E02 bar: β from 1 to 10¹⁶. At β = 10 both ends are at 24 °C (not held); at β = 10⁴, 20.004 °C; the larger β, the more accurate, and the matrix's condition number (how hard the system is to solve, covered in episode 9) grows with β.
2. The chip (the E06 case, 1 mm mesh): solved with a direct solver, the answer stays fine however large β gets (10¹⁶ times the largest diagonal cell), with the error dropping about as 1/β; switch to conjugate gradient, which approaches step by step (episode 9), with the common stopping test "residual below 10⁻⁸ of the right side", and at 10⁶ times the temperature is 8 K off; at 10⁸ times it "converges" on the first step and the temperature is 76 K off: β × 35 makes the right side so large that this test fails.

So eliminate when you can; when you use the penalty method, make β only as large as the accuracy you need, not as large as possible.

## 3. Dependencies

- The output above comes from Python 3.13.2, NumPy 2.3.1 and SciPy 1.16.0 (2026-11-16). It uses `coo_matrix` and `diags` from `scipy.sparse` and `spsolve` and `cg` from `scipy.sparse.linalg`. In the course container with Python 3.12.3, NumPy 1.26.4 and SciPy 1.11.4, the output of `chip_e07.py --part chip --no-refine` and `--part bar` is the same word for word (checked 2026-11-16); for `penalty_e07.py` the direct-solver columns are the same, while the conjugate gradient step counts and errors differ slightly in the rows with small β (for example 196 steps at β = 10², an error of 0.027 K at 10⁴; different SciPy versions), and with large β the conclusion "converges on the first step, 76 K off" stays the same (before SciPy 1.12 conjugate gradient used a `tol` argument; the script tries both).
- No plots.

## 4. Assumptions and exceptions

In the video a result carries only its main assumption; the rest are here.

- **"Insulated needs nothing written"** (in this weak form of heat conduction): the extra boundary term from moving the derivative in the weak form is "heat flowing out × test function". On an insulated edge the heat flowing out is 0, so this term is 0 to begin with, and the program needs not one line added. In the E06 program, the chip's bottom and sides and the base's bottom were "insulated" in exactly this way all along. Put the other way round, in a finite element program **an edge with nothing written is an insulated edge**; forget a boundary condition, and the program won't complain, it will just treat the edge as insulated.
- **"Given heat flow only changes f"**: what is given is the heat flowing in per square meter, q_n (W/m²), a known number, so it only goes to the right side. The end of a 1D bar is a single point, so the whole amount goes into the last cell; on an edge in 2D (length L), each of the two hats integrates to L/2 along the edge, so each of the two end points gets half, q_n L t / 2, assuming the heat flow is even along the edge; if not, integrate it weighted by the hats.
- **"Convection changes the diagonal cell of K and f"**: in 1D the end touches only one node, so only that one diagonal cell changes. In 2D an edge touches two nodes, the temperature along the edge changes linearly between them, and the heat flowing out depends on both nodes, so what changes is a 2×2 small table (the diagonal cells and the cell between the two nodes), with coefficients h_c L t / 6 × [[2, 1], [1, 2]]. The 2 and the 1 come from multiplying two hats along this edge and integrating: a hat times itself gives L/3, two neighbors give L/6. The cell between these two nodes is already stored (they share a triangle), so the sparse matrix doesn't need to store extra cells (the "cells that were 0 before 0" in the output).
- **"A convection boundary makes the matrix solvable"**: C1 and C2 have no fixed temperature at all, and the matrix can still be solved, because every air-cooled edge adds a positive number to the diagonal cells. Conversely, if every edge were insulated, K times all ones would be 0 (`checks_e07.txt` line 4) and the matrix would be singular; that makes physical sense too: the chip keeps making heat with nowhere for it to go, so there is no steady state.
- **"A fixed temperature is the limit of convection"**: with convection only at the fin tips and h_c = 10⁹ W/(m²·K), the maximum temperature is 76.108 °C, the same as with E06's fixed temperature (`checks_e07.txt` line 3). This is also the idea behind the penalty method.
- **h_c is one number, and also more than one**: using one h_c for the whole surface in this example is a simplification. On a real heat sink, h_c differs between the windward and leeward sides and between root and tip, and depends on the air speed and the fin spacing; the air also warms up as it flows past the fins, getting hotter downstream. All of this has to come from empirical formulas, experiments or flow simulation (conjugate heat transfer, among the "not covered" items of section 7); a conduction program can't compute it itself. The maximum temperature changes quickly with h_c: about 165 °C at h_c = 100, about 76 °C at 500 (`checks_e07.txt` line 8).
- **Contact resistance is not one more boundary condition**: it is not on the outer edge of the part but between two materials, a coupling between the two sides (both sides' temperatures are unknown). The temperature jumps at the interface and one node has only one temperature, so the interface gets two sets of nodes: the chip side keeps the old numbers, the base side gets its own copy (numbered at the end: 2278–2310, 33 in all; a convention set in E06), and the two copies are joined by the contact resistance small table. In 1D this small table is the E01 spring's A/R_t × [[1, −1], [−1, 1]]; in 2D the 4×4 small table for one stretch of interface (length L) is L t / (6 R_t) × [[2, 1, −2, −1], [1, 2, −1, −2], [−2, −1, 2, 1], [−1, −2, 1, 2]], where the 2 and 1 come from the same place as for convection. After splitting, the sparse matrix stores 194 more cells (each interface node is linked to its own copy on the other side and that copy's two neighbors), far from the diagonal, since the new numbers are appended at the end. A very small R_t (10⁻¹²) brings it back to C1 without contact resistance (`checks_e07.txt` line 2).
- **The 2D model, thickness, and the units of h_c and R_t**: 2D computes one cross-section, 20 mm thick perpendicular to the picture. h_c is how many watts each square meter of surface gives off per degree of difference; R_t is the resistance per square meter of interface, and dividing it by the area gives K/W. The chip temperatures in this example only hold within this simplified model; they are not design numbers (E06's assumptions still apply: a thicker silicon die, constant k, 2D).
- **One level of refinement**: 0.5 → 0.25 mm changes the maximum temperature by 0.08 K in C1 and 0.07 K in C2. How the error shrinks with the mesh is looked at in episode 8, with a manufactured solution.

## 5. Change it and play

**Exercise 1: less air.** Lower h_c from 250 to 100 W/(m²·K):

```bash
python3 chip_e07.py --part chip --no-refine --h-c 100
```

Think about two things before you run it:

1. How many degrees above the air are the air-cooled surfaces on average? (Work it out by hand with P / (h_c A).)
2. About how hot is the hottest spot of the chip?

<details><summary>Check your answer</summary>

```text
hand estimate: mean surface temperature - air = P / (h_c A) = 65 / (100 x 0.006) = 108.333 K; FEM: 108.333 K -> PASS
max temperature 164.665 °C at node 17 (x = 26 mm, y = 0 mm); min temperature 131.198 °C
```

(This is the C1 part; C2, with the thermal paste layer added, gives 168.605 °C.) The surface has to average 108 K above the air: all 65 W must be handed to the air, and with h_c 2.5 times smaller the temperature difference has to be 2.5 times larger. The hottest spot of the chip rises with it, from 99 °C to 165 °C. Who supplies h_c matters more than how the program is written.

</details>

**Exercise 2: given heat flow.** Attach a small 5 W part to the left side of the base as well (that face is then no longer air-cooled): `--side-flux 5`. Think first: how many cells of the right side f change, and how many of the big table K? In the energy conservation line, how much heat should the air carry away?

<details><summary>Check your answer</summary>

```text
  given flux on the left side of the base: K cells changed 0 (in 0 rows), f entries changed 9; nonzero cells 10669 -> 10669, cells that were 0 before 0
energy: generated 70.000000 W, carried away by the air  sum h_c (T - T_air) dA = 70.000000 W, relative difference < 1e-9 -> PASS
```

The left side is 4 mm high: 8 edges, 9 nodes. f changes in 9 cells, K not in one; the air has to carry away 65 + 5 = 70 W.

</details>
