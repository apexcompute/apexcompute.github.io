> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E08/).

# E08 materials: how do you know it's right? Manufactured solutions, mesh refinement, order of convergence

Finite Elements from Scratch (I used two open courses, from EAFIT and Imperial College London, as references; not affiliated with the authors of those courses, see `../NOTICE.md`). I wrote the scripts myself; they contain no notebooks, code, data or assignments from those two courses; "make up an answer, refine the mesh, see the error drop at the order it should" is a general way to verify finite element programs, and the plate, the answer, the program and the tests here are all my own.

The program imports `../E07/chip_e07.py` from the same materials (the convection boundary `add_convection`) and the `../E06/chip_e06.py` it brings in (mesh, small tables, assembly, fixed temperatures), not one line changed. So the `E06/`, `E07/` and `E08/` folders have to stay together.

Two files:

- `mms_e08.py`: four parts.
  1. **The books** (`--part ledger`): the air-cooled chip of E07 (C1). E07 checked it with two checks: the air carries away 65 W, and the surface is on average P / (h_c A) = 43.333 K above the air. Here we pretend the program has a bug that makes every conduction small table only half its right value, and compute again: both checks still PASS, while the maximum temperature goes from 98.859 °C to 117.296 °C.
  2. **Make up an answer** (`--part answer`): an aluminum plate; first make up a temperature field, then work back to the heat source.
  3. **Refine, compare errors** (`--part plate`): meshes of 4, 2, 1, 0.5, 0.25 mm, each compared to the made-up answer by its overall error; `--bug f-sign` deliberately writes one sign in the convection line wrong.
  4. **A manufactured solution with the air at 0 °C** (`--part air0`): the same bug, which this manufactured solution can't see.
- `test_e08.py`: "is the order of convergence right" written as an automatic test, four items.

| Parameter | Default | Command line | Notes |
|---|---|---|---|
| Aluminum plate | 40 mm × 20 mm, 20 mm thick, k = 200 W/(m·K) | edit the script | thickness and k the same as the aluminum in E06, E07 |
| Air on the top edge | h_c = 250 W/(m²·K), air 35 °C | `--h-c` | as in E07 (illustrative, see the E07 README) |
| Amplitude of the made-up answer `AMP` | 30 K | edit the script | |
| Meshes | 4, 2, 1, 0.5, 0.25 mm | edit `MESHES` in the script | halved each time; 0.5 mm is the same as the chip meshes of E06, E07 |
| The pretend bug of part 1 `LEDGER_SCALE` | 0.5 | edit the script | the factor the conduction small tables are multiplied by |

## 1. How to run

```bash
python3 mms_e08.py                        # all four parts, ten-odd seconds
python3 mms_e08.py --part plate           # the first command run in the video
python3 mms_e08.py --part plate --bug f-sign
python3 test_e08.py                       # automatic test; python3 test_e08.py --bug f-sign to see it report FAIL
```

The full output is kept in the course repository under `experiments/E08/results/` (`mms_e08.txt` and others; every number in the video comes from there).

### The made-up answer

```text
T(x, y) = 35 + 30 cos(π x / a) × (1 + (h_c / k)(b − y)), a = 40 mm, b = 20 mm
```

- The first factor handles left and right: high on the left, low on the right, with zero slope on the left and right edges. Those two edges have nothing written, insulated by default, which matches exactly. The top right corner is only 5 °C, colder than the air: on the right half of the top edge the air is heating the plate. A made-up problem is allowed to do that.
- The second factor handles up and down: h_c / k = 1.25 per meter, going from 1.025 at the bottom edge to 1 at the top edge, almost 1. It is built for the top edge: there, the heat conducted out, −k ∂T/∂y, is exactly h_c × (T − 35), that is, this answer exactly satisfies the air-cooling condition on the top edge (output lines 25, 26).
- The bottom edge gets a fixed temperature, taken from the answer: T(x, 0) = 35 + 30.75 cos(π x / a).

Working back to the heat source: put the answer into the heat conduction equation −k (∂²T/∂x² + ∂²T/∂y²) = q. The second factor is linear in y, so ∂²T/∂y² = 0; ∂²T/∂x² turns the cosine into −(π/a)² times itself. So

```text
q = k (π / a)² × (T − 35), k (π / a)² = 1.2337×10⁶ W/(m³·K)
```

At the bottom left corner q = 3.79×10⁷ W/m³; at the bottom right it is the same amount negative (absorbing heat), and over the whole plate it adds up to 0. A made-up heat source doesn't need to look like anything real; the program just takes it as the given q.

### The correct program (`--part plate`)

```text
  h mm   nodes   T error K   down x  order   q error kW/m^2   down x  order
  4.00      66     0.22354        -      -            30.39        -      -
  2.00     231     0.05655     3.95   1.98            15.27     1.99   0.99
  1.00     861     0.01419     3.99   1.99             7.65     2.00   1.00
  0.50    3321     0.00355     4.00   2.00             3.83     2.00   1.00
  0.25   13041     0.00089     4.00   2.00             1.91     2.00   1.00
```

Each time the mesh is halved, the overall temperature error drops to about 1/4 (order of convergence 2) and the overall heat flow error to about 1/2 (order of convergence 1). "down x" is how many times smaller than on the previous mesh, and "order" is log₂ of that factor.

### One sign written wrong (`--part plate --bug f-sign`)

In `add_convection`, `f[e] += h_c * t_air * L * t / 2.0` is written as `-=`:

```text
  h mm   nodes   T error K   down x  order   q error kW/m^2   down x  order
  4.00      66     0.96209        -      -            34.46        -      -
  2.00     231     0.97515     0.99  -0.02            22.76     1.51   0.60
  1.00     861     0.98279     0.99  -0.01            18.66     1.22   0.29
  0.50    3321     0.98497     1.00   0.00            17.48     1.07   0.09
  0.25   13041     0.98553     1.00   0.00            17.18     1.02   0.03
```

The temperature error stops at about 1 K and doesn't drop however fine the mesh. This sign makes the program think the air is at −35 °C (digit for digit the same as "the correct program, air at −35 °C", `checks_e08.txt` items 5 and 6): every mesh solves a different problem, and the finer the mesh, the more accurately it solves the wrong one. That part of the top edge's right side (the known load) is off by 2 h_c T_air = 17500 W per square meter in all, 14 W along the whole top edge, and does not shrink with the mesh. This is the difference from writing the right side wrong, not extra heat carried away by the air after solving. The continuous case can be worked by hand: in the aluminum plate, this error shifts the top edge temperature by 70 h_c b / (k + h_c b) ≈ 1.71 K, dropping linearly to 0 at the bottom edge; the root mean square over the whole plate is 1.71 / √3 ≈ 0.99 K, exactly the number the table stops at.

## 2. Assumptions and exceptions

In the video a result carries only its main assumption; the rest are here.

- **What "overall error" is**: square the error at every point, average it over the whole plate, then take the square root (root mean square). Math books call it the L² error (divided by the area before the square root); the heat flow column compares the two components of the heat flow −k∇T. Each triangle uses 6 integration points (exact for degree-4 polynomials), so the numbers in the table are for "the whole plate", not just the nodes. The largest node error alone also drops, but in this example its order climbs slowly from 1.60 to 1.79 (the largest is at the left corner of the top edge, `checks_e08.txt` item 8), less clean than the overall error; that is why the video only uses the overall error.
- **When "temperature drops to 1/4, heat flow to 1/2" holds**: linear triangles, a smooth enough answer, a mesh halved regularly each time, and boundaries and heat source given with the accuracy they need. This example meets them all. Where the answer is not smooth (sharp corners, sudden jumps in the heat source, material boundaries), the order drops; episode 13 looks at sharp corners. When the mesh is not halved regularly, use log(error ratio) / log(mesh ratio).
- **Why 2 and 1**: in the "overall" sense, the finite element solution is almost the best piecewise linear function this mesh can manage (this is Céa's lemma: the finite element error is at most some constant times the error of "the best approximation", which is why finite elements are also called "quasi-optimal"; here "overall" is measured by heat flow). How close the best piecewise linear function can get depends on fitting a curve with straight pieces (the chord and arc of episode 3): the slope difference is proportional to the element size h, the value difference to h². Heat flow is the slope of temperature, so the heat flow error drops one order and the temperature error two. The temperature's "2" needs one more step of argument (a duality argument, often called the Aubin–Nitsche trick), which needs a regular enough domain and boundary; this series doesn't cover it.
- **One heat source value per element**: E06's `assemble` takes only one q per element. Here it takes the value at the element center, which amounts to treating the heat source as constant inside the element. Done this way in this example, the temperature's order of convergence is still observed to be 2 (`checks_e08.txt` item 7; for smooth heat sources and linear elements this generally holds too, but here only this example was checked). For more accuracy, give it at the integration points.
- **Whichever term you want to check, don't let that term happen to be 0 in the made-up problem**: part 4 sets the air to 0 °C, so the known part of convection, h_c T_air, is 0, and writing its sign wrong changes the result by not one digit: this manufactured solution can't see this bug. Likewise, if the made-up answer happened to equal the air temperature on the top edge with no heat flow, the h_c part would be multiplied by 0 too. When making up an answer, make every term of the equation and every kind of edge nonzero, and don't make the ups and downs too small.
- **When the error is small, coarse meshes can't see it**: change the top edge h_c to 25 (`--h-c 25`, 10 times less air), and the wrong heat is 10 times smaller too. The temperature error first drops from 0.226 to 0.105, and only then stops at about 0.10 K; for the first two or three meshes the heat flow error still seems to halve each time (`mms_e08_hc25.txt`). Compare only one or two meshes and you would think nothing is wrong; refine a few more times and see whether it stops.
- **What a manufactured solution checks, and what it doesn't**: it checks the program and the discretization: whether the equation and boundary conditions are written right, and whether the error drops at the order this kind of element should give; and it only checks the parts of the program this made-up problem actually uses (this example has no contact resistance and no second material, so it never touches that code). The right order of convergence is strong evidence, but not a proof that "every part of the program is right". It does not check whether the physical model is right: a wrong k or h_c, 2D in place of 3D, h_c taken as one number, the size of a contact resistance; a manufactured solution can't catch any of these (the answer was made up with the program's own k). Whether the model is right has to be compared with experiments, more complete calculations and handbooks; that is a different job, often called "validation", kept separate from the "verification" here.
- **Why the books alone aren't enough**: every conduction small table is symmetric, and each of its rows and columns adds up to 0 (no heat flows when two nodes are equally hot). Adding up all the equations relies on "every column adds up to 0": the conduction part cancels completely, leaving only "heat made = heat leaving through the edges". So any bug that doesn't break this structure (for example the whole small table multiplied by a wrong constant) still balances energy (part 1: small tables times 0.5, 0.25, 2, `checks_e08.txt` items 2–4). Not every bug is like this: a bug that breaks the symmetry or the column sums shows up in the books. The average surface temperature rise = P / (h_c A) is the same account written another way (one h_c and one air temperature for the whole surface, heat leaving only through these edges), not a second, independent check. The books are still worth doing: they are quick, and catch a class of bugs in heat sources and boundaries.
- **What "doesn't converge" really means**: the program with the wrong sign is in fact converging too, to the answer of a different problem (air at −35 °C). Measured against the made-up answer, the error stops at the difference between the two problems' answers and no longer shrinks with the mesh.

## 3. Change it and play

**Exercise 1: write another sign wrong.** This time the f line is right; write wrong the sign of convection's part in the big table K (the convection small table h_c L t / 6 × [[2, 1], [1, 2]], not the thermal conductivity k):

```bash
python3 mms_e08.py --part plate --bug k-sign
```

Think first: how will the error change? Near which number does it stop, larger or smaller than with f-sign?

<details><summary>Check your answer</summary>

```text
  h mm   nodes   T error K   down x  order   q error kW/m^2   down x  order
  4.00      66     1.10405        -      -            36.53        -      -
  2.00     231     1.08380     1.02   0.03            25.06     1.46   0.54
  1.00     861     1.08315     1.00   0.00            21.20     1.18   0.24
  0.50    3321     1.08328     1.00   0.00            20.12     1.05   0.08
  0.25   13041     1.08333     1.00   0.00            19.84     1.01   0.02
```

It stops too, at about 1.08 K. Convection's part in the big table has the wrong sign, which makes the program think "the hotter the surface, the more heat it draws in"; the top edge condition has become a different one. Both kinds of mistake flatten the convergence plot.

</details>

**Exercise 2: less air.** `python3 mms_e08.py --part plate --bug f-sign --h-c 25`. Think first: will the error still stop? Above or below 1 K? From which mesh on can you tell?

<details><summary>Check your answer</summary>

Temperature errors 0.226, 0.105, 0.099, 0.100, 0.101 K: the first refinement still drops it (2.16 times), then it stops at about 0.10 K. The wrong heat is 10 times smaller, and the number it stops at is about 10 times smaller too. For the first three meshes the heat flow error still looks like it is halving each time. So refine a few more times.

</details>

**Exercise 3: the automatic test.** `python3 test_e08.py` (four PASS), then `python3 test_e08.py --bug f-sign` (the order-of-convergence items FAIL). Write a bug of your own (for example, leave out the thickness t in the E06 small table, in a copy of your own) and see whether the test catches it.

## 3a. Where the original courses cover this

- Imperial (the one leaning to theory and implementation): implementation chapter 6, `6_finite_element_problems.rst`, "The method of manufactured solutions" (two steps: pick a function that satisfies the boundary conditions, put it into the left side of the equation to get the right side), "Errors and convergence" (the L² error), "Numerically estimating convergence rates" (the log of the error ratio of two meshes estimates the order); the automatic tests of the assignments, `test/test_11_helmholtz_convergence.py` and `test_12_poisson_convergence.py`; theory lecture 3 on interpolation error, lecture 5 on Céa's lemma. Our plate, answer, program and tests are all our own and don't use its `fe_utils`.
- EAFIT (the hands-on one): NB-11 `11_convergence.ipynb`, a compressed bar of varying cross-section, the mesh halved again and again, watching which number the total potential energy approaches and the slope of the error on log-log axes.

## 4. Dependencies

- The output above comes from Python 3.13.2, NumPy 2.3.1 and SciPy 1.16.0 (2026-11-17). It uses `coo_matrix` from `scipy.sparse` and `spsolve` from `scipy.sparse.linalg`; when `np.trapezoid` is missing (before NumPy 2.0) it uses `np.trapz`.
- No plots.
