# Lists

A list holds one kind of value. Items count from 1, like people
count: `item 1` is the first, and there is no item 0. Going past
the end is checked — at compile time when the size is known,
otherwise in the assembly with a plain message. Only a `changeable`
list can grow with `add`. `for each` walks the whole list.

```humble run
main:
    changeable names be a list of "Joel", "Erin"
    add "Angel" to names
    say how many in names
    say the first of names
    say item 2 in names
done
```

```output
3
Joel
Erin
```

```humble run
to total a numbers as list of number:
    changeable sum be 0
    for each number in numbers:
        set sum to sum + number
    done
    give back sum
done

main:
    say total(a list of 10, 20, 12)
done
```

```output
42
```

## Try it

Make a list of your three favourite foods and print each one with `for each`.

## Recap

Lists count from 1, grow only when changeable, and are bounds-checked.

Next: [Choices, maybe and outcome](09-choices-maybe-and-outcome.md)
