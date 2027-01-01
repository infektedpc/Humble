# Reference

The full reference, every form exactly as the compiler accepts
it, lives in the repository at `docs/reference.md`, next to the
specification in `SPEC.md` with Rust and Rattle mapping tables.

The short version:

- Kinds: number, text, truth, list of a kind, choice, maybe,
  outcome, record.
- `let` / `changeable` / `set` / `say` / `give back`.
- `if` / `otherwise if` / `otherwise`, all ending in `done`.
- `repeat while`, `repeat N times [as i]`,
  `repeat with i from A to B`, `for each x in xs`.
- Comparisons in words or symbols; `and` / `or` / `not`.
- Text: `length of`, `letter 1 of`, `split`, `join`,
  `upper case of`, `trim`, `replace ... with ... in ...`.
- Lists: `a list of ...`, `add x to xs`, `add x to bag's items`,
  `how many in xs`, `a copy of xs` (deep),
  `item 2 in xs` — counting from 1.
- `when` handles every case or it does not compile.
- `read the file "x"` / `write text to the file "x"` give outcomes.
- Command line: `humble compile|build|run program.hum`.
