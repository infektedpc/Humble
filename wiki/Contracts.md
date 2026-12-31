# Contracts: needs and promises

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

`needs` is what a task requires; `promises` is what it guarantees
about `the result`. Simple contracts are proved at compile time.
Anything unproven becomes a check in the assembly that stops the
program with a plain message. A contract is never silently
skipped.

This is Humble's honest step toward Rattle-style machine-checked
contracts: proving everything is roadmap, checking everything is
now. Also checked: division by zero, overflow, bounds, exhaustive
`when`, and file outcomes that must be looked at.
