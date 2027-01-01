# Humble

A programming language for humans. It reads like plain English, it is
secure by default, and it compiles straight down to assembly — no virtual
machine, no garbage collector, no interpreter in the output path.

**Principles, in order: readability first, then security, then speed.**
If a feature would make programs harder to read, it does not go in, no
matter how clever it is.

## A taste

```humble
to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    give back "Hello, " + person
done

main:
    let name be "Joel"
    say greet(lend name)
    say greet(name)
done
```

That prints `Hello, Joel` twice. The `needs` and `promises` lines are a
contract: the compiler proves them when it can, and inserts a run-time
check when it cannot. It never silently skips one.

## Try it

You need Python 3 and a C compiler (`cc`) to assemble and link.

```sh
./humble run examples/greet.hum        # compile and run
./humble compile examples/greet.hum    # print the assembly it makes
./humble build examples/fizzbuzz.hum -o fizzbuzz && ./fizzbuzz
python3 -m unittest discover tests     # the test suite
```

The assembly is meant to be read: every task is a labelled block and
comments say what the Humble lines meant.

## What v0.3 can do

- Tasks (functions) with parameters and `give back`, including recursion
- `let` values that cannot change, `changeable` values that can
- `say` for text, numbers and yes/no answers
- `if` / `otherwise` / `otherwise if`, `repeat while`, `repeat N times`,
  `repeat with i from 1 to 10`
- Arithmetic `+ - * / %`, comparisons in words (`is more than`,
  `is at least`, ...) or symbols, text joining with `+`, `length of`,
  `starts with`, `contains`, `is empty`
- Contracts: `needs` (what a task requires) and `promises` (what it
  guarantees about `the result`)
- Ownership in plain words: `lend` a value to keep using it, `give` it
  away for good — using it afterwards is a compile-time error;
  `a given child` parameters a task keeps, and `a copy of` for a
  deep copy
- Lists: `a list of "Joel", "Erin"`, `an empty list of text`,
  `add "Angel" to names` (changeable lists only), `for each name in
  names:`, `how many in names`, `the first of names`, `item 2 in names`
  — items count from 1, like people count, and going past the end is
  checked (at compile time when the size is known, otherwise in the
  assembly with a plain message)
- Fuller text: `letter 2 of word`, `letters 2 to 4 of word`,
  `split word by ","`, `join names with ", "`, `upper case of word`,
  `lower case of word`, `trim word`, `replace "old" with "new" in word`
  (letters count from 1; plain ASCII for now)
- Choices, maybe and outcome: `choice Colour:` with cases `red`,
  `green`, `blue`; `some value` / `nothing`; `worked value` /
  `failed "reason"`. `when` looks inside and must handle every case —
  forgetting one is a compile-time error naming the missing case
- Files: `read the file "notes.txt"` gives an outcome (worked text or
  failed reason) and `write contents to the file "notes.txt"` gives an
  outcome too. File trouble never crashes the program, and the outcome
  must be looked at
- Records: `record Person:` with fields like `name is text` and
  `age is a number`; make one with `a Person with name "Joel" and
  age 40`, read `joel's name` or `the age of joel`, and change a field
  with `set joel's age to 41` when joel is changeable. Missing, extra
  or wrong-kind fields are compile-time errors naming the field
- Modules: `use "greetings.hum"` at the top of a file brings in its
  tasks, records and choices. Used files have no `main:` of their own;
  a missing file, a circle of uses, or a name declared in two files is
  a plain error naming the files
- `the arguments` is the list of words given to the program,
  `text of count` writes a number (or truth) out as text, and a task
  may take a `changeable` parameter it is allowed to change — the
  caller must pass a changeable value, checked at compile time

## Documentation

- [How to Program in Humble](book/README.md) — the book, beginner
  to advanced. Every program in it is run by the test suite.
- [Documentation](docs/README.md) — getting started, language
  tour, reference, contracts and safety, ownership, errors,
  assembly output, compiler internals, self-hosting, roadmap, FAQ.
- [Examples](examples/README.md) — 35 runnable programs, each one
  a test with its exact output recorded.
- [Tok ↔ Humble transpilers](docs/transpilers.md) —
  `./tools/humble2tok` and `./tools/tok2humble`, contracts intact
  both ways; all 35 examples and the 100-program corpus
  (`corpus/humble100/`) round-trip with exact output.
- [Wiki pages](wiki/Home.md) — ready to publish to the repository
  wiki; see [wiki/PUBLISHING.md](wiki/PUBLISHING.md).
- [SPEC.md](SPEC.md) — specification, Rust and Rattle mapping
  tables, honest gaps and the self-hosting roadmap.

## Stage 1 is complete, and stage 2 proves it

The compiler has been rewritten in Humble itself, like Tok.
[selfhost/lexer.hum](selfhost/lexer.hum) prints a `.hum` file's
tokens, [selfhost/parser.hum](selfhost/parser.hum) builds its syntax
tree and prints it indented (the parsing itself is the shared
[selfhost/syntax.hum](selfhost/syntax.hum) module), and
[selfhost/compiler.hum](selfhost/compiler.hum) is the assembly
writer: it checks kinds, ownership and contracts, follows `use`
files, and prints x86-64 assembly in stage 0's shape, run-time
helpers included ([selfhost/runtime.hum](selfhost/runtime.hum)).
The stage 1 compiler compiles every example and all 100 corpus
programs to the exact expected output. Stage 2 is the proof: stage 1
compiles `compiler.hum`, and the resulting compiler compiles
`compiler.hum` again to byte-identical assembly — the
Humble-written compiler compiles itself. (Its comments differ
slightly from stage 0's, so the fixpoint is stage 1 against
itself, not against the bootstrap.)

```sh
./humble run selfhost/lexer.hum -- examples/hello.hum
# line 2: word main
# line 2: symbol :
# line 3: word say
# line 3: text Hello, world!
# line 4: word done
./humble run selfhost/parser.hum -- examples/hello.hum
# program
#   main (line 2)
#     say (line 3)
#       text "Hello, world!" (line 3)
./humble build selfhost/compiler.hum -o humble1
./humble1 examples/hello.hum > hello.s && cc hello.s -o hello && ./hello
# Hello, world!
```

## Safety, in plain English

Errors say what is wrong and on which line, like:

```
Line 4: 'name' was already given away, so it cannot be used again.
Lend it instead of giving it if you still need it afterwards.
```

Checked for you: changing a value that is not changeable, using a value
after giving it away, unknown names, mixing numbers and text, dividing
by zero (checked in the emitted assembly), and numbers growing too big
(overflow is checked in the emitted assembly — no silent wraparound).

## Honest limits of v0.3

This is a growing core, not a finished language. Not yet: asking the
user for input, generics, abilities (traits), a full borrow checker
with lifetimes, dependent types or proof-carrying contracts, and
targets other than x86-64 Linux. The stage 1 compiler checks less
than stage 0 in places (contracts are checked at run time rather
than proved, and some kind mistakes stage 0 names plainly are only
caught later); stage 0 remains the reference for error messages.
Only values with a single provable owner are freed, and only
shallowly; shared or escaping values still leak, lists and records
are shared when named or lent (changing through one name is seen
through the others, with a plain warning that v0.4 will refuse
second names), and text work counts plain ASCII letters.
See [SPEC.md](SPEC.md) for the full picture and the
[roadmap](docs/roadmap.md), including writing the compiler in
Humble itself.

## Licence

GPL-3.0-or-later. See [LICENSE](LICENSE).
