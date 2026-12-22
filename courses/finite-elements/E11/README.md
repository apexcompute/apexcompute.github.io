> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E11/).

# E11 course materials: from temperature to displacement: strain, stress, the material matrix, plane stress and plane strain

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). The examples in this episode (a rubber band, an aluminum plate under uniform stretch), the program and the numbers are my own; so are the mesh, data structures and function interfaces.

[Draft] 2026-11-17, E11 production agent. The program directly imports `../E06/chip_e06.py` from the same course materials (the mesh `make_mesh`, outer edges `boundary_edges`, handling of known values `fix_nodes`, and the heat assembly for comparison), without changing a single line; so the `E06/` and `E11/` folders must sit side by side. The cantilever beam of episode 12 goes on using this episode's functions.

## 0. What this episode's program adds to E06

| | Heat (E06) | Elasticity (this episode) |
|---|---|---|
| Unknowns per node | 1: temperature T | 2: displacements u_x, u_y (node n's u_x is unknown number 2n−1, u_y is number 2n, counting from 1) |
| Small table of one triangle | 3 × 3 = thickness × area × (slopes)ᵀ k (slopes) | 6 × 6 = thickness × area × Bᵀ D B |
| The slope table | 2 × 3: slopes of the three shape functions along x and along y | B, 3 × 6: the same three sets of slopes, arranged as "node displacements → three strains" |
| Material | one number k | the 3 × 3 material matrix D (set by E, ν; one kind for plane stress and one for plane strain) |
| Big table | N × N, W/K | 2N × 2N, N/mm; on the same mesh it stores 4 times as many cells as heat |
| What is given on an edge | heat flux (E07), half to each end of an edge | pull, half to each end of an edge |
| The unknowns whose values are known | fixed temperatures: moved to the right-hand side, rows and columns struck out (`fix_nodes`) | held displacements: the same `fix_nodes`, passed the numbers of the unknowns |
| With no known values at all | heating the whole block up together costs no heat; the matrix is singular | moving or turning the whole block costs no effort; the matrix is singular (three kinds, covered in episode 12) |

Units: length mm, force N, stress MPa (1 MPa = 1 N/mm²). The big table K is in N/mm, like the spring k of episode 1.

## 1. How to run

```bash
python3 elastic_e11.py                 # runs all four parts (about 1 second)
python3 elastic_e11.py --part plate    # the three aluminum plate cases: the run in the video
```

The expected output is identical, character for character, to `experiments/E11/results/elastic_e11.txt` (default) and `elastic_e11_plate.txt` (`--part plate`) (checked on this machine with NumPy 2.3 / SciPy 1.16 and in the course container with NumPy 1.26 / SciPy 1.11).

### Part 1: the rubber band (`--part band`, by hand)

Original length 100 mm, width 6 mm, thickness 1 mm, stretched 10 mm by a 0.6 N pull (idealized numbers, picked to be easy to compute; roughly the size of a rubber band, not a measured material curve):

| Quantity | How | Value |
|---|---|---|
| Strain | 10 / 100 | 0.1 (0.1 mm of stretch per millimeter, no units) |
| Stress | 0.6 N / 6 mm² | 0.1 MPa |
| Young's modulus E | stress / strain | 1 MPa |
| Narrowing | Poisson's ratio ν = 0.5: strain across the width = −0.5 × 0.1 | 6 → 5.7 mm |
| As one spring | k = E A / L = 1 × 6 / 100 | 0.06 N/mm; × 10 mm = 0.6 N |

Twice as long, same pull: it stretches 20 mm, and the strain is still 0.1; twice as wide, same stretch: it takes 1.2 N, and the stress is still 0.1 MPa.

### Part 2: the material matrix (`--part D`)

Aluminum is taken as E = 70000 MPa, ν = 0.33: numbers picked for an easy demo; different alloys and tempers differ.

```text
plane stress (σ_zz = 0)      D = E/(1−ν²) × [[1, ν, 0], [ν, 1, 0], [0, 0, (1−ν)/2]]
                               = [[78555, 25923, 0], [25923, 78555, 0], [0, 0, 26316]] MPa
plane strain (ε_zz = 0)      D = E/((1+ν)(1−2ν)) × [[1−ν, ν, 0], [ν, 1−ν, 0], [0, 0, (1−2ν)/2]]
                               = [[103715, 51084, 0], [51084, 103715, 0], [0, 0, 26316]] MPa
```

Multiply the uniform-stretch strains through: plane stress (0.001, −0.00033, 0) → (70, 0, 0) MPa; plane strain (0.00089110, −0.00043890, 0) → (70, 0, 0) MPa, and in addition σ_zz = 23.1 MPa appears in z. The bottom-right cell 26316 = G = E / (2(1+ν)), the same for both plane cases.

Where D comes from (plane stress): first write "strains from known stresses": a one-way pull stretches by σ/E and shrinks sideways by ν σ/E; pulling in both directions, add them up:

```text
ε_xx = (σ_xx − ν σ_yy) / E
ε_yy = (σ_yy − ν σ_xx) / E
γ_xy = σ_xy / G
```

Solve the first two lines as two equations for σ_xx, σ_yy, and you get the first two rows of D above. Plane strain takes one more step: in 3D, ε_xx = (σ_xx − ν σ_yy − ν σ_zz)/E, and ε_zz = (σ_zz − ν σ_xx − ν σ_yy)/E = 0 → σ_zz = ν(σ_xx + σ_yy); put that back and solve. Check 1 of `experiments/E11/run_e11.py` verifies both kinds of D numerically with the 3D 6 × 6 compliance matrix.

### Part 3: one triangle (`--part one`)

Element 1 of the plate mesh, corners (0, 0), (5, 0), (5, 5) mm. The slopes of the three shape functions are the same set as E06's `element_table`: (−0.2, 0), (0.2, −0.2), (0, 0.2) per millimeter. The three rows of B:

```text
ε_xx   = Σ sx_i u_xi                 (slope of u_x along x)
ε_yy   = Σ sy_i u_yi                 (slope of u_y along y)
γ_xy   = Σ (sy_i u_xi + sx_i u_yi)   (slope of u_x along y + slope of u_y along x: how much a right angle changed)
```

The 6 × 6 small table = thickness × area × Bᵀ D B (N/mm), symmetric; of the 18 cells that pair u_x with u_y, 14 are not 0; the heat small table has no cells like these. A 1D bar with the same recipe (B = [−1/L, 1/L], D replaced by E, area A) gives E A / L × [[1, −1], [−1, 1]], the spring small table of episode 1; for the rubber band, k = 0.06 N/mm.

### Part 4: the aluminum plate under uniform stretch (`--part plate`, the run in the video)

An aluminum plate 40 × 20 mm, 1 mm thick; the right edge pulled at 70 MPa per square millimeter (70 × 20 × 1 = 1400 N in all); the left edge held only in x (it can slide up and down, so it is free to narrow), and the bottom-left corner also held in y (otherwise the whole plate could move up and down, and the equations would have no unique solution). These supports make the solution unique without getting in the way of uniform narrowing; they are not the minimum set of supports, and why they are placed like this, and how else they could be placed, is covered in episode 12. Mesh h = 5 mm: 45 nodes, 64 triangles, 90 unknowns; the 90 × 90 big table stores 1044 cells (cells recorded by the sparse matrix, a few of which happen to have the value 0), while the 45 × 45 heat big table on the same mesh stores 261 cells, exactly a quarter as many.

By hand (σ_xx = 70 MPa the same everywhere, σ_yy = σ_xy = 0):

| | Plane stress | Plane strain |
|---|---|---|
| ε_xx | σ/E = 0.001 | (1 − ν²) σ/E = 0.00089110 |
| Right edge moves right | 0.040000 mm | 0.035644 mm |
| ε_yy | −ν σ/E = −0.00033 | −ν(1 + ν) σ/E = −0.00043890 |
| Top edge moves down | 0.006600 mm | 0.008778 mm |
| z direction | ε_zz = −0.00033 (the 1 mm thickness gets 0.00033 mm thinner), σ_zz = 0 | ε_zz = 0, σ_zz = ν σ = 23.1 MPa |

In all three cases the program matches the hand calculation to printing precision (the displacement at each node differs by < 1e-12 mm; the smallest and largest σ_xx over the 64 triangles are both 70.000): P1 plane stress, regular mesh; P2 the same, but the 21 interior nodes moved randomly by up to 0.3 h in x and in y (seed 11, smallest angle 12.7°); P3 plane strain. The forces at the held unknowns on the left edge add up to −1400 N (holding it back to the left).

## 2. Dependencies

Python 3, NumPy, SciPy (on this machine 3.13 / 2.3 / 1.16, in the course container 1.26 / 1.11; the output is identical, character for character).

## 3. What the uniform stretch check is, and what it can catch

- The exact displacement is u_x = ε_xx x, u_y = ε_yy y, two "flat slopes" (linear functions). A linear triangle is already a flat slope in each element, so this exact solution can be pieced together element by element, however messy the mesh.
- Finite elements pick one displacement out of "the displacements that can be pieced together"; when the exact solution is among them, the pick is exactly the exact solution (the optimality of Galerkin, called Céa's lemma in textbooks). So a correctly written program should match the hand calculation to within rounding on any mesh; if it differs, there is a mistake in B, D, the assembly, how the pull is shared out, or the supports. Conditions: linear triangles, the same material everywhere, a pull uniform along the edge and shared out to the nodes the element way, straight edges, supports compatible with the exact solution, and triangles that are neither flipped nor squashed flat into a line (this example only moves interior nodes).
- What it catches: check 4 of `run_e11.py` deliberately swaps the two slopes in the third row of B; on the messy mesh the stress is off by about 17 %, and the check fails.
- What it doesn't catch: first, it only uses constant stress; fields that vary, like bending or stress concentration, need the manufactured solutions and mesh refinement of episode 8; second, it only checks "whether the program computes its own model", while whether to use plane stress or plane strain is our judgment about the part (check 10); third, on a regular mesh some mistakes cancel each other out, which is why the video also messes up the mesh once more.
- Textbooks call this kind of check the patch test.

## 4. Conditions and exceptions

- **Small deformation, linear elasticity**: strain is taken over the original length, stress over the original cross-section, and force is proportional to deformation. Stretching the rubber band by a tenth is only an illustration; once real rubber stretches by several tenths it is no longer a straight line, which belongs to large deformation and hyperelastic materials, not covered in this course.
- **Isotropic**: the material is equally stiff in every direction, so two constants E, ν are enough; G follows from them. Wood or carbon fiber won't do.
- **Shear strain γ_xy is "how much a right angle changed"** (in radians), equal to the sum of the two slopes; some books use half of it, ε_xy, and the bottom-right corner of D becomes 2G accordingly. When the whole block turns by a small angle, the two slopes are one positive and one negative and add up to 0, so turning doesn't count as deformation.
- **The two shear stresses are equal**: σ_xy on the vertical face of a small square equals σ_yx on the horizontal face; otherwise the square would start spinning by itself (moment balance about its center). So stress in 2D has only three numbers.
- **Plane stress**: thin, no forces on the front and back faces, all loads in the plane of the plate, far from where it is pressed locally: σ_zz ≈ 0. The plate gets thinner through its thickness (ε_zz ≠ 0). **Plane strain**: very long along z, with geometry and loads not changing along z, far from the two ends: no slice can stretch or shrink along z, ε_zz ≈ 0; σ_zz appears in z. "Thin plate vs long dam" is only a memory hook; to decide, look at which of σ_zz and ε_zz is closer to 0.
- **Plane strain is harder to stretch** only for this uniform one-way stretch (σ_yy = 0): the ratio of stretches is 1 − ν², shorter for any ν ≠ 0 and equal only at ν = 0; for other problems it isn't necessarily this simply "stiffer".
- **When ν is close to 0.5 (rubber)**: the denominator 1 − 2ν in the plane strain D → 0, and the numbers in its cells become huge; uniform stretch still comes out right (the check only uses (1 − ν²)), but in bending problems linear triangles "lock" and come out too stiff (episode 12 only touches on it).
- **Sharing an edge's pull out to the nodes**: when the pull along an edge is uniform, each end gets half; when it isn't, it has to be weighted by the shape functions (like heat flux on an edge in E07).
- **Supports**: holding every left-edge node in x and the bottom-left corner in y removes exactly the three effortless motions without getting in the way of narrowing; hold more (say, also hold the left edge in y) and the plate can no longer narrow freely, extra stress appears near the left edge, and it is no longer uniform stretch.
- **The numbers**: aluminum's E and ν are picked for the demo; the rubber band's numbers are idealized sizes (Poisson's ratio about 0.5, not put into the plane strain D).

## 5. Try it yourself

1. `python3 elastic_e11.py --part plate --nu 0`: first guess how much the top edge moves and how much the right edge moves, then run it.

   <details><summary>Check your answer</summary>The top edge doesn't move at all (0.000000 mm), and the right edge is still 0.040000 mm: with Poisson's ratio 0, it doesn't narrow when stretched; the plane stress and plane strain D also become the same (P1 and P3 are identical).</details>

2. `python3 elastic_e11.py --part plate --plane strain --nu 0.45`: first use the formulas in the table of section 1 to work out by hand how much the right edge moves, how much the top edge moves, and how big σ_zz is, then run it.

   <details><summary>Check your answer</summary>ε_xx = (1 − 0.45²) × 0.001 = 0.0007975, right edge 0.031900 mm; ε_yy = −0.45 × 1.45 × 0.001 = −0.0006525, top edge −0.013050 mm; σ_zz = 0.45 × 70 = 31.5 MPa. The larger ν is, the bigger the difference made by holding z.</details>
