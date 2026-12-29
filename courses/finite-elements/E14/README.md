> **Watch and try it:** the video, a guess-first question and the interactive figures for this episode are on [the episode page](https://apexcompute.github.io/courses/finite-elements/E14/).

# E14 course materials: bars and beams for slender parts: second moment of area, the cube, trusses and frames, a two-link robot arm

Finite Elements from Scratch (drawing on two open courses, from EAFIT and Imperial College London; not affiliated with the authors of either course, see `../NOTICE.md`). The examples in this episode (a narrow 10 × 1 mm ruler, a triangular bracket on a wall, a two-link aluminum arm), the program and the numbers are my own; so are the data structures and function interfaces.

[Draft] 2026-11-17, E14 production agent. Bar elements, beam elements, assembly and the two-link arm are all written in `frame_e14.py`; part 2 (comparison with episode 12's solid mesh) and part 4's "the same arm as a 2D solid" directly import `../E12/cantilever_e12.py` (which in turn imports `../E11/elastic_e11.py`, `../E06/chip_e06.py`, `../E05/quad_e05.py`), not a line changed. So the `E05/`, `E06/`, `E11/`, `E12/` and `E14/` folders must sit side by side.

## 0. What this episode adds

| | Episode 12 (2D solid) | This episode (bars, beams) |
|---|---|---|
| Unknowns per node | 2 (u_x, u_y) | bar 2 (u_x, u_y); beam 3 (u_x, u_y, rotation θ) |
| One element | triangle 6 × 6, quadrilateral 8 × 8 | bar 4 × 4 (episode 1's spring k = E A / L, turned to the bar's direction); beam 6 × 6 (tension and compression along the beam + bending across it) |
| How the cross-section comes in | the mesh fills the whole cross-section | only two numbers come in: cross-sectional area A (for tension and compression), second moment of area I (for bending) |
| Cantilever beam 100 × 10 × 1 mm, 35 N | 160 × 16 triangles, 5474 unknowns, end 1.984 mm | one beam element, 2 unknowns left after holding, end 2.000 mm |
| Newly written functions | — | `area`, `inertia`, `bar_table`, `frame_table`, `assemble`, `solve_held`, `arm_nodes`, `solve_arm_frame`, `arm_formula`, `solid_arm` |

Units: length mm, force N, Young's modulus MPa (= N/mm²); A in mm², I in mm⁴; rotation in rad (radians), moment in N·mm.

## 1. How to run

```bash
python3 frame_e14.py                 # all four parts (about 3 seconds)
python3 frame_e14.py --part ruler    # the ruler lying flat, standing on edge
python3 frame_e14.py --part one      # episode 12's cantilever beam, one beam element
python3 frame_e14.py --part truss    # bars: the triangular bracket on a wall; the two-link arm as bars (the run in the video)
python3 frame_e14.py --part arm      # two-link arm: beam elements vs episode 12's solid program (the run in the video)
```

The expected output is identical, character for character, to `experiments/E14/results/frame_e14.txt` (default), `frame_e14_truss.txt` and `frame_e14_arm.txt` (checked on this machine with NumPy 2.3 / SciPy 1.16 and in the course container with NumPy 1.26 / SciPy 1.11).

### Part 1: the ruler lying flat, standing on edge (`--part ruler`)

The same 10 × 1 mm cross-section (the cross-section of episode 12's beam and of this episode's arm). When it bends, the layer at the cross-section's center line gets neither longer nor shorter, and the farther a layer is from the center line, the more it is stretched (or squeezed); the force it pulls with is proportional to its distance from the center line, and that force's lever arm about the center line is again proportional to the distance, so each strip contributes "width × thickness × distance²". Adding them up gives the second moment of area:

```text
I = ∑ width × this strip's thickness × (distance to center line)²   →   cut very fine:   I = b h³ / 12
     b: cross-section width (perpendicular to the bending)  h: cross-section height (along the bending)
flat (h = 1 mm, b = 10 mm):    I = 10 × 1³ / 12 = 0.833 mm⁴
on edge (h = 10 mm, b = 1 mm): I = 1 × 10³ / 12 = 83.333 mm⁴      on edge / flat = 100
```

The area is the same (10 mm²); the material is just turned another way: on edge, the material is far from the center line, so it is a hundred times harder to bend. Cut into 1, 2, 10, 100 strips and added up, it gives 0, 62.5, 82.5, 83.325 mm⁴ (lines 10–14 of the results), getting closer to 83.333 the finer it is cut. Cut into one strip, that strip sits exactly on the center line and gives 0: this only shows that "one distance per strip" is too coarse, not that the cross-section doesn't resist bending.

### Part 2: one beam element (`--part one`)

A beam element has three unknowns at each end: seen in the beam's own direction, how far it moves along the beam u, how far it moves across v, and how much it turns θ (counterclockwise positive); the program then turns these into u_x, u_y in the x, y directions (rotation needs no turning). The bending part is a 4 × 4 table (v₁, θ₁, v₂, θ₂), with coefficients E I / L³ times the numbers 12, 6 L, 4 L², 2 L²; the tension and compression part is the same as a bar, E A / L. Where the table comes from: virtual work, as in episode 12, except that the shape inside the beam is no longer a flat slope but a cubic curve (giving the position and slope at both ends fixes exactly one cubic). The derivation is in the fold at the end of this section.

Episode 12's beam (100 × 10 × 1 mm, aluminum 70000 MPa, 35 N down at the end), with only one element: all three held at the wall end, leaving two unknowns, how far the end moves up u_y and how much it turns θ (the beam lies horizontally, so moving across is u_y):

```text
[  12 E I / L³   −6 E I / L² ] [ u_y ]   [ −35 ]          [    70.0    −3500.0 ] [ u_y ]   [ −35 ]
[ −6 E I / L²     4 E I / L  ] [  θ  ] = [   0 ]    i.e.  [ −3500.0   233333.3 ] [  θ  ] = [   0 ]
row 2: no moment at the end  ⇒  θ = (6 / (4 L)) u_y = 1.5 u_y / L
put into row 1: (12 − 9) E I / L³ × u_y = −35   ⇒   u_y = −35 L³ / (3 E I) = −2.000 mm, θ = −0.0300 rad
```

This is episode 12's beam theory: put I = t H³ / 12 into P L³ / (3 E I) and you get 12 P L³ / (3 E t H³) = 4 P L³ / (E t H³). Why the cube: the moment grows all the way from the end to the wall (one L), the bending adds up along the way into a slope (another L), and the slope adds up along the way into the downward position (one more L). The cube of H comes from I.

<details><summary>Where the beam element's 4 × 4 table comes from (virtual work, cubic curve)</summary>

How far a point in the beam moves sideways is written v(s) (s measured along the beam, 0 to L), and the bending strain is −y v''(s) (y is the distance to the center line). The cubic curve v(s) = v₁ N₁ + θ₁ N₂ + v₂ N₃ + θ₂ N₄, where the N are four cubic curves that are "1 at one end with slope 0" or "slope 1 with position 0" (Hermite shape functions). Virtual work: outside force × virtual displacement = ∫ E I v''(s) δv''(s) ds; moving each of the four virtual displacements once gives four rows, whose coefficients are exactly the numbers above. With a concentrated force at the end and the same cross-section everywhere, the shape the real beam (beam theory) bends into is itself a cubic curve, so one element is exact. With a distributed load (for example its own weight) the real shape is quartic; the values at the nodes are still right, but the middle of the element is a little off (this is a property of this kind of beam element; these course materials don't compute distributed loads).
</details>

### Part 3: bars (`--part truss`)

A bar only takes tension and compression: both ends are connected by hinges, and the force can only act along the bar. Its small table is episode 1's spring, k = E A / L; the difference is that a bar can lie at an angle, and its stretch only counts "the part of the difference between the two ends' moves along the bar's direction", so each node needs two unknowns u_x, u_y, and the table becomes 4 × 4 (`bar_table`). A structure made only of bars, connected at the nodes by hinges, is called a **truss**.

1. A triangular bracket on a wall: a 100 mm horizontal bar on top and a 141.4 mm diagonal brace below, both hung on the wall with hinges, 10 N down at the end: the horizontal bar is pulled with 10.0 N, the brace is squeezed with 14.1 N, and the end goes down only 0.0055 mm (lines 30–35 of the results; the statics hand calculation and the virtual work hand calculation are in check 6). The triangle makes each bar take only tension or compression, so it is very stiff.
2. The two-link arm treated as bars too: shoulder and elbow both hinges. After holding the shoulder's u_x, u_y there are still 4 unknowns, but only 2 independent equations, 2 short: the forearm can turn about the elbow, and the whole arm can turn about the shoulder, both without effort (episode 12's "effortless motions"; here it is a mechanism). Bars don't resist turning, and nothing holds the forearm up.

### Part 4: the two-link arm (`--part arm`, the run in the video)

The upper arm goes straight up 100 mm from the shoulder (0, 0) to the elbow, and the forearm goes forward 100 mm from the elbow to the end (center-line lengths); the cross-section is the same as episode 12's beam, 10 mm high, 1 mm thick (A = 10 mm², I = 83.33 mm⁴), aluminum 70000 MPa; the shoulder is held in u_x, u_y, θ (base not moving, motor locked), the elbow is welded (the two links share one rotation at the elbow), and 10 N acts down at the end (a teaching number).

| Pieces per link | Nodes | Unknowns | End goes down |
|---|---|---|---|
| 1 | 3 | 9 (3 held) | 2.287 mm |
| 2, 4, 8 | 5, 9, 17 | 15, 27, 51 | 2.287 mm (unchanged) |

With a concentrated force at the end, beam elements are exact at the nodes, so splitting finer changes nothing (check 2; even 16 pieces differ by only 2e-11). Where 2.287 mm comes from (letting only one part deform at a time, with the rest made 10⁶ times stiffer): the forearm's own bending 0.5714, **the upper arm's bending 1.7143**, the upper arm's shortening by compression 0.0014. The upper arm accounts for three quarters: the force hangs at the end of the forearm, but for the upper arm it is a moment of 10 N × 100 mm, which bends the upper arm all along its length; the elbow turns 0.0171 rad, the whole forearm turns down with it, and the 100 mm forearm magnifies this rotation into 1.714 mm at the end. A truss has nothing like this: the ends of a bar are hinges and can't pass on a moment.

The same arm handed to episode 12's 2D solid program (two rectangles pieced into an L shape, center lines aligned with the beam elements; the shoulder edge welded, 10 N down evenly over the end edge; plane stress, 1 mm thick):

| Square side | Unknowns | Triangles | Quadrilaterals |
|---|---|---|---|
| 5 mm | 246 | 1.211 mm | 1.970 mm |
| 2.5 mm | 810 | 1.839 | 2.161 |
| 1.25 mm | 2898 | 2.123 | 2.219 |
| 0.625 mm | 10914 | 2.211 | 2.237 |
| 0.3125 mm (check 3) | 42306 | 2.235 | 2.242 |

Refined further, the solid still settles at about 2.24, about 2 % less than the beam elements' 2.287. The beam elements have 9 unknowns; the solid has over ten thousand.

## 4. Conditions and exceptions

- **The assumptions of beam elements (this kind)**: slender, small deformation, linear elasticity; a cross-section stays a plane perpendicular to the center line after bending, so the little deformation from shear is ignored (as in episode 12's beam theory); the cross-section doesn't change along a link.
- **"One element is exact"** holds only when "there are only concentrated forces at the nodes and the cross-section doesn't change"; with a distributed load the node values are still right, but the middle of an element isn't exact.
- **Beam and solid differ by about 2 % (on this arm)**: the two models make different assumptions; neither one is computed wrong. The solid has shear (making it a little softer), the 10 × 10 mm block at the elbow is solid and stiffer than "two center lines meeting at a point", and welding the shoulder edge is not quite the same as the beam's "three held at the shoulder". The more slender the arm, the smaller the difference: 1.2 % with 200 mm per link (check 5).
- **How much each link accounts for**: in the solid too, the upper arm takes the larger share (check 4: making the upper arm 1000 times stiffer leaves 0.494 mm, making the forearm stiffer leaves 1.728 mm); here the block at the elbow is counted with the upper arm, so the split can only be approximate.
- **In robotics**: multibody simulation usually treats links as rigid bodies (not deforming), and the reducers and bearings in the joints are also compliant; none of this is computed in these course materials. When deformation matters (long arms, lightweighting, end sag under load), modeling the links with bar and beam elements is a common first step; local stresses at connections, holes and fillets are beyond what beams handle and need a solid model (episode 13).
- 10 N and 70000 MPa are numbers picked for the demo; they don't represent any real robot arm, and don't judge safety.

## 5. Exercise: forearm lengthened to 150 mm

```bash
python3 frame_e14.py --part arm --L2 150
```

Guess first: about how many times larger does the end sag become? How much do the upper arm and the forearm each account for? Do the solid program and the beam elements still differ by about 2 %?

<details><summary>Answer (`experiments/E14/results/frame_e14_L150.txt`)</summary>

Beam elements 5.787 mm (about 2.5 times): the forearm's own bending 1.9286 (150 cubed over 100 cubed, 3.375 times), the upper arm's bending 3.8571 (the moment is 1.5 times larger and the forearm's magnification is also 1.5 times larger, 2.25 times), shortening 0.0014. Solid quadrilaterals with 0.625 mm squares give 5.672 mm, about 2 % different.
</details>

## 6. Environment

Python 3 (3.13.2 on this machine, 3.12.3 in the container), NumPy, SciPy (versions in `experiments/E14/results/env.txt` and `env_container.txt`). SolidsPy is not needed.
