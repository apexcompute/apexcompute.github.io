# Copyright (c) 2026 the course author. All rights reserved. For personal learning only.
"""E08: "is the order of convergence right" written as an automatic test. Run it every time the program changes:

    python3 test_e08.py                 the correct program: all four should PASS
    python3 test_e08.py --bug f-sign    the program with one sign wrong: the two order-of-convergence items should FAIL

It can also be handed to pytest (pytest test_e08.py), but it runs directly without pytest installed.
The idea of the test (make up an answer, refine the mesh, see the error drop at the order it should) is a common way to verify finite element programs; the test code here is my own,
and only uses mms_e08.py in the same folder. It uses three meshes (2, 1, 0.5 mm) and finishes in a few seconds.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import mms_e08 as M          # noqa: E402

MESHES = (2.0, 1.0, 0.5)
WANT_T = (1.8, 2.2)          # linear triangles: the temperature's order of convergence should be close to 2
WANT_Q = (0.8, 1.2)          # the heat flow's order of convergence should be close to 1
BUG = None                   # changed by --bug on the command line


def _rows():
    return M.convergence(M.make_answer(), BUG, MESHES)


def test_answer_satisfies_edges():
    """The made-up answer has to be right itself first: zero slope on the left and right edges, heat conducted out of the top edge = h_c (T - T_air)."""
    ans = M.make_answer()
    import numpy as np
    ys = np.linspace(0, ans["b"], 11)
    xs = np.linspace(0, ans["a"], 11)
    gl, _ = ans["grad"](np.zeros(11), ys)
    gr, _ = ans["grad"](np.full(11, ans["a"]), ys)
    _, gy = ans["grad"](xs, np.full(11, ans["b"]))
    top = -ans["k"] * gy - ans["h_c"] * (ans["T"](xs, np.full(11, ans["b"])) - ans["t_air"])
    assert max(abs(gl).max(), abs(gr).max(), abs(top).max()) < 1e-9


def test_error_goes_down():
    rows = _rows()
    assert rows[-1]["eT"] < rows[0]["eT"] / 10


def test_order_temperature():
    rows = _rows()
    _, p = M.order(rows[-2]["eT"], rows[-1]["eT"])
    assert WANT_T[0] <= p <= WANT_T[1], f"temperature order {p:.2f}, want {WANT_T[0]}-{WANT_T[1]}"


def test_order_heat_flux():
    rows = _rows()
    _, p = M.order(rows[-2]["eq"], rows[-1]["eq"])
    assert WANT_Q[0] <= p <= WANT_Q[1], f"heat flux order {p:.2f}, want {WANT_Q[0]}-{WANT_Q[1]}"


def main(argv=None):
    global BUG
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--bug", choices=["f-sign", "k-sign"], default=None)
    BUG = p.parse_args(argv).bug
    rows = _rows()
    print(f"program: {'as it is' if BUG is None else 'one sign written wrong (' + BUG + ')'}; "
          f"meshes {', '.join(f'{h:g}' for h in MESHES)} mm")
    _, pT = M.order(rows[-2]["eT"], rows[-1]["eT"])
    _, pq = M.order(rows[-2]["eq"], rows[-1]["eq"])
    info = {"test_answer_satisfies_edges": "",
            "test_error_goes_down": f"T error {rows[0]['eT']:.5f} -> {rows[-1]['eT']:.5f} K",
            "test_order_temperature": f"order {pT:.2f}, want {WANT_T[0]}-{WANT_T[1]}",
            "test_order_heat_flux": f"order {pq:.2f}, want {WANT_Q[0]}-{WANT_Q[1]}"}
    failed = 0
    for name, fn in ((n, globals()[n]) for n in info):
        try:
            fn()
            ok = True
        except AssertionError:
            ok = False
            failed += 1
        print(f"  {name:30s} {'PASS' if ok else 'FAIL'}  {info[name]}")
    print(f"{4 - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
