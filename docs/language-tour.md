# Language tour

Humble in five minutes. Principles, in order: **readability first,
then security, then speed.**

```humble run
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

```output
Hello, Joel
Hello, Joel
```

- Tasks read like sentences; filler words are dropped from headers.
- `let` cannot change; `changeable` can, with `set`.
- `needs` / `promises` are contracts: proved when possible,
  checked in the assembly when not, never skipped.
- `lend` keeps a value; `give` hands it over for good. A `given`
  parameter is one the task keeps, and `a copy of` makes a deep copy.

The rest of the core, each with runnable examples in `examples/`:

- Decisions and repeats: `if` / `otherwise`, `repeat while`,
  `repeat N times`, `repeat with i from 1 to 10`, `for each`.
- Text: join with `+`, `length of`, `letter 1 of`, `split`, `join`,
  `upper case of`, `trim`, `replace ... with ... in ...`.
- Lists count from 1 and are bounds-checked.
- Choices, maybe (`some` / `nothing`) and outcome
  (`worked` / `failed "reason"`), with exhaustive `when`.
- Records with named, kind-checked fields: `joel's name`.
- Files as outcomes; `the arguments`; modules with `use "file.hum"`.

Full detail: [reference](reference.md). Learn it properly:
[How to Program in Humble](../book/README.md).
