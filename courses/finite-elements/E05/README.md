> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E05/).

# E05 materials: a slanted element, how to integrate over it, and what happens with too few integration points

Finite Elements from Scratch (I used two open courses, from EAFIT and Imperial College London, as references; not affiliated with the authors of those courses, see `../NOTICE.md`). I wrote the script myself; it contains no notebooks, code, data or assignments from those two courses; the data structures and function interfaces are my own.

```text
                         3 (5,4)
                    .´   |
        4 (0,2) .´       |        one quadrilateral element of an aluminum plate, four corners (mm, counterclockwise)
          |              |        edge 1-2 horizontal, edge 4-1 vertical, edges 2-3 and 3-4 slanted; no two edges parallel
          1 (0,0) ----- 2 (4,0)
```

Aluminium plate: thermal conductivity k = 200 W/(m·K), thickness t = 5 mm, so k t = 1 W/K; 2D steady heat conduction, no heat made inside the element. The second half solves a whole trapezoidal aluminum plate (bottom edge 24 mm, top edge 16 mm, height 24 mm, 6×6 quadrilateral elements): the bottom edge sits on a cold plate at 20 °C, a small part at the middle of the top edge puts in 2 W, and the other edges are insulated.

| Parameter | Default | Command line |
|---|---|---|
| The element's four corners | (0,0), (4,0), (5,4), (0,2) mm | change `CORNERS_MM` at the top of the script |
| Thermal conductivity | 200 W/(m·K) | `--k` |
| Plate thickness | 5 mm | `--thick` |
| Elements per direction for the whole plate | 6 | `--plate-n` |
| How the heat comes in | one node at the middle of the top edge | `--spread`: evenly along the stretch of the top edge over the two middle elements |
| Print only one part | everything | `--part element`, `--part plate` |
| Exercise: the single integration point elsewhere | not used | `--one-point 0.25,0.25` |

## 1. How to run

```bash
python3 quad_e05.py
```

It finishes in under a second. `--part area` stops after the area (that is the first command run in the video). The script first does a unit check, then prints one element in five steps:

1. **Area by hand**: cut along diagonal 1-3 into two triangles, 8 + 5 = 13 mm²;
2. **Reference element**: a square of side 1; four shape functions N1 = (1−ξ)(1−η), N2 = ξ(1−η), N3 = ξη, N4 = (1−ξ)η carry it onto the slanted element (the middle (0.5, 0.5) → (2.25, 1.5) mm);
3. **Jacobian matrix**: one small step across and one up on the square, how far on the element; its determinant = the area growth factor: 8, 16, 18, 10 at the four corners, 13 at the middle;
4. **Gauss quadrature**: on a line, 1 point (0.5) and 2 points (0.2113, 0.7887, half each) first try ξ, ξ², ξ³, ξ⁴; on the square, 2×2 points give the area, 13 mm² with both 1 point and 2×2; then the element's 4×4 small table;
4b. **Slope conversion**: at the middle, with a ramp temperature, it rises 4.5 and 0.5 degrees per 1 step on the square, which the Jacobian matrix turns into 1 degree per millimeter on the element, unchanged along y (output lines 76–77);
5. **Too few integration points**: the ramp temperature (rising 1 degree per millimeter) gives the same with one point as with 2×2; the "checkerboard" temperature (1, −1, 1, −1 at the four corners) with only the one point at the middle gives K T all four 0, T·(K T) = 0; 2×2 gives 3.219 W·K.

Then it solves the whole plate: 1 point gives an up-and-down checkerboard, 2×2 is smooth. The last lines of the output should be:

```text
2x2 vs 3x3 points: largest difference in T = 9.3e-05 K
1 point vs 2x2 points: largest difference in T = 2.05 K
  heat out through the bottom with 1 point (center): 2 W
  heat out through the bottom with 2x2 points: 2 W
  whole plate, checkerboard +1/-1 on every node, 1 point (center): T.(K T) = 0 W K
  whole plate, checkerboard +1/-1 on every node, 2x2 points: T.(K T) = 98.93 W K
```

The full output is kept in the course repository at `experiments/E05/results/quad_e05.txt` (every number in the video comes from there). Numbers below 1e-9 (rounding noise) are printed as 0. The `T.(K T)` in the output is the "T transpose K T" of the video: multiply each entry of K T by that corner's temperature and add them up.

In the program, corners and nodes are counted from 0 (the Python habit); everything printed has 1 added.

## 2. Dependencies

- The output above comes from Python 3.13.2 and NumPy 2.3.1 (2026-11-16). Only `numpy.linalg.det`, `numpy.linalg.solve`, `numpy.polynomial.legendre.leggauss` (Gauss points for 3 or more points) and array arithmetic are used.
- No plots, no matplotlib.

## 3. Assumptions and exceptions

In the video a result carries only its main assumption; the rest are here.

- **"Area = the average growth factor = the value at the middle, so one point integrates it exactly"**: holds for quadrilateral elements with straight edges, the four corners not out of order, and a growth factor positive everywhere in the element: in the determinant carried over by the four shape functions, the ξη term cancels exactly, so the determinant varies linearly both across and up. When the four corners are out of order and twisted so that the determinant changes sign somewhere, the signed determinant can't be used as the area directly (that kind of bad element comes next episode); it also fails when the element's edges are curved (elements with more corners).
- **"Two Gauss points integrate up to cubics exactly"**: n Gauss points integrate polynomials up to degree 2n − 1 exactly. The positions 0.5 ± 0.5/√3 come from this requirement (two positions and two weights, four numbers, so that 1, ξ, ξ², ξ³ are all exact).
- **"2×2 points for the small table: not off at all on a square or a parallelogram, off by under 1% on this slanted element"**: for elements that are squares, rectangles or any parallelogram (the mapping is "affine"), what the small table integrates is a polynomial (at most quadratic in each direction), so 2×2 is exact (a 4 mm square gives 2.667 with both 2×2 and 3×3); for elements whose opposite edges are not parallel, what is integrated includes a division by the determinant and is no longer a polynomial, so no number of points is exactly right: for this element 2×2 is off by 0.7%, 3×3 by 0.02% (compared to 10×10). The more slanted the element, the larger the error.
- **"With only the one point at the middle, the checkerboard temperature gives T transpose K T = 0"**: holds for a four-cornered quadrilateral of any shape: on the reference square the checkerboard is (1 − 2ξ)(1 − 2η), whose slopes in both directions are 0 at the middle. "One point only sees two slopes, so at least one of the three wiggles can't be seen" is said for this one four-corner element and one integration point; with more points, each point adds two more numbers, and how the slope varies with position can be seen too. In linear triangle elements with straight edges and three corners (used next episode), the Jacobian matrix and the temperature slope are constant, so one point is exact and this checkerboard can't happen.
- **"On the whole plate, 1 point gives an up-and-down pattern"**: in this example it is most visible when the heat comes in at one node of the top edge (off from 2×2 by up to 2.05 K). Once the bottom edge temperature is fixed, the checkerboard of the whole plate is no longer strictly "needs no heat"; it is only held indirectly by the bottom edge and the other wiggles, and something has to set it off: heat coming in at one node happens to carry a strong up-and-down component.
  - Heat coming in evenly along a piece of the edge (`python3 quad_e05.py --part plate --spread`): the up-and-down pattern is much weaker, off from 2×2 by up to 0.18 K (`experiments/E05/results/quad_e05_spread.txt`).
  - Refined to 12×12 (`--plate-n 12`), it still goes up and down, off by up to 2.51 K (`quad_e05_plate12.txt`): this is not a problem of a coarse mesh, it is a problem of integration points.
  - Some programs use only one point on purpose (it saves time, and in elasticity has other benefits too) and add an extra term to hold this checkerboard down. An intro course doesn't go into it.
- **"The heat out is 2 W both times"**: 2 W comes in and the plate stores no heat, so what leaves through the bottom edge is 2 W, and both integrations satisfy this overall balance. So "the total heat adds up" can't catch the integration point problem; how to check systematically whether a program is right comes later, in the episode "how do you know it's right".
- **"2×2 is enough"**: for normally shaped four-corner elements of this kind, usually yes. "Seeing every kind of wiggle" is a necessary condition; it doesn't guarantee enough accuracy for badly twisted elements, which need their integration error checked separately. Elements with more corners (with nodes at the middle of each edge too) need more points. Once there are enough, adding points only changes the last few digits.

## 4. Change it and play

Use only one integration point, but not at the middle: at (0.25, 0.25):

```bash
python3 quad_e05.py --part element --one-point 0.25,0.25
```

Think about two things before you run it:

1. Is the area still 13 mm²?
2. Is T transpose K T of the checkerboard temperature still 0?

<details><summary>Check your answer</summary>

```text
your own rule: 1 point at (0.25, 0.25)
  area = 10.5 mm^2   (exact 13)
  checkerboard: T.(K T) = 1.905 W K   (2x2: 3.219)
  T = x: T.(K T) = 10.5 W K   (2x2: 13)
```

The checkerboard can be seen now (this point is not at the middle, and the checkerboard has a slope there), but the area became 10.5: one point has weight 1, so it takes the growth factor of the whole element to be the 10.5 at (0.25, 0.25), while the average growth factor is 13 only when taken at the middle. The ramp temperature goes wrong along with it. Wherever one point goes, it fixes one thing and breaks another, so four-corner elements usually use 2×2.

</details>
