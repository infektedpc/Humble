# Values that change, and values that do not

In the last chapter, every value was written out in full where it
was used. That works for three lines of shopping list, but real
programs need to remember things: a name, a score, how many cups of
tea have been made today. Naming a value lets you write it once and
use the name everywhere else. If the value ever needs to change, you
change it in one place, and every use of the name picks up the new
value. Names also make programs read better. `say score` tells the
reader more than `say 42` ever could.

Humble asks one extra question when you name a value, and it is a
question most languages never ask: is this value allowed to change?
You answer it in the way you write the line, and the compiler holds
you to your answer. That small honesty up front prevents a whole
family of bugs later, where a value changes halfway through a
program and nobody can work out who changed it or why.

## Naming a value that stays put: let

The word `let` names a value that cannot change. Write `let`, then
the name, then `be`, then the value. Read it as a sentence: "let
name be Joel". From then on, the name stands for that value wherever
you use it.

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

Notice there are no quotation marks around `name` and `age` in the
`say` lines. That is the difference from the last chapter: a bare
word is a name, and Humble looks up the value it stands for. With
quotes, `say "name"` would print the four letters n, a, m, e. Without
quotes, `say name` prints whatever `name` was given. Mixing those up
is common at first, so when output looks wrong, check your quotes.

A `let` value can be any of the kinds you have met: text, a number,
or a truth. It can also be worked out from other values, as in
`let total be ticket * people`. Arithmetic gets its own chapter
next. The point here is that such a value is worked out once, when
the `let` line runs, and then stays put. If the values it came from
change later, it does not follow them. It holds the answer, not the
recipe.

## Why "cannot change" is the safe default

It might seem odd to make unchangeable the default. Surely changing
values is the whole point of a computer? Sometimes, yes. But in a
good program, most values do not need to change: a name, a price, a
limit, a greeting. When the compiler knows a value cannot change, it
can stop you the moment you try to change it by accident, and it can
promise every reader of the program that the value means the same
thing on line fifty as it did on line five.

So the rule is simple. Use `let` unless you have a reason not to.
When a value truly needs to change, say so out loud. Humble has a
word for exactly that.

## Naming a value that changes: changeable and set

The word `changeable` names a value that is allowed to change, and
the word `set` changes it. Read it as sentences again: "changeable
count be 0", then "set count to count plus 1". The second sentence
looks odd the first time you meet it, so take it slowly. `set count
to count + 1` means: work out the right-hand side using the current
value of `count`, then store the answer back into `count`. The old
value is replaced. Counting is just doing that again and again.

```humble run
main:
    changeable count be 0
    set count to count + 1
    set count to count + 1
    set count to count + 1
    say count
done
```

```output
3
```

Each `set` line adds one to whatever `count` currently holds, so
after three of them the count is 3. This pattern, a changeable value
updated from its own previous value, is one of the most useful in
all of programming. Scores, totals, tallies and balances all work
this way.

A changeable value can be set to something completely new, not just
adjusted. Here a mood starts one way and is later set to another,
and each `say` shows the value as it stands at that moment:

```humble run
main:
    changeable mood be "sleepy"
    say mood
    set mood to "awake"
    say mood
    set mood to "hungry"
    say mood
done
```

```output
sleepy
awake
hungry
```

The order of the lines is what makes this work. `say mood` prints
the current value, so the same line written three times prints three
different things, because `mood` changed in between. With a `let`
value that could never happen, which is exactly the promise `let`
makes.

## A running total

Here is the pattern doing real work: keeping a total as items are
added. Each `set` adds one item's price to the running total. Notice
that the individual prices are `let` values, because they never
change, while the total is `changeable`, because changing is its
whole job.

```humble run
main:
    let tea be 3
    let mug be 8
    let biscuits be 4
    changeable total be 0
    set total to total + tea
    set total to total + mug
    set total to total + biscuits
    say total
done
```

```output
15
```

Starting the total at 0 matters. A running total has to start
somewhere, and 0 is the honest starting point: nothing added yet.
Forgetting to start at 0, or starting at the first item and then
adding it again, are classic small mistakes. Writing the steps out
one per line, as above, makes them easy to check by eye.

## Keeping a copy that does not follow

Sometimes you want to remember what a changeable value used to be,
before it changes. A `let` value taken from a changeable one is a
snapshot: it keeps the value from the moment the `let` line ran, and
later changes do not reach it.

```humble run
main:
    changeable score be 10
    let best be score
    set score to 4
    say best
    say score
done
```

```output
10
4
```

`best` is 10 forever, even though `score` dropped to 4. That is not
a trick; it is the `let` promise doing its job. If you want a value
that follows another one, do not copy it: just use the original name
each time, so you always see its current value.

Swapping two changeable values uses the same idea. You cannot set
one straight from the other, because the first `set` would destroy a
value you still need. Keep a snapshot in a `let` first:

```humble run
main:
    changeable left be "tea"
    changeable right be "coffee"
    let saved be left
    set left to right
    set right to saved
    say left
    say right
done
```

```output
coffee
tea
```

## Choosing good names

A name should say what the value is. `total`, `score` and `mood`
tell the reader what they hold; `x`, `thing` and `stuff` do not, and
a program full of them becomes a puzzle. Names can contain letters,
digits and underscores, like `my_count2`, but they cannot start with
a digit. Humble is also fussy about capital letters: `Count` and
`count` are two different names, so pick one spelling and stick to
it. Most people write names in lower case, with underscores between
words, like `cups_of_tea`.

Some words belong to Humble itself and cannot be used as names:
`let`, `say`, `set`, `done`, `yes`, `no`, and quite a few others.
That is fair enough. If you could name a value `say`, then the line
`say say` would be anybody's guess. When you try, Humble tells you
plainly, as you will see below.

One more rule: a name can only be given a value once in the same
place. You cannot `let` the same name twice and expect the second
one to win. If a value needs a new value, it should have been
`changeable`, and you should `set` it. If it is a genuinely different
value, give it a genuinely different name. The compiler enforces
this, which keeps every name meaning one thing.

## Common mistakes

Trying to `set` a `let` value is the mistake this chapter exists to
catch. If `count` was named with `let` and a later line says
`set count to 2`, you will see:

```text
Line 3: 'count' is not changeable, so it cannot be set. Declare it with 'changeable count be ...' if it needs to change.
```

The message names the value, gives the line, and shows you the fix.
Decide honestly: does this value need to change? If yes, change
`let` to `changeable`. If no, the `set` line is the mistake, and
deleting it is the fix.

Setting a name that was never given a value at all gives a shorter
message. The line `set count to 2` with no earlier naming of `count`
gives:

```text
Line 2: I do not know any value called 'count' here.
```

You must name a value before you can set it or say it. Check the
spelling too: `count` and `Count` are different names, and a typo
looks exactly like a name that was never created.

Naming the same value twice, with a second line `let count be 2`
after an earlier `let count be 1`, gives:

```text
Line 3: 'count' already has a value here. Pick a new name, or use 'set' if it is changeable.
```

Using one of Humble's own words as a name, such as the line
`let letter be 1`, gives:

```text
Line 2: 'letter' is a Humble word, so it cannot be a name.
```

Pick a different name, like `first_letter`, and move on. The full
list of Humble's own words is in the reference, but you rarely need
it: the error tells you the moment you step on one.

Forgetting the word `be` is easy when you are typing fast. The line
`let count 5` gives:

```text
Line 2: To name a value, write: let name be "Joel"  (or: changeable count be 0)
```

And a changeable value must keep its kind. If `count` started as a
number, the line `set count to "two"` gives:

```text
Line 3: 'count' holds number, so it cannot be set to text.
```

A name holds one kind of value for its whole life. That is another
small honesty that prevents big confusion: `count` is always a
number, so every use of it can be trusted to be one.

## Exercises

1. Name a `let` value for your favourite drink and a `let` value for
   how many cups you have had today, then say both.
2. Start a changeable `balance` at 100. Spend 30, then earn 12,
   using `set` each time, then say the balance.
3. Start a changeable `temperature` at 20, take a `let` snapshot
   called `morning`, set the temperature to 27, then say both
   values.

## Answers

Answer 1. Both values are `let`, because neither needs to change
during the program.

```humble run
main:
    let drink be "tea"
    let cups be 3
    say drink
    say cups
done
```

```output
tea
3
```

Answer 2. Each `set` works from the current balance, so the steps
happen in order: 100, then 70, then 82.

```humble run
main:
    changeable balance be 100
    set balance to balance - 30
    set balance to balance + 12
    say balance
done
```

```output
82
```

Answer 3. The snapshot keeps the morning value even after the
temperature changes.

```humble run
main:
    changeable temperature be 20
    let morning be temperature
    set temperature to 27
    say morning
    say temperature
done
```

```output
20
27
```

## Recap

`let` names a value that cannot change, and that is the safe
default. `changeable` names a value that may change, and `set`
changes it, often using its own current value, as in
`set count to count + 1`. A `let` taken from a changeable value is a
snapshot that later changes cannot reach. Names should say what they
hold, Humble's own words cannot be names, and a name keeps one kind
of value for its whole life. Saying which values may change, out
loud in the program, is part of the program's meaning.

Next: [Numbers and arithmetic](03-numbers-and-arithmetic.md)
