# Humble

A programming language for humans. It reads like plain English, it
is secure by default, and it compiles straight down to assembly —
no virtual machine, no garbage collector, no interpreter in the
output path.

**Principles, in order: readability first, then security, then
speed.**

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

Start with [[Getting-Started]], take the [[Language-Tour]], or
read the book, *How to Program in Humble*, in the repository's
`book/` folder. Every program in the book, docs and wiki is run by
the test suite.

Status, honestly: v0.3, a growing core. The compiler is being
rewritten in Humble itself; the lexer and parser already are. Licence:
GPL-3.0-or-later.
