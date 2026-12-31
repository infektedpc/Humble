# Tok ↔ Humble transpilers

Humble and Tok are cousins: both compile straight to assembly, both
carry contracts (`needs`/`promises` in Humble, `promise`/`ensures`
in Tok). These tools translate between them:

```sh
./tools/humble2tok program.hum -o program.tok
./tools/tok2humble program.tok -o program.hum
```

Tok grammar was verified against the Tok specification in
`Erinsahootie/tok-lang` at commit `aff0a70f` (v0.8.0, promises
phase 4). Unsupported constructs fail with a plain error naming the
construct — never silent wrong output.

## Proof

- All 35 examples and all 100 corpus programs
  (`corpus/humble100/`) transpile Humble → Tok, compile with Tok's
  own compiler, run, and match expected output exactly.
- The same 135 programs round-trip Humble → Tok → Humble, compile
  with Humble, run, and match expected output exactly.
- Tok specification examples (hello, fib, fizzbuzz, structs/enums/
  match, error values, promises, strings, empty slices, nested
  slices, bench) transpile Tok → Humble and run with the same
  output. These live in `tests/test_transpilers.py`.

## Mapping

| Humble | Tok |
| --- | --- |
| `to greet a person:` | `fn greet(person:[]u8) -> []u8` (kinds inferred) |
| `main:` | `fn main() !io` |
| `let` / `changeable` / `set` | `:=` / `=` (Tok values are always assignable) |
| `say x` | `print(x)` + `print("\n")`; truth says `yes`/`no` |
| `give back x` | `ret x` |
| `if / otherwise if / otherwise` | `if / else if / else` |
| `repeat while c:` | `for c { }` |
| `repeat N times as i:` | `for i in 0..N` |
| `repeat with i from A to B:` | `for i in A..B + 1` (both ends included) |
| `for each x in xs:` | `for x in xs` |
| `item 2 in xs` (counts from 1) | `xs[1]` (Tok counts from 0) |
| `letter 2 of word` | helper, 1-based in, text out |
| `a list of 1, 2` / `add x to xs` | `[1, 2]` / push helper (slices are fixed length) |
| `how many in xs` / `length of word` | `len(xs)` |
| text `+`, split/join/trim/case/replace | `humble_*` helper functions |
| `record Person:` / `joel's name` | `struct Person` / `joel.name` |
| `choice Colour:` / `when` | `enum Colour` / exhaustive `match` |
| `maybe text` (`some`/`nothing`) | generated `enum Maybe_Text` |
| `outcome text` (`worked`/`failed "why"`) | generated `enum Outcome_Text` (Tok `!T` errors are codes, Humble reasons are text, so the reason is kept) |
| `read the file p` / `write t to the file p` | `tryreadfile` / `trywritefile` wrapped as outcome |
| `the arguments` | `nargs()`/`arg(i)` helper, program name skipped |
| changeable parameter | boxed as a one-item slice `[]T`, so mutation reaches the caller |
| `use "file.hum"` | inlined (Tok `use` becomes `use "file.hum"` the other way) |

Tok → Humble is the same table read backwards, plus:

- `print` pieces are buffered into a pending line and said when a
  newline print arrives, because `say` always ends the line. A
  program whose last print has no newline gains one.
- Payload enums (`enum Shape { Circle(i64), Empty }`) become a
  record with a `kind` choice plus one value field per variant,
  since Humble choices carry no payload.
- `!T` with `ok`/`err(code)` becomes `outcome` with
  `failed "error <code>"`; `expr?` becomes a `when` that gives back
  the failure. `Err(e)` binds the numeric code back out.
- Index assignment `xs[i] = v` rebuilds the list (Humble lists
  grow with `add`; there is no item assignment).
- Names that are Humble words (`at`, `empty`, `nothing`, `a`) gain
  a `_value`/`_case` suffix.

## Contracts

Both languages have both halves, so contracts cross intact:

- Numeric contracts that fit Tok's promise shape (pure task,
  number/list-of-number/record-of-numbers, linear comparisons)
  become real Tok clauses: `needs` → `promise`, `promises` →
  `ensures` with `the result` → `ret`. Tok's checker can prove
  them under `--prove` at zero runtime cost.
- Contracts outside that shape (text, choices, io tasks) become
  runtime checks in Tok that stop with
  `contract broken: needs ...`, plus a marker comment
  (`// humble-needs: ...`) so `tok2humble` restores the exact
  Humble words. A contract is never silently dropped.
- Tok `promise`/`ensures` become Humble `needs`/`promises`
  (conjunctions split into one line each).
- Tok `invariant` and `decreases` have no Humble equivalent yet;
  they are reported in a comment, not carried over.

## Ownership

Tok has no borrow checker (arena memory, value semantics), so
`lend`/`give` cannot be enforced in Tok output. `humble2tok`
passes the value and writes a marker
(`// humble-ownership: lend name`); `tok2humble` restores the
exact `lend`/`give`. The meaning is preserved in the round trip
and visible to a Tok reader, but Tok itself does not check it.

## Gaps (plain errors, named)

Tok → Humble: floats (`f64`, math builtins), closures/fn values,
`break`/`continue`, bitwise operators, `extern`/`export` C
interop, raw `ptr`/`addr`, arena mark/reset, `exit(code)`,
globals used inside tasks, writing a byte into text (`s[i] = c`),
catch-all `_` match arms, match/propagate inside a loop condition.

Humble → Tok: saying a list/record/maybe/outcome, `contains` on a
list of records/choices, comparing two lists of text, ordering a
choice, an empty list or `nothing`/`failed` with no kind anywhere
to infer from (add a kind note).

## Corpus

`corpus/humble100/` holds 100 varied Humble programs with expected
outputs, ready to transpile and hand over for Tok-side
verification. `corpus/generate_humble100.py` regenerates and
re-verifies them.
