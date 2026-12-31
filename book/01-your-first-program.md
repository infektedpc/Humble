# Your first program

Every Humble program has a `main:` part. That is where it starts.
Lines that start with `#` are comments for people; the compiler
ignores them. A block ends with a line that just says `done`.
`say` prints a value and moves to a new line.

```humble run
main:
    say "Hello, world!"
done
```

```output
Hello, world!
```

```humble run
main:
    say "Humble reads like English."
    say 42
    say yes
done
```

```output
Humble reads like English.
42
yes
```

## Try it

Change the greeting to your own name, then add a second `say` line.

## Recap

You have written, compiled and run a Humble program. It became assembly, then a native executable — no interpreter ran it.

Next: [Values that change, and values that do not](02-values-that-change-and-values-that-do-not.md)
