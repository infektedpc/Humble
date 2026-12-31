# Truth and decisions

So far, every program in this book has marched straight from top to
bottom, doing exactly the same thing every time it runs. Real
programs need to make choices. Is it raining? Then take an umbrella.
Is the score high enough? Then say well done. Is there anything left
to do? Then keep going; if not, stop.

Humble makes those choices with truth values and with `if`. A truth
value is the answer to a yes-or-no question, and there are only two:
`yes` and `no`. Nearly every decision a program makes comes down to
questions like these, answered one at a time. This chapter shows how
to ask them, join answers together, and act on the result. The next
chapter uses the same answers to decide whether to repeat work.

## Truth values: `yes` and `no`

Truth values are `yes` and `no`. (The compiler also accepts `true`
and `false`, but this book uses `yes` and `no`, because they read
like answers.) A truth is a value like any other value you have met:
you can give it a name with `let`, and you can `say` it.

Three small words join truths together. `and` needs both sides to be
`yes`. `or` needs at least one side to be `yes`. `not` flips one
answer over: `not yes` is `no`, and `not no` is `yes`.

```humble run
main:
    let raining be yes
    let cold be no
    say raining and cold
    say raining or cold
    say not raining
done
```

```output
no
yes
no
```

Read each line aloud and it should make sense. It is raining and it
is cold: that is `no`, because it is not cold, and `and` needs both
sides. It is raining or it is cold: that is `yes`, because raining
alone is enough for `or`. It is not raining: that is `no`, because
it plainly is raining.

Here is the whole story for `and` and `or`, with every combination:

| first | second | `and` | `or` |
| --- | --- | --- | --- |
| `yes` | `yes` | `yes` | `yes` |
| `yes` | `no` | `no` | `yes` |
| `no` | `yes` | `no` | `yes` |
| `no` | `no` | `no` | `no` |

Notice that `or` is generous: `yes or yes` is `yes`. Everyday
English sometimes means "one or the other but not both", as in "tea
or coffee?" Humble's `or` does not mean that. It means "at least
one of these", and both being true is fine.

## Comparisons give you truths

Writing `let raining be yes` is fine for practice, but usually a
program works the answer out from other values. That is what
comparisons are for. You met them with numbers in the last chapter:
`is`, `is not`, `is more than`, `is less than`, `is at least` and
`is at most`. Every comparison produces a truth, so a comparison can
go anywhere a truth can go: after `let`, after `say`, or joined to
another comparison with `and`.

```humble run
main:
    let score be 84
    let passed be score is at least 60
    say passed
    say score is more than 100
    say score is not 84
    say "cat" is "cat"
done
```

```output
yes
no
no
yes
```

Two things are worth noticing. First, `passed` holds a truth, worked
out once from `score`. If `score` could change later, `passed` would
still hold the old answer, because `let` names the value it was
given, not the question that produced it. Second, text can be
compared with `is` and `is not`, as the last line shows. Text has
much more to offer, and chapter 7 is devoted to it.

Mind the edges of comparisons, because that is where mistakes hide.
`score is at least 60` is `yes` when the score is exactly 60: "at
least" includes the number itself. `score is more than 60` is `no`
when the score is exactly 60. The same goes for `is at most` and
`is less than`. When you write a comparison, ask yourself what
should happen at the exact boundary, and pick the words that say
that.

## Joining questions together

Real decisions often need more than one question. You may ride the
roller coaster if you are tall enough and old enough. The library is
open if it is a weekday or a Saturday morning. Humble lets you join
comparisons with `and`, `or` and `not`, just as you joined plain
truths above.

When several of these words appear together, `not` applies first,
then `and`, then `or`. So `yes or no and no` is read as
`yes or (no and no)`, which is `yes`. That rule is worth knowing,
but you do not have to rely on it. Parentheses group things exactly
as they do in arithmetic, and a pair of parentheses costs nothing.
If a line takes a moment to untangle, add parentheses until it reads
the way you mean it. The next person to read the program, who may be
you in a month, will be grateful.

There is one more kindness built into `and` and `or`: they stop
early. For `and`, if the left side is `no`, the answer is already
`no`, so the right side is never worked out. For `or`, if the left
side is `yes`, the answer is already `yes`. This is called
short-circuiting, and it is more than a speed trick. It lets you
guard a dangerous question behind a safe one:

```humble run
main:
    let people be 0
    let slices be 12
    say people is not 0 and slices / people is at least 2
    say people is 0 or slices / people is at least 2
done
```

```output
no
yes
```

Dividing by zero stops a Humble program with a plain message, as
chapter 3 explained. Here it never happens. In the first `say`,
`people is not 0` is `no`, so the division on the right is skipped.
In the second, `people is 0` is `yes`, so the right side is skipped
again. Putting the guard first, on the left, is the pattern to
remember: check that a thing is safe before you use it, in that
order, in the same line.

## Choosing with `if`

A truth on its own just sits there. `if` is how a program acts on
one. Write `if`, then a truth, then a colon. The lines after it,
down to the matching `done`, run only when the truth is `yes`. When
the truth is `no`, the program skips those lines and carries on
after the `done`.

`otherwise` gives the other path: the lines that run when the truth
was `no`. Exactly one of the two paths runs, never both, never
neither.

```humble run
main:
    let raining be yes
    let cold be no
    if raining and not cold:
        say "take an umbrella"
    otherwise:
        say "no umbrella needed"
    done
    say "off we go"
done
```

```output
take an umbrella
off we go
```

Notice the two `done` lines. The first ends the choice; the second
ends `main:`. Every block ends with its own `done`, and the
indentation is there to help your eyes match them up. The compiler
does not care about indentation, but people do, so keep it tidy.

The last line, `say "off we go"`, sits outside the choice, so it
runs either way. That is a useful shape: decide the part that
differs, then carry on with the part that is always the same. Try
changing `raining` to `no` in your head and following the program
again. The umbrella line is skipped, the `otherwise` line runs, and
"off we go" still appears. Following a program by hand like this,
with different values, is one of the best habits you can build. It
is how you convince yourself a decision says what you meant.

An `if` does not need an `otherwise`. If there is nothing special to
do in the `no` case, leave it out, and the program simply skips the
block and moves on.

Choices can sit inside choices: an `if` inside another `if` asks a
second question only when the first answer was `yes`. Each layer
makes the program harder to follow, though, and often one joined
question with `and` says the same thing more plainly.

## Several choices: `otherwise if`

Sometimes there are more than two paths. A score might earn an A, a
B, or an encouragement. `otherwise if` offers another choice when
the first truth was `no`, and you can chain as many as you need,
ending with a plain `otherwise` for everything left over. The whole
choice still ends with one `done`.

This program uses a task, which is chapter 6's topic. For now, read
`to grade a score:` as "here is a piece of work called `grade`,
which is handed a `score`", and `give back` as handing an answer
back to whoever asked. The decision inside is what matters here.

```humble run
to grade a score:
    if score is at least 90:
        give back "A"
    otherwise if score is at least 80:
        give back "B"
    otherwise:
        give back "keep practising"
    done
done

main:
    say grade(95)
    say grade(90)
    say grade(84)
    say grade(80)
    say grade(50)
done
```

```output
A
A
B
B
keep practising
```

The chain is tried from the top, and the first truth that is `yes`
wins. The rest are not even asked. That is why the order matters so
much. A score of 95 is also at least 80, but it never reaches the
second question, because the first one already matched. If you
swapped the two questions, every score of 80 or more would earn a B,
and the A would be unreachable. When you write a chain, put the
strictest test first and let each later test catch what is left.

The boundary scores are in the program on purpose: 90 earns an A and
80 earns a B, because `is at least` includes the number itself. When
you test your own chains, always try the values exactly on each
boundary, plus one just below it. That is where off-by-one mistakes
live.

The final `otherwise` is a safety net. It catches every score the
earlier questions let through, so the task always gives something
back. Leaving it out is allowed when the earlier questions truly
cover everything, but a plain `otherwise` that handles the leftovers
is usually clearer than trusting that they do.

## Common mistakes

Errors in Humble are written to be read, so let us look at a few you
are likely to meet. In each case the offending line is shown first,
as it might appear on line 2 of a small program, and then the exact
message the compiler gives.

An `if` needs a truth, not a number. Writing `if 5:` gives:

```text
Line 2: An 'if' needs a yes/no answer, not number. Try a comparison like: if count is more than 0:
```

The fix is to ask a complete question: `if count is more than 0:`.
Other languages treat numbers as truths, with zero meaning false.
Humble does not. A question must be asked out loud.

The joining words need truths on both sides. Writing
`say yes and 5` gives:

```text
Line 2: 'and' joins two truths (yes/no answers), not truth and number.
```

Likewise, `say not 5` gives:

```text
Line 2: 'not' works on a truth (yes/no answer), not number.
```

Comparisons need matching kinds. Writing `say 5 is "five"` gives:

```text
Line 2: I cannot compare number with text. They need to be the same kind of value.
```

A single equals sign is not a comparison in Humble. Writing
`if score = 90:` gives:

```text
Line 2: I do not understand the character '=' here.
```

Use the words instead: `if score is 90:`. (The symbol form is `==`,
if you prefer symbols, but the words read better.)

Finally, every choice needs its `done`. Forgetting it, so that the
`done` meant for `main:` is swallowed by the `if`, gives:

```text
Line 4: This block never ends. I expected a line that just says: done
```

And `otherwise` cannot stand alone. Writing `otherwise:` where no
`if` is open gives:

```text
Line 2: 'otherwise' only makes sense inside an 'if'.
```

When an error names a line, check that line and the one above it:
a missing colon or `done` is often noticed a line late.

## Exercises

Try each exercise before reading its answer. Writing the program,
running it, and changing the values to check the boundaries will
teach you more than reading alone.

**Exercise 1.** A number is even when dividing it by 2 leaves no
remainder. Using `%` from chapter 3, write a program that says
whether 17 is even or odd, then check it with an even number too.

**Exercise 2.** A fairground ride needs a rider who is at least 12
years old and at least 140 centimetres tall. Write a program that
says whether a 13-year-old who is 135 centimetres tall may ride, and
make the message say why not if they may not. You will need `and`
for the happy path; think about what the `otherwise` path can say
without more questions.

**Exercise 3.** Write a program that describes a number as positive,
zero, or negative, using an `if` chain. Test it with a positive
number, with 0, and with a negative number, because 0 is the
boundary where mistakes hide.

### Answers

**Answer 1.** The remainder tells the story: `number % 2 is 0` is
the whole question.

```humble run
main:
    let number be 17
    if number % 2 is 0:
        say "even"
    otherwise:
        say "odd"
    done
done
```

```output
odd
```

**Answer 2.** Both conditions must hold, so `and` joins them. The
`otherwise` message stays honest without guessing which condition
failed.

```humble run
main:
    let age be 13
    let height be 135
    if age is at least 12 and height is at least 140:
        say "you may ride"
    otherwise:
        say "sorry, not yet: you need to be 12 and 140 tall"
    done
done
```

```output
sorry, not yet: you need to be 12 and 140 tall
```

**Answer 3.** Ask about positive first, then zero, and let
`otherwise` catch the negatives. Run it three times, changing the
number to 7, then 0, then `0 - 3`, so every path is checked.

```humble run
main:
    let number be 0
    if number is more than 0:
        say "positive"
    otherwise if number is 0:
        say "zero"
    otherwise:
        say "negative"
    done
done
```

```output
zero
```

## Recap

Truth values are `yes` and `no`. Comparisons produce truths, and
`and`, `or` and `not` join them, with `and` and `or` stopping early
once the answer is settled. `if` acts on a truth, `otherwise if`
offers another choice, and `otherwise` catches whatever is left. The
first matching branch in a chain wins, so order and boundaries
deserve your attention. Every choice ends with `done`.

Next: [Repeating yourself](05-repeating-yourself.md)
