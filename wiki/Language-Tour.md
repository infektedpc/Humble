# Language tour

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

- `let` cannot change; `changeable` can, with `set`.
- Decisions: `if` / `otherwise`. Repeats: `repeat while`,
  `repeat N times`, `repeat with i from 1 to 10`, `for each`.
- Lists count from 1 and are bounds-checked.
- Choices, maybe (`some`/`nothing`) and outcome
  (`worked`/`failed "reason"`) with exhaustive `when`.
- Records: `joel's name`. Files give outcomes. Modules:
  `use "file.hum"`.
- Contracts [[Contracts]]; ownership [[Ownership]].

The book in `book/` teaches all of it, chapter by chapter, with
tested programs.
