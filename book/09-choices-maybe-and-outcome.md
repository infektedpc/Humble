# Choices, maybe and outcome

Many real things come in a small set of possibilities. A traffic
light is red, amber, or green, never purple. A person may have a
nickname, or may not. A calculation may work, or may fail for a
reason worth explaining. Programs that pretend otherwise, that
assume the nickname always exists and the division always works,
are programs that crash on exactly the day someone needed them.

This chapter teaches three honest ways to say what can happen. A
**choice** is a fixed set of cases, declared once. A **maybe** is
`some value` or `nothing`: a value that might be there, and might
not. An **outcome** is `worked value` or `failed "reason"`: a job
that either succeeded, or failed and can say why. One tool,
`when`, looks inside all three, and it insists that **every case
must be handled**. Forgetting one is a compile-time error naming
the missing case. Nothing is silently ignored.

That insistence is the heart of the chapter: a friend checking
you have packed everything before a trip. Read each program
slowly and guess its output.

## Choices: a fixed set of cases

Why declare a choice instead of using text like `"red"` and
`"green"`? Because text can say anything, including `"gren"` by
typo, and the compiler cannot know you meant a colour. A choice
can only ever be one of its declared cases. A typo becomes a plain
error at compile time, not a mystery at run time, and everyone
reading the program can see the full set of possibilities in one
place.

You declare a choice by naming it and listing its cases, one per
line, ending with `done`. Case names start with a small letter,
like ordinary values, while the choice name starts with a capital,
like a kind. After that, `let favourite be green` makes a value of
that choice, and the compiler knows `green` is one of its cases.

`when favourite is:` then looks at the value and runs exactly one
block: the block for the case the value actually is. Each case
name is followed by a colon, and the lines under it run only for
that case. Every case must appear. Leave one out and the compiler
stops you, naming the case you forgot, before the program ever
runs. That is exhaustive handling, and it means a new case added
later will point at every `when` that needs a decision, instead of
slipping past unnoticed.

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

Only the `green` block ran. The others are promises about the
other cases, written down and checked, so the program is ready
for any colour it might be given.

## Saying, comparing, and qualifying cases

A choice value can be said, and `say favourite` prints the case
name. Choices also compare with `is` and `is not`, which is handy
for a quick single question where a full `when` would be more
than you need. Use `when` when every case needs its own behaviour,
and a comparison when you only care about one case.

Sometimes two choices share a case name, so a plain `red` would
be ambiguous. Qualify it with its choice name: `Colour.green`
says exactly which green you mean. Qualifying is always allowed;
use it whenever it removes doubt.

Choices work beautifully with tasks. A task can receive a choice,
decide with `when`, and give back an answer for every case. The
exhaustive check still applies inside the task, so no case can be
forgotten there either.

```humble run
choice Colour:
    red
    green
    blue
done

choice Light:
    stop
    wait
    go
done

to advice for a light:
    when light is:
        stop:
            give back "stay put"
        wait:
            give back "get ready"
        go:
            give back "off you go"
    done
done

main:
    let favourite be Colour.green
    say favourite
    say favourite is green
    say favourite is not red
    say advice(go)
    say advice(stop)
done
```

```output
green
yes
yes
off you go
stay put
```

## Maybe: some value, or nothing

A **maybe** is the honest replacement for null, the invisible
nothing that other languages let slip into places expecting a
value, where it later causes crashes far from its source. Humble
has no null. If a value might be missing, its kind says so:
`maybe text` means either some text, or nothing. The possibility
of absence is written in the open, where every reader and the
compiler can see it.

You make one with `some value`, like `some "Joel"`, or with
`nothing`. Here is a wrinkle worth understanding: `nothing` alone
does not say what kind of value it would have held, so naming one
needs a kind note, like `let name as maybe text be nothing`. That
note is not bureaucracy. It is the information the compiler needs
to check the rest of your program, and it tells the reader what
sort of thing is missing.

You can ask a maybe which it is: `name is some` and
`name is nothing` answer `yes` or `no`. But to use the value
inside, look with `when`. The `some person:` case binds the value
to the name `person` for that block, so you can say it, join it,
or work with it. The `nothing:` case runs when there is no value,
and it is where your program decides what missing means: a default,
a kind message, or a different path. Both cases must be handled.

A maybe cannot be said directly, because it might not hold a
value. `say name` on a maybe is refused, with a message telling
you to look inside first. That refusal is the whole design in
miniature: you may not use a maybe-value as if it were certainly
there.

```humble run
main:
    let nickname be some "Doc"
    let middle_name as maybe text be nothing
    say nickname is some
    say middle_name is nothing
    when nickname is:
        some name:
            say "Nickname: " + name
        nothing:
            say "No nickname."
    done
    when middle_name is:
        some name:
            say "Middle name: " + name
        nothing:
            say "No middle name."
    done
done
```

```output
yes
yes
Nickname: Doc
No middle name.
```

## Maybe from a task

Maybe shines when a task might not find what it was asked for. A
lookup that sometimes succeeds should say so in its answer, rather
than returning empty text and hoping the caller notices, or
crashing and hoping nobody minds. Returning `some value` when
found and `nothing` when not makes the caller handle both, every
time, because `when` will not let them forget.

The compiler learns the kind, maybe text, from the `some` case,
so no kind note is needed there. The missing case gets a calm,
planned answer instead of a surprise.

```humble run
to nickname for a person:
    if person is "Joel":
        give back some "Doc"
    done
    if person is "Erin":
        give back some "Hootie"
    done
    give back nothing
done

main:
    when nickname("Joel") is:
        some name:
            say "Joel is " + name + "."
        nothing:
            say "Joel has no nickname."
    done
    when nickname("Sam") is:
        some name:
            say "Sam is " + name + "."
        nothing:
            say "Sam has no nickname."
    done
done
```

```output
Joel is Doc.
Sam has no nickname.
```

## Outcome: worked, or failed with a reason

An **outcome** is the honest replacement for exceptions, the
crash-and-hope style of error handling where a failure jumps out
of a task and lands who-knows-where. An outcome keeps failure in
the open, as an ordinary value the caller must look at. It is
either `worked value`, carrying the result, or `failed "reason"`,
carrying a piece of text that explains what went wrong. A failure
always carries its reason. There is no bare, unexplained failure.

Division is the classic example. Dividing by zero cannot produce
a number, and pretending otherwise, or crashing, helps nobody. So
a careful divide task gives back an outcome: `worked` with the
answer when the division is possible, and `failed` with the reason
when it is not. The caller uses `when` to handle both, binding
the answer in the `worked answer:` case and the reason in the
`failed problem:` case. Both must be handled, as always.

Like `nothing`, a bare `failed "reason"` does not say what kind of
value success would have held, so naming one on its own needs a
kind note, like `let answer as outcome number be failed "no
answer yet"`. Inside a task that also gives back `worked` values,
the compiler learns the kind from those, as below.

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
            say "The answer is " + text of answer + "."
        failed problem:
            say "Sorry: " + problem + "."
    done
done
```

```output
5
Sorry: cannot divide by zero.
```

The program did not crash on the second division. It received a
failure with a reason, handled it, and carried on. File reading
and writing later use exactly this pattern.

## Asking an outcome which it is

Sometimes you only need to know whether something worked, before
deciding what to do next. `result worked` and `result failed`
answer `yes` or `no`, just as `is some` and `is nothing` do for a
maybe. Asking is fine for a quick check, but to use the value or
the reason, look inside with `when`. And like a maybe, an outcome
cannot be said directly, because it might hold a failure instead
of a value.

Storing the outcome matters when the job should happen once:
divide once, then ask and handle the same result.

```humble run
to divide a top by a bottom:
    if bottom is 0:
        give back failed "cannot divide by zero"
    done
    give back worked top / bottom
done

main:
    let answer be divide(20, 4)
    say answer worked
    say answer failed
    when answer is:
        worked value:
            say "Answer: " + text of value
        failed problem:
            say "Problem: " + problem
    done
    let missing as outcome number be failed "no answer yet"
    say missing failed
    when missing is:
        worked value:
            say value
        failed problem:
            say problem
    done
done
```

```output
yes
no
Answer: 5
yes
no answer yet
```

## Common mistakes

The errors in this chapter are mostly the exhaustive check doing
its job. Read them as reminders, not rebukes: each names exactly
what was forgotten, repeated, or mistyped.

Forgetting a case in `when`, say leaving `blue` out of the colour
example, is caught before the program runs:

```text
Line 8: This 'when' does not handle every case of choice Colour: missing 'blue'. Every case must be handled, so nothing is silently ignored.
```

The same check guards maybe. Handling only `some person:` and
forgetting `nothing:` names the missing case:

```text
Line 3: This 'when' does not handle every case of maybe text: missing 'nothing'. Every case must be handled, so nothing is silently ignored.
```

Handling a case twice, like two `green:` blocks, is refused,
because each case gets one block:

```text
Line 12: The case 'green' is handled twice. Each case gets one block.
```

Naming a case that does not exist, like `purple:` for `Colour`,
lists the real cases to help you spot the typo:

```text
Line 12: 'purple' is not a case of choice Colour. Its cases are: red, green, blue.
```

Naming `nothing` without a kind note, like `let name be nothing`,
leaves the compiler guessing what kind is missing:

```text
Line 2: I cannot tell what kind of value that would hold. Say it, like: let name as maybe text be ...
```

And saying a maybe directly, like `say name` where `name` is a
maybe text, is refused until you look inside:

```text
Line 3: A maybe text might not hold a value. Look inside first with 'when', then say what you find.
```

## Exercises

Try each exercise before reading its answer. If yours prints the
same output by a slightly different route, that is a win.

**Exercise 1.** Declare a choice `Season` with cases `spring`,
`summer`, `autumn`, and `winter`. Pick `autumn`, then use `when`
to print a short line for every season. Then delete one case,
read the error, and put it back.

Answer:

```humble run
choice Season:
    spring
    summer
    autumn
    winter
done

main:
    let now be autumn
    say now
    when now is:
        spring:
            say "Things are growing."
        summer:
            say "Things are warm."
        autumn:
            say "Leaves are falling."
        winter:
            say "Things are cold."
    done
done
```

```output
autumn
Leaves are falling.
```

**Exercise 2.** Write a task that gives back a maybe text: `some`
greeting for `"Joel"`, and `nothing` for anyone else. Handle both
cases for Joel and for Sam.

Answer:

```humble run
to greeting for a person:
    if person is "Joel":
        give back some "Hello, Joel!"
    done
    give back nothing
done

main:
    when greeting("Joel") is:
        some message:
            say message
        nothing:
            say "No special greeting."
    done
    when greeting("Sam") is:
        some message:
            say message
        nothing:
            say "No special greeting for Sam."
    done
done
```

```output
Hello, Joel!
No special greeting for Sam.
```

**Exercise 3.** Write a safe subtraction task that gives back an
outcome number: `failed "that would go below zero"` when the
answer would be negative, otherwise `worked` with the answer.
Handle both cases for 10 take away 4, and 4 take away 10.

Answer:

```humble run
to subtract a top by a bottom:
    if bottom is more than top:
        give back failed "that would go below zero"
    done
    give back worked top - bottom
done

main:
    when subtract(10, 4) is:
        worked answer:
            say answer
        failed problem:
            say problem
    done
    when subtract(4, 10) is:
        worked answer:
            say answer
        failed problem:
            say problem
    done
done
```

```output
6
that would go below zero
```

## Recap

A choice is a fixed set of cases, declared once, so a value can
only ever be one of them; cases can be said, compared with `is`
and `is not`, and qualified like `Colour.green` when names clash.
A maybe is `some value` or `nothing`, the honest replacement for
null, asked about with `is some` and `is nothing`. An outcome is
`worked value` or `failed "reason"`, the honest replacement for
exceptions, asked about with `worked` and `failed`, and a failure
always carries its reason. `when` looks inside all three, binds
the value or reason inside each block, and must handle every
case: missing, duplicate, and unknown cases are compile-time
errors naming them. A maybe or outcome cannot be said directly,
because it might not hold a value, and `nothing` or `failed`
named alone needs a kind note. Every possibility is visible, and
nothing is silently ignored.

Next: [Contracts: needs and promises](10-contracts-needs-and-promises.md)
