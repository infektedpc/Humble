# Numbers and arithmetic

Computers earned their name by counting, and counting is still what
they do best. Scores, prices, ages, distances, how many days until
Saturday: a surprising amount of programming is whole numbers being
added, compared and shared out. This chapter covers Humble's
numbers honestly: what they can hold, what the arithmetic signs do,
where the surprises hide, and what happens when a number grows too
big or a division makes no sense.

The good news is that Humble arithmetic reads the way you would say
it, and it refuses to lie to you. In many languages, a number that
grows too big quietly wraps around and becomes a small or negative
number, and the program carries on with nonsense. Humble checks its
arithmetic in the compiled program itself and stops with a plain
message instead. A stopped program you can fix. A quietly wrong
answer can travel a long way before anyone notices.

## Whole numbers only, for now

Numbers in Humble are whole numbers: no fractions, no decimal
points. That is a deliberate choice, not an oversight. Whole numbers
are exact. When Humble says a total is 42, it is exactly 42, never
41.999999 because of how fractions are stored. Exactness comes
first; fractions can be added later, carefully, when they can be
done honestly.

Whole does not mean small. A Humble number can be as large as
9223372036854775807, about nine quintillion, and as small as the
negative of that and one more. You will not count that high by hand.
The point is that ordinary counting, money in whole units, and
measurements in whole units all fit comfortably, with room to spare.

Negative numbers are written with a minus sign in front, like `-5`.
Zero is just `0`. Numbers are written with no commas and no spaces
inside them, so one thousand is `1000`, never `1,000`. If you write
the comma, Humble will read it as separating two things, and the
error message will leave you puzzled. Leave commas for sentences.

## Adding, subtracting and multiplying

The signs are the familiar ones: `+` adds, `-` subtracts, and `*`
multiplies. The star is used for multiplying because the letter x
would be confused with a name. Each of these works on two numbers
and gives a number back, so you can say the result, name it with
`let`, or use it inside a bigger calculation.

```humble run
main:
    say 40 + 2
    say 100 - 58
    say 6 * 7
    say 0 - 7
done
```

```output
42
42
42
-7
```

That last line is worth a look. Subtracting a bigger number from a
smaller one gives a negative answer, exactly as it should. Humble
does not clamp answers at zero or pretend debts do not exist. If the
honest answer is `-7`, you get `-7`.

## Which part happens first

When a line has more than one sign in it, Humble follows the order
you learned at school: multiplication and division happen before
addition and subtraction. So `2 + 3 * 4` means 2 plus the result of
3 times 4, which is 14, not 5 times 4. If you want the addition
first, say so with parentheses. Parentheses always win, and using
them when you are unsure costs nothing. A reader never has to guess
what parentheses mean.

```humble run
main:
    say 2 + 3 * 4
    say (2 + 3) * 4
    say 10 - 3 - 2
    say 20 / 5 / 2
done
```

```output
14
20
5
2
```

The last two lines show the other rule: when signs are of equal
strength, Humble works from left to right. `10 - 3 - 2` is 7 minus
2, which is 5. It is not 10 minus the result of 3 minus 2. When in
doubt, add parentheses and make your meaning impossible to miss.
Clear beats clever, every time.

A minus sign in front of a value turns it negative, or turns a
negative value positive. That works on names as well as plain
numbers, so if `balance` holds `-30`, then `-balance` is 30, the
size of the debt without its direction.

## Dividing, and what is left over

Division uses `/`, and because Humble numbers are whole, division
gives a whole-number answer. `17 / 5` is 3, because five goes into
seventeen three whole times. The part left over is not thrown away
silently; it has its own sign, `%`, read as "remainder". `17 % 5` is
2, because after three fives, two are left. Between them, `/` and
`%` tell the whole story of sharing something out.

```humble run
main:
    say 17 / 5
    say 17 % 5
    say 20 / 5
    say 20 % 5
    say 1 / 2
done
```

```output
3
2
4
0
0
```

Notice `1 / 2` is 0. One shared between two people gives each person
zero whole ones, and the remainder, `1 % 2`, would be 1: the whole
thing left over. That can startle people who expect a half, so
remember: no fractions yet. If you are sharing money, count in the
smallest whole unit, like cents or pennies, and division and
remainder will keep every unit accounted for.

Sharing is where these two signs earn their keep. Suppose 100 days
need turning into weeks and leftover days. There are 7 days in a
week, so whole weeks are `100 / 7` and leftover days are `100 % 7`:

```humble run
main:
    let days be 100
    let weeks be days / 7
    let left_over be days % 7
    say weeks
    say left_over
done
```

```output
14
2
```

One hundred days is fourteen weeks and two days. Naming the steps
with `let`, as here, makes the working easy to follow and easy to
check. You can also use the remainder to ask whether one number
divides another exactly: if `days % 7` is 0, the days make whole
weeks with nothing left over. Later chapters turn that trick into
decisions and repeats.

## Negative division, honestly

Division with negative numbers follows one rule: the answer is
rounded toward zero. So `-17 / 5` is `-3`, not `-4`, because -3 is
closer to zero than -4. The remainder then takes the sign of the
number being divided, so `-17 % 5` is `-2`. You do not need to
memorise this for everyday counting, where numbers are usually
positive. It is written down here so that if you ever meet it, the
behaviour is a documented rule and not a mystery.

```humble run
main:
    say -17 / 5
    say -17 % 5
    say 17 / -5
    say 17 % -5
done
```

```output
-3
-2
-3
2
```

## Comparing numbers

Arithmetic works out new numbers. Comparison asks questions about
numbers, and the answer is a truth value, `yes` or `no`. Humble
lets you ask in words, which read best in a sentence, or in symbols,
which are shorter. Both mean the same thing, so use whichever makes
the line clearer.

In words: `is` asks whether two values are equal, `is not` asks
whether they differ, and `is more than`, `is less than`, `is at
least` and `is at most` cover the rest. "At least" includes the
boundary: 7 is at least 7. "At most" includes it too. In symbols,
the same questions are `==`, `!=`, `>`, `<`, `>=` and `<=`. Notice
that equality in symbols is two equals signs, `==`, because a single
`=` is not used for asking questions in Humble.

```humble run
main:
    let price be 6
    let people be 7
    say price * people
    say price is less than people
    say people is at least 7
    say price is people
    say price is not people
done
```

```output
42
yes
yes
no
yes
```

For now these answers are only being said out loud. In the next
chapter they become decisions: do this if the answer is yes, do that
otherwise. Comparisons are where a program stops merely calculating
and starts choosing, so it is worth being sure which question you
are asking, especially at the boundary. "More than 7" and "at least
7" differ by exactly one case, the case where the value is 7, and
that one case is where bugs like to live.

You cannot chain comparisons. A line like `1 is less than 2 is less
than 3` asks two questions in one breath, and Humble will refuse it
rather than guess. Ask one question at a time. Later you will meet
`and` and `or` for combining answers honestly.

## Arithmetic that refuses to lie

Two things can go wrong with whole-number arithmetic, and Humble
checks for both in the compiled program. The first is dividing by
zero, which has no honest answer. The second is overflow: an answer
too big for a number to hold, like adding 1 to the largest possible
number. In both cases the program stops and says what happened,
instead of wrapping around to a wrong answer and carrying on.

These are run-time stops, not compile-time errors, because often
the compiler cannot know in advance what values will arrive. A
division that is fine for one pair of numbers is impossible for
another. So the check travels with the program, in the assembly
itself, and fires the moment the impossible calculation is
attempted. Nothing after that line runs. That is deliberate: a
program that has divided by zero has no trustworthy state to
continue from.

The honest limit to remember is the size of a number. About nine
quintillion is enormous for counting people, prices and days, but
multiplying two large numbers reaches it faster than intuition
suggests. If your program stops with a message about a number
growing too big, believe it, and look for the multiplication or the
repeated addition that ran away.

## Common mistakes

Dividing by zero stops the program. A line like `say 10 / 0` does
not produce a value; when the program runs, it stops with:

```text
Stopped: tried to divide by zero.
```

The remainder sign behaves the same way: `say 10 % 0` stops with the
same message, because asking what is left over after sharing among
nobody is the same impossible question.

Overflow stops the program too. Adding 1 to the largest number,
with a line like `say 9223372036854775807 + 1`, stops when run with:

```text
Stopped: a number grew too big to hold safely.
```

Writing a number that is too big in the first place is caught even
earlier, while compiling. The line `say 9223372036854775808` gives:

```text
Line 2: That number is too big. Numbers go from -9223372036854775808 to 9223372036854775807.
```

Mixing kinds is caught while compiling as well. Adding text and a
number, as in `say "age " + 40`, gives:

```text
Line 2: I cannot add text and number. Add two numbers, or join two pieces of text.
```

The `+` sign does two jobs: it adds numbers, and it joins text.
What it will not do is guess which job you meant when the two sides
disagree. If you want a number inside a sentence, a later chapter
shows how to write a number out as text first.

Chaining comparisons, as in `say 1 is less than 2 is less than 3`,
gives:

```text
Line 2: I do not understand 'is' at the end of this line.
```

Ask one question per comparison. And expecting a fraction is the
quietest mistake of all, because nothing complains: `1 / 2` simply
gives 0. If an answer looks too small, check whether a division
threw away a remainder you needed, and use `%` to see what was left
over.

## Exercises

1. A hall holds 8 people per row. For 53 people, work out how many
   full rows there are and how many people are left over, and say
   both answers.
2. Say the answers to `3 + 4 * 5` and `(3 + 4) * 5`, and be ready to
   explain why they differ.
3. Name a `let` value `score` holding 85. Say whether it is at
   least 50, whether it is more than 90, and whether it is not 100.

## Answers

Answer 1. Full rows are division, leftovers are the remainder:
53 is six eights, which is 48, with 5 left over.

```humble run
main:
    let people be 53
    say people / 8
    say people % 8
done
```

```output
6
5
```

Answer 2. Multiplication happens before addition unless parentheses
say otherwise, so the answers are 23 and 35.

```humble run
main:
    say 3 + 4 * 5
    say (3 + 4) * 5
done
```

```output
23
35
```

Answer 3. Each comparison answers `yes` or `no`. The score passes
50, does not beat 90, and is not a perfect 100.

```humble run
main:
    let score be 85
    say score is at least 50
    say score is more than 90
    say score is not 100
done
```

```output
yes
no
yes
```

## Recap

Numbers are exact whole numbers, from about minus nine quintillion
to plus nine quintillion, with no fractions yet. `+`, `-` and `*`
add, subtract and multiply; multiplication and division happen
before addition and subtraction, equal signs work left to right,
and parentheses always win. `/` gives the whole-number answer and
`%` gives what is left over, with negative division rounding toward
zero. Comparisons can be words or symbols and answer `yes` or `no`.
Dividing by zero and growing a number too big stop the program with
a plain message instead of wrapping silently.

Next: [Truth and decisions](04-truth-and-decisions.md)
