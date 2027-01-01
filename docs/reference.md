# Reference

Every form in Humble v0.3, exactly as the compiler accepts it.
Forms are shown in plain text; runnable programs are in the book
and the examples folder, where the test suite runs them.

## Program shape

- A program is tasks, records and choices plus one `main:`.
- Blocks end with a line that just says `done`.
- `#` starts a comment. Indentation is for humans.
- `use "file.hum"` lines come first and bring in that file's tasks,
  records and choices. Used files have no `main:`.

## Values and kinds

Kinds: `number` (signed 64-bit whole number), `text`, `truth`
(`yes`/`no`, also `true`/`false`), `list of KIND`, a choice name,
`maybe KIND`, `outcome KIND`, a record name. A kind can be said out
loud: `let name as maybe text be nothing`,
`to total a numbers as list of number:`.

- `let name be value` — cannot change.
- `changeable name be value` — change with `set name to value`.
- `say value` — print text, a number, a truth, or a choice case.
- `the arguments` — list of text given at start-up.
- `text of value` — a number or truth written out as text.

## Tasks

```text
to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    give back "Hello, " + person
done
```

- Header filler words (`a an the by with from for to in on`) drop out.
- At most 6 parameters. A parameter may be `changeable`; the caller
  must then pass a changeable value by its plain name. A parameter
  may be `given` (`a given child as Node`); the task keeps it, so
  the caller must `give` it, pass a fresh value, or pass a copy.
- `give back value` returns. Recursion works.
- Calls look like `greet(name)`, `divide(10, 2)`.

## Decisions and repeats

```text
if condition: ... otherwise if condition: ... otherwise: ... done
repeat while condition: ... done
repeat 5 times: ... done
repeat 5 times as i: ... done        (i counts 0, 1, 2, 3, 4)
repeat with i from 1 to 10: ... done (both ends included)
for each name in names: ... done
```

## Expressions

- `+ - * / %`, parentheses, unary minus. Division truncates toward
  zero; `%` is the remainder.
- Comparisons: `is`, `is not`, `is more than`, `is less than`,
  `is at least`, `is at most`, and `== != > < >= <=`.
- `and`, `or`, `not` — short-circuiting.
- Text: `+` joins, `length of word`, `word starts with "x"`,
  `word contains "x"`, `word is empty`, `word is not empty`,
  `letter 2 of word`, `the first letter of word`,
  `the last letter of word`, `letters 2 to 4 of word`,
  `split word by ","`, `join names with ", "`, `upper case of word`,
  `lower case of word`, `trim word`,
  `replace "old" with "new" in word`.

## Lists

```text
let names be a list of "Joel", "Erin"
let empty be an empty list of text
add "Angel" to names          (changeable lists only)
add "Angel" to bag's items    (through its owner; root changeable)
add "Angel" to item 1 in rows (through its owner; root changeable)
how many in names
the first of names / the last of names / item 2 in names
names contains "Erin" / names is empty
```

Items count from 1. There is no item 0. Bounds are checked at
compile time when the size is known, otherwise in the assembly.

## Choices, maybe, outcome

```text
choice Colour:
    red
    green
    blue
done

some value / nothing
worked value / failed "reason"
name is some / name is nothing / result worked / result failed

when favourite is:
    red: ...
    green: ...
    blue: ...
done
```

`when` must handle every case; a missing, duplicate or unknown
case is a compile-time error naming it. Case names may be
qualified: `Colour.green`.

## Records

```text
record Person:
    name is text
    age is a number
done

let joel be a Person with name "Joel" and age 40
joel's name
joel's home's city       (nested reads in one step)
the age of joel
set joel's age to 41     (changeable records only)
set the city of the home of item 1 in people to "Moved"  (through its owner)
```

Every field must be named exactly once, with the right kind.

## Files

```text
let contents be read the file "notes.txt"      (outcome text)
let written be write text to the file "copy.txt" (outcome truth)
```

The outcome must be looked at with `when`; bare use is an error.

## Ownership and contracts

- `lend name` borrows; `give name` moves. Use after `give` is a
  compile-time error. `a copy of name` is a deep copy. Compiling
  warns, in plain English, about second names, stored lends and
  shared mutation — the patterns v0.4 will refuse — while still
  running the program. See [ownership](ownership.md).
  (`given` and `copy` are contextual phrases, not reserved words.)
- `needs condition` and `promises condition` about `the result`.
  See [contracts and safety](contracts-and-safety.md).

## Words you cannot use as names

These are Humble's own words: to, main, needs, promises, let,
changeable, be, set, say, give, back, lend, if, otherwise, repeat,
while, times, as, done, is, not, and, or, empty, starts, contains,
length, of, more, less, than, at, least, most, yes, no, true,
false, result, list, each, item, how, many, letter, letters,
split, join, upper, lower, trim, replace, choice, when, some,
nothing, worked, failed, maybe, outcome, record, use, arguments.
The compiler tells you plainly if you try.

## Command line

```sh
./humble compile program.hum [-o program.s]   # write assembly
./humble build   program.hum [-o program]     # make an executable
./humble run     program.hum [-- words...]    # build and run it
```
