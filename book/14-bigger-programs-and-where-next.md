# Bigger programs, and where next

You now have the whole core: values, decisions, repeats, tasks,
text, lists, choices, maybe, outcome, contracts, ownership,
records, files and modules (`use "other.hum"` brings in another
file's tasks, records and choices; see the examples folder).

Two bigger programs to read aloud. If you can follow them, the
language is doing its job.

```humble run
main:
    repeat with i from 1 to 15:
        if i % 15 is 0:
            say "FizzBuzz"
        otherwise if i % 3 is 0:
            say "Fizz"
        otherwise if i % 5 is 0:
            say "Buzz"
        otherwise:
            say i
        done
    done
done
```

```output
1
2
Fizz
4
Buzz
Fizz
7
8
Fizz
Buzz
11
Fizz
13
14
FizzBuzz
```

```humble run
to prime a number:
    if number is less than 2:
        give back no
    done
    changeable divisor be 2
    repeat while divisor * divisor is at most number:
        if number % divisor is 0:
            give back no
        done
        set divisor to divisor + 1
    done
    give back yes
done

main:
    repeat with n from 2 to 20:
        if prime(n):
            say n
        done
    done
done
```

```output
2
3
5
7
11
13
17
19
```

## Try it

Browse the examples folder: 35 runnable programs, each one a test. Pick one and change it.

## Recap

Humble is growing toward Rust's safety and Rattle's checked contracts, in plain English, straight to assembly. The compiler itself is being rewritten in Humble — the lexer already is. See the roadmap.
