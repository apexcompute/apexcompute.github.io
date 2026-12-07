# E07 seed workspaces

- `library_skills/`: a small library loans module, `library/loans.py` (written by us, with three faults left in on
  purpose: SQL built with an f-string, a mutable default argument, and overdue days counted one too many), plus `skills/`.
- `library_noskills/`: the same `library/`, without `skills/` (example 4).

`skills/` is an unchanged copy of the upstream shareAI-lab/learn-claude-code `skills/` folder (upstream `448c75b`;
MIT, Copyright (c) 2024 shareAI Lab). s07's `code.py` scans `*/SKILL.md` under `skills/` in the current working
directory (lines 45–46: `WORKDIR = Path.cwd()`, `SKILLS_DIR = WORKDIR / "skills"`). The recorder copies the seed to
`/workspace` in the container and runs there, so the skills folder only needs to be in the seed.
