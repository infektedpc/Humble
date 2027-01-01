# Errors

Every compile error is plain English with a line number, and most
say how to fix it. Errors inside a used module name that file too:
`Line 3 in greetings.hum: ...`.

## The catalogue, by kind

**Names and values**

- `'keep' keeps items, so it must be given, not lent. Write 'give
  names', pass a fresh value, or pass 'a copy of names'.` A `given`
  parameter is kept by the task, so a plain or lent name will not do.
- `'name' was already given away, so it cannot be used again. Lend
  it instead of giving it if you still need it afterwards.`
- `'count' is not changeable, so it cannot be set. Declare it with
  'changeable count be ...' if it needs to change.`
- `'letter' is a Humble word, so it cannot be a name.` — pick
  another name; the full list is in the [reference](reference.md).
- Unknown name or task: the error names what it could not find.

**Kinds**

- Mixing kinds, like adding text and a number, names both kinds.
- A list holding mixed kinds, or `add` of the wrong kind.
- Saying a whole list, record, maybe or outcome: look inside with
  `when`, or say the pieces.

**Bounds**

- `item 0` does not exist; items count from 1.
- Going past the end of a list or text: compile-time error when
  the size is known, otherwise a plain run-time message naming
  the item and the size.

**Choices, maybe, outcome**

- `when` missing a case names the missing case. Duplicate and
  unknown cases are named too.
- `nothing` or `failed ...` without a kind note: add one, like
  `let name as maybe text be nothing`.

**Records and modules**

- Missing, extra, duplicate or wrong-kind record field, named.
- Unknown field lists the fields the record does have.
- Missing module file, a circle of `use`s, `main:` in a used file,
  or a name declared in two files: both files are named.

**Run-time stops (in the assembly, plain messages)**

- Contract broken: `Contract broken in divide: needs bottom is
  not 0 (line 6)`, exit nonzero.
- Division by zero and number overflow stop with a plain message
  instead of wrapping.
- Bounds checks that could not be proved at compile time.

**File trouble is not an error.** Reading or writing a file gives
an outcome — `worked` value or `failed` reason — and the program
decides what to do. See [the book](../book/13-files-and-arguments.md).
