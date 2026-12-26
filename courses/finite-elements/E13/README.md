> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E13/).

# E13 course materials: how to read a stress plot: which numbers you can trust and which you can't (stress concentration, singularities)

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). The examples in this episode (episode 12's cantilever beam, an aluminum plate with a round / square / rounded square hole), the program and the numbers are my own; so are the mesh, data structures and function interfaces.

[Draft] 2026-11-17, E13 production agent. The program directly imports `../E12/cantilever_e12.py` from the same course materials (cantilever beam), which in turn imports `../E11/elastic_e11.py` (material matrix, small table, assembly, edge forces, stress of each triangle), `../E06/chip_e06.py` (outer edges, `fix_nodes`) and `../E05/quad_e05.py`, none with a line changed; so the `E05/`, `E06/`, `E11/`, `E12/` and `E13/` folders must sit side by side.

## 0. What this episode's program adds to E11 and E12

| | Episodes 11 and 12 | This episode |
|---|---|---|
| Mesh | squares cut into triangles along the diagonal (episode 6's `make_mesh`) | plate with a hole: `hole_mesh`, cells dense at the hole edge, sparse far from the hole; three kinds: round hole, square hole, rounded square hole |
| Stress | `element_stress`: one number per triangle | the same function; plus `nodal_average` (nodal averaging), `edge_jumps` (how much neighboring triangles differ), `spread_at` (the triangles around one node) |
| Holding | episode 11: every left-edge node held left-right, the bottom-left corner held up-down | plate with a hole as in episode 11; cantilever beam as in episode 12 |
| What we look at | displacement | stress: where the numbers settle as the mesh is refined, and where they keep rising |

Units: length mm, force N, stress MPa (= N/mm²). "Refining the mesh one level": the cell counts in both directions each double, there are 4 times as many triangles, and a typical cell's side roughly halves (cells are squeezed tighter at the square hole's corners, so the shortest side doesn't necessarily halve exactly; see h in the table); "level" in the tables is how many cells per 1/8 turn of the hole edge.

## 1. How to run

```bash
python3 stress_e13.py                  # cantilever beam + round / square hole (about 20-40 seconds, depending on the machine)
python3 stress_e13.py --part holes     # round hole vs square hole: the run in the video (about 15-30 seconds, depending on the machine)
python3 stress_e13.py --part fillet    # rounding the square hole's corners: radius 2, 1, 0.5 mm and the sharp corner (about 4 minutes)
python3 stress_e13.py --part kirsch    # self-check: exact "infinite plate" stress on the outer edges, the peak should be exactly 3 times
python3 stress_e13.py --part point     # self-check: a concentrated force on one node
```

The expected output is identical, character for character, to `experiments/E13/results/stress_e13.txt` (default), `stress_e13_holes.txt`, `stress_e13_fillet.txt`, `stress_e13_kirsch.txt` and `stress_e13_point.txt` (checked on this machine with NumPy 2.3 / SciPy 1.16 and in the course container with NumPy 1.26 / SciPy 1.11).

### Part 1: two places on the cantilever beam (`--part beam`)

Episode 12's aluminum cantilever beam (100 × 10 × 1 mm, the left end welded to the wall, 35 N down at the right end). Beam theory says the bending stress on the top face is 6 P (L − x) / (t H²): 210 MPa at the root, 105 MPa at the middle of the beam (50 mm from the wall).

| Mesh | Root corner: largest triangle | Top face at the middle: nodal average | Triangles around that node |
|---|---|---|---|
| 10 × 1 | 50.0 | 7.9 | −28.8 to 28.8 |
| 20 × 2 | 117.4 | 38.4 | −3.4 to 62.3 |
| 40 × 4 | 179.7 | 73.0 | 41.7 to 90.8 (three: 41.7, 90.8, 86.4) |
| 80 × 8 | 214.3 | 92.0 | 74.2 to 102.2 |
| 160 × 16 | 239.9 | 99.7 | 90.5 to 105.0 |
| 320 × 32 | 271.4 | 102.7 | 98.0 to 105.3 |

(MPa.) The number at the middle of the beam moves toward beam theory's 105 (extrapolated from the last three levels, about 104.6, item 5 of `checks_e13.txt`); the number at the root corner keeps rising. How much the triangles around one node differ (how much it "jumps") roughly halves with each level: 49.1, 28.0, 14.5, 7.3.

### Part 2: round hole vs square hole (`--part holes`, the run in the video)

An aluminum plate 100 × 100 × 1 mm, the right edge pulled to the right at 10 MPa per square millimeter, the left edge held as in episode 11. A hole in the middle: a round hole 10 mm across, or a square hole 10 × 10 mm (sides parallel to the pull, four sharp corners).

| Level | Triangles | Unknowns | Round hole: shortest side at hole edge | Round hole: largest σ_xx | Square hole: shortest side at hole edge | Square hole: largest σ_xx | vs previous level |
|---|---|---|---|---|---|---|---|
| 2 | 128 | 160 | 1.951 mm | 23.5 | 1.114 mm | 27.0 | |
| 4 | 512 | 576 | 0.980 | 28.3 | 0.388 | 35.2 | × 1.31 |
| 8 | 2048 | 2176 | 0.491 | 30.0 | 0.164 | 48.0 | × 1.36 |
| 16 | 8192 | 8448 | 0.245 | 30.4 | 0.076 | 64.2 | × 1.34 |
| 32 | 32768 | 33280 | 0.123 | 30.6 | 0.036 | 85.5 | × 1.33 |
| 64 | 131072 | 132096 | 0.061 | 30.6 | 0.018 | 113.7 | × 1.33 |

- Round hole: the peak is directly above and below the hole (the two points perpendicular to the pull), and it settles at 30.6 MPa (the last two levels agree to one decimal place), 3.06 times the 10 MPa far away. For an infinite plate, linear elasticity, uniform material, a free round hole, and uniform one-way pull far away, the classical analytical solution (Kirsch, 1898) is exactly 3 times; this finite square plate with these supports gives 3.06 (part 4's self-check replaces the boundary with the exact infinite-plate stress, and the peak is then 3.005 times). In the mesh, the round hole edge is pieced together from many short straight lines, so on coarse meshes the changes in the peak also include this geometric error.
- Square hole: the peak is at the four corners, multiplied by about 1.33 with each level, and it kept rising through these six levels. The table can only show that "it didn't stop in these six levels"; "that point is infinite in theory" comes from elasticity theory (section 4).
- The largest value after nodal averaging (the step many programs do before drawing a smooth contour plot): round hole 23.5, 28.3, 30.0, 30.4, 30.5, 30.5; square hole 22.5, 25.9, 35.3, 46.8, 61.5, 80.9. Averaging made the numbers a bit smaller, but "one settles, one rises" didn't change at all.
- The largest difference in σ_xx between two neighboring triangles: round hole 11.1, 10.5, 7.4, 4.2, 2.2, 1.1 (halving each level); square hole 10.5, 18.0, 24.8, 32.5, 43.4, 58.2 (growing).
- The wall holds 1000 N in all (= 10 MPa × 100 mm × 1 mm); the smallest angle among all the triangles is 12.3 degrees.

This course names the two cases: **stress concentration**: stress gathers at the edge of the hole and is several times larger than far away, but it is a definite, finite number, which a fine enough mesh can compute accurately; **singularity**: there is stress concentration at a sharp corner too, but at that point the linear elastic model has no finite value independent of the mesh; the computed number mainly reflects how close the mesh takes you to the corner, and can't be taken directly as the part's peak stress. The red spot is still a warning: go back and check the real fillet, loads and material.

### Part 3: rounding the square hole's corners (`--part fillet`)

The same square hole, with its four corners rounded to radius rc, and the mesh denser at the corners (levels 8 to 128):

| Fillet radius | Level 8 | 16 | 32 | 64 | 128 |
|---|---|---|---|---|---|
| 2 mm | 27.1 | 30.5 | 31.2 | 31.3 | 31.3 |
| 1 mm | 32.2 | 35.3 | 36.6 | 37.0 | 37.0 |
| 0.5 mm | 37.0 | 41.3 | 44.1 | 44.8 | 44.9 |
| sharp corner (0) | 48.0 | 64.2 | 85.5 | 113.7 | 151.6 |

(Largest σ_xx, MPa; in this part the square hole mesh is the same as part 2's mesh at the same level.) With a fillet, it settles; the smaller the fillet, the higher it settles; with a radius of zero, there is nowhere to settle. A sharp corner can be seen as the limit "fillet radius taken to zero": a finite fillet gives the problem a length, and at radius zero the linear elastic model has no such length.

## 2. Dependencies

Python 3, NumPy, SciPy (on this machine 3.13 / 2.3 / 1.16, in the course container 1.26 / 1.11; the output is identical, character for character). SolidsPy is not used; `experiments/E13/` separately checked one thing in a container with SolidsPy 1.1.0.post1 installed (the "nodal averaging" item of section 4).

## 3. How the mesh is made (`hole_mesh`)

Only 1/8 of the plate is computed (from the hole center to the right edge, 0 to 45 degrees), then flipped over the 45-degree line, the x axis and the y axis to piece together the whole plate, so the mesh is symmetric top-bottom, left-right and across the diagonals. In the 1/8 piece, a straight "spoke" joins a point on the hole edge to a point on the outer edge; the hole edge is split into n cells and each spoke into 2n cells, fine near the hole edge and coarser outward (the first ring of cells at the hole edge is close to square); each small quadrilateral is cut along its shorter diagonal into two triangles. For the square hole and the rounded square hole, the cells at the hole edge are squeezed a bit more toward the corner. When n doubles, the cell counts in both directions double and all the old nodes are still there (item 2 of `checks_e13.txt`); a new triangle is not necessarily exactly a quarter of an old one (the diagonal is picked again as the shorter one of the new cell). This is a small tool written for this course; no other meshing program is used.

## 4. Conditions and exceptions

- **"One number per triangle" holds only for linear triangles**: the displacement in a triangle is a flat slope, with the same slope everywhere, so strain and stress are the same everywhere too. In quadrilaterals and quadratic triangles the stress varies inside an element, and it still jumps between neighboring elements, just by less.
- **Nodal averaging adds no new information from the solve**: it only rearranges the element values that are already there. This course uses the simplest "add up and divide by how many". SolidsPy's documentation says "first extrapolate from the integration points to the nodes, then average by the number of elements sharing that node"; but its version 1.1.0.post1 has only one integration point for three-node triangles, and its source adds each triangle's stress only to that triangle's first node while still counting all three nodes, so the node values it gives differ from the simple average (`experiments/E13/results/solidspy_e13.txt`: computing it ourselves the same way matches it digit for digit). Keep this in mind when drawing stress contour plots of three-node triangles with SolidsPy; other programs may weight by area, or fit a surface over a small patch of elements and take node values from it (the Zienkiewicz–Zhu "recovery"). Inside a regular mesh where the stress is smooth, the errors of neighboring elements partly cancel, and the average often comes closer to the true value (on some meshes there is even "superconvergence"), but that isn't guaranteed; nodes on an edge have elements on one side only, and a simple average doesn't get this benefit; at a singularity no averaging removes the divergence.
- **The round hole's 3 times**: the exact result for an infinite plate, uniform pull far away, linear elasticity and small deformation, independent of the hole's size and the material; a plate of finite width comes out a bit higher (an empirical formula gives about 3.03 when the width is 10 times the hole diameter, item 4 of `checks_e13.txt`; our square plate has its top and bottom edges only 45 mm from the hole and rollers on the left, and gets 3.06). The episode itself only says "in this example".
- **Why a sharp corner is infinite**: in linear elasticity theory, at a re-entrant corner where the material opens through 270 degrees and neither wall of the hole carries outside forces, the stress near the corner varies as r^(λ−1), λ ≈ 0.5445 (Williams 1952), where r is the distance to the corner point; as r goes to zero, the stress goes to infinity. So each time the mesh halves, the stress in the triangle at the corner is multiplied by about 2^0.4555 ≈ 1.37 (this is the asymptotic theory, assuming the load really excites this kind of deformation; measured around 1.33, item 1 of `checks_e13.txt`). This is a property of the linear elastic model: most machined inside corners have a little fillet (cracks and the like can't be treated as small fillets); at a certain stress the material yields and the linear elastic infinity no longer holds, but that doesn't mean the spot isn't dangerous; how to judge fatigue and yielding is not covered in this course.
- **Other singularities**: a concentrated force on a single node (`--part point`: an ideal point force; each time the mesh halves, the stress next to it is multiplied by 2; the same 200 N spread over the whole edge gives 10 MPa everywhere; a real force always acts over some area); holding only one point; a fully welded edge suddenly changing to a free edge at a point (the corner at the root in episode 12: not a re-entrant corner, a different source, rising more slowly than a sharp corner); the corner where an interface between two materials meets the outer edge.
- **Away from a singularity**: refine there and check whether the number at the same location (or along the same path) converges; in these examples it does (the top face at the middle of the beam moves toward 105 MPa). There is no general "this far away is enough", and a small patch near the singularity converges slowly.
- **Settling only means the discretization step has passed**: when the number at the same location settles over two or three successive refinements, the discretization error is probably under control; it doesn't prove that the geometry, loads, holding or material model are right.
- **A posteriori error estimates, adaptive refinement**: where the material is the same and the stress is smooth, neighboring elements jumping a lot suggests the mesh there may not be fine enough yet. Some programs use clues like this to estimate the error and refine only there; this is called a posteriori error estimation and adaptive refinement. Residual-type estimates use the jumps in traction between elements and the imbalance inside elements; the Zienkiewicz–Zhu kind compares "the recovered smooth stress" with the element stress; neither is the same as just taking the largest jump in σ_xx. This course only points in that direction and doesn't implement it.
- **The numbers**: aluminum's E = 70000 MPa, ν = 0.33 are picked for the demo (as in episodes 11 and 12); the 10 MPa pull is only to make the ratios easy to read, not about safety. In a linear elastic model stress is proportional to the pull: double the pull, and every number doubles.

## 5. Try it yourself

`python3 stress_e13.py --part fillet --rc 0.25`: halve the fillet radius again, to 0.25 mm. Guess first: will the peak settle? If so, at about what value?

<details><summary>Check your answer</summary>It settles, but needs a finer mesh to do so: 41.8, 49.1, 53.4, 55.1, 55.6 MPa (levels 8 to 128); the last level still rises by half a megapascal, so it settles around 56 MPa, about 5.6 times the value far away. Radii 2, 1, 0.5, 0.25 mm settle at 31.3, 37.0, 44.9, about 56: each halving of the radius raises the peak by around a fifth, and the smaller it gets, the closer the ratio comes to the sharp corner's 1.37 (item 1 of `checks_e13.txt`). The last line of the same file is the sharp corner, already at 151.6 by level 128 and still rising.</details>
