> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E15/).

# E15 course materials: the chip warps as soon as it heats up: thermal strain, one-way coupling, bimetal strip

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). **Neither course has this episode**; the examples (an aluminum strip, a two-layer silicon + aluminum strip, a powered strip that makes heat), the program and the numbers are my own.

[Draft] 2026-11-17, E15 production agent. The program directly imports `../E11/elastic_e11.py` from the same course materials (material matrix D, B, small table, assembly, stress, not a line changed), which in turn imports `../E06/chip_e06.py` (mesh, heat assembly, outer edges, `fix_nodes`); the convection boundary uses `add_convection` from `../E07/chip_e07.py`. So the `E06/`, `E07/`, `E11/` and `E15/` folders must sit side by side (E07 doesn't need E05; E11 doesn't need E12).

## 0. What this episode's program adds to E11

| | E11 (aluminum plate under uniform stretch) | This episode |
|---|---|---|
| Where the right-hand side f comes from | pull on an edge | **thermal strain**: t × area × Bᵀ D ε_th for each triangle (`thermal_load`) |
| Stress | σ = D B u | σ = D (B u − ε_th) |
| Material | one aluminum | each element's own E, ν, α_T (two kinds, silicon and aluminum; like each element's own k in episode 6) |
| What is held | u_x of every left-edge node + u_y of the bottom-left corner | left free: only three held (u_x, u_y at the middle of the bottom edge, u_x at the middle of the top edge); or both ends held so it can't get longer |
| Where the temperature comes from | — | uniform; or first solved with the heat program of episodes 6 and 7 on **the same mesh** (one-way coupling) |
| Newly written functions | — | `strip_mesh`, `materials`, `thermal_load`, `hold_three`, `hold_ends`, `solve_thermal`, `bow_of`, `timoshenko`, `heat_chip` |

Units: the structure uses mm, N, MPa (= N/mm²), K in N/mm, f in N, u in mm; temperature °C, temperature differences K (a difference of 1 °C is a difference of 1 K); the heat program uses m, W, W/K as in episodes 6 and 7.

## 1. How to run

```bash
python3 thermal_e15.py                  # runs all five parts (about 20 seconds)
python3 thermal_e15.py --part plate     # one piece of aluminum: left free vs both ends held (the first run in the video)
python3 thermal_e15.py --part strip     # silicon + aluminum, compared with the bimetal strip formula (the second run in the video)
python3 thermal_e15.py --part chip      # temperature first, then warping (the third run in the video, about 10 seconds)
```

The expected output is identical, character for character, to `experiments/E15/results/thermal_e15.txt` (default), `thermal_e15_plate.txt`, `thermal_e15_strip.txt` and `thermal_e15_chip.txt` (checked on this machine with NumPy 2.3 / SciPy 1.16 and in the course container with NumPy 1.26 / SciPy 1.11).

### Part 1: thermal expansion (`--part expand`)

A 40 mm strip raised from 25 °C to 125 °C (a difference of 100 K): each millimeter grows by α_T × temperature difference. Aluminum, α_T = 23 × 10⁻⁶ /K, grows 0.0920 mm; silicon, 2.6 × 10⁻⁶ /K, grows 0.0104 mm; aluminum is about 8.8 times silicon. With both ends held so it can't get longer: stress = −E α_T ΔT, aluminum −161 MPa, silicon −33.8 MPa (compression).

### Part 2: one triangle (`--part one`)

A 1 mm right triangle (aluminum) heated by 100 K: thermal strain ε_th = α_T ΔT (1, 1, 0) (in plane stress it expands in both x and y, with no skew), D ε_th = 240.299 MPa (= E α_T ΔT / (1 − ν)). The six forces on the three corners, t × area × Bᵀ D ε_th: (−120.149, 0), (+120.149, −120.149), (0, +120.149) N, all pushing outward, adding up to 0. Multiplying episode 11's 6 × 6 small table by the "free expansion" displacement α_T ΔT (x, y) gives exactly these six forces: f_th is "the force needed to push this triangle into the shape it wants".

### Part 3: an aluminum strip (`--part plate`, the first run in the video)

40 × 2 mm, t = 1 mm, mesh 0.25 mm (1449 nodes).

- **Forces from thermal strain**: at interior nodes, the pushes of neighboring triangles cancel out, giving 0 (< 1e-9 N); only the nodes on the outer edges are left, all pointing outward, up to 60.075 N (at the corners).
- **(F) Left free**: only three held, exactly stopping the three effortless motions (episode 12), held at the middle, left-right symmetric. It grows 0.092000 mm longer and 0.004600 mm thicker, every node matching the hand calculation α_T ΔT (x − L/2, y); the stress in every triangle is < 1e-6 MPa; there is no force at the three held unknowns. **Uniform and free: it only expands, no stress.**
- **(H) Both ends held**: u_x = 0 on the left and right edges. Every triangle has σ_xx = −161.000 MPa, matching the hand calculation −E α_T ΔT; the walls push back with 322 N (= 161 MPa × 2 mm × 1 mm). In the thickness direction it actually expands more (0.006118 mm = (1 + ν) α_T ΔT × 2): squeezed in x, the Poisson effect makes it bulge up and down.

### Part 4: silicon + aluminum (`--part strip`, the second run in the video)

1 mm of silicon on top, 1 mm of aluminum below, 40 mm long, t = 1 mm, glued together at 25 °C (**the two layers share the nodes on the interface = glued solid, no adhesive layer modeled**), the whole strip raised to 125 °C, left free (only three held).

- σ_xx across the middle section, bottom to top: aluminum bottom +27.34, aluminum top −77.60, silicon bottom +122.34, silicon top −72.09 MPa: **there is stress even when left free**, because each layer is held back by the other.
- Over the middle half, aluminum averages −25.13 MPa (compressed) and silicon +25.13 MPa (stretched); times thickness and t, aluminum −25.13 N and silicon +25.13 N, adding up to 0 (with no wall, the resultant must be 0). This pair of forces, one in the lower half and one in the upper half, isn't on one line, so it bends the strip: aluminum is on the outside of the curve, and **the two ends curl up 0.2974 mm** (held at the middle).
- **The bimetal strip formula** (Timoshenko 1925; two layers glued solid, slender, uniformly heated, bending into a circular arc):

```text
1/R = 6 (a_al − a_si) ΔT (1 + m)² / ( h [ 3 (1 + m)² + (1 + m n)(m² + 1/(m n)) ] )
m = thickness ratio of the two layers = 1, n = E_si / E_al = 1.8571, h = total thickness 2 mm
for m = 1: 1/R = 24 (a_al − a_si) ΔT / ( h (14 + n + 1/n) ) = 1.493 × 10⁻³ /mm, R = 669.8 mm
the ends curl up (rise of the circular arc) = L² / (8 R) = 0.2986 mm
```

| Square | Nodes | Unknowns | Ends curl up | / formula |
|---|---|---|---|---|
| 0.5 mm | 405 | 810 | 0.2425 mm | 0.812 |
| 0.25 mm | 1449 | 2898 | 0.2822 | 0.945 |
| 0.125 mm | 5457 | 10914 | 0.2942 | 0.985 |
| 0.0625 mm | 21153 | 42306 | 0.2974 | 0.996 |

Linear triangles are too stiff in bending (episode 12), so coarse meshes curl less; with each halving, the gap to the formula shrinks to about 1/3.8 (check 3, extrapolated 0.9997). **In this example** the finest mesh differs from the formula by 0.4 %.

### Part 5: powered, making heat (`--part chip`, the third run in the video)

The same strip, with the middle 8 mm of the silicon layer making 1 W of heat (for this 1 mm wide strip), air cooling on the bottom face (episode 7's convection, h_c = 250 W/(m²·K), air 25 °C), the other outer edges insulated.

1. **Heat** (episode 6's assembly + episode 7's convection, the same 0.0625 mm mesh, 21153 temperatures): 120.61 – 132.10 °C, hottest at the middle of the top face, coolest at the two ends of the bottom face; the heat leaving through the bottom face is 1.000000 W (= the heat made).
2. **Structure** (episode 11's program): each node's temperature minus 25 °C is handed over unchanged as ΔT; K, the holding and `thermal_load` are all unchanged. The ends curl up 0.3040 mm, 2.2 % more than the 0.2974 for the whole strip uniformly at 125 °C: the middle is hot and bends more sharply (1/R = 1.586 × 10⁻³ /mm), the ends are cooler and bend more gently (1.455 × 10⁻³).

The heat program runs only once, and the structural program sends nothing back to it: this is **one-way coupling**.

## 2. Conditions and exceptions

- **The condition for one-way coupling**: deformation doesn't change the heat transfer. Check 6: handing the deformed shape back to the heat program and computing again changes the highest temperature by only 0.28 K (mainly because the strip grows 0.23 % longer, and the area cooled by air on the bottom face grows a little with it). If the deformation would open a gap between the chip and the heat sink (changing episode 7's contact resistance along with it), the deformation is large enough to change the shape, or the deformation itself makes heat (friction, repeated bending), then the two sides have to be computed back and forth; these course materials don't do that.
- **Thermal strain**: linear elasticity, small deformation; α_T, E, ν taken as constants (real materials vary with temperature); in plane stress ε_th = α_T ΔT (1, 1, 0). For plane strain (something very long), z is held, and the in-plane thermal strain must be multiplied by (1 + ν); these course materials don't include it.
- **The stress-free temperature** (T_REF): thermal strain is counted from it. The two layers are glued at 25 °C; real packages are mostly soldered or cured at high temperature, so when cooled to room temperature ΔT is negative and the warping goes the other way (exercise 1, check 7).
- **The bimetal strip formula**: two layers glued solid (no adhesive layer), slender, uniformly heated, linear elasticity, small deformation, derived for a "narrow strip" (not held in the t direction); it doesn't cover the stretch about one thickness from each end: there σ_xx drops to 0, the interface carries forces that pull the two layers apart and slide them past each other, and at the corner where the interface meets the end face the stress doesn't necessarily converge as the mesh is refined (episode 13: numbers at sharp corners can't be read directly). The formula was also checked at other thickness ratios and lengths (check 4: silicon 0.5 mm 0.994, silicon 2 mm 1.000, length 80 mm 0.996).
- **A real chip is square** (3D): it wants to bend in both directions, a flat plate needs a correction like E/(1 − ν), and the four corners curl the most; these course materials only do a 2D narrow strip.
- **Material numbers**: silicon E 130000 MPa, ν 0.28, α_T 2.6 × 10⁻⁶ /K, k 150 W/(m·K); aluminum 70000 MPa, 0.33, 23 × 10⁻⁶ /K, 200 W/(m·K), all round numbers picked for the demo (single-crystal silicon's E is about 130–190 GPa depending on orientation; the low end is taken). 1 W and h_c 250 are illustrative values; how much it warps and how big the stresses are don't represent any real product, and don't judge safety.
- **Holding**: left free, only three are held, at the middle, left-right symmetric; there is no force at those three (< 1e-6 N), which shows they only remove the effortless motions and don't hold back the expansion. Hold more (for example both ends) and stress appears out of nowhere (part 3 (H)).

## 3. Exercises

**Exercise 1: glued hot, then cooled**

```bash
python3 thermal_e15.py --part strip --t-ref 125 --t-hot 25
```

Guess first: with the two layers glued at 125 °C and cooled to 25 °C, which way does it curl? By how much? Is the aluminum stretched or compressed?

<details><summary>Answer (`experiments/E15/results/thermal_e15_cool.txt`)</summary>

The two ends bend **down** 0.2974 mm (the middle arches up), the same size as when heated, in the opposite direction; over the middle half, aluminum averages +25.13 MPa (stretched) and silicon −25.13 MPa (compressed). When cooling, aluminum wants to shrink more, and the silicon holds it back.
</details>

**Exercise 2: silicon layer half as thick**

```bash
python3 thermal_e15.py --part strip --t-si 0.5
```

Guess first: with the silicon layer cut from 1 mm to 0.5 mm, does it curl more or less?

<details><summary>Answer (`experiments/E15/results/thermal_e15_thin.txt`)</summary>

It curls **more**: 0.3920 mm (formula 0.3945, ratio 0.994). The whole strip is thinner (total thickness 1.5 mm), so it bends more easily; the silicon layer is stretched to an average of +38.38 MPa. With thicker silicon (2 mm) it curls less: 0.1559 mm (check 4).
</details>

## 4. Environment

Python 3 (3.13.2 on this machine, 3.12.3 in the container), NumPy, SciPy (versions in `experiments/E15/results/env.txt` and `env_container.txt`). SolidsPy is not needed.
