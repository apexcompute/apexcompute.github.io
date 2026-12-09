#!/usr/bin/env python3
# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""make_seeds.py - build the seed workspaces of E08's examples (the content is made by this script from fixed random
seeds; none of it comes from the upstream repository).

    python3 make_seeds.py            # writes seeds/ next to this file; move an existing seeds/ away first

Three workspaces, sized for s08's thresholds (CONTEXT_CHAR_LIMIT = 50000 characters, 200000 for one batch of tool
results, 30000 for one result):
  handbook_project/  two versions of one handbook, v1.md and v2.md, about 27,000 characters each, over 50,000 together;
                     v2 changes 3 rules (R007, R118, R231)
  chapters_project/  6 station logs ch1.md-ch6.md, about 10,000 characters each; read one at a time, messages go over
                     50,000 at the 5th and 6th; the middle of ch2.md says the spare key is in locker 47, the others name other lockers
  logs_project/      one logs/server.log of about 240,000 characters (over the 200,000 batch limit in one read), with a fixed number of ERROR lines
English edition: the same generator as the Chinese edition, with "yuan" -> "dollars" and "litres" -> "liters".
"""
import os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "seeds")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ---------- handbook_project ----------
ZONES = ["north", "south", "east", "west", "harbor", "airport", "river", "hill"]
ITEMS = ["parcels", "pallets", "cold boxes", "fragile crates", "returns", "bulk sacks", "documents", "spare parts"]
CHANGES = {7: ("fee", 9), 118: ("days", 5), 231: ("keep", 45)}   # the three rules v2 changes: R007 fee, R118 days, R231 days kept


def rule(i, rng, v2=False):
    z, it = rng.choice(ZONES), rng.choice(ITEMS)
    days, fee, keep = rng.randint(1, 4), rng.randint(3, 8), rng.choice([7, 14, 30])
    if v2 and i in CHANGES:
        k, v = CHANGES[i]
        days, fee, keep = (v if k == "days" else days), (v if k == "fee" else fee), (v if k == "keep" else keep)
    return (f"R{i:03d}  {it.capitalize()} for the {z} zone leave within {days} day(s); "
            f"handling fee {fee} dollars; records are kept for {keep} days.")


def handbook(v2):
    rng = random.Random(8)
    head = [f"# Warehouse Handbook {'v2' if v2 else 'v1'}", "",
            "Each rule has a number. Staff follow the newest version.", ""]
    return "\n".join(head + [rule(i, rng, v2) for i in range(1, 241)]) + "\n"


# ---------- chapters_project ----------
STATIONS = ["Harbor", "Mill", "Orchard", "Quarry", "Ridge", "Delta"]
LOCKERS = {1: 12, 2: 47, 3: 30, 4: 8, 5: 21, 6: 63}
TOPICS = ["checked the pumps", "counted the stock", "logged the weather", "repaired a fence",
          "trained a new worker", "tested the radio", "cleaned the filters", "moved the spare tires"]


def chapter(n):
    rng = random.Random(100 + n)
    st = STATIONS[n - 1]
    lines = [f"# Station log {n}: {st} station", "",
             f"This log covers one month at {st} station: daily checks, small repairs and supplies.", ""]
    day = 1
    while sum(len(x) + 1 for x in lines) < 9600:
        a, b = rng.sample(TOPICS, 2)
        lines.append(f"Day {day}. The team {a} in the morning and {b} after lunch. "
                     f"Temperature {rng.randint(3, 29)} C, {rng.randint(0, 9)} visitors, "
                     f"{rng.randint(10, 99)} liters of water used. Nothing else to report.")
        if day == 15:
            lines.append(f"Note: the spare key for the {st} gate is kept in locker {LOCKERS[n]}.")
        day += 1
    return "\n".join(lines) + "\n"


# ---------- logs_project ----------
def server_log():
    rng = random.Random(24)
    lines, n_err = [], 0
    svcs = ["api", "auth", "billing", "search", "worker"]
    while sum(len(x) + 1 for x in lines) < 240000:
        h, m, s = divmod(len(lines), 3600)[0] % 24, (len(lines) // 60) % 60, len(lines) % 60
        lvl = rng.choices(["INFO", "WARN", "ERROR"], [90, 8, 2])[0]
        n_err += lvl == "ERROR"
        lines.append(f"2026-11-02 {h:02d}:{m:02d}:{s:02d} {lvl:<5} {rng.choice(svcs):<8} "
                     f"request {rng.randint(100000, 999999)} took {rng.randint(3, 900)} ms")
    return "\n".join(lines) + "\n", n_err


def main():
    if os.path.exists(OUT) and os.listdir(OUT):
        sys.exit(f"{OUT} is not empty; move it away before building again")
    write(os.path.join(OUT, "handbook_project", "handbook", "v1.md"), handbook(False))
    write(os.path.join(OUT, "handbook_project", "handbook", "v2.md"), handbook(True))
    write(os.path.join(OUT, "handbook_project", "README.md"),
          "# handbook_project\n\nTwo versions of the same warehouse handbook.\n")
    for n in range(1, 7):
        write(os.path.join(OUT, "chapters_project", "chapters", f"ch{n}.md"), chapter(n))
    write(os.path.join(OUT, "chapters_project", "README.md"),
          "# chapters_project\n\nSix monthly station logs.\n")
    log, n_err = server_log()
    write(os.path.join(OUT, "logs_project", "logs", "server.log"), log)
    write(os.path.join(OUT, "logs_project", "README.md"), "# logs_project\n\nOne day of server logs.\n")
    for root, _, files in sorted(os.walk(OUT)):
        for f in sorted(files):
            p = os.path.join(root, f)
            print(f"{os.path.relpath(p, OUT):45s} {len(open(p, encoding='utf-8').read()):>7d} chars")
    print(f"ERROR lines in server.log: {n_err}")


if __name__ == "__main__":
    main()
