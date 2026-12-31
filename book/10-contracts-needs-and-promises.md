# Contracts: needs and promises

Every task you write makes two quiet bargains.

The first bargain is with whoever calls it: "Give me sensible
values, and I will do my job." The second is with whoever receives
the answer: "What I hand back will be the kind of thing you were
expecting."

Most languages leave those bargains in comments, or in the
programmer's head. Comments drift. Heads forget. Six months later,
somebody calls your task with a value it was never built for, and
the program fails somewhere far away, in a place that makes no
sense.

Humble lets you write the bargain down, in the task itself, in
plain words. That written bargain is a **contract**. It has two
halves:

- `needs` says what must be true when the task starts. This is the
  caller's side of the bargain.
- `promises` says what will be true about `the result` when the
  task gives a value back. This is the task's side.

And here is the important part: a contract is never just
documentation. The compiler **proves** the simple ones before your
program ever runs. Anything it cannot prove becomes a check inside
the running program, which stops with a plain message if the
bargain is broken. A contract is never silently skipped.

## Your first contract

Here is the greeting task from earlier chapters, now saying out
loud what it has always quietly assumed:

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

Read it as two sentences. "I need the person to not be empty."
"I promise the result starts with Hello."

The `needs` line is checked when the task is entered, before any
of its other lines run. The `promises` line is checked about
`the result` — the value being given back — just before it leaves.

Notice where the contract lives: at the top of the task, where
anyone reading the task sees it first. It is not buried in an
`if` halfway down the body. The bargain is part of the task's
shape, like its name and its parameters.

## Why bother? The divide problem

Consider dividing. Division by zero is meaningless, and Humble
already stops the program with a plain message if it happens. So
why write `needs bottom is not 0`?

Because *where* a failure is reported matters. Without a contract,
the failure is reported at the division, deep inside somebody
else's task, and you have to work backwards to find who passed the
zero. With a contract, the failure is reported at the door of the
task, naming the exact thing the caller got wrong. The blame lands
on the right side of the bargain.

Contracts also help the reader who never runs the program. A task
that says `needs how many in names is more than 0` tells you how
to call it correctly without you having to read its whole body
first. The contract is the instructions on the box.

## Promises about the result

A `promises` line talks about `the result`, and it can also mention
the parameters, because the interesting promises are usually
relationships: "the result is at least the low end I was given."

This task squeezes a value into a range. It has one need and two
promises, and three different `give back` lines:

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
    say clamp(0 - 3, 1, 10)
    say clamp(99, 1, 10)
done
```

```output
5
1
10
```

Every `give back` is checked against every promise. There is no
side door: a task with three exits makes its promises at all three
exits, or the program stops. That is what makes a promise worth
trusting. You do not have to check which path the task took; the
result honours the contract, or you hear about it immediately.

You may write several `needs` lines and several `promises` lines.
Each one is a separate, simple statement. Prefer several small,
clear lines over one long tangled condition — the error message
will quote the exact line that broke, so small lines give precise
blame.

## Contracts about text and lists

Contracts are not only about numbers. Anything you can say in an
`if` condition, you can say in a contract: text that must not be
empty, text that must start with a prefix, a list that must hold
at least one item.

```humble run
to first_name a names as list of text:
    needs how many in names is more than 0
    promises the result is not empty
    give back the first of names
done

main:
    let names be a list of "Joel", "Erin", "Angel"
    say first_name(names)
done
```

```output
Joel
```

Without the `needs` line, calling this task with an empty list
would fail at `the first of names`, inside the task. With it, the
caller is told at the door: this task needs at least one name.
Same failure, far better address.

Here is a promise doing quiet work on text. The task builds a
label, and promises the label's shape:

```humble run
to make_label a word:
    needs word is not empty
    promises the result starts with "label: "
    give back "label: " + word
done

main:
    changeable word be "humble"
    say make_label(word)
done
```

```output
label: humble
```

That promise is one the compiler can often prove outright: the
result is built by joining `"label: "` in front of something, so
of course it starts with `"label: "`. Which brings us to the
question you should be asking: who checks all this, and when?

## Proved when possible, checked when not

Humble's compiler is a modest prover. It proves the simple shapes:

- contracts that are plainly always true;
- a `needs` line satisfied by literal arguments, or by `let`
  values that cannot change, at every call site;
- `promises the result starts with ...` when the returned text is
  visibly built starting with that prefix;
- list sizes it can count, and a few similar shapes.

A proved contract costs nothing when the program runs. In the
assembly Humble writes, it leaves only a comment saying it was
proved at compile time. You can read that assembly yourself —
it is meant to be read.

Anything the compiler cannot prove is **not** dropped, and it is
not an error either. It becomes a run-time check in the assembly.
Here is a division task called with a value the compiler cannot
see through, because it changes:

```humble run
to divide a top by a bottom:
    needs bottom is not 0
    give back top / bottom
done

main:
    changeable bottom be 2
    say divide(10, bottom)
    set bottom to 5
    say divide(10, bottom)
done
```

```output
5
2
```

Both calls pass the check while the program runs, so you see only
the answers. The check is really there, though — set `bottom` to
`0` before a call and the program stops at the task's door.

This split is the honest heart of the design. Some languages with
contracts — Rattle is the one Humble admires — machine-check every
contract before the program runs, using dependent types and proof
terms. Humble v0.3 does not do that, and this book will not
pretend otherwise. What Humble does today is: prove what is
simple, check the rest while running, and **never skip one**.
Proving everything is the roadmap; checking everything is now.
As the prover grows, more contracts will move from the second
group to the first, and your programs will not need to change —
the words you write stay the same.

One more consequence worth noticing: because unproven contracts
are checked while running rather than rejected while compiling,
you can write a contract you are not sure the compiler can prove,
and it still protects you. There is no penalty for being
ambitious in what you promise, beyond the tiny cost of the check
itself.

## Writing contracts worth having

A few habits make contracts pull their weight:

- **State what the caller must arrange, not what the task will
  fix.** If your task can handle an empty list gracefully, it does
  not `need` a non-empty one. A need is a demand; make demands
  only where the task truly cannot proceed.
- **Promise what callers will rely on.** If every caller checks
  that the result is not empty, that check belongs in your
  `promises`, once, instead of in every caller.
- **Keep them small and readable.** `needs bottom is not 0` can be
  read aloud. If a contract line needs a paragraph of explanation,
  it is probably two contract lines, or a sign the task does too
  much.
- **Do not restate the body.** A promise that merely repeats how
  the task computes its answer adds no safety. Promise the
  property that matters: the range, the prefix, the non-emptiness.

Here is a small task whose contract is the whole point. It
describes a number in words, and promises never to hand back
empty text — whichever branch it takes:

```humble run
to describe a value:
    promises the result is not empty
    if value is more than 0:
        give back "positive"
    done
    if value is less than 0:
        give back "negative"
    done
    give back "zero"
done

main:
    say describe(3)
    say describe(0 - 1)
    say describe(0)
done
```

```output
positive
negative
zero
```

## Common mistakes

**Breaking a need.** Call the greeting task with empty text —
`say greet("")` — and the program stops before the task body
runs:

```text
Contract broken in greet: needs person is not empty (line 2)
```

The message names the task, quotes the exact contract line, and
gives its line number. The caller broke the bargain, and the
message says so. (Your line number will point at your own
contract line, wherever it sits in your file.)

**Breaking a promise.** Suppose a task `double` begins with
`promises the result is more than value` and its body is
`give back value + value`. That sounds true — until somebody
doubles a negative number. Calling `double(0 - 5)` stops the
program:

```text
Contract broken in double: promises the result is more than value (line 2)
```

This is the contract earning its keep. The promise was wrong, not
the caller: doubling a negative number gives a smaller number.
Either fix the promise or add the missing need,
`needs value is more than 0`, so the bargain is honest. Writing
contracts has a way of exposing assumptions you did not know you
had made. That exposure is a feature.

**Expecting a contract to fix things.** A contract does not repair
a bad value, clamp it, or substitute a default. It stops the
program and explains. If you want recovery instead of stopping,
that is what `outcome` is for (chapter 9): hand back
`failed "reason"` and let the caller decide. Contracts are for
"this must never happen"; outcomes are for "this might happen,
and here is the reason." Choosing between them is choosing who
is at fault.

**Promising what you cannot keep.** If a promise is broken by
ordinary, reasonable calls, the contract is noise and people will
learn to ignore it. Promise less, but mean it.

## Exercises

1. Write a task `absolute` that gives back a number without its
   sign, and promise that the result is at least 0. Show it on a
   negative number, a positive number, and zero.
2. Write a task `shout` that needs a non-empty word and promises
   the result contains `"!"`. Show it working.
3. Write a task `percent_of` that takes a percent and a whole,
   needs the percent to be between 0 and 100 inclusive, and
   promises the result is at most the whole. Show it on
   50 percent of 200. (Whole-number division is fine here.)

### Answers

Exercise 1 — the promise holds on every path, including zero:

```humble run
to absolute a value:
    promises the result is at least 0
    if value is less than 0:
        give back 0 - value
    done
    give back value
done

main:
    say absolute(0 - 7)
    say absolute(7)
    say absolute(0)
done
```

```output
7
7
0
```

Exercise 2 — a need about the input, a promise about the shape of
the output:

```humble run
to shout a word:
    needs word is not empty
    promises the result contains "!"
    give back word + "!"
done

main:
    say shout("humble")
done
```

```output
humble!
```

Exercise 3 — two needs fence the percent in; the promise is about
the relationship between result and input:

```humble run
to percent_of a percent and a whole:
    needs percent is at least 0
    needs percent is at most 100
    needs whole is at least 0
    promises the result is at most whole
    give back whole * percent / 100
done

main:
    say percent_of(50, 200)
done
```

```output
100
```

## Recap

- `needs` is the caller's side of the bargain, checked on entry.
- `promises` is the task's side, checked about `the result` at
  every `give back`.
- Simple contracts are proved at compile time; the rest become
  run-time checks that stop the program with a plain message.
  None are ever skipped.
- A broken contract names the task and quotes the exact line, so
  blame lands on the right side of the bargain.
- Contracts are for "must never happen"; `outcome` is for
  "might happen, here is why."

Next: [Ownership: lend and give](11-ownership-lend-and-give.md)
