# Values that change, and values that do not

`let` names a value that cannot change. That is the safe default:
most values in a good program do not need to change, and the
compiler will stop you if you try. When a value truly needs to
change, say so out loud with `changeable`, and change it with `set`.

```humble run
main:
    let name be "Joel"
    let age be 40
    say name
    say age
done
```

```output
Joel
40
```

```humble run
main:
    changeable count be 0
    set count to count + 1
    set count to count + 1
    say count
done
```

```output
2
```

## Try it

Try setting a `let` value. Read the error: it tells you the line and how to fix it.

## Recap

`let` cannot change; `changeable` can, with `set`. Saying which is which is part of the program's meaning.

Next: [Numbers and arithmetic](03-numbers-and-arithmetic.md)
