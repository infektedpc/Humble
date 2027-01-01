# Appendix: the whole language on a few pages

For quick looking-up: Humble's own words, the kinds, every
statement form, the error messages and their fixes, and where to go
next — version 0.3.0 exactly. Full detail is in `docs/`; the
[book contents](README.md) restarts the book.

## Words you cannot use as names

You cannot name a value, task, record or choice with any of these;
the compiler tells you plainly if you try. Pick another name.

```text
to, main, needs, promises, let, changeable, be, set, say, give,
back, lend, if, otherwise, repeat, while, times, as, done, is, not,
and, or, empty, starts, contains, length, of, more, less, than, at,
least, most, yes, no, true, false, result, list, each, item, how,
many, letter, letters, split, join, upper, lower, trim, replace,
choice, when, some, nothing, worked, failed, maybe, outcome,
record, use, arguments
```

In a task header, filler words (`a`, `an`, `the`, `by`, `with`,
`from`, `for`, `to`, `in`, `on`) drop out, so `to divide a top by a
bottom:` has parameters `top` and `bottom`.

## The kinds of value

The compiler works a value's kind out from its use, but you can say
it out loud: `let name as maybe text be nothing`,
`to total a numbers as list of number:`.

- `number` — a signed 64-bit whole number; no decimals yet.
  Overflow and division by zero stop with a plain message.
- `text` — text in double quotes, joined with `+`. Letter counting
  counts bytes, equalling letters only for plain ASCII.
- `truth` — `yes` or `no` (also `true` or `false`).
- `list of KIND` — an ordered list of one kind, such as
  `list of text`. Items count from 1; there is no item 0.
- A choice name, such as `Colour` — one of a fixed set of cases;
  qualify as `Colour.green` when two choices share a case name.
- `maybe KIND` — `some value` or `nothing`, instead of null.
- `outcome KIND` — `worked value` or `failed "reason"`, instead of
  exceptions; a failure always carries its reason as text.
- A record name, such as `Person` — named fields, each of any kind,
  including lists, choices, maybe, outcome and other records.

A whole list, record, maybe or outcome cannot be `say`d; say its
pieces, or look inside with `when`. A choice case prints its name.

## Every statement form

A program is tasks, records and choices, plus one `main:`. Blocks
end with a line that just says `done`, `#` starts a comment, and
indentation is for humans. Each form below is one line of
explanation; the chapters show them working.

```text
use "file.hum"            bring in a file's tasks/records/choices (first; it has no main:)
to greet a person: ... done   declare a task (at most 6 parameters; each may be changeable/given/kind-noted)
main: ... done            where the program starts (exactly one)
record Person: ... done   declare a record; field lines name kind
choice Colour: ... done   declare a choice; lines name cases
needs condition           contract checked when a task starts
promises condition        contract about the result, checked before give back
let name be value         unchangeable value (or let name as KIND be value)
changeable name be value  value that can change
set name to value         change it; also revives a given-away name
set joel's age to 41      change a changeable record's field
say value                 print text/number/truth/choice case + new line
give back value           return from a task (promises checked first)
greet(lend name)          call a task as a statement
add "Angel" to names      grow a changeable list
add "Angel" to bag's items  grow a list through its owner (root changeable)
if condition: ... done    block only when the condition holds
otherwise if condition:   next test in an if
otherwise:                block when no earlier test held
repeat while condition: ... done   repeat while it holds
repeat 5 times: ... done  repeat a counted number of times
repeat 5 times as i: ... done      i counts 0, 1, 2, 3, 4 (items count from 1: item (i + 1), not item i)
repeat with i from 1 to 10: ... done  both ends included
for each name in names: ... done   once per list item
when favourite is: ... done   look inside choice/maybe/outcome; every case handled
```

Expressions inside those statements: `+ - * / %`, parentheses
(division truncates toward zero; `%` is the remainder), comparisons
in words or symbols (`is`, `is not`, `is more than`, `is less than`,
`is at least`, `is at most`, `== != > < >= <=`), short-circuiting
`and`/`or`/`not`, calls like `divide(10, 2)`, `lend name` (borrow),
`give name` (hand ownership over), `a copy of name` (deep copy),
`joel's home's city` (nested field read), `the arguments`, and
`text of value`. Text: `length of word`, `word starts with "x"`,
`word contains "x"`, `word is empty`, `letter 2 of word`,
`the first letter of word`, `the last letter of word`,
`letters 2 to 4 of word`, `split word by ","`, `join names with ", "`,
`upper case of word`, `lower case of word`, `trim word`,
`replace "old" with "new" in word`. Lists: `a list of "Joel", "Erin"`,
`an empty list of text`, `how many in names`, `the first of names`,
`the last of names`, `item 2 in names`, `names contains "Erin"`,
`names is empty`. Records: `a Person with name "Joel" and age 40`
(every field exactly once), read as `joel's name` or `the age of joel`.
Files: `read the file "notes.txt"` (outcome text) and
`write text to the file "copy.txt"` (outcome truth); using either
bare, without looking at the outcome, is a compile-time error.

## Error messages: meaning and fix

Every compile error is plain English with a line number, most
saying how to fix it; errors in a used module name that file too
(`Line 3 in greetings.hum: ...`). Read the message slowly — it is
the explanation, not a code to look up.

**Names and values**

- `'name' was already given away, so it cannot be used again.` You
  used a value after `give` handed ownership over. Fix: `lend` it
  if you still need it, or `set` a fresh value to revive the name.
- `'count' is not changeable, so it cannot be set.` A `let` value
  cannot change. Fix: declare `changeable count be ...`, or make a
  changeable copy. An ordinary parameter says so too; declare it
  `changeable` in the task header if the task should change the
  caller's value.
- `'letter' is a Humble word, so it cannot be a name.` Fix: pick
  another name (list above).
- Unknown name/task: the error names what it could not find. Fix:
  spelling, declaration before use, or a missing `use`.

**Kinds**

- Mixing kinds (adding text and a number) names both. Fix: convert
  deliberately — `text of count` — or use the expected kind.
- A list of mixed kinds, or `add` of the wrong kind: a list holds
  one kind; make every item that kind.
- Saying a whole list/record/maybe/outcome is refused. Fix: `when`
  to look inside, or `say` the pieces.

**Bounds**

- `item 0` does not exist; items and letters count from 1. The
  first is `item 1`.
- Past the end of a list or text: compile-time error when the size
  is known, else a run-time message naming item and size. Fix:
  check `how many in names` / `length of word`, or use `for each`.

**Choices, maybe, outcome**

- `when` missing a case names it; duplicates and unknown cases are
  named too. Fix: every case exactly once — nothing silently ignored.
- `nothing` / `failed ...` without a kind note: neither says what
  kind it would have held. Fix: `let name as maybe text be nothing`.

**Records and modules**

- Missing, extra, duplicate or wrong-kind field is named. Fix:
  every field exactly once, with its kind of value.
- Unknown field lists the record's fields. Fix: use one, or add it.
- Missing module, a circle of `use`s, `main:` in a used file, or a
  name declared twice names the files. Fix: path is relative to the
  using file; break the circle; `main:` lives in the program only.

**Run-time stops**

Checks that can only happen while running stop the program with a
plain message and nonzero exit, never a quietly wrong answer. A
broken contract prints `Contract broken in divide: needs bottom is
not 0 (line 6)` — fix the caller so `needs` holds, or the task so
`promises` holds; contracts are proved when possible, run-time
checked otherwise, never skipped. Division by zero, overflow and
unprovable bounds stop likewise: guard with `if` or a contract.

File trouble is not an error: reading/writing gives an outcome,
`worked` or `failed` reason, and your program decides. If a read
keeps failing, print the `failed` reason — the system's own
explanation, usually naming the real problem, such as a wrong path.

## Where to go next

First, `docs/`: the reference lists every form exactly as the
compiler accepts it; other pages cover contracts and safety,
ownership, errors and the command line (`./humble compile`,
`./humble build`, `./humble run`, words after `--` becoming the
program's arguments). `SPEC.md` separates what v0.3.0 does from the
roadmap, mapping Humble against Rust and Rattle honestly, gaps
included: no maps or generics, no lifetimes or full borrow checker,
contracts proved only in simple cases, only single-owner memory
freed yet, one
target (x86-64 Linux), at most 6 parameters per task.

Second, `examples/`: complete programs — greetings, countdowns,
FizzBuzz, lists, choices, contracts, records, files, a bank
account — each run by the test suite with exact output checked.
Read them, run them, change them, and predict the new output before
running: still the fastest way to learn.

Third, `selfhost/`: the compiler written in Humble itself. The
lexer prints a `.hum` file's tokens with line numbers; the parser
builds its syntax tree and prints it indented; the assembly
writer checks a program and prints its assembly. All are tested
exactly against the examples and the 100-program corpus, and the
compiler compiles itself to byte-identical assembly. Beyond
that: generics, abilities,
lifetimes, stronger contract proving, more targets, and an
optimiser that never sacrifices readable output by default.

Best next step, though: a small program of your own that you
actually want, in sentences you can read aloud. Stuck? The error
message is the first teacher, this appendix the second, and the
[book contents](README.md) leads back to the chapter that explains
it properly.
