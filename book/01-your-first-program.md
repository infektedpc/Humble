# Your first program

Welcome. This book assumes you have never programmed before, and it
will not punish you for that. Humble was designed so that a program
reads as plainly as possible, close to the English you would use to
explain the same idea to a friend. If you can read a Humble program
aloud and roughly follow it, the language is doing its job. When
something goes wrong, Humble tries to answer in plain English too,
with the line number where the trouble is and, most of the time, a
hint about how to fix it.

That matters because programming is mostly reading and fixing, not
typing perfect code the first time. Everyone makes mistakes. The
difference between a frustrating language and a friendly one is
whether the mistake tells you what happened. So in every chapter of
this book you will see real error messages, exactly as the compiler
prints them, alongside the working programs. Errors are not a sign
that you are bad at this. They are part of the conversation.

## Where a program starts

Every Humble program has a part that starts with the line `main:`.
That is where the program begins when you run it. Think of `main:` as
saying "start here". The lines after it are instructions, carried out
one at a time, in order, from top to bottom. When the instructions
run out, the program ends.

A block of instructions ends with a line that just says `done`. That
word is Humble's way of closing a block, the way a full stop closes a
sentence. You will see `done` again and again in this book: after
`main:`, after decisions, after repeats, after tasks. Whenever you
open a block, you close it with `done`.

Here is the smallest useful program. It says one thing:

```humble run
main:
    say "Hello, world!"
done
```

```output
Hello, world!
```

Read it aloud: "main: say Hello, world! done." That is genuinely all
there is to it. The word `say` means print this, then move to a new
line, so the next thing printed starts fresh below it. The words
inside the quotation marks are text, and they are printed exactly as
written, spaces and punctuation included.

Notice the four spaces before `say`. That indentation is for human
eyes: it shows at a glance that the `say` line belongs inside the
`main:` block. The compiler reads line by line and does not mind how
far you indent, but you will mind, later, when programs grow. Indent
the lines inside a block, and your future self will thank you.

## One line at a time, in order

A program can say more than one thing. Each `say` line prints its
value on its own line, and the lines run in the order you wrote
them, top to bottom, never skipping and never reordering. That
sounds obvious, and it is, but it is also the whole secret of how
programs behave: they do exactly what you wrote, in the order you
wrote it, even when what you wrote is not quite what you meant.

```humble run
main:
    say "First, put the kettle on."
    say "Second, find a mug."
    say "Third, wait for the whistle."
done
```

```output
First, put the kettle on.
Second, find a mug.
Third, wait for the whistle.
```

If you swap two lines, the output swaps too. The computer has no
opinion about kettles. It follows your list. Much of programming is
learning to write the list in the order that gives the result you
want, and then reading the output to check whether it did.

## Three kinds of value you can say

So far you have only said text. Humble has several kinds of value,
and three of them can be said straight away. Text goes in quotation
marks. A whole number is written plainly, with no commas and no
quotation marks. A truth value is written `yes` or `no`.

```humble run
main:
    say "Humble reads like English."
    say 42
    say yes
    say no
done
```

```output
Humble reads like English.
42
yes
no
```

The quotation marks are how Humble knows you mean the words
themselves. Without them, a word is a name, and Humble will go
looking for a value with that name. That is a useful thing, and the
next chapter is all about naming values, but for plain words you
want printed as they are, keep the quotes on.

Numbers need no decoration. `42` is a number, `0` is a number, and
`-5` is a number too, for when things go below zero. Chapter 3 is
devoted to numbers and arithmetic, so for now it is enough to know
that a number can be said and prints as itself.

Truth values answer questions: `yes` means true and `no` means
false. Humble also accepts the words `true` and `false`, because
people coming from other languages expect them, but it always prints
them back as `yes` and `no`, which read better in a sentence. Later
chapters use truth values to make decisions. For now, notice that
`yes` and `no` are values in their own right, not text: there are no
quotation marks around them.

```humble run
main:
    say true
    say false
    say -5
    say 0
done
```

```output
yes
no
-5
0
```

## Notes for people: comments

Lines that start with `#` are comments. A comment is a note for the
human reader; the compiler ignores it completely, and it never
appears in the output. Comments are where you explain why you wrote
something, not what you wrote, because the code already shows what.
A good comment saves the next reader, who is often you in three
weeks, from having to guess.

You can also leave blank lines to give a program breathing room, and
put a comment after an instruction on the same line. Blank lines and
comments change nothing about what the program does. They exist
purely to make the program kinder to read.

```humble run
# A tiny morning routine.
main:
    say "Wake up."

    # The important part.
    say "Make tea." # always
    say "Then, and only then, email."
done
```

```output
Wake up.
Make tea.
Then, and only then, email.
```

One warning: inside quotation marks, `#` is just a character like
any other, not the start of a comment. Text is printed exactly as
written, so a `#` inside quotes is printed too. The same goes for
apostrophes and other punctuation. If you want a quotation mark
itself inside text, write it as `\"` so Humble knows it is part of
the words and not the end of them.

```humble run
main:
    say "It's fine to use apostrophes."
    say "The # sign is only a comment outside quotes."
    say "She said \"hello\" and smiled."
done
```

```output
It's fine to use apostrophes.
The # sign is only a comment outside quotes.
She said "hello" and smiled.
```

## What happens when you run it

When you run a Humble program, it is compiled: translated, all at
once, into assembly language, and then into a native executable your
computer runs directly. There is no interpreter sitting between your
program and the machine, reading it line by line each time. That is
worth knowing for one practical reason. If your program has a
mistake in it, the compiler finds it before anything runs, and tells
you the line. Nothing half-runs and then falls over. Either the
whole program is accepted and runs, or you get a plain message
explaining what to fix, and nothing runs at all.

That is also why the error messages in this book are worth reading
carefully. They are not scolding you. They are the compiler doing
its half of the job: checking your work before the computer ever
sees it, and saying in ordinary words what it could not understand.

## Common mistakes

Forgetting `done` is the classic first mistake. If a block never
ends, Humble says so, and tells you what it was waiting for. If your
program ends with the line `say "hi"` and no `done` after it, you
will see:

```text
Line 2: This block never ends. I expected a line that just says: done
```

Forgetting the colon after `main` is another. The line `main`
without its colon is not recognised as the start of the program:

```text
Line 1: At the top level I expect a task like 'to greet a person:', a choice like 'choice Colour:', a record like 'record Person:', or 'main:'.
```

That message mentions tasks, choices and records, which you have not
met yet. Do not worry about them. The useful part is at the end:
Humble expected `main:` and did not find it. Later chapters explain
the rest.

Writing a word without quotation marks makes Humble look for a
value with that name. The line `say banana` gives:

```text
Line 2: I do not know any value called 'banana' here. Did you forget to write: let banana be ... ?
```

Again, the fix is in the message. Either put quotes around the word
if you meant the word itself, or name a value, which is the next
chapter's subject.

Leaving a closing quotation mark off confuses things in a different
way. The line `say "hi` with no closing quote gives:

```text
Line 2: I do not understand the character '"' here.
```

That one is less helpful than most, so remember it: if Humble
complains about a quotation mark character, count your quotes on
that line. They should come in pairs.

Finally, `say` needs something to say. A bare `say` on its own line
gives:

```text
Line 2: Say what? Write: say "hello"
```

Short, plain, and it even shows you the shape of a working line.
That is the style of error Humble aims for everywhere.

## Exercises

Try these before looking at the answers. Type them in, run them,
and change things to see what happens. Breaking a program on
purpose and reading the error is a perfectly good way to learn.

1. Write a program that says your name, then your town, then a
   number that means something to you, each on its own line.
2. Write a program with a comment at the top explaining what it
   does, which then says three lines of a shopping list.
3. Write a program that says a sentence containing an apostrophe, a
   truth value, and a negative number.

## Answers

Answer 1. Your name, town and number will differ, but the shape is
the same: three `say` lines inside `main:` and `done`.

```humble run
main:
    say "Joel"
    say "Lake Havasu City"
    say 42
done
```

```output
Joel
Lake Havasu City
42
```

Answer 2. The comment explains the program to a person and never
appears in the output.

```humble run
# My shopping list for Saturday.
main:
    say "tea"
    say "oat milk"
    say "biscuits"
done
```

```output
tea
oat milk
biscuits
```

Answer 3. The apostrophe sits safely inside the quotation marks,
`yes` is a truth value with no quotes, and `-3` is a number.

```humble run
main:
    say "It's colder than it looks."
    say yes
    say -3
done
```

```output
It's colder than it looks.
yes
-3
```

## Recap

Every program starts at `main:` and blocks end with `done`. `say`
prints a value and moves to a new line, and instructions run in
order, top to bottom. Text goes in quotation marks, numbers are
written plainly, and truth values are `yes` and `no`. Lines starting
with `#` are comments for people, and blank lines are free. When
something is wrong, the compiler tells you the line and, usually,
how to fix it, before anything runs.

Next: [Values that change, and values that do not](02-values-that-change-and-values-that-do-not.md)
