# Contributing

Humble's principles, in order: readability, then security, then
speed. Contributions are judged in that order.

## Ground rules

- If a beginner cannot read a program aloud and roughly follow it,
  the design is wrong. New syntax must read like plain English.
- Safe by default. A contract is proved or checked, never skipped.
  Errors are plain English with line numbers and, where possible,
  the fix.
- Assembly output stays commented, readable and deterministic.
- Honest limits: document what does not work yet. Nothing claims
  a feature exists before it does.

## Working on the compiler

```sh
python3 -m unittest discover tests
```

- Every example in `examples/` is a test: add the program, add its
  expected output under `examples/expected/`, add it to
  `examples/manifest.json`. Module-only files are marked.
- Every runnable program in the book, docs and wiki is a test:
  write it as a `humble run` block followed by an `output` block.
- New language behaviour needs tests for the happy path and for
  the plain-English error.
- Update the reference, the spec's mapping tables, and the
  changelog in the same change.

## Licence

GPL-3.0-or-later. By contributing you agree your work is under it.
