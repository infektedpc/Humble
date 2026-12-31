# Tasks

A task is a named piece of work. Its header reads like a sentence:
`to greet a person:` has one parameter, `person`. Filler words
(`a`, `the`, `by`, `with`) are dropped, so `to divide a top by a
bottom:` has parameters `top` and `bottom`. `give back` returns a
value. Tasks can call themselves — that is recursion.

```humble run
to double a number:
    give back number * 2
done

main:
    say double(21)
    say double(double(5))
done
```

```output
42
20
```

```humble run
to factorial a number:
    if number is at most 1:
        give back 1
    done
    give back number * factorial(number - 1)
done

main:
    say factorial(5)
    say factorial(10)
done
```

```output
120
3628800
```

## Try it

Write a task `to square a number:` and use it three times.

## Recap

Tasks name work, take values, and give one value back.

Next: [Text](07-text.md)
