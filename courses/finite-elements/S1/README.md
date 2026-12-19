> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/S1/).

# S1 (optional) course materials: thermal conductivity that changes with temperature: what to do when the equations are no longer linear (Picard, Newton)

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). I wrote the script myself, and it contains no notebooks, code, data or assignments from those two courses; the examples, data structures and function interfaces are my own.

This episode is optional; the later episodes of the main line don't depend on it. The program directly imports `../E03/bar_e03.py` from the same course materials (mesh `make_mesh`, element small table `element_table`, end temperatures `fix_ends`), without changing a single line, so the `E03/` and `S1/` folders must sit side by side.

```text
   20 °C |o-----o-----o-----o-----o| 20 °C        n = 4: nodes 1 ... 5, elements 1 ... 4, the midpoint is node 3
        x = 0                  x = 4 cm
```

The same bar geometry as E03 (4 cm long, 1 cm² cross-section, 20 °C at both ends, uniform heat throughout), with two things changed:

| Parameter | Default | Command line | Source |
|---|---|---|---|
| Thermal conductivity | `k(T) = 150 − 0.4 (T − 20)` W/(m·K): 150 at 20 °C, 98 at 150 °C | `--k20`, `--slope` | an **illustrative material** inspired by silicon's trend of "conducting worse the hotter it gets" (silicon at room temperature is around 150 [to be verified: primary source]); only used below two hundred degrees, section 3 |
| Heat produced in the whole bar | 320 W (4 times E03's, 8000 W per meter) | `--power` | picked so the middle gets above a hundred degrees |
| Number of elements | 4 | `--n` | |
| Starting guess | all middle nodes guessed at 20 °C | `--start` | |
| Stopping rule | the temperature change in this step is below 1e-8 K, at most 30 steps | edit `TOL`, `MAXIT` in the script | |

An element's k is computed from the average temperature of its two ends (when k is a straight line, this is exactly k integrated along the element divided by its length).

## 1. How to run

```bash
python3 nonlinear_s1.py
```

Under a second. It first does the unit check, then prints eight parts (the full output is in the course repository at `experiments/S1/results/nonlinear_s1.txt`; every number in the video comes from there and from the other results in the same folder):

1. **Material**: k at a few temperatures; k becomes 0 at 395 °C.
2. **What if k is always taken as 150**: the midpoint is at 126.667 °C; taking into account that k changes with temperature, the exact answer is 148.779 °C, an underestimate of 22.1 K. The midpoint's k is down to 98.5. Raising the power from 80 W to 320 W (4 times) takes the midpoint's temperature rise from 27.69 K to 128.78 K (4.65 times, not 4 times): this is what "no longer linear" means.
3. **One unknown** (two elements, split as in E02): the heat balance of the middle node is a function of one variable, `g(T) = 1.5 s − 0.002 s² − 160` (W, s = T − 20). Newton: 126.667 → 147.867 → 148.7769 → 148.778555; Picard only shrinks by about a fifth per step.
4. **Picard** (4 elements): midpoint 20 → 126.667 → 145.055 → 148.203 → 148.694 ..., off the exact answer by 22.1 → 3.72 → 0.575 → 0.084 K, shrinking to about a seventh each step, and only stopping after 14 steps.
5. **Newton** (4 elements): 22.1 → 0.911 → 0.0017 → 5.7e-9 K, stopping at step 5. It prints the big table K(T) and the tangent table J of step 1: J has the extra "k changes with temperature" piece compared with K(T), and is **not symmetric**.
6. **Side by side**: the two columns above put together (the first terminal demo in the video, `--part compare`).
7. **Starting guess of 500 °C** (`--part start --start 500`, the second terminal demo in the video): Newton 500 → 736.2 → 654.4 → 641.6 → 641.2, it "converges" and the heat balance is 0, but some elements have k = −106: not a physical solution. Picard comes back from 500 °C to 148.8; two Picard steps first and then Newton also come back to 148.8.
8. **Picard isn't guaranteed either**: with a different made-up material, `k = 150 exp(0.1 (T − 20))` (the hotter, the better it conducts, rising fast), with 4 elements Picard jumps back and forth between 22.2 °C and 112.9 °C and doesn't stop after 30 steps; Newton converges to 46.2 °C in 14 steps.

```text
=== 6. side by side (n = 4, start 20 °C; answer at the middle 148.778555 °C) ===
   step   Picard: T middle   off by [K]   |   Newton: T middle   off by [K]
      0          20.000000          129   |          20.000000          129
      1         126.666667         22.1   |         126.666667         22.1
      2         145.055197         3.72   |         147.867495        0.911
      3         148.203225        0.575   |         148.776876      1.7e-03
      4         148.694349       0.0842   |         148.778555      5.7e-09
      5         148.766576        0.012   |         148.778555            0
      6         148.776875      1.7e-03   |
     ...
     14         148.778555      2.3e-10   |
   stopped when a step changed T by less than 1e-08 K: Picard 14 steps, Newton 5 steps
```

In the program, nodes and elements count from 0 (the Python habit); everything printed has 1 added.

## 2. Dependencies

- The output above was produced with Python 3.13.2, NumPy 2.3.1 (2026-11-17); the terminal in the video ran in the course container with Python 3.12.3, NumPy 1.26.4, and the output is identical, character for character. Only `numpy` is used.
- It must sit in the same course materials as `../E03/bar_e03.py`.

## 3. Conditions and exceptions

In the video each conclusion carries only its main condition; the rest are here.

- **The straight-line k is an illustration**: silicon is about 150 W/(m·K) at room temperature and around 100 at a bit over a hundred degrees [to be verified: the size of handbook values]. The real k(T) is curved, and the straight line only resembles it between about 20 and 200 °C; it becomes 0 at 395 °C and negative above that; a negative thermal conductivity would mean heat flowing from cold to hot, and there is no such material. The 641 °C that Newton runs to in part 7 lies exactly where this line shouldn't be used.
- **"This example has an exact answer that can be written down"**: write s = T − 20, θ = 150 s − 0.2 s² (k integrated from 20 °C to T). An element's heat flow (k̄A/h)(Tᵢ − Tⱼ), when k is a straight line and k̄ is taken as the average of the two ends, equals exactly A(θᵢ − θⱼ)/h. So, switching the unknowns to θ, the equations become E03's linear system with constant k (150): θ = 150 × "the temperature rise if k stayed at 150". As E03 showed, in a 1D example like this, with coefficients constant within an element and the heat shared out exactly, the nodes match the exact solution; solve for θ, then one quadratic equation gives the exact T at the nodes (`exact_T`). The other root of the quadratic (the middle nodes taking the other branch, the ends still at 20 °C) is the non-physical algebraic root at 641.2 °C. Note: in the one-unknown problem, at 641.2 °C the element's k computed from the average of its two ends (330.6 °C) is still a positive 25.76, while the straight line already gives k = −98.49 at the midpoint temperature; with four elements, the two middle elements have k = −106 (items 14 and 23 of `checks_s1.txt`). The two-element "heat flowing away" curve turns over at 395 °C: heat flowing away = the element's k × temperature difference; the difference keeps growing while k keeps dropping, and past 395 °C the product gets smaller (395 °C is exactly the temperature where the straight-line k becomes 0, which is also the top of θ).
- **"Each Newton step gives the same midpoint number as the one-unknown problem"**: this also comes from the above. Write K₀ for the big table with k always 150; the heat balance can be written `(K₀/150) θ(T) − f` (θ taken node by node), and the tangent table is column j of `(K₀/150)` times node j's k(Tⱼ) (hence not symmetric). Solving one Newton step turns out to be exactly a one-variable Newton step at each node on "θ(Tᵢ) = the exact θᵢ": the nodes don't affect each other, and with 2, 4, 8 or 40 elements the midpoint number at every step is the same (item 3 of `checks_s1.txt`). General nonlinear problems aren't this convenient.
- **"Newton's error at each step becomes the square of the previous one times a number"**: in this example that number is about 0.002 /K (the curvature of the one-unknown problem divided by twice the slope, 0.004 / (2 × 0.985)); the error goes 22.1 → 0.911 → 0.0017 → 5.7e-9 K, observed orders 1.97, 2.00 (items 4 and 5). It only holds close enough to the solution; at the first step, with an error of 129 K, squaring doesn't apply.
- **"Picard shrinks to about a seventh per step"**: only with 4 elements; with 40 elements the ratio rises from 7 to over 20 (item 7): the finer the mesh, the more nodes near the ends, and on average Picard is actually faster. How fast Picard is depends on the problem: the more strongly k changes with temperature, the slower; at 80 W (E03's power) Picard takes 8 steps and Newton 4.
- **"A starting guess that is too poor"**: in this example the pattern is very clean: a starting guess below 395 °C (the side where k is still positive) always brings Newton back to 148.8 °C (starting from 300 °C: 28.4 → 129.0 → 148.0 → 148.8); above 395 °C it always runs to 641.2 °C (starting from 400 °C, the tangent is almost flat, the first step flings it to 6460 °C, and it slowly comes back). The reason is again the item above: each node follows tangents on its own downward-opening parabola θ(T), whose top is at 395 °C, where k = 0. General problems have no dividing line this clear.
- **"Picard came back even from a very poor starting guess"**: in this example it comes back to 148.8 °C from 400, 500 and 800 °C, but along the way one step goes to −1817.8 °C (below absolute zero): Picard just "happened" to come back, it isn't guaranteed. With the made-up material of part 8, Picard doesn't stop even from a perfectly good 20 °C (only with 4 elements; with 40 elements it converges in 27 steps, `nonlinear_s1_fast_n40.txt`).
- **Picard first, then Newton**: from 500 °C, two Picard steps first and then Newton come back to 148.8 °C (item 19). Real programs have other ways to keep Newton from jumping around (for example limiting how far each step goes); these course materials don't do that.
- **Stopping rule**: the program stops when "the temperature change in this step is below 1e-8 K". Near the solution, how much a Newton step changes is about how far off the previous step still was (compare the two columns of part 5), so it can serve as an estimate of the error; far away it can't. Real programs have no exact answer, and can only watch the change and the heat balance, and also set a maximum number of steps and check that the numbers are finite. A small heat balance (W) can also serve as a stopping rule, but its size depends on the number of elements (the more elements, the less heat each node gets). The error of the nonlinear iteration is only part of the error; once it is much smaller than the errors from the mesh and the model, computing further makes no sense.
- **Power limit**: with this straight-line k, above 562.5 W of heat in the whole bar there is no steady solution any more (the hotter it gets, the worse it conducts, and the heat can't be got out no matter what; item 16). A real material's k doesn't become negative, but "thermal conductivity dropping with temperature → harder to cool the hotter it gets" is something chips really run into.
- **The tangent table is not symmetric**: the conjugate gradient of episode 9 needs a symmetric big table; Newton's tangent table is generally not symmetric and needs other solvers (not covered in this course). Picard's K(T) at each step is still symmetric.
- **Radiation boundaries**: when a surface radiates outward, the heat given off is proportional to the difference of the fourth powers of absolute temperature (εσ(T⁴ − T_ambient⁴)), so the boundary cells also change with temperature, which is nonlinear too; these course materials don't compute it.
- **Reproducing the outline's smoke test**: the set `k = 1 + 2T`, `q = 10`, 40 elements, starting guess 0 (section 10 of the course outline), rerun with the same functions as this program: Newton residual 2-norm 4.7e-1 → 1.7e-2 → 2.4e-5 → 3.4e-11, the same as the smoke test; solution error 7.9e-2 → 2.4e-3 → 2.3e-6 → 2.2e-12, observed orders 1.98, 2.00 (item 18).

## 4. Try it yourself

Lower the power back to episode 3's 80 W:

```bash
python3 nonlinear_s1.py --part compare --power 80
```

Think about two things before running it:

1. How much higher is the midpoint temperature than with k always 150? (With 150 it is 46.67 °C.)
2. How many steps do Picard and Newton each take to stop? More or fewer than at 320 W?

<details><summary>Check your answer</summary>

```text
=== 6. side by side (n = 4, start 20 °C; answer at the middle 47.6889003 °C) ===
   step   Picard: T middle   off by [K]   |   Newton: T middle   off by [K]
      0          20.000000         27.7   |          20.000000         27.7
      1          46.666667         1.02   |          46.666667         1.02
      2          47.656950        0.032   |          47.687400      1.5e-03
      3          47.687967      9.3e-04   |          47.688900      3.2e-09
      4          47.688874      2.7e-05   |          47.688900            0
      5          47.688900      7.5e-07   |
      6          47.688900      2.1e-08   |
      7          47.688900      6.0e-10   |
      8          47.688900      1.7e-11   |
   stopped when a step changed T by less than 1e-08 K: Picard 8 steps, Newton 4 steps
```

Only 1.02 K higher: the middle only gets to 48 °C, the midpoint's k drops by only about 7 %, and the nonlinearity is weak. Picard shrinks by about a thirtieth per step and stops after 8 steps; Newton takes 4. The weaker the nonlinearity, the faster Picard is and the smaller its gap to Newton; solving once with k as a constant is already nearly enough.

</details>
