> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E10/).

# E10 course materials: the chip suddenly at full power, how long until the temperature rises? Mass matrix, explicit and implicit

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). Neither course covers transient heat; the examples, program and numbers in this episode are my own, and so are the mesh, data structures and function interfaces.

[Draft] 2026-11-17, E10 production agent. The program directly imports `../E06/chip_e06.py` (mesh, small tables, assembly, outer edges) and `../E07/chip_e07.py` (edge types, air cooling) from the same course materials, without changing a single line; this episode only adds the mass matrix and two kinds of time stepping. So the `E06/`, `E07/` and `E10/` folders must sit side by side.

The equation:

```text
M dT/dt + K T = f
```

- `M`: the mass matrix, which in a heat problem is the "heat capacity" term (J/K). Each cell is ∫ ρc Nᵢ Nⱼ dV: ρc is the volumetric heat capacity (density × specific heat), and Nᵢ, Nⱼ are two hats. The name comes from structural dynamics (where it really holds mass); in a heat problem "heat capacity matrix" fits better, but everyone keeps calling it the "mass matrix".
- `K`: the big table (W/K), E06's conduction plus E07's air cooling.
- `f`: the right-hand side (W), the heat from the chip plus the known part of the air cooling, h_c T_air.

| Parameter | Default | Command line | Source |
|---|---|---|---|
| Volumetric heat capacity of silicon `RHO_C_CHIP` | 2330 × 700 = 1.631×10⁶ J/(m³·K) | edit the script | a typical handbook value (density about 2330 kg/m³, specific heat about 700 J/(kg·K)) [to be verified: primary source] |
| Volumetric heat capacity of aluminum alloy `RHO_C_SINK` | 2700 × 900 = 2.43×10⁶ J/(m³·K) | edit the script | same as above (about 2700 kg/m³, about 900 J/(kg·K)) [to be verified] |
| Starting temperature `T_START` | 35 °C (the whole block at air temperature, chip off) | edit the script | illustration |
| Implicit step for part 2 | 0.1 s | `--dt` | |
| How long to march | 120 s | `--t-end` | |
| Heat transfer coefficient | 250 W/(m²·K) (E07's illustrative value) | `--h-c` | E07 |
| Pulse length | 5 s | `--pulse` | illustration |
| Bar: heat capacity of each element | 6 J/K (equivalent to ρc = 3×10⁶, a bit larger than real aluminum) | edit the script | chosen to be easy to compute |

## 1. How to run

```bash
python3 transient_e10.py              # runs all six parts, about half a minute
python3 transient_e10.py --part crit  # only the critical step of explicit (the run in the video's terminal, about two seconds)
```

`--part bar | chip | crit | accuracy | pulse | lumped` runs only one of the parts. The full output is stored in the course repository at `experiments/E10/results/transient_e10.txt` (every number in the video comes from there). Run in the course container (NumPy 1.26, SciPy 1.11), it comes out identical, character for character.

### Part 1: the bar (the hand-computed steps)

The bar from E02 and E07, two elements, 1 W/K per element in the big table K. Each element's heat capacity is taken as 6 J/K, so the mass small table is 6/6 × [[2, 1], [1, 2]] = [[2, 1], [1, 2]] J/K; assembled:

```text
K [W/K]          M [J/K]
 1  -1   0        2   1   0
-1   2  -1        1   4   1
 0  -1   1        0   1   2
```

- M stores exactly the same cells as K (only where two nodes are in the same element).
- Each row of M adds up to 3, 6, 3: the heat capacity each node gets; all of it adds up to 12 J/K, the heat capacity of the whole bar. Each row of K adds up to 0: heating the whole bar up together costs no conduction.
- **Both ends fixed at 20 °C, leaving only the middle node**: row 2 of M is 1, 4, 1; the ends don't move, so the two 1 cells multiply the ends' rate of temperature rise, which is 0, leaving only `4 dT2/dt + 2 T2 = 80`. Steady state T2 = 40 °C, τ = 4/2 = 2 s, exact solution T2 = 40 − 20 e^(−t/2).
  - explicit Δt = 1 s: 20, 30, 35, 37.5; the gap to 40 is multiplied by 0.5 each step;
  - explicit Δt = 4 s (= 2τ): 20, 60, 20, 60; the gap is multiplied by −1 each step, jumping back and forth;
  - explicit Δt = 6 s: 20, 80, −40, 200; the gap is multiplied by −2 each step: it blows up;
  - implicit Δt = 6 s: 20, 35, 38.75; the gap is multiplied by 1/4 each step: no blow-up, but at 6 seconds the 35 is 4 degrees off the exact 39.0.

### Part 2: the chip suddenly at full power

E07's C1 (air cooling on every surface open to the air, h_c = 250, air 35 °C, no fixed temperature), all at 35 °C at first; at t = 0 the chip suddenly makes 65 W. Implicit Δt = 0.1 s for 120 s:

| t (s) | 1 | 2 | 5 | 10 | 15 | 20 | 30 | 45 | 60 | 120 |
|---|---|---|---|---|---|---|---|---|---|---|
| Hottest point (°C) | 46.31 | 51.45 | 61.11 | 71.69 | 79.12 | 84.49 | 91.23 | 95.91 | 97.72 | 98.83 |

- The hottest point (middle of the chip's bottom face) reaches half of its final rise at 7.5 s and 90 % at 32.8 s; it ends at E07's 98.859 °C (item 1 of `checks_e10.txt`).
- **Hand check**: all of M adds up to 22.8166 J/K = silicon 0.64 cm³ × ρc + aluminum 8.96 cm³ × ρc (PASS). Treat the whole block as one temperature: τ = C / (h_c A) = 22.82 / 1.5 = 15.2 s; in the program the surface average takes 16.8 s to reach 63.2 % of its final rise. They differ this little because the heat sink is aluminum and conducts well, so temperatures across the block don't differ much; the area near the chip heats up first, so the hottest point is faster than the surface average.
- **Energy**: in 120 s the chip made 7800 J = 1081.58 J stored + 6718.42 J carried off by the air (implicit Euler conserves it exactly at every step, PASS).

### Part 3: the critical step of explicit (the run in the video's terminal)

```text
  mesh h   nodes   critical dt   smaller by   hand: rho c h^2/(4k), chip   steps for 60 s
     1 mm     659    2.6511 ms                          2.7183 ms          22633
   0.5 mm    2277    0.6556 ms       4.04x              0.6796 ms          91518
  0.25 mm    8393    0.1638 ms       4.00x              0.1699 ms         366335
```

- Critical step = 2 / the speed of the fastest kind of change (`critical_step`: the largest λ of K x = λ M_lumped x, with scipy's `eigsh`). Halve the mesh and it shrinks to a quarter.
- The hand column: the small patch one node in the chip looks after has heat capacity ρc t h²; the conduction between it and its four neighbors adds up to 4 k t (each path is half as long, but the cross-section is also half as wide, so it doesn't depend on h); divide one by the other, ρc h² / (4k), with h squared.
- 2000 steps on the 0.5 mm mesh: 0.98 times the critical step is stable, 1.02 times blows up to 10²⁹ °C. Same on 1 mm and 0.25 mm (items 4 and 5 of `checks_e10.txt`).
- To march the same 60 s: explicit needs over ninety-one thousand steps on 0.5 mm and over three hundred sixty thousand on 0.25 mm (with 4 times as many nodes per step); implicit Δt = 1 s needs only 60 steps.

### Part 4: is implicit accurate with big steps?

Hottest point (°C), with implicit Δt = 0.01 s as the reference:

| | t = 5 s | 20 s | 60 s |
|---|---|---|---|
| implicit Δt = 0.01 s (reference) | 61.17 | 84.54 | 97.73 |
| implicit Δt = 1 s | 60.50 (−0.66) | 83.97 (−0.56) | 97.59 (−0.14) |
| implicit Δt = 5 s | 57.88 (−3.28) | 81.89 (−2.65) | 97.00 (−0.73) |
| implicit Δt = 20 s | — | 75.69 (−8.85) | 94.50 (−3.23) |
| explicit 0.59 ms (101686 steps) | 61.17 | 84.54 | 97.73 |

Implicit doesn't blow up, but with big steps it always "lags half a beat" (the rise is underestimated); the error is roughly proportional to the step, so halving the step halves the error (item 6 of `checks_e10.txt`).

### Part 5: power pulse

65 W on for only 5 s, then off: the hottest point reaches 61.1 °C (at 5 seconds), far below the 98.9 °C when it stays on; most of the heat from those 5 seconds was stored in the chip and the base. Implicit Δt = 5 s: 57.9 °C (one step is the whole pulse); Δt = 10 s: one step jumps over the whole pulse, the program never "sees" it at all, and the hottest point stays at 35 °C.

## 2. Dependencies

Python 3, NumPy, SciPy (`scipy.sparse`, `scipy.sparse.linalg`). The output is identical, character for character, on a laptop (Python 3.13, NumPy 2.3, SciPy 1.16) and in the course container (NumPy 1.26, SciPy 1.11).

## 3. Lumped mass (`--part lumped`, extra)

An explicit step is `M (Tⁿ⁺¹ − Tⁿ) / Δt = f − K Tⁿ`: Tⁿ⁺¹ − Tⁿ has to be "divided" out of M. M is not diagonal, so strictly each step also means solving a system with M (it is easy to solve, but it is still a system). The common approach is **lumped mass**: add up each row of M and put it on the diagonal (bar: 3, 6, 3), so that a step only needs each node divided by its own share of the heat capacity. In these course materials explicit always uses lumped mass, and implicit uses the full M.

```text
  mesh h   critical dt lumped   critical dt full M   ratio
     1 mm         2.6511 ms           0.7863 ms      3.37
   0.5 mm         0.6556 ms           0.1939 ms      3.38
```

- Explicit with the full M has a critical step another 3.4 times smaller (and each step also needs a system solved). Both change as h².
- It hardly affects the temperatures: with implicit Δt = 0.1 s, the full M and lumped mass differ by at most 0.005 K at the hottest point over the first 20 s (item 9 of `checks_e10.txt`); the total heat capacity is the same for both (item 10).
- In this example, with linear triangles and a regular mesh, lumping by "adding up each row" comes naturally; on quadratic elements a plain row sum gives zero or negative diagonal cells, and another lumping method is needed, not covered in this intro.

## 4. Conditions and exceptions

In the video each conclusion carries only its main condition; the rest are here.

- **"Implicit never blows up, whatever the step"**: for a problem like heat conduction (M and K both symmetric, positive definite or semidefinite, K positive definite when there is air cooling) implicit Euler is unconditionally stable: the gap to steady state can only shrink at each step. Δt = 100 s or 10⁴ s doesn't blow up in one step either (items 2 and 3 of `checks_e10.txt`). Other equations and other implicit schemes may not behave this way; and "stable" does not mean "accurate" (part 4).
- **"The explicit step shrinks as h² with the mesh"**: this is a feature of diffusion-type equations (heat conduction): halve the mesh and one node's heat capacity becomes a quarter (the area, in 2D), while the conduction to its neighbors stays the same. In 3D it is also h² (volume h³, conduction k h). Wave and convection equations have a different explicit limit, not covered in this course.
- **"The critical step is about one node's τ"**: for a single node on its own (neighbors not moving), explicit can go up to 2τ (4 s in part 1); with many nodes linked together, the worst case is a sawtooth alternating high and low: as a node shoots down, its neighbors shoot up, so the usable step is only about τ, that is ρc h² / (4k). The exact value the program computes is a little smaller than this hand estimate (nodes on edges and at the boundary between the two materials are "faster").
- **τ = C / (h_c A), "treating the whole block as one temperature"**: only close when temperatures across the block don't differ much (aluminum conducts well, the heat sink is small); in this example 15.2 s vs the program's 16.8 s. Parts that conduct poorly or are large can't be estimated this way.
- **"Half the rise at 7.5 s, 90 % at 33 s"**: only in this simplified model: 2D, a thickened chip, h_c the same everywhere, the whole block at 35 °C at first, power jumping straight to 65 W. A real chip is much thinner with much less heat capacity, so its junction temperature rises faster; nor is this a design number.
- **The heat capacity numbers**: ρc is a typical handbook value [to be verified]; it varies a little with temperature, but this example treats it as constant.
- **Battery heating**: the same equation, only the heat source is inside the cells, the materials are stacked layer on layer, and the heat made during charging and discharging varies with the current; these course materials don't compute batteries.

## 5. Try it yourself

**Exercise 1: less wind; how long until the temperature rises?** h_c from 250 down to 100 W/(m²·K):

```bash
python3 transient_e10.py --part chip --h-c 100 --t-end 300
```

First estimate with τ = C / (h_c A): C is still 22.8 J/K, and h_c A becomes 100 × 0.006 = 0.6 W/K. How many seconds until the surface average reaches a bit over 60 % of its final rise?

<details><summary>Check your answer</summary>

```text
  tau = C / (h_c A) = 38.03 s; final rise P/(h_c A) = 108.333 K
surface mean reaches 63.2 % of its final rise at t = 39.6 s (one-temperature estimate 38.0 s)
hottest point reaches 50 % of its final rise (164.665 °C) at t = 22.4 s
```

With 2.5 times less wind, the final rise is 2.5 times larger, and the time to rise is also about 2.5 times longer: the heat capacity hasn't changed, but less heat per second can be handed to the air.

</details>

**Exercise 2: implicit step of 5 s.** `--part chip --dt 5`: first guess how much lower the hottest point is at 20 seconds than the 84.49 °C with Δt = 0.1 s, then run it.

<details><summary>Check your answer</summary>

```text
       20          81.89               63.05      0.647
```

2.6 degrees lower. With a big step, implicit always lags half a beat.

</details>

**Exercise 3: a longer pulse.** `--part pulse --pulse 10`: 65 W on for 10 s; how hot does it get at most? And with Δt = 10 s?

<details><summary>Check your answer</summary>

```text
  implicit dt =  0.1 s: hottest 71.69 °C at t = 10 s
  implicit dt =   10 s: hottest 66.37 °C at t = 10 s  (one step = the whole pulse)
```

</details>
