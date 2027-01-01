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
phase 4). `given` parameters transpile (Tok has no borrow checker,
so the word drops and the call-site `give` is kept as a comment);
`a copy of` has no Tok mapping yet and fails with a plain error
naming it, until the transpiler pass re-proves the corpus.
Unsupported constructs fail with a plain error naming the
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
  output. These live in `tests/test_transpilers.py`, along with
  closure/misc samples (callbacks, captures, handler arrays,
  break/continue, globals, struct copies, byte slices, contract
  helpers) that run with exact expected output.
- Angel's Tok corpus (`corpus/tok100/`, all 100 programs,
  including the float programs 081–090) transpiles Tok → Humble
  via `run_humble_crosscheck.py` and matches expected output
  exactly, 100/100.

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
| generated record `TokFloat {num, den}` + `humble_float_*` helpers | `f64` (Tok → Humble only; see Floats) |
| `use "file.hum"` | inlined (Tok `use` becomes `use "file.hum"` the other way) |
| (no bitwise words) | `& \| ^ ~ << >>` and `&= \|= ^= <<= >>=` become generated `humble_bit_*` helper tasks |
| checked `+ - *` (overflow stops) | wrapping i64 `+ - *`, unary `-`, `+= -= *=` become generated `humble_wrap_*` helper tasks |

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
- Closures and fn values are defunctionalised: each signature
  shape gets a generated record (`id` plus one maybe-field per
  capture) and a dispatch task that branches on the id. A
  top-level fn used as a value gets a wrapper closure. Captures
  that are changed (assigned, element-written, or passed to a
  parameter that changes its elements) are boxed in a one-field
  record, so the change is shared between the closure and the
  place that made it, across calls. Record captures copy at
  creation, as Tok values do.
- Globals used inside tasks are boxed into one generated
  `HumbleGlobals` record, created in `main` (initialisers run in
  order) and threaded as an extra parameter through the call
  graph; closures that need globals capture the box. Globals
  only `main` uses stay plain locals.
- `break`/`continue` become flag-transformed loops: the loop
  condition and the rest of each iteration are guarded by the
  flags, so nested loops and match arms behave as written.
- Shadowed names (a local over a global, a loop variable over a
  parameter, a match binding over a local) are renamed apart
  before translation, so each binding keeps its own storage.
- Tok struct/enum values copy; Humble records are shared. A
  generated copy task per record kind copies values flowing into
  a declaration, assignment, parameter, return, field, element,
  capture, or match/loop binding. List fields stay shared (slice
  semantics) and closure values stay shared.
- A slice/text parameter whose elements are changed is a
  writeback parameter: the caller passes a box holding the
  value, and the changed value is written back to the caller's
  variable, field, or element when the call returns. Plainly
  reassigning such a parameter disconnects it first (earlier
  element changes still write back), matching Tok.
- `[]u8` is Humble text and `u8` is a byte kind: `alloc(u8, n)`
  makes blank text, `s[i] = c` rebuilds the text with the new
  letter, `i64(s[i])` is the byte value, and char comparisons
  (`c < '0'`) compare byte values. Byte↔letter conversion covers
  printable ASCII plus tab, newline, return, and zero; other
  byte values stop with a contract error instead of guessing.
- Slice, record, maybe, and outcome equality compare piece by
  piece through generated helpers (float fields and elements
  compare through the float helpers, so NaN stays unequal to
  itself); text ordering (`<`, `<=`, ...) uses a generated
  ordering task. Bool prints as `true`/`false`.

## Bitwise operators and wrapping arithmetic

Tok numbers are signed 64-bit and wrap: `9223372036854775807 + 1`
is `-9223372036854775808`. Humble numbers are the same range but
checked — overflow stops the program. So `tok2humble` never emits
a bare numeric `+`, `-`, or `*` for Tok arithmetic; it emits calls
to generated helper tasks (`humble_wrap_add`, `humble_wrap_sub`,
`humble_wrap_mul`, `humble_wrap_neg`), and likewise
`humble_bit_and` / `or` / `xor` / `not` / `shl` / `shr` for
`& | ^ ~ << >>`. Compound assignments (`+=`, `&=`, `<<=`, …) go
through the same helpers, with the whole right-hand side as the
second value (`c += n & 1` adds the masked value). Only helpers
actually used are emitted.

The helpers split each value into unsigned 32-bit halves
(`humble_bit_lo` / `humble_bit_hi` / `humble_bit_join`;
multiply uses 16-bit limbs) and only do arithmetic that provably
fits, so they are exact for every i64, including the smallest:
`~x` is `-1 - x`, negating the smallest i64 gives itself, shift
counts are masked with `& 63` (`1 << 65` is `2`, `1 << -1` is the
smallest i64), and `>>` is arithmetic (the sign bit replicates:
`-16 >> 2` is `-4`). Integer literals wrap the same way:
`9223372036854775808` and `0x8000000000000000` are the smallest
i64, `0xffffffffffffffff` is `-1`. Conversions truncate:
`i32(x)` keeps the low 32 bits sign-extended, `u8(x)` the low
8 bits (`u8(-1)` is `255`).

Boundaries, plainly:

- `/` and `%` (and `/=`, `%=`) stay Humble checked division:
  dividing by zero stops in both languages, and smallest-i64
  divided by `-1` stops in Humble rather than wrapping.
- Arithmetic the transpiler itself generates for bookkeeping
  (the `+1` that turns a Tok 0-based index into a Humble 1-based
  place, the `-1` on a range end) stays checked Humble
  arithmetic; it is not Tok arithmetic and does not wrap.
- `i64(c)` where `c` is a byte of text (`s[i]`): a generated
  byte-value lookup gives the value. It is exact for tab,
  newline, return, and printable ASCII; other bytes (control
  or non-ASCII) stop with a contract error instead of guessing,
  as above.
- The `humble_` name prefix is reserved for generated helpers:
  `humble2tok` recognises calls to the bitwise/wrapping helpers
  and restores the Tok operator (`humble_bit_and(a, b)` becomes
  `(a & b)`), dropping the helper definition, so
  Tok → Humble → Tok gives the operators back.

## Floats (Tok → Humble)

Humble numbers are whole, by design, so `tok2humble` does not add a
float kind to the Humble compiler. Instead a Tok `f64` (and `f32`,
treated the same) becomes a generated Humble record
`TokFloat {num, den}` holding an **exact rational**, reduced by
gcd with `den > 0`, plus generated `humble_float_*` helper tasks.
Float literals, variables, parameters, returns, struct fields,
enum payloads, `!f64`, and float slices (`[]f64`, `alloc(f64, n)`)
all carry that record; a whole number mixed into float arithmetic
or passed where an `f64` is expected converts automatically, while
a float used where a whole number is needed is a plain error
telling you to write `i64(...)`.

- Arithmetic `+ - * / %`, unary `-`, and comparisons
  `== != < <= > >=` go through the helpers. Multiplication and
  division cross-cancel by gcd before multiplying, and comparison
  uses a Euclidean (continued-fraction) walk, so neither needs
  cross-products that overflow sooner than the values themselves.
- `den = 0` is infinity with the sign in `num` (`1.0/0.0` prints
  `inf`, `-1.0/0.0` prints `-inf`); `num = 0` with `den = 0` is
  NaN (`0.0/0.0`, `sqrt(-1.0)`), which compares unequal to
  everything, itself included. Zero is always normalised to `0/1`,
  so `-0.0` prints as `0.0`. `fmin`/`fmax` ignore a NaN argument
  and return the other, as C's do.
- Printing matches Tok: fixed six decimals, trailing zeros
  trimmed, but integral values keep `.0` (`7.0`, `0.3`,
  `3.333333`). The six-decimal rounding is half-to-even on the
  exact rational value.
- `f64(i64)` is exact; `i64(f64)` truncates toward zero (infinity
  saturates to the whole-number limit, NaN becomes 0).
  `floor`/`ceil`/`trunc`/`fabs` are exact. `round` is
  half-to-even, as the corpus pins down: `round(2.5)` is `2.0`
  and `round(3.5)` is `4.0` (likewise `round(-2.5)` is `-2.0`).
- `sqrt` scales its argument into `[1, 100)` by powers of 100,
  reads sixteen decimal digits, and runs a Newton integer-square-
  root iteration, giving a result accurate to about 10^-11 of the
  scaled value before scaling back — comfortably past the six
  printed decimals at ordinary magnitudes. `sqrt` of a negative
  is NaN, of infinity is infinity.
- `sin`/`cos`/`tan`/`exp`/`log`/`pow` remain plain named errors.

Honest limits: this is exact rational arithmetic, not binary
`f64`. `0.1 + 0.2` is exactly `0.3`; an exact decimal tie at the
seventh printed digit rounds half-to-even where a binary `f64`
might sit just either side of the tie and print the other way;
and results can differ from `f64` beyond the printed decimals.
The range is moderate: numerator and denominator must each fit a
whole number (i64). A literal whose reduced numerator or
denominator does not fit (a very long decimal, `1e30`, `1e-30`)
fails at transpile time with a plain error, and arithmetic that
grows the parts past the limit stops with Humble's checked
"a number grew too big to hold safely" — never silent wraparound.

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
- Tok loop `invariant` becomes a checker task with `needs`,
  run at the loop head each turn and once after the loop (unless
  the loop can `break`, or the invariant names the loop
  variable). `seen` in an invariant is the sum of the number
  elements (or range values) seen before the current turn.
  `each(xs) >= 0`-style promise clauses and `sum(xs)` become
  generated helper tasks. A struct `invariant` becomes a
  checker run when a value is made, passed, or given back —
  not after every field assignment, since a valid two-field
  update passes through a temporarily broken middle state.
  `decreases` is reported in a comment, not carried over.

## Ownership

Tok has no borrow checker (arena memory, value semantics), so
`lend`/`give` cannot be enforced in Tok output. `humble2tok`
passes the value and writes a marker
(`// humble-ownership: lend name`); `tok2humble` restores the
exact `lend`/`give`. The meaning is preserved in the round trip
and visible to a Tok reader, but Tok itself does not check it.

## Gaps (plain errors, named)

Tok → Humble: float `sin`/`cos`/`tan`/`exp`/`log`/`pow`,
`extern`/`export` C interop, raw `ptr`/`addr`, arena mark/reset,
`exit(code)`, match/propagate or an element-changing call inside
a loop condition, a closure with more than 5 parameters (a
Humble task takes at most 6 values, one being the closure
itself), a task with 6 parameters that also uses globals,
printing or comparing closures, a changed capture of a
changeable-marker parameter, `each(...)` outside a comparison,
`sum(...)` over kinds other
than numbers/floats, `seen` on a condition loop or over
non-number elements, and a closure parameter whose kind cannot
be told from its note, its expected fn type, or its body (add a
type note).

Known limits of the mapping (not errors): an element change is
visible through the variable, box, global, capture, or writeback
parameter it was made through, but not through a second alias of
the same slice (`ys := xs; ys[0] = 99` does not change `xs[0]`),
because Humble list index assignment rebuilds the list. A
partial printed line is flushed (gaining its newline) when a
task or closure returns, so a line split across a call boundary
comes out as two lines. Byte conversion is ASCII-only, as
above.

Humble → Tok: saying a list/record/maybe/outcome, `contains` on a
list of records/choices, comparing two lists of text, ordering a
choice, an empty list or `nothing`/`failed` with no kind anywhere
to infer from (add a kind note).

## Corpus

`corpus/humble100/` holds 100 varied Humble programs with expected
outputs, ready to transpile and hand over for Tok-side
verification. `corpus/generate_humble100.py` regenerates and
re-verifies them. `corpus/tok100/` is Angel's 100 Tok programs
for the reverse direction; `run_humble_crosscheck.py` there
transpiles each with `tok2humble`, runs it under Humble, and
byte-compares against the expected output.
