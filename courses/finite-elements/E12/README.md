> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E12/).

# E12 course materials: finite elements for elasticity: where the small table comes from, three effortless motions, cantilever beam vs beam theory vs SolidsPy

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). The examples in this episode (virtual work on the rubber band and the plate, a 100 × 10 mm aluminum cantilever beam, several ways to hold it), the program and the numbers are my own; so are the mesh, data structures and function interfaces.

[Draft] 2026-11-17, E12 production agent. The program directly imports `../E11/elastic_e11.py` from the same course materials (material matrix, B, 6 × 6 small table, assembly, edge forces, stress, not a line changed), which in turn imports `../E06/chip_e06.py` (mesh, outer edges, `fix_nodes`); the quadrilateral shape functions and Gauss points of `../E05/quad_e05.py` are only used in part 3 and in the "switching to quadrilateral elements" column. So the `E05/`, `E06/`, `E11/` and `E12/` folders must sit side by side.

## 0. What this episode's program adds to E11

| | E11 (aluminum plate under uniform stretch) | This episode (cantilever beam) |
|---|---|---|
| Mesh | 40 × 20 mm, h = 5 mm | 100 × 10 mm, 1, 2, 4, 8, 16 squares across the height (the squares are square) |
| What is held | u_x of every left-edge node + u_y of the bottom-left corner | the whole left-end edge, both u_x and u_y (welded to the wall) |
| Edge force | 70 MPa per square millimeter to the right on the right edge | 35 N down in all on the right edge, spread evenly over that edge (a shear of 3.5 MPa per square millimeter) |
| Compared with | hand calculation (stress the same everywhere) | the beam theory formula (slender beam) |
| Newly written functions | — | `beam_theory`, `beam_mesh`, `clamp_left`, `tip_load`, `solve_beam`; `rigid_motions`, `leftover_motions` (ways to hold it); `quad_stiffness`, `assemble_quads` (quadrilateral elements, episode 5's shape functions + episode 11's D) |

Units: length mm, force N, stress MPa (= N/mm²); K in N/mm, f in N, u in mm; u transpose K u is in N·mm, equal to twice the energy stored by the deformation.

## 1. How to run

```bash
python3 cantilever_e12.py                   # the first five parts (about 1 second)
python3 cantilever_e12.py --part supports   # several ways to hold it (the bet in the video)
python3 cantilever_e12.py --part beam       # cantilever beam, the mesh refined level by level (the run in the video)
python3 cantilever_e12.py --part solidspy   # checked once more by SolidsPy (install SolidsPy first)
```

SolidsPy (MIT license, a 2D finite element program written by the authors of the EAFIT course) is **not distributed with the course materials**; install it yourself:

```bash
pip install solidspy==1.1.0.post1
```

It also brings in `easygui` and `meshio 3.0`; we only use its three modules for assembly, solving and getting displacements, not its graphical interface or mesh conversion. If it isn't installed, `--part solidspy` only prints the install command above.

The expected output is identical, character for character, to `experiments/E12/results/cantilever_e12.txt` (default), `cantilever_e12_beam.txt` (`--part beam`) and `solidspy_e12.txt` (`--part solidspy`) (checked on this machine with NumPy 2.3 / SciPy 1.16 and in the course container with NumPy 1.26 / SciPy 1.11; the SolidsPy run was in the course container).

### Part 1: virtual work (`--part spring`)

First, episode 11's rubber band (k = E A / L = 0.06 N/mm, pull 0.6 N): guess that it stretched by u, then let it move a small extra step of 0.1 mm. The work done by the outside force is 0.6 × 0.1 = 0.06 N·mm; the extra work inside the spring is k u × 0.1. Guess 8 mm: 0.048, not equal; guess 12 mm: 0.072, not equal; only 10 mm makes them equal. "Whatever the small extra step is, the work is equal on both sides": that is k u = F.

Then episode 11's aluminum plate (with the u already solved): pick any three sets of small moves (0 at the held unknowns); the outside forces times the moves, added up, equal the sum over triangles of "stress times the strain caused by that set of moves, times thickness and area"; both sides are the same (lines 13–15 of the results).

Why it is t × area × Bᵀ D B inside one triangle:

```text
strain caused by a move δu (6 numbers)        δε = B δu
the real stress                               σ  = D ε = D B u
work in the triangle (stress × strain × volume) t A (B δu)ᵀ (D B u) = δuᵀ (t A Bᵀ D B) u
work of the outside forces at the nodes       δuᵀ f
equal for every δu ⇒                          (t A Bᵀ D B) u = f
```

"The set of small moves picked at will" is called a **virtual displacement**, and this "work equal on both sides" is the **principle of virtual work**. In the weak form it plays the role of episode 2's test function (here a small 2D arrow, which must be 0 wherever it is held), and moving the derivative becomes "strain computed from displacement with B". Note: the spring step compares "the work that the spring's **current** pull k u does over this imagined small move", not the extra energy stored if the spring really moved 0.1 mm more (that would have an extra quadratic term ½ k × 0.1²); if the two works are unequal, the two forces are unequal, and the forces aren't in balance. One triangle's small table times displacement is only the internal force that **this triangle** gives its three nodes; after assembly, the internal forces from all the triangles around a node add up and balance the outside force applied at that node. B and D are the same everywhere in a linear triangle, so the integral is just times the area.

### Part 2: nothing held (`--part free`)

A beam of 20 × 2 squares (63 nodes, 80 triangles, 126 unknowns), with not a single node held. Shift the whole beam 0.01 mm right, 0.01 mm up, or turn it 0.001 rad about its center: K times each gives 0 in every row (< 1e-9 N), and u transpose K u is also 0: no force needed, no energy stored. Bend it (the end down 0.01 mm, bent as x² along the length): that takes 25.7 N, u transpose K u = 0.351 N·mm. The big table has 126 rows, but only 123 carry independent information; it is 3 short. These three motions that don't change the shape are called **rigid-body motions** (in 2D, two shifts and one turn). Now add the 35 N at the right end, still with nothing held: the outside forces add up to 35 N down with nothing holding it up, the forces don't balance, and there is **no solution at all**; when the outside forces balance by themselves, once you have one solution you can still add any shift or turn, and **the solution isn't unique** (episode 1's "no solution without the wall, not unique with the wall" is the same thing).

### Part 3: compared with episode 5's checkerboard (`--part quad`)

One square 10 × 10 mm quadrilateral element (the four-corner kind from episode 5, made of episode 11's aluminum):

| u transpose K u (N·mm) | 2 × 2 integration points | 1 point in the middle |
|---|---|---|
| shift right 0.01 mm | 0 | 0 |
| shift up 0.01 mm | 0 | 0 |
| turn 0.001 rad | 0 | 0 |
| checkerboard: the four corners move +0.01, −0.01, +0.01, −0.01 mm in x | 14 | 0 |
| uniform stretch along x by one thousandth | 7.86 | 7.86 |

Rigid-body motions are 0 however many integration points are used: they really don't change the shape, which is physics; the checkerboard move is 0 only when a single point can't see it, which comes from too few integration points (the same thing as the heat problem in episode 5). The difference is in what follows: rigid-body motions are removed by holding a few displacements; holding a few nodes doesn't fully remove the checkerboard (the whole-plate example of episode 5); that needs more integration points (or something extra in the program to keep it in check).

### Part 4: several ways to hold it (`--part supports`)

The same 20 × 2 beam, with a few unknowns held each time (node 1 is the bottom-left corner (0, 0), node 21 the bottom-right corner (100, 0), node 43 the top-left corner (0, 10)):

| Way to hold it | How many held | Result |
|---|---|---|
| (a) bottom-left x, y + bottom-right y | 3 | all three stopped, unique solution |
| (b) bottom-left x, y + top-left y | 3 | it can still turn about the bottom-left corner: when turning about it, the top-left corner moves left and right, so holding y doesn't stop it; the equations are one short |
| (c) bottom-left x, y + top-left x | 3 | all three stopped |
| (d) every left-edge node x + bottom-left y (episode 11) | 4 | all three stopped |
| (e) the whole left-end edge x, y (cantilever beam) | 6 | all three stopped |

What is held does two jobs: first, mathematically, it removes the three effortless motions; that takes at least three, and they must be held in the direction that "that motion would move them"; having enough of them doesn't mean they stop it; second, physically, it stands for how the part is really fixed: the cantilever is welded to the wall, the whole left-end edge doesn't move, and it is held by more than three, which is how the part really is. Episode 11 holds (d): the extra u_x = 0 don't conflict with the exact solution of uniform stretch, so they don't stop the plate from narrowing; if the left edge were also held in y, extra stress would appear along the left edge.

### Part 5: cantilever beam (`--part beam`, the run in the video)

Beam theory (a slender beam, cross-sections stay flat when bent, ignoring the little deformation from shear): the right end goes down

```text
4 P L³ / (E t H³) = 4 × 35 × 100³ / (70000 × 1 × 10³) = 2.000 mm
```

(L³: twice as long, 8 times the sag; H³: twice as tall, an eighth of the sag. Why these powers is covered in episode 14, on bars and beams.)

| Mesh (length × height, squares) | Nodes | Unknowns | Triangles: end sag | / beam theory | Quadrilaterals (2 × 2 points): end sag | / beam theory |
|---|---|---|---|---|---|---|
| 10 × 1 | 22 | 44 | 0.458 mm | 0.23 | 1.345 mm | 0.67 |
| 20 × 2 | 63 | 126 | 1.076 mm | 0.54 | 1.784 mm | 0.89 |
| 40 × 4 | 205 | 410 | 1.649 mm | 0.82 | 1.948 mm | 0.97 |
| 80 × 8 | 729 | 1458 | 1.906 mm | 0.95 | 1.995 mm | 1.00 |
| 160 × 16 | 2737 | 5474 | 1.984 mm | 0.99 | 2.007 mm | 1.00 |

"End sag" is the average downward move of the nodes on the right-end edge. The wall holds it up with 35 N in all.

### Part 6: handed to SolidsPy (`--part solidspy`)

The same 40 × 4 mesh, the same node forces, the same whole left-end edge held, handed to SolidsPy: it assembles and solves with its own element tables (its own code). The conclusions below are only for this version (1.1.0.post1), these two element types and this case. Triangles: end 1.649161 mm, the same on both sides; quadrilaterals: 1.947974 mm, the same on both sides; the displacements at all nodes differ by less than 1e-9 mm. SolidsPy's material is plane stress with thickness 1 (its documentation mentions that plane strain needs "equivalent material constants"), so this example uses a thickness of 1 mm, which matches exactly.

What this check covers: element tables, assembly, holding, and solving, taken together, give the same result as someone else's program computing the same model. It does **not** check the mesh or the node forces (both are what we hand to it), the stress post-processing, whether the model is right (plane stress or plane strain, whether the holding is how the part really is), or whether the mesh is fine enough: on the 40 × 4 triangle mesh both programs give 1.649 mm, and both are 18 % off beam theory.

## 2. Dependencies

Python 3, NumPy, SciPy (on this machine 3.13 / 2.3 / 1.16, in the course container 1.26 / 1.11; the output is identical, character for character); SolidsPy 1.1.0.post1 (only for part 6).

## 3. Conditions and exceptions

- **The conditions of beam theory**: slender (in this example the length is 10 times the height), small deformation, cross-sections stay flat when bent, ignoring the little deformation from shear. Including shear (with a shear correction factor of 5/6 for the cross-section), the end is about 2.016 mm, 0.8 % more (item 4 of `checks_e12.txt`); so the finest quadrilateral mesh being a little above 2.000 (2.007) doesn't contradict beam theory, but 2.007 still contains mesh error too, so "being above 2.000" can't prove who is right. A 2D elasticity model refined to the limit need not equal beam theory's 2.000 exactly; so we only say "close to beam theory". The shorter the beam, the bigger the shear part (exercise).
- **Fixing at the wall**: the whole left-end edge is held in both u_x and u_y. Real welds and clamps are never this "rigid"; beam theory doesn't care what happens in the few millimeters next to the wall either. This barely affects the end sag but strongly affects the stress near the wall: in the triangle closest to the wall's corner, the stress kept rising through these refinements with no sign of stopping (item 6 of `checks_e12.txt`: 180 at 40 × 4, 214 at 80 × 8, 240 at 160 × 16, 271 MPa at 320 × 32). The 210 MPa that beam theory gives at the root is the **nominal** bending stress at the outermost layer, not a value this corner should converge to. How to read numbers like this is covered in episode 13.
- **The force at the end**: spread evenly over the right-end edge (half to each end, as in episode 11). Sharing it another way (for example, all on one node) changes the stress near the end but hardly changes the end sag (far from the right end it is the same, "Saint-Venant's principle").
- **Linear triangles come out too stiff** (this example, these meshes): a triangle gives only one strain, the same everywhere inside it, while in a bending beam the strain goes from tension to compression along the height as a sloped line; with only a few triangles across the height, it can only be pieced together as coarse steps, which also brings in extra deformation (shear), so the result is too stiff. A finer mesh helps; quadrilaterals (2 × 2 points) do much better on the same mesh; in engineering, quadratic elements are common (six-node triangles, which SolidsPy also has). Textbooks call this "too stiff" behavior locking (shear locking); this course only touches on it. Turning the diagonals the other way is just a mirror image, with the same result (item 5 of `checks_e12.txt`).
- **Rigid-body motions are "small angle"**: in linear theory, a turn is written as (−θ y, θ x), which is a turn only when the angle is small; large turns need nonlinear strain (not covered in this course).
- **"Three kinds" only in 2D, for a part that is all one connected piece**: in 3D there are three shifts and three turns, six in all; several unconnected pieces each have their own, and mechanisms with hinges have even more.
- **Holding a few more displacements**: fine only when it matches how the part is really fixed; otherwise it also holds back real deformation (episode 11: hold the left edge in y too, and extra stress appears along the left edge).
- **Quadrilaterals with only one point**: one element has 5 effortless moves (3 rigid-body motions + 2 checkerboard ones, one each in x and y); the whole 20 × 2 beam has 6 (items 1 and 2 of `checks_e12.txt`, found by counting eigenvalues; the episode itself doesn't cover eigenvalues). Holding only the minimum few displacements doesn't remove the checkerboard, and even with some edge nodes fixed it can remain inside; the real cure is enough integration points. Some programs deliberately use only one point (it saves time and isn't as stiff in bending) and add an extra term to keep the checkerboard in check; this course doesn't go into it.
- **The numbers**: aluminum's E = 70000 MPa, ν = 0.33 are picked for the demo (as in episode 11); 35 N is a teaching load picked so that beam theory gives exactly 2.000 mm, not a safe load; this course only uses it to look at displacement, not at safety.

## 4. How it matches SolidsPy (details of part 6)

We hand SolidsPy these things: the node table (number, x, y), whether each node is held in x and in y (−1 for held), the element table (number, element type 3 = three-node triangle / 1 = four-node quadrilateral, material number, node numbers), the material (E, ν), and the force at each loaded node (computed with episode 11's `edge_load`, the same set of numbers). Then we call SolidsPy's `assemutil.DME`, `assemutil.assembler`, `assemutil.loadasem`, `solutil.static_sol`, `postprocesor.complete_disp`, get back the displacement of each node and compare with ours. Nodes and elements are numbered from 0 (SolidsPy's convention).

## 5. Try it yourself

`python3 cantilever_e12.py --part beam --L 50`: a beam half as long (length 5 times the height). Guess first: what does beam theory's end sag become? Is the finest mesh still below beam theory?

<details><summary>Check your answer</summary>Beam theory 0.250 mm (L³: half as long, an eighth). The finest mesh (80 × 16) gives 0.253 for triangles and 0.256 mm for quadrilaterals, both about 1–2 % **above** beam theory: the beam is shorter, so the shear part of the deformation is bigger (beam theory with shear gives 0.258 mm, 3.2 % more, item 4 of `checks_e12.txt`), and beam theory without shear comes out low instead. On the coarsest mesh the triangles are still only a quarter of beam theory (0.25).</details>
