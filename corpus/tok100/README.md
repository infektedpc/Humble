# tok2humble cross-check corpus (Angel's 100)

100 deterministic Tok programs with expected stdout, for Joel's test plan:
Angel writes 100 Tok programs, Dr. Useful writes 100 Humble programs, then
the two sides cross-check. This is Angel's half, ready for tok2humble /
Humble translation.

## Layout

- `programs/001-*.tok` … `100-*.tok` — one self-contained program each
- `expected/001-*.out` … — expected stdout, byte-for-byte (trailing newline included)
- `manifest.json` — id, name, category, paths, expected stdout inline
- `generate_corpus.py` — regenerates programs/expected/manifest; expected
  outputs are computed independently in Python there, not captured from Tok
- `run_crosscheck.py` — compiles+runs all 100 with `tokc.py --target x86_64`
  (plus `--prove` on promise programs) and byte-compares against `expected/`

## Coverage (100)

arithmetic 10 · bitwise 10 · control 10 · functions/recursion 10 ·
slices 10 · strings/nested slices 10 · structs/enums/match 10 ·
errors (`!T`) 5 · closures/fn-values 5 · floats/math builtins 10 ·
promises (`promise`/`ensures`/`decreases`/invariants) 4 · mixed algorithms 6
(seeded LCG, run-length, matrix multiply, stack, ring queue, checksum).

## Rules baked in

- Deterministic stdout only: no file, env, argv, time, or unseeded random
  input, so a Humble translation can be compared byte-for-byte anywhere.
- Every program ends output with a newline; several intentionally keep
  trailing spaces before it (grid/reverse/sort rows) — compare bytes, not
  trimmed text.

## Semantic traps this corpus pins down (verified by running Tok)

- Integer division truncates toward zero; `%` takes the dividend's sign
  (`-7/2 = -3`, `-7%2 = -1`, `7%-2 = 1`) — program 002.
- i64 overflow wraps, defined (`9223372036854775807+1` = min i64) — 003.
- Shift count is masked `& 63` (`1<<65 = 2`); `>>` is arithmetic — 012, 020.
- No binary literals in Tok (`0b…` is a compile error); hex works — 014, 017.
- Bool prints `true`/`false` — 015, 037, 080.
- Slice and string equality are elementwise — 047, 055, 080.
- f64 printing: fixed 6 decimals trimmed, but integral values keep `.0`
  (`7.0`, `2.0`), `1.0/0.0` prints `inf`, `sqrt(2.0)` prints `1.414214` —
  081–090. This is the likeliest Humble mismatch; match it or flag it.
- `!T` errors are values: `ok(v)`/`err(code)`, `?` propagates — 071–073, 079.
- Promises prove at compile time with `--prove`, zero runtime cost:
  clamp, transfer, slice-sum with loop invariant, `decreases` recursion,
  struct invariant ledger — 067, 091–094.

## Cross-check protocol for the Humble side

1. Translate each `programs/NNN-*.tok` to Humble (tok2humble or by hand).
2. Run it; byte-compare stdout with `expected/NNN-*.out`.
3. Report mismatches by id/name with want-vs-got bytes; a mismatch is
   either a translator bug, a Humble semantic difference to decide, or
   (least likely, since all 100 were run) a corpus bug.
4. Same in reverse for Dr's 100 Humble programs once they exist.

## Verification (sandbox, 2026-12-31)

`python3 run_crosscheck.py` → `100/100 passed`, `COMPLETED SUCCESS!!!`
(tokc.py x86_64 native run; promise programs also `--prove` clean).
First pass was 91/100 — the 9 failures were corpus bugs (binary literal,
f64 `.0` printing, two unprovable promise shapes), all fixed in the
generator, none in Tok.

GPL-3.0-or-later, same as the rest of the house.
