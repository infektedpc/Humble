# Numbers and arithmetic

Numbers are whole numbers, from about minus nine quintillion to plus
nine quintillion. There are no fractions yet, on purpose: exactness
first. `+ - * / %` work as you expect; division gives a whole
number and `%` gives what is left over. Comparisons can be words
(`is more than`, `is at least`) or symbols (`>`, `>=`).

Arithmetic is checked in the assembly itself: dividing by zero, or
growing a number too big, stops the program with a plain message
instead of silently wrapping around.

```humble run
main:
    say 2 + 3 * 4
    say (2 + 3) * 4
    say 17 / 5
    say 17 % 5
done
```

```output
14
20
3
2
```

```humble run
main:
    let price be 6
    let people be 7
    say price * people
    say price is less than people
    say people is at least 7
done
```

```output
42
yes
yes
```

## Try it

Work out how many whole weeks are in 100 days, and how many days are left over.

## Recap

Whole numbers, checked arithmetic, comparisons in words or symbols.

Next: [Truth and decisions](04-truth-and-decisions.md)
