# Humble — language specification and roadmap

Version 0.3.0 (bootstrap compiler; stage 1 complete, stage 2 fixpoint proven). Licence: GPL-3.0-or-later.

Humble is a language for humans that aims at the feature set of Rust
(ownership, safety, native code) and of Rattle (Anthropic's Rust-like,
dependently typed language whose `requires`/`ensures` contracts are
machine-checked), while compiling straight down to assembly and staying
extremely readable. Those are the goals; this document separates what
v0.3 actually does from what is still roadmap. Nothing below claims a
feature exists before it does.

## Principles, in order

1. **Readability.** Programs read as plain English. No braces, no
   semicolons, no punctuation soup. If a beginner cannot read a program
   aloud and roughly follow it, the design is wrong.
2. **Security.** Safe by default: immutable unless declared
   `changeable`, ownership checked, contracts checked, arithmetic
   checked. Errors are plain English with line numbers.
3. **Speed.** Straight to native assembly, no VM, no GC, no interpreter
   in the output path. Speed never buys its way past 1 or 2.

## The language as implemented in v0.3

### Program shape

A program is a set of tasks plus one `main:`. Blocks end with a line
that just says `done`. `#` starts a comment. Indentation is for humans;
the compiler reads line by line.

```humble
to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    give back "Hello, " + person
done

main:
    let name be "Joel"
    say greet(lend name)
done
```

Task headers read like sentences: filler words (`a`, `an`, `the`, `by`,
`with`, `from`, `for`, `to`, `in`, `on`) are dropped, so
`to divide a top by a bottom:` has parameters `top` and `bottom`.
Because they are dropped, filler words cannot be parameter names:
`to copy from from to to:` declares no parameters at all, and using
`from` in the body is a plain error naming it as a filler word.
Rename instead, like `to copy a source to a target:`. A parameter may carry a plain type
note — `a word as text` — but usually the compiler works the kind out
from how the value is used. At most 6 parameters in v0.3. A parameter may be declared
`changeable` (`to grow a changeable items as list of text:`): the task
may then change it — add to the list, set a record's field, or set the
parameter itself — and the caller must pass a changeable value by its
plain name, checked at compile time. Ordinary parameters cannot be
changed. A parameter may instead be declared `given`
(`to add_child a changeable parent as Node and a given child as Node:`):
the task keeps it, so the caller must `give` it, pass a fresh value,
or pass `a copy of` it; a plain or lent name is a plain error. `given`
(and `copy`) are contextual phrases, not reserved words.

### Values

Kinds: **number** (signed 64-bit), **text**, **truth** (`yes`/`no`,
also `true`/`false`), **list of** another kind, a **choice** (below),
**maybe** another kind, **outcome** another kind, and a **record**
(below). There is no
floating point yet, on purpose: exactness first. A kind can be said
out loud where it helps: `a names as list of text` for a parameter,
`let name as maybe text be nothing` for a value.

- `let name be value` — cannot be changed afterwards.
- `changeable count be 0` — can be changed with `set count to ...`.
- Ordinary parameters cannot be set; declare the parameter
  `changeable` in the task header if the task should change the
  caller's value, or make a changeable copy for local work.
- `say value` prints text, a number, or `yes`/`no`, then a new line.
- `the arguments` is a list of text: the words given to the program
  when it was started, not counting the program's own name.
- `text of count` writes a number or truth out as text (`text of 42`
  is `"42"`, `text of yes` is `"yes"`), for building messages.

### Control flow

```humble
if count is more than 0:
    say "positive"
otherwise if count is 0:
    say "zero"
otherwise:
    say "negative"
done

repeat while count is more than 0: ... done
repeat 5 times: ... done
repeat 5 times as i: ... done        # i counts 0, 1, 2, 3, 4
# Warning: that counter starts at 0 but list items and letters count
# from 1, so `item i in names` fails on the first turn. Use
# `item (i + 1) in names`, or count from 1 with `repeat with i from 1`.
repeat with i from 1 to 15: ... done # i counts 1..15 inclusive
```

### Expressions

`+ - * / %` (division truncates toward zero; `%` is the remainder),
parentheses, comparisons in words or symbols (`is`, `is not`,
`is more than`, `is less than`, `is at least`, `is at most`, `>`, `<`,
`>=`, `<=`, `==`, `!=`), `and` / `or` / `not` (short-circuiting),
text joining with `+`, `length of word`, `word starts with "..."`,
`word contains "..."`, `word is empty` / `is not empty`, and task calls
like `divide(10, 2)`. Recursion works.

### Lists

```humble
changeable names be a list of "Joel", "Erin"
add "Angel" to names
say how many in names        # 3
say the first of names       # Joel
say item 2 in names          # Erin
for each name in names:
    say name
done
```

- A list holds one kind of value; mixing kinds is a plain error.
  `an empty list of text` starts empty and grows with `add`.
- **Items count from 1**, like people count: `item 1` is the first.
  There is no item 0. Going past the end is a compile-time error when
  the size is known, otherwise a bounds check in the assembly stops
  the program with a plain message naming the item and the size.
- Only a `changeable` list can grow with `add`; parameters cannot.
- Lists can be parameters (`as list of text`) and given back, and
  `lend`/`give` ownership applies as usual. Lists are shared when
  named or lent: adding through one name is seen through the others.
  A list with a single provable owner is freed at scope end
  (shallowly; see honest gaps). `a copy of names` is always a deep
  copy. Adding through an owner works: `add "x" to bag's items` and
  `add "y" to item 1 in rows`, when the root value is changeable.
- `names contains "Erin"`, `names is empty`, `the last of names` work
  as they read. A whole list cannot be `say`d; say its pieces.

### Fuller text

Letters count from 1, like list items, with the same bounds checking:

- `letter 2 of word`, `the first letter of word`,
  `the last letter of word` — one letter, as text.
- `letters 2 to 4 of word` — that piece of the text, both ends
  included. `letters 3 to 2 of word` is the empty piece.
- `split word by ","` — a list of text pieces. Empty pieces are kept:
  `"a,,b"` splits into `"a"`, `""`, `"b"`, and a trailing separator
  leaves an empty last piece. Splitting by empty text is an error.
- `join names with ", "` — one piece of text from a list of text.
- `upper case of word`, `lower case of word`, `trim word` (spaces,
  tabs and newlines off both ends),
  `replace "old" with "new" in word` (every occurrence).

Text work counts bytes, which equals letters only for plain ASCII.
That honesty note stays until real Unicode text lands.

### Choices, maybe and outcome

```humble
choice Colour:
    red
    green
    blue
done

let favourite be green
when favourite is:
    red:
        say "warm"
    green:
        say "go"
    blue:
        say "calm"
done
```

- A **choice** is a fixed set of cases, declared once. Case names can
  be used plainly (`green`) or qualified (`Colour.green`) when two
  choices share a case name. `say favourite` prints the case name,
  and choices compare with `is` / `is not`.
- A **maybe** is `some value` or `nothing` — the honest replacement
  for null. `name is some` and `name is nothing` ask which it is.
- An **outcome** is `worked value` or `failed "reason"` — the honest
  replacement for exceptions. `result worked` and `result failed`
  ask which it is. A failure always carries its reason in text.
- `when` looks inside any of the three and binds the value inside:
  `some person:`, `worked answer:`, `failed problem:`, `nothing:`.
  **Every case must be handled.** Forgetting one is a compile-time
  error naming the missing case; handling one twice, or naming a
  case that does not exist, is also a plain error. Nothing is
  silently ignored.
- A maybe/outcome cannot be `say`d directly, because it might not
  hold a value; look inside with `when` first. `nothing` and
  `failed ...` do not say what kind they would have held, so naming
  one needs a kind note: `let name as maybe text be nothing`.

### Files

```humble
let contents be read the file "notes.txt"
when contents is:
    worked text:
        say text
    failed problem:
        say "could not read: " + problem
done
let written be write contents_text to the file "copy.txt"
```

- `read the file "path"` gives an **outcome text**: the file's
  contents, or the system's reason it could not be read.
- `write text to the file "path"` gives an **outcome truth**: worked
  yes, or failed with the reason.
- File trouble never crashes the program. The outcome must be looked
  at: using either form as a bare statement is a compile-time error.

### Records

```humble
record Person:
    name is text
    age is a number
    tags is a list of text
    nickname is maybe text
done

changeable joel be a Person with name "Joel" and age 40 and tags a list of "humble" and nickname nothing
say joel's name
say the age of joel
set joel's age to 41
```

- A **record** bundles named fields, each with its kind said out loud:
  `name is text`, `age is a number`, `tags is a list of text`,
  `nickname is maybe text`, `favourite is Colour`, `friend is maybe
  Person`. Fields may be any kind, including lists, choices, maybe,
  outcome and other records.
- Making one names every field: `a Person with name "Joel" and age
  40`. Field order does not matter. A missing field, an extra field,
  a field given twice, or a value of the wrong kind is a compile-time
  error naming the field. Field values stop at `and`, so wrap a value
  that needs `and`/`or` in parentheses.
- Reading a field reads like English: `joel's name` or `the name of
  joel`, and nested reads work in one step: `joel's home's city`.
  Asking for a field the record does not have is a plain error
  listing its fields.
- `set joel's age to 41` (or `set the age of joel to 41`) changes a
  field, only when the record value is `changeable` (or a changeable
  parameter). Records can be parameters, given back, and held in
  lists; `lend`/`give` ownership applies as usual. Like lists,
  records are shared when named or lent. A record with a single
  provable owner is freed at scope end (shallowly). Setting through
  an owner works: `set the city of the home of item 1 in people to
  "Moved"`, when the root value is changeable.
- A whole record cannot be `say`d or compared with `is`; say and
  compare its fields.

### Modules

```humble
use "greetings.hum"

main:
    let joel be a Person with name "Joel" and age 40
    say greet(lend joel)
done
```

- `use "file.hum"` at the top of a file (before anything else) brings
  in that file's tasks, records and choices. The path is relative to
  the file doing the using, so used files can use files beside
  themselves.
- A used file has no `main:`; only the program file does. Each file
  is brought in once, in the order uses are written, depth first, so
  the merged program and its assembly are deterministic.
- A missing file, a circle of files using each other, a `main:` in a
  used file, or the same task/record/choice declared in two files is
  a plain error naming the files involved. Errors inside a used file
  name that file and its line.

### Ownership: lend and give

Passing a value normally lends it. Two explicit forms:

- `lend name` — borrow: the caller keeps the value and can use it after.
- `give name` — move: ownership hands over; using `name` afterwards is
  a compile-time error in plain English. Setting a fresh value into a
  `changeable` name revives it.
- `a given child` in a task header — the task keeps that parameter;
  callers must give it (see task headers above).
- `a copy of name` — a deep copy: lists, records, maybe/outcome boxes
  and text inside are copied too, so the copy can change freely.

v0.3 checks moves in straight-line order and conservatively across
blocks. There are no lifetimes yet (see roadmap), and lists and
records are still shared when named or lent: a second name sees
changes through the first, and a lent value can still be stored in
a list or record. That is a real limit, stated plainly — and now
warned about plainly too. v0.4 ownership phases 2-3 print
a warning, and still compile and run the program, for each
pattern v0.4 will refuse: a second name for a list/record/box
(bare or through a field/item), storing a lent value, using a
value after storing it, changing through a second name, giving
back a lent value, and passing one value changeably and also as
another argument. Warnings look like:

```text
Line 3: warning: this will be an error in v0.4: 'same' would be a second name for the list 'names', and a list has one owner. Lend it for a look, give it to hand it over, or write 'a copy of names' for a second list.
```

Text never warns (it will be counted invisibly, decision D4), and
storing a local does not warn: in v0.4 storing hands it over.
Examples, the corpus, the book and the self-hosted compiler are at
zero warnings except one book snippet (ch11) that teaches the
pattern and quotes its warning. Stage 1 emits the same warnings
(as assembly comments, its only voice) and the same shallow frees
as stage 0, and the stage-2 fixpoint still passes byte-identical.
Phase 4, not yet done, turns the warnings into errors and bumps
the version to v0.4.0. Design and phases:
`docs/v04-ownership-design.md`.

### Contracts: needs and promises

```humble
to divide a top by a bottom:
    needs bottom is not 0
    promises the result is at least 0
    give back top / bottom
done
```

- `needs` is checked on entry; `promises` is checked about
  `the result` before every `give back`.
- The compiler **proves** simple contracts at compile time: constant
  contracts, tautologies, `needs` satisfied by literal arguments (or
  immutable `let` values) at every call site, `promises ... starts
  with` when the returned text is built starting with that prefix, and
  a few similar shapes. Proven contracts emit only an assembly comment.
- Anything it cannot prove gets a **run-time check in the assembly**
  that prints e.g. `Contract broken in divide: needs bottom is not 0
  (line 6)` and exits nonzero. A contract is never silently skipped.

This is deliberately weaker than Rattle's machine-checked dependent
types; it is the honest current step toward them (see mapping table).
Contracts can talk about lists and text too: `needs how many in
names is more than 0` is proved when callers pass known lists, and
checked at run time otherwise — never skipped.

### Checked arithmetic

Division by zero and signed overflow (add, subtract, multiply, negate,
and the `INT_MIN / -1` corner) are checked in the emitted assembly and
stop the program with a plain message instead of wrapping silently.

### Errors

All compile errors are plain English with a line number, e.g.
`Line 3: 'count' is not changeable, so it cannot be set. Declare it
with 'changeable count be ...' if it needs to change.`

## How v0.3 compiles

The bootstrap compiler is Python 3, standard library only
(`humble.py`). It emits commented, human-readable x86-64 GAS assembly;
`cc` assembles and links it. Text values are a length followed by the
letters; a list is a count, room to grow, and a pointer to its items;
a maybe/outcome is a tag and the value inside; a choice is its case
number; a record is one 8-byte slot per field in declaration order. Helpers for text, lists and files are hand-written assembly
using only the C library for printing, memory and files. Values
with a single provable owner (fresh joined text, lists, records
and boxes that never escape their task) are freed at scope end,
on `give back`, and when a changeable name is set to a fresh
value; freeing is shallow in this phase, so nested/shared values
still leak (a known gap, shrinking by design).

Sample of the emitted assembly for `examples/greet.hum`:

```asm
humble_greet:  # to greet(person)
    pushq %rbp
    movq %rsp, %rbp
    subq $16, %rsp  # room for named values
    movq %rdi, -16(%rbp)  # parameter person
    # contract proven at compile time: needs person is not empty
    # give back ...
    leaq .Ltext_0(%rip), %rax
    pushq %rax
    movq -16(%rbp), %rax
    movq %rax, %rsi
    popq %rdi
    call humble_concat  # join two pieces of text
    movq %rax, -8(%rbp)  # this is 'the result'
    # contract proven at compile time: promises the result starts with "Hello"
    movq -8(%rbp), %rax
    jmp .Lgreet_done
```

Output is deterministic: same source, same assembly, byte for byte.

## Rust features — mapping

| Rust | Humble | status |
|---|---|---|
| `fn` | `to greet a person:` | done |
| `let` / `let mut` | `let` / `changeable` | done |
| move | `give name` | done, straight-line + conservative blocks |
| borrow `&x` | `lend name` | basic; no lifetimes yet |
| borrow checker / lifetimes | — | roadmap |
| `i64`, `String`, `bool` | number, text, truth | done (joined text leaks) |
| `Vec<T>` | list of T | done v0.2; shared when named, single-owner lists freed shallowly |
| `if/else`, `while`, `for` | `if/otherwise`, `repeat while/with` | done |
| `struct` | records | done v0.3 |
| `enum`, `Option`, `Result` | choices, maybe, outcome | done v0.2 |
| `match` | `when ... is:` with every case handled | done v0.2 |
| generics | — | roadmap |
| traits | abilities (planned wording) | roadmap |
| checked arithmetic in debug | always checked | done |
| modules / crates | `use "file.hum"` | done v0.3; no crates/packages yet |
| file IO with `Result` | read/write the file, outcome | done v0.2 |
| native code, no GC | straight to assembly | done (x86-64 Linux) |
| macros | — | deliberately not planned; readability first |

## Rattle features — mapping

| Rattle | Humble | status |
|---|---|---|
| `requires` contract | `needs` | done |
| `ensures` contract | `promises` about `the result` | done |
| contracts machine-checked | simple prover + run-time checks | partial, honest subset |
| dependent types | — | roadmap; needs choices + proof terms |
| Rust-like ownership/safety | lend/give, immutable by default | basic version done |
| proof failure = compile error | unproven = run-time check, never skipped | current compromise, stated |

The long-term direction is to grow the prover until run-time contract
checks are the rare exception, without ever making contracts harder to
read than `needs bottom is not 0`.

## Honest gaps in v0.3

- No maps or generics. No asking the user for input yet (arguments
  and files work). Lists of lists need parentheses in a literal:
  `a list of (a list of 1), (a list of 2)`.
- No lifetimes or full borrow checker; moves are checked simply.
- Contracts are proved only in simple cases; the rest are run-time
  checks. No dependent types, no proof terms, no SMT solver.
- Only values with a single provable owner are freed, and only
  shallowly (a list's items, a record's fields and a box's payload
  are not freed yet); shared or escaping values still leak. Lists
  and records are shared when named or lent, so
  changing through one name is seen through the others. `length of` and letter counting count
  bytes, which equals letters only for plain ASCII.
- One target: x86-64 Linux, assembled/linked via `cc`. At most 6
  parameters per task. No optimiser; the assembly is straightforward
  rather than fast, by design (readability first).
- The bootstrap compiler is Python; it is a means to an end (below).

## Roadmap, including self-hosting

Like Tok, Humble should end up written in Humble. Explicit stages:

- **Stage 0 — bootstrap compiler (this, now v0.3).** Python stdlib compiler,
  examples, tests. Proves the language core and the assembly output.
- **Stage 1 — Humble-in-Humble compiler (complete).** The compiler
  rewritten as a Humble program, compiled by stage 0: lexer
  (`selfhost/lexer.hum`), parser (`selfhost/parser.hum` over the
  shared `selfhost/syntax.hum`), and assembly writer
  (`selfhost/compiler.hum`, run-time helpers as data in
  `selfhost/runtime.hum`). It works out kinds as stage 0 does,
  checks ownership and unknown names, follows `use` files, checks
  contracts at run time, and compiles every example and all 100
  corpus programs to the exact expected output.
- **Stage 2 — self-compile proof (done).** Stage 1 compiles
  `compiler.hum` and the result compiles `compiler.hum` again to
  byte-identical assembly (a fixpoint; comments differ slightly
  from stage 0, so this is stage 1 against itself). Humble can now
  be developed in Humble; stage 0 is the bootstrap seed.

Language features self-hosting needs, in priority order:

1. [x] **Text handling** — letter access, slicing, split/join,
   case/trim/replace (v0.2). A compiler is mostly text.
2. [x] **Lists** — growable lists of values (tokens, lines, symbols),
   with `for each` repetition in plain words (v0.2).
3. [x] **Choices with maybe and outcome** — token kinds, syntax tree
   nodes, and honest error handling instead of crashes, with `when`
   handling every case (v0.2).
4. [x] **File reading and writing** — read source files, write
   assembly, errors as outcomes (v0.2).
5. [x] **Records (structs)** — named bundles for tokens, symbols,
   tasks (v0.3; the stage 1 lexer holds tokens in a `Token` record).
6. [x] **Modules / multiple files** — `use "file.hum"`, so the
   compiler is not one huge file (v0.3).
   Small features the lexer needed, also v0.3: `the arguments`,
   `text of` a number, changeable parameters, and the `\r` escape.
   Writing the lexer also found and fixed a parser bug: a nested
   `if` closed by `done` no longer steals an outer `otherwise`.
7. Then, for the wider Rust/Rattle goals: generics, abilities
   (traits), lifetimes and a real borrow checker, stronger contract
   proving toward dependent types, more targets (ARM64 first), and an
   optimiser that never sacrifices readable output by default.

Design choices that keep that path open:

- Line-oriented grammar with a tiny keyword set — a Humble-written
  parser stays small and readable.
- Deterministic assembly output — the stage-2 proof can compare bytes.
- Explicit value kinds internally and no hidden runtime — the
  self-hosted compiler needs no magic to emit.
- The compiler only writes text (assembly), never binary blobs — file
  writing of text is all stage 1 needs from the host.
- No features that only a Python host could implement; everything
  so far is expressible in the planned Humble feature set above.
