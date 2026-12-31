# Ownership: lend and give

Passing a value normally lends it: the caller keeps it and can use
it afterwards. `lend name` says that out loud. `give name` hands
ownership over for good; using the name afterwards is a
compile-time error in plain English. This is Rust's ownership idea
in human words, in its basic form: there are no lifetimes yet.

```humble run
to shout a word:
    give back word + "!"
done

main:
    let name be "humble"
    say shout(lend name)
    say name
done
```

```output
humble!
humble
```

```humble run
to shout a word:
    give back word + "!"
done

main:
    let name be "humble"
    say shout(give name)
done
```

```output
humble!
```

## Try it

Add a `say name` after the `give` and read the error. It suggests lending instead.

## Recap

Lend to keep, give to hand over. The compiler remembers which you did.

Next: [Records](12-records.md)
