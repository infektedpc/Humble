# Choices, maybe and outcome

A **choice** is a fixed set of cases. A **maybe** is `some value` or
`nothing` — the honest replacement for null. An **outcome** is
`worked value` or `failed "reason"` — the honest replacement for
exceptions. `when` looks inside any of them, and **every case must
be handled**: forgetting one is a compile-time error naming the
missing case.

```humble run
choice Colour:
    red
    green
    blue
done

main:
    let favourite be green
    when favourite is:
        red:
            say "warm"
        green:
            say "go"
        blue:
            say "calm"
    done
done
```

```output
go
```

```humble run
to divide a top by a bottom:
    if bottom is 0:
        give back failed "cannot divide by zero"
    done
    give back worked top / bottom
done

main:
    when divide(10, 2) is:
        worked answer:
            say answer
        failed problem:
            say problem
    done
    when divide(10, 0) is:
        worked answer:
            say answer
        failed problem:
            say problem
    done
done
```

```output
5
cannot divide by zero
```

## Try it

Delete one case from the colour example and read the error. It names what you forgot.

## Recap

Choices, maybe and outcome make every possibility visible, and `when` handles them all.

Next: [Contracts: needs and promises](10-contracts-needs-and-promises.md)
