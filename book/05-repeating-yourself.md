# Repeating yourself

Computers are patient. Ask a person to add up the numbers from 1 to
1,000 and they will sigh; ask a program and it will not even notice.
But only if you can tell it to repeat work without writing the work
out a thousand times. Copying and pasting the same lines is not just
tedious, it is where mistakes breed: change one copy, forget another,
and the program quietly disagrees with itself.

Humble has three repeats, and they cover most work. `repeat while`
keeps going while something is true. `repeat N times` does something
a set number of times. `repeat with i from 1 to 10` counts through a
range of numbers, including both ends, like a person counting. This
chapter takes each in turn, then shows the pattern that makes
repeats truly useful: building up an answer a little at a time.

Every repeat ends with `done`, just like an `if`. The lines between
the repeat line and its `done` are the body: the work that happens
again and again. One run through the body is sometimes called a
round or an iteration; this book will mostly say "each time round".

## Repeating while something is true

`repeat while` takes a truth, exactly as `if` does. Before each time
round, the program asks the question. While the answer is `yes`, the
body runs. The first time the answer is `no`, the repeat ends and
the program carries on after the `done`.

```humble run
main:
    changeable count be 3
    repeat while count is more than 0:
        say count
        set count to count - 1
    done
    say "Lift off!"
done
```

```output
3
2
1
Lift off!
```

Follow it by hand. `count` starts at 3. Is 3 more than 0? Yes, so
the body says 3 and sets `count` to 2. Is 2 more than 0? Yes: say 2,
set `count` to 1. Then say 1, set `count` to 0. Is 0 more than 0?
No, so the repeat ends and "Lift off!" is said. Notice that 0 itself
is never said, because the question is asked before the body runs,
not after.

Two things make this work, and both are your responsibility. First,
something in the body must move the program towards the answer
becoming `no`. Here, `set count to count - 1` does that. Forget that
line and `count` stays 3 forever: the question is always `yes`, and
the program says 3 endlessly. That is an infinite loop, the classic
repeat mistake. Humble cannot stop you writing one, because only you
know when the work should end. If a program of yours seems stuck
repeating, this is the first thing to check. Second, `count` must be
`changeable`, because the body sets it. A `let` value cannot be set,
as chapter 2 explained, and the compiler will refuse.

It is also fine for the body to run zero times. If `count` had
started at 0, the first question would already be `no`, the body
would be skipped entirely, and only "Lift off!" would appear. That
is often exactly what you want: do this work while there is work to
do, and if there is none, do nothing.

Sometimes the ending condition is not a simple count. You might be
searching for the first number that fits some rule, and you do not
know in advance how far you will have to look. A `changeable` truth
makes a good flag for this: keep repeating while the flag says you
are still searching, and set it to `no` when you find what you want.

```humble run
main:
    changeable number be 1
    changeable searching be yes
    repeat while searching:
        if number % 7 is 0:
            say number
            set searching to no
        otherwise:
            set number to number + 1
        done
    done
done
```

```output
7
```

Humble has no separate "stop this repeat now" word in v0.3. The flag
pattern above is the honest way to finish early: change the thing
the question asks about, and the repeat ends at the top of the next
round. It reads plainly, which is the point.

## Repeating a set number of times

When you know exactly how many times the work should happen,
`repeat N times` says so directly. There is no question to ask and
no counter to look after; the program counts for you.

```humble run
main:
    changeable total be 1
    repeat 5 times:
        set total to total * 2
        say total
    done
done
```

```output
2
4
8
16
32
```

Each time round, `total` doubles. Starting from 1, five doublings
give 32. The number of times does not have to be written as a plain
number: it can be a name, or a small calculation, as long as it works
out to a number. If that number is 0 or negative, the body simply
runs zero times and the program moves on. That is a gentle rule, but
it can hide a mistake: if you expected five rounds and got none,
check what number you actually asked for.

## Counting from one number to another

Often the body needs to know which round it is on. `repeat with i
from 1 to 10` gives the body a counter, here called `i`, which takes
each value from 1 to 10 in turn. Both ends are included, like a
person counting on their fingers: that repeat runs ten times, with
`i` equal to 1, then 2, and so on up to 10.

```humble run
main:
    changeable total be 0
    repeat with i from 1 to 10:
        set total to total + i
    done
    say total
done
```

```output
55
```

This is the building-up pattern. `total` starts at 0, outside the
repeat, and each time round adds the current `i` to it: 0 + 1, then
+ 2, then + 3, all the way to + 10, giving 55. The `say` sits after
the `done`, so only the final answer is printed. Move it inside the
body and you would see every running total instead, which is a fine
way to watch a repeat think while you are learning.

The counter name is yours to choose. `i` is a common choice, short
for index, but `repeat with day from 1 to 7:` reads better when the
numbers mean days. The starting and ending values can be names or
calculations too, and they are worked out once, before the repeat
starts. Changing a name used as the end value inside the body does
not stretch or shrink the repeat; the journey was planned before it
began.

One honest limit: the counted repeat only counts upwards. Writing
`repeat with i from 5 to 1:` runs the body zero times, because
counting up from 5 never reaches 1. It is not an error, which makes
it an easy mistake to miss. To count down, use `repeat while` with a
`changeable` counter, as the countdown at the start of this chapter
does.

The counter belongs to the repeat. You cannot `set` it inside the
body, and it does not exist after the `done`. If you need a value to
survive the repeat, keep it in a `changeable` name declared before
the repeat, like `total` above. That division is deliberate: the
counter is the repeat's business, the answer you are building is
yours.

## Counting from zero: `repeat N times as i`

There is one more form. `repeat 3 times as i` runs three times and
counts 0, 1, 2: it starts at zero and stops before reaching 3.

```humble run
main:
    repeat 3 times as i:
        say i
    done
    repeat with i from 1 to 3:
        say i
    done
done
```

```output
0
1
2
1
2
3
```

Both repeats run three times; they differ only in what the counter
says. Counting from 1 matches how people count, and how Humble
counts list items and letters in later chapters. Counting from 0 is
handy when the counter is an offset: how far from the start you are,
where the start itself is 0 away. Neither is better in general.
Pick the one whose numbers mean what your body needs, and be
deliberate about it, because an off-by-one counter is one of the
most common small bugs in all of programming. One warning in
particular: list items and letters count from 1, so inside
`repeat N times as i` the natural-looking `item i in names` fails
on the very first turn, when `i` is 0 and there is no item 0.
Write `item (i + 1) in names` there, or count from 1 instead with
`repeat with i from 1 to N`.

## Repeats inside repeats

A repeat body can contain another repeat. The inner repeat runs all
the way through for each single round of the outer one. That is how
you cover a grid: every row, and within each row, every column.

```humble run
main:
    repeat with row from 1 to 3:
        repeat with column from 1 to 4:
            say row * column
        done
        say "---"
    done
done
```

```output
1
2
3
4
---
2
4
6
8
---
3
6
9
12
---
```

Read the output against the program. The outer repeat sets `row` to
1, and the inner repeat runs all the way through, saying
1, 2, 3, 4. Only then does the outer repeat move `row` to 2, and the
inner repeat runs again from the beginning: 2, 4, 6, 8. Three outer
rounds, four inner rounds each, twelve products in all. The `---`
line sits in the outer body but outside the inner repeat, so it is
said once per row, after that row is finished. Where a line sits
relative to the `done`s decides how often it runs, which is why
tidy indentation matters: it lets your eyes see the structure the
compiler sees.

Nested repeats multiply work quickly. Ten rounds around ten rounds
is a hundred; a thousand around a thousand is a million. That is
sometimes exactly what you want, and sometimes a surprise. Before
nesting, ask roughly how many times the innermost body will run.

Later chapters add one more repeat: `for each`, which walks through
a list of values one by one. It arrives with lists in chapter 8.

## Common mistakes

The offending line comes first in each case, as it might appear on
line 2 of a small program, then the compiler's exact message.

`repeat while` needs a truth, just like `if`. Writing
`repeat while 5:` gives:

```text
Line 2: 'repeat while' needs a yes/no answer, not number.
```

Ask a complete question instead: `repeat while count is more than 0:`.

Building up an answer needs a `changeable` name. If `total` was
declared with `let`, then `set total to total + i` inside the repeat
gives:

```text
Line 4: 'total' is not changeable, so it cannot be set. Declare it with 'changeable total be ...' if it needs to change.
```

The fix is in the message: declare it `changeable` from the start.
Values that change inside a repeat almost always need this.

The counter cannot be set. Writing `set i to 99` inside a counted
repeat gives:

```text
Line 3: 'i' is not changeable, so it cannot be set. Declare it with 'changeable i be ...' if it needs to change.
```

Do not follow that advice literally here: the counter is the
repeat's to manage. If you need to jump around, use `repeat while`
with your own `changeable` counter.

The counter also vanishes afterwards. Writing `say i` after the
repeat's `done` gives:

```text
Line 5: I do not know any value called 'i' here. Did you forget to write: let i be ... ?
```

If the final counter value matters, copy it into a `changeable` name
inside the body.

And the number of times must be a number. Writing
`repeat "three" times:` gives:

```text
Line 2: 'repeat ... times' needs a number, not text.
```

The quietest mistake has no message at all: a `repeat while` whose
body never changes the answer to its question runs forever, and a
counted repeat from a bigger number to a smaller one runs zero
times. When a repeat does nothing, or never stops, reread its first
line and ask what changes each time round.

## Exercises

**Exercise 1.** Print the numbers from 1 to 20, but only the even
ones. A counted repeat plus an `if` from chapter 4 will do it.

**Exercise 2.** Build up a product instead of a total: multiply the
numbers from 1 to 6 together and say the result. Think about what
the starting value must be. Starting a total at 0 works for adding;
what happens if a product starts at 0?

**Exercise 3.** Say the squares of the numbers from 1 to 5: 1, 4, 9,
16, 25. Then say the same squares counting from 0 with
`repeat 5 times as i`, and notice what changes.

### Answers

**Answer 1.** The `if` filters each number as the repeat offers it.

```humble run
main:
    repeat with i from 1 to 20:
        if i % 2 is 0:
            say i
        done
    done
done
```

```output
2
4
6
8
10
12
14
16
18
20
```

**Answer 2.** A product must start at 1, the number that changes
nothing when multiplied. Starting at 0 would make every later
multiplication 0.

```humble run
main:
    changeable product be 1
    repeat with i from 1 to 6:
        set product to product * i
    done
    say product
done
```

```output
720
```

**Answer 3.** The square of `i` is `i * i`. Counting from 0 gives
the squares of 0 to 4 instead, which is the off-by-one difference in
action.

```humble run
main:
    repeat with i from 1 to 5:
        say i * i
    done
    repeat 5 times as i:
        say i * i
    done
done
```

```output
1
4
9
16
25
0
1
4
9
16
```

## Recap

`repeat while` runs while its question stays `yes`, checking before
each round, and something in the body must bring the answer to `no`.
`repeat N times` runs a set number of times, and
`repeat N times as i` counts from 0. `repeat with i from 1 to 10`
counts upwards including both ends. Keep answers you are building in
`changeable` names outside the repeat; the counter itself belongs to
the repeat and does not survive it.

Next: [Tasks](06-tasks.md)
