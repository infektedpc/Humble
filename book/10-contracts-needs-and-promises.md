# Contracts: needs and promises

A task can state a contract. `needs` says what must be true when
the task starts. `promises` says what will be true about
`the result` when it gives a value back.

The compiler **proves** simple contracts at compile time. Anything
it cannot prove becomes a check in the assembly that stops the
program with a plain message. A contract is never silently
skipped. This is Humble's step toward Rattle-style machine-checked
contracts, stated honestly: proving everything is roadmap, checking
everything is now.

```humble run
to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    give back "Hello, " + person
done

main:
    say greet("Joel")
done
```

```output
Hello, Joel
```

```humble run
to clamp a value and a low and a high:
    needs low is at most high
    promises the result is at least low
    promises the result is at most high
    if value is less than low:
        give back low
    done
    if value is more than high:
        give back high
    done
    give back value
done

main:
    say clamp(5, 1, 10)
    say clamp(99, 1, 10)
done
```

```output
5
10
```

## Try it

Add a contract to a task of your own, then break it on purpose and read the message.

## Recap

`needs` and `promises` are proved when possible and checked when not — never skipped.

Next: [Ownership: lend and give](11-ownership-lend-and-give.md)
