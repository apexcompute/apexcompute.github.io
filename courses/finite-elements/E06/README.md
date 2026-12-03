> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E06/).

# E06 materials: a heated chip, and what the program actually stores

Finite Elements from Scratch (I used two open courses, from EAFIT and Imperial College London, as references; not affiliated with the authors of those courses, see `../NOTICE.md`). I wrote the script myself; it contains no notebooks, code, data or assignments from those two courses; the mesh, data structures and function interfaces are my own.

```text
          fin tips: fixed temperature 35 °C
   ||        ||        ||        ||        ||        ||      6 fins (aluminum), each 2 mm thick, 20 mm high, 10 mm apart
   ||        ||        ||        ||        ||        ||
  ==================================================        base (aluminum), 52 mm x 4 mm
                    [     chip     ]                         chip (silicon), 16 mm x 2 mm, heats evenly, 65 W
```

A 2D cross-section; the thickness perpendicular to the picture is t = 20 mm (the chip counts as 16 mm x 20 mm). Apart from the fin tips, all outer edges are insulated (no heat in or out).

| Parameter | Default | Source |
|---|---|---|
| Thermal conductivity of silicon `K_CHIP` | 150 W/(m·K) | silicon at room temperature is about 148 W/(m·K), a common handbook value [to be checked: find a primary source] |
| Thermal conductivity of aluminum alloy `K_SINK` | 200 W/(m·K) | a class of aluminum alloys often used for extruded heat sinks is about 200 W/(m·K) [to be checked: grade and temper can change it by about 10%] |
| Chip power `POWER` | 65 W | illustrative: a common power class of desktop processors [to be checked] |
| Fin tip temperature `T_TIP` | 35 °C | illustrative: the air temperature inside a computer case |
| Geometry, thickness `DEPTH` | see the picture above | illustrative. Real silicon dies are mostly 0.3–0.8 mm thick; 2 mm here so it shows in the picture |
| Mesh size `H_MESH` | 0.5 mm | refined one level to 0.25 mm for comparison |

All of them are at the top of the script, with units in the comments.

## 1. How to run

```bash
python3 chip_e06.py --no-refine      # this is the command run in the video: one pass on a 0.5 mm mesh
python3 chip_e06.py                  # then refine to 0.25 mm and compare
python3 chip_e06.py --part tiny      # a small example with two squares: the big table grows one element at a time
python3 chip_e06.py --part bad       # bad elements
```

It finishes in about a second. The program has the same five steps as episode 3: make the mesh (`make_mesh`), one element's small table and its share of the heat (`element_table`, `element_heat`), add the elements one at a time into the big table (`assemble`), move the fixed-temperature nodes to the right side and cross them out (`fix_nodes`), solve (`solve`).

What `--no-refine` prints (line numbers refer to `experiments/E06/results/chip_e06_norefine.txt`):

1. Unit check (line 1), geometry and materials (lines 2–3);
2. Number of nodes and elements (line 6: 2277 nodes, 3840 triangles, 256 in the chip and 3584 aluminum);
3. The first three rows of the node table and the element table (lines 7–14). One row of the element table is "local 1, 2, 3 → global node numbers", plus this element's own material and k; line 15 is the first aluminum element;
4. The big table K (lines 16–20): 2277 x 2277, 5184729 cells in all, 14509 stored (0.28%), at most 7 per row; the sparse matrix takes about 0.18 MB, the full table would take 41.5 MB;
5. The chip's volume heat source and the total of f (line 21), the fixed-temperature nodes (line 22);
6. Self-checks (lines 24–30, all should be `PASS`);
7. The highest temperature and which node it is at (line 31: 76.108 °C, at the middle of the chip's bottom face);
8. "Far-reaching links" (lines 34–35): the row of the big table for the chip's bottom-left node stores only 4 cells; yet make 1 W more there, and every one of the 2247 nodes without a fixed temperature gets a little hotter (steady temperature rise, at least 0.0064 K). The big table only records how much heat directly neighboring nodes exchange; the equations of all nodes are solved together, and these neighbor links chain into one whole web, so extra heat in one place changes the solution everywhere.

What each self-check looks at:

- **Every triangle has positive area; the smallest angle**: only when the nodes go counterclockwise is the area positive; a negative area means an element is "flipped", and its whole small table changes sign (`--part bad`). The smallest angle in this mesh is 45°, so there are no too-flat elements.
- **K is symmetric, every row adds up to 0**: every row adding up to 0 means that when the whole part has one temperature no heat is needed ("heat only cares about temperature differences").
- **The heat sources add up to the chip power**: each entry of f is the heat sent into that node (W), and they should add up to exactly 65 W. This checks the unit conversion from power to volume heat source and back through area times thickness.
- **Heat taken out at the fin tips = 65 W**: bring back the crossed-out rows, and `f − K T` is the heat that has to be taken out at those nodes (the fin tips carry the heat away). As long as every row adds up to 0 and the equations are solved accurately this holds, so it checks assembly and solving, not whether the result is accurate.
- **Nowhere is cooler than the fin tips**: where heat is only made and never absorbed, the lowest temperature should be where the temperature is fixed.
- **Fin root, by hand**: with the fin sides insulated and the tip temperature fixed, a fin's "temperature averaged across its width" is exactly a straight line in height, so a fin's average temperature rise at the root = the heat it carries x height / (k x width x thickness). The heat carried by the 6 fins adds up to 65 W, so the mean of the 6 average root rises = P·H_fin / (N·k·w·t) = 65 x 0.02 / (6 x 200 x 0.002 x 0.02) = 27.083 K. The program's value differs from it at the 1e-13 level (on this structured mesh, the discrete solution satisfies this straight-line relation too). The two middle fins are about 34.7 K and the two outermost about 20.7 K: the chip is in the middle, so the middle fins carry more heat.

The default (one level finer) also prints the 0.25 mm pass (line numbers refer to `chip_e06.txt`): 8393 nodes, 55897 cells stored (0.08%); the full table would take 563.5 MB, the sparse matrix about 0.70 MB; the highest temperature changes from 76.108 °C to 76.207 °C, 0.1 K apart, about 0.24% of the temperature rise (41 K).

Other options: `--h H` changes the mesh size (mm; all geometry sizes must be whole multiples of it); `--k-chip K` changes the chip's thermal conductivity; `--power P` changes the chip power; `--save-npz FILE` saves the nodes, elements and temperatures of the 0.5 mm mesh (the course repository uses it to draw the temperature picture).

### `--part tiny`

Two 1 mm squares, the left one chip (k t = 150 x 0.02 = 3 W/K), the right one aluminum (k t = 4 W/K): 6 nodes, 4 triangles. It first prints the node table and the element table, then the slopes of the three shape functions of element 1 (per millimeter: N1 (−1, 0), N2 (1, −1), N3 (0, 1)) and its area 0.5 mm², and then after adding each element prints its 3x3 small table and the big table (`.` is a cell nothing has been added to yet). At the end: every row adds up to 0; 24 of the 36 cells are stored, and the other 12 are always 0 (those two nodes are not in the same element).

### `--part bad`

- A normal right triangle (counterclockwise) and its small table;
- The same triangle with its corners written clockwise: the area becomes negative, the numbers between the same pairs of corners all change sign (the order of rows and columns follows the order of the corners), and the diagonal is negative;
- A flat, obtuse triangle (0, 0), (1, 0), (0.5, 0.05) mm: angles 5.7°, 5.7°, 168.6°; the largest number in the small table is 40 W/K (4 for the normal one), and the cell between corners 1 and 2 is positive, +9.9;
- The quadrilateral from episode 5, and the same with corners 3 and 4 swapped: the growth factor (the determinant of the Jacobian matrix) at the four corners goes from 8, 16, 18, 10 to 16, 8, −18, −10, some positive and some negative.

## 2. Dependencies

- The output above comes from Python 3.13.2, NumPy 2.3.1 and SciPy 1.16.0 (2026-11-16). It uses `coo_matrix` from `scipy.sparse` and `scipy.sparse.linalg.spsolve`; in the course container (Ubuntu 24.04, Python 3.12.3, NumPy 1.26.4, SciPy 1.11.4) the output of all four commands is the same word for word.
- The script itself draws no pictures. The plotting scripts in the course repository also need matplotlib.

## 3. Assumptions and exceptions

In the video a result carries only its main assumption; the rest are here.

- **Fixing the fin tips at 35 °C is a simplification in E06**: a real heat sink gives its heat to the air over its whole surface (convection), and the tips are not at the air temperature. Here only one method, fixed temperature, is used, simplifying "where the heat finally goes" to "the fin tips are a cold end at a fixed temperature", with all other edges insulated. The chip temperature computed this way is not a design number; it only shows the structure of the program and what the temperature field looks like. Episode 7 replaces it with convection over the fin surfaces, and adds the contact resistance between the chip and the base (here the two are in perfect contact).
- **The 2D model and the thickness**: 2D computes one cross-section, which amounts to assuming the part has thickness t perpendicular to the picture, the same everywhere. The chip's power first becomes a volume heat source q = P / (chip width x chip height x t) = 65 / (0.016 x 0.002 x 0.02) ≈ 1.0156 x 10⁸ W/m³; the heat made in one triangle element = q x area x t (W), a third to each corner. The small table is multiplied by t too, so K is in W/K. The temperature does not depend on t: t appears in both K and f and cancels (as long as the chip's total power is converted with the same t). Real chips and heat sinks are 3D; 2D results only show trends.
- **"Whether a cell has a number depends only on whether the two nodes share an element"**: for two nodes not in the same element, no element ever adds anything to that cell, so it is always 0 and the program doesn't store it. For nodes in the same element the program stores the cell, but its value isn't necessarily nonzero: this mesh is all right triangles, and for the two nodes at the ends of each small square's diagonal, both triangles give 0 (the planes of the two shape functions tilt one along x and one along y, perpendicular to each other, so the dot product of their slopes is 0). Of the 14509 cells stored on the 0.5 mm mesh, 3840 are like this, and 10669 (0.21%) are truly nonzero. When the triangles are not right triangles, these cells are not 0. Which cells are stored is set by the mesh connectivity, not by whether the value happens to be 0.
- **"At most 7 cells per row"**: an interior node is surrounded by 6 triangles and neighbors 6 nodes (1 cell for itself + 6). Nodes on edges and corners have fewer neighbors: 3–6 cells.
- **The cells with numbers crowd near the diagonal**: nodes are numbered "row by row", so nodes neighboring up and down differ by about one row's node count, and the farthest cell is 106 columns from the diagonal (0.5 mm mesh; the base row has 105 nodes). With another numbering, the sparse matrix stores the same number of cells in different positions; this matters later when solving (episode 9).
- **How fixed temperatures are handled**: as in episode 3, the known-temperature columns times the temperature move to the right side, then those nodes' rows and columns are crossed out ("elimination"). The remaining matrix is still symmetric. There are other ways (penalty, Lagrange multipliers); episode 7 and its extra script come back to them.
- **The thermal conductivity is constant**: silicon's thermal conductivity drops quite a lot as it gets hotter; here it is taken as constant. Taking that into account makes the equation nonlinear (optional episode S1).
- **The highest temperature is at the middle of the chip's bottom face**: holds in this example, because the chip's bottom face is insulated, the chip is in the middle and the fins on the two sides are symmetric. The mesh diagonals are all cut in one direction, so left and right are not strictly symmetric, and corresponding numbers on the left and right differ slightly in the second decimal place (for example fin root rises of 34.70 and 34.71).
- **Why triangles, and why cut so neatly**: for straight-edged linear triangles, the shape functions are flat tilted planes with the same slope everywhere in the element, so the small table's integral is just "times the area", with no integration points to choose (the problem of episode 5 doesn't arise here). The mesh is cut from graph paper only to keep the program short and the numbering easy to explain; meshes of real parts come from meshing software, with triangles of uneven size and direction.
- **Bad elements**: a triangle with negative area (corners in the wrong order) has its whole small table change sign; a quadrilateral whose growth factor is positive in some places and negative in others has "folded over"; both must be caught before computing. In a triangle with an angle over 90°, the cell between the two ends of the edge opposite that angle is positive (the +9.9 of `--part bad`; this triangle is both flat and very obtuse, so the number is also ten times larger): looking at this one element alone, when the neighbor gets hotter, this node has to send in more heat instead. Valid obtuse elements do this too, so unlike a negative area it is not necessarily wrong; in a whole mesh, this cell of an edge is the sum from the two triangles on either side of it; when the two angles facing the edge add up to more than 180°, the sum is positive too, and the solved temperature can show ups and downs it shouldn't have (in the literature, the discrete maximum principle, for example Ciarlet & Raviart 1973 [to be checked: not separately verified in this course]). Too-flat elements also make the system harder to solve accurately (episode 9).
- **The mesh is refined only one level**: this only shows that 0.5 mm is already enough for this picture. How the error shrinks with the mesh is the subject of episode 8.

## 4. Change it and play

Replace the chip with a very poor conductor, k = 1 W/(m·K) (illustrative: over a hundred times worse than silicon):

```bash
python3 chip_e06.py --k-chip 1 --no-refine
```

Think about two things before you run it:

1. How much will the highest temperature rise? A few degrees, or a lot?
2. Will the average temperature rise at the fin roots change?

<details><summary>Check your answer</summary>

```text
  fin root rises, left to right [K]: 20.58 25.68 34.99 34.99 25.68 20.58
max temperature 279.563 °C at node 1 (x = 18 mm, y = 0 mm, chip)
```

The highest temperature goes from about 76 °C to about 280 °C. On the 0.5 mm mesh the hottest node moved to the chip's bottom-left corner (line 31); the left and right corners should be about equally hot, and this comes from the chip being a very poor conductor while the mesh diagonals are all cut one way, so the chip corners are not cut finely enough. Refine one level (`--k-chip 1 --h 0.25 --no-refine`), and the hottest point goes back to the middle of the chip's bottom face (278.945 °C). The heat first has to cross the 2 mm thick, poorly conducting chip before it reaches the base, and that layer alone takes a temperature difference of about q·H²/(2k) ≈ 200 K. The average temperature rise at the fin roots does not change (still 27.083 K): the 65 W all has to leave through the 6 fins in the end, and the temperature difference the fins need depends only on the fins themselves, not on what the chip is made of. All the program changes is the k carried by each of the 256 chip elements; the mesh, the element table and which cells the sparse matrix stores all stay the same.

</details>
