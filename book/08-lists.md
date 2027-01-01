# Lists

One value is rarely enough. A program that knows one name is a
party trick; a program that knows everyone's names can greet the
whole room. Shopping, scores, songs, search results, the pieces
you split text into in the last chapter: real programs hold
collections of things, and they need a kind way to hold them.

That kind way is a list. A list holds several values together
under one name, in order, so you can count them, pick one out,
walk through them all, and add more when the collection grows.
This chapter teaches making lists, counting and reaching into
them, growing them, asking questions about them, and passing them
to tasks that do useful work with them.

Read each program slowly and guess its output before looking.
Most list mistakes are really counting mistakes, and guessing is
how you catch your own counting before the compiler has to.

## Making a list

Why insist that a list holds one kind of value? Because a list of
names should contain names, and a list of scores should contain
scores. If a number sneaks into a list of text, something has gone
wrong somewhere, and it is far kinder to hear about it at once,
in plain words, than to discover it later when the program tries
to greet the number 7. So a list holds one kind of value, and
mixing kinds is a plain error naming both kinds.

You make a list by saying what is in it: `a list of "Joel",
"Erin"`. The commas separate the items, and the order you write
them is the order the list keeps. A list of numbers looks the
same: `a list of 10, 20, 12`. The compiler works out the kind from
the items, and checks that every item agrees.

Sometimes you need to start with nothing and grow. That is
`an empty list of text`, or `an empty list of number`. An empty
list must say what kind it will hold, because there are no items
yet for the compiler to learn from. Starting empty is honest: a
shopping list before anyone has thought of anything really is
empty, and your program can say so and check for it.

A list cannot be said all at once: `say names` is refused,
because no single piece of text is the whole list. Say its pieces
instead, which `for each` below makes easy.

```humble run
main:
    let names be a list of "Joel", "Erin", "Angel"
    let scores be a list of 10, 20, 12
    say how many in names
    say how many in scores
    say the first of names
    say the last of names
    say item 2 in scores
done
```

```output
3
3
Joel
Angel
20
```

## Counting from 1, and reaching in

Here is the rule this whole chapter stands on: items count from
1, like people count. `item 1` is the first item, `item 2` is the
second, and there is no item 0. If you have used other
programming languages, this may feel unusual, because many of them
count from 0 for reasons of history and machinery. Humble counts
the way you count chairs around a table, because the person
reading the program matters more than the machinery underneath.

`how many in names` counts the items. `the first of names` and
`the last of names` are shortcuts that save you counting.
`item 2 in names` reaches straight to a numbered item. Together
these answer the everyday questions: how much have I got, what is
at the start, what is at the end, and what is in a particular spot?

Reaching past the end is checked, always. When the size of the
list is known while compiling, asking for `item 3` in a list of
two is a compile-time error naming the item and the size, and the
program never runs. When the size is only known while the program
runs, a bounds check in the program itself stops it with a plain
message naming the item and the size. You never get a mystery
value from beyond the end, and you never get silence. That safety
is the point: an item that is not there is a bug, and bugs should
speak up early and clearly, not quietly poison the rest of the run.

The same counting applies to letters in text. One rule everywhere
is easier to remember than two rules that nearly match.

```humble run
main:
    let foods be a list of "pie", "soup", "cake", "salad"
    say item 1 in foods
    say item 3 in foods
    say the first of foods
    say the last of foods
    say how many in foods
done
```

```output
pie
cake
pie
salad
4
```

## Growing a list with add

Collections grow. A friend joins the list, a score is recorded, an
item is remembered for the shopping. Growing is done with `add`:
`add "Angel" to names` puts the new item at the end of the list,
after everything already there. The list keeps its order, and the
new item becomes the last one.

Only a `changeable` list can grow. That is the same protection
you met with ordinary values: a plain `let` list is settled, and
nothing can be added to it. If a list needs to grow, declare it
changeable from the start, so anyone reading the program knows it
may change. The compiler enforces this and, if you forget, tells
you exactly how to declare it instead.

The added value must match the list's kind. Adding a number to a
list of text is a plain error. Again, that is kindness: the
mistake is named at the moment you make it, while you still
remember what you meant.

One honest note: in version 0.3.0, lists are shared when named or
lent, so adding through one name is seen through the other, and
only a list with a single provable owner is freed when its scope
ends. The compiler warns about second names, because v0.4 will
refuse them; `a copy of names` makes a real second list, deeply
copied. You deserve to know that rather than discover it by
surprise.

```humble run
main:
    changeable names be a list of "Joel", "Erin"
    say how many in names
    add "Angel" to names
    say how many in names
    say the last of names
    changeable basket be an empty list of text
    say basket is empty
    add "apples" to basket
    add "bread" to basket
    say basket is empty
    say how many in basket
    say item 1 in basket
done
```

```output
2
3
Angel
yes
no
2
apples
```

Notice `basket is empty` answering `yes`, then `no` after items
are added. That question gets its own section next.

## Asking questions about a list

Before using a list, a careful program asks about it. Is there
anything in it at all? Does it already contain the thing I am
about to add, or the person I am looking for? These questions
prevent the classic embarrassments: reaching into an empty list,
or adding the same name twice.

`names is empty` answers `yes` when the list holds nothing, and
`names is not empty` answers the opposite. `names contains
"Erin"` answers `yes` when that exact value is somewhere in the
list. Both answers are truths, ready to guide an `if`.

Asking first is a habit worth building: it turns would-be errors
into ordinary decisions your program handles calmly.

```humble run
main:
    changeable guests be a list of "Joel", "Erin"
    say guests contains "Erin"
    say guests contains "Angel"
    if guests contains "Angel":
        say "Angel is already coming."
    otherwise:
        add "Angel" to guests
        say "Angel added."
    done
    say how many in guests
    say guests is empty
    say guests is not empty
done
```

```output
yes
no
Angel added.
3
no
yes
```

## Walking through a list with for each

Counting and reaching handle one item at a time. Most list work,
though, touches every item: print every name, add up every score,
check every guest. Writing `item 1`, `item 2`, `item 3` by hand
would be tedious and fragile, because the list might grow. Instead,
`for each` walks the whole list for you.

`for each name in names:` means: take each item in turn, call it
`name` while you work with it, and run the block below once per
item, in order. When the items run out, the block simply stops
running and the program carries on after `done`. An empty list
runs the block zero times, calmly, which is exactly right: there
is nothing to do, so nothing is done.

Pick a word for one item that says what it is: `name` for names,
`score` for scores. The block then reads like a sentence about
one thing at a time, which is how you should think about it.

```humble run
main:
    let foods be a list of "pie", "soup", "cake"
    for each food in foods:
        say "I like " + food + "."
    done
    let scores be a list of 10, 20, 12
    changeable total be 0
    for each score in scores:
        set total to total + score
    done
    say total
done
```

```output
I like pie.
I like soup.
I like cake.
42
```

That second half is a pattern you will use constantly: start a
total at 0, walk the list, add each item in.

## Lists and tasks

A list becomes far more useful when a task can receive one, work
on it, and perhaps give one back. Then the walking and counting
live in one place, written once, and every caller benefits.

A parameter says its kind out loud: `a numbers as list of number`
means the task expects a list of numbers, and the compiler checks
that callers pass one. Inside the task, the list can be counted,
reached into, and walked with `for each`, just like a list made
in `main:`. Ordinary parameters cannot be changed, so a task
cannot add to a list it was merely lent; growing a caller's list
takes a changeable parameter, which later chapters cover.

A task can also build a new list and give it back: start empty,
add as you walk the input, then `give back` the finished list.
The caller's list stays exactly as it was.

```humble run
to total a numbers as list of number:
    changeable sum be 0
    for each number in numbers:
        set sum to sum + number
    done
    give back sum
done

to doubled a numbers as list of number:
    changeable answers be an empty list of number
    for each number in numbers:
        add number * 2 to answers
    done
    give back answers
done

main:
    let scores be a list of 10, 20, 12
    say total(scores)
    let bigger be doubled(scores)
    say how many in bigger
    say item 1 in bigger
    say the last of bigger
    say item 1 in scores
done
```

```output
42
3
20
24
10
```

The last line proves the original was untouched: `scores` still
starts with 10. New list out, old list safe.

## Common mistakes

These are the mistakes everyone makes with lists. The messages
are plain, name the problem, and usually say how to fix it.

Asking for item 0, like `say item 0 in names`, forgets that items
count from 1:

```text
Line 3: There is no item 0 in that list: it has 2 item(s), counting from 1.
```

Asking past the end, like `say item 3 in names` for a list of two,
is caught the same way:

```text
Line 3: There is no item 3 in that list: it has 2 item(s), counting from 1.
```

Adding to a settled list, like `add "Angel" to names` when `names`
was made with `let`, is refused with the fix spelled out:

```text
Line 3: 'names' is not changeable, so nothing can be added to it. Declare it with 'changeable names be a list of ...' to grow it.
```

Mixing kinds, like `a list of "Joel", 7`, names both kinds:

```text
Line 2: A list holds one kind of value. This list started with text, but one item is number.
```

Adding the wrong kind, like `add 7 to names` for a list of text,
is caught too:

```text
Line 3: That is a list of text, so number cannot be added to it.
```

And saying a whole list, like `say names`, points you at the
pieces instead:

```text
Line 3: A whole list of text cannot be said at once. Say its pieces: for each item in ...: say item
```

## Exercises

Try each exercise before reading its answer. If yours prints the
same output by a slightly different route, that is a win.

**Exercise 1.** Make a list of your three favourite foods, print
each one with `for each`, then print how many foods there are and
which one is last.

Answer:

```humble run
main:
    let foods be a list of "pie", "soup", "cake"
    for each food in foods:
        say food
    done
    say how many in foods
    say the last of foods
done
```

```output
pie
soup
cake
3
cake
```

**Exercise 2.** Start with an empty list of text for a guest list.
Add two names, check whether a third name is already there, add
it only if it is missing, then print the count and every guest.

Answer:

```humble run
main:
    changeable guests be an empty list of text
    add "Joel" to guests
    add "Erin" to guests
    if guests contains "Angel":
        say "Angel is already there."
    otherwise:
        add "Angel" to guests
        say "Angel added."
    done
    say how many in guests
    for each guest in guests:
        say guest
    done
done
```

```output
Angel added.
3
Joel
Erin
Angel
```

**Exercise 3.** Write a task that receives a list of numbers and
gives back the biggest one. Walk the list, keeping the biggest
seen so far in a changeable value. Test it on 7, 42, and 13.

Answer:

```humble run
to biggest a numbers as list of number:
    changeable best be the first of numbers
    for each number in numbers:
        if number is more than best:
            set best to number
        done
    done
    give back best
done

main:
    say biggest(a list of 7, 42, 13)
done
```

```output
42
```

## Recap

A list holds one kind of value, in order, and mixing kinds is a
plain error. Items count from 1, like people count: `item 1` is
the first, there is no item 0, and `the first of`, `the last of`,
and `how many in` answer the everyday questions. Going past the
end is bounds-checked, at compile time when the size is known and
in the program otherwise, never silently wrong. Only a
`changeable` list can grow with `add`, and the added value must
match the list's kind. `is empty` and `contains` let a careful
program ask before acting. `for each` walks every item in order,
running zero times for an empty list. Tasks can receive lists,
with the kind said out loud, and give new lists back, leaving the
caller's list untouched. Passing a list plainly, like
`total(scores)`, already lends it — writing `lend` out loud is
always optional and means the same thing, for lists, records, and
every other kind; chapter 11 covers when saying it helps the
reader. Lists are shared when named or lent (with a warning,
because v0.4 will refuse second names; `a copy of` is the honest
second list), and only single-owner lists are freed yet, which
stays an honest limit of version 0.3.0.

Next: [Choices, maybe and outcome](09-choices-maybe-and-outcome.md)
