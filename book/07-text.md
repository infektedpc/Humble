# Text

Names are text. Messages are text. Labels, greetings, and most of
what a program shows a person are text too. Sooner or later, every
useful program needs to build text, ask questions about it, pick
out a letter or a piece, split it apart, join it back up, and tidy
it when it arrives messy.

This chapter teaches all of that, in plain phrases you can read
aloud. Read each program slowly, guess what it will print, then
compare your guess with the output underneath. Guessing first is
not a test you can fail. It is how the ideas settle in.

One honest note before we start. In version 0.3.0, text work
counts plain ASCII letters: the basic English letters, digits,
spaces, and common punctuation. For plain ASCII text, counting
letters and counting the stored bytes give the same answer, so
everything here behaves exactly as it reads. Text with accents or
letters from other writing systems is not handled properly yet.
That limit stays until real Unicode text lands. For the names and
messages in this chapter, you are on safe ground.

## Joining text together

Why join text? Because a friendly message is rarely one fixed
piece. Part stays the same, like `"Hello, "`, and part changes,
like a person's name. Joining builds the whole message from those
parts, so the same code can greet anyone.

In Humble, `+` joins two pieces of text, end to end, with nothing
extra slipped in between. If you want a space or a comma in the
result, put it in one of the pieces yourself. Notice the space
inside `"Hello, "` below. Forget it, and you get `Hello,Joel!`.
Nothing is broken then; the program did exactly what it was told.
The fix is simply to add the space where you want it to appear.

Sometimes a number belongs inside a message. You cannot join text
and a number directly, because Humble will not silently turn one
kind of value into another. Instead, say what you mean: `text of`
writes a number, or a truth, out as text. `text of 42` is the text
`"42"`, and `text of yes` is the text `"yes"`. Once written out,
it joins like any other piece. Silent conversions hide mistakes,
so Humble makes you ask out loud. It costs three small words and
buys you programs that never surprise you about what kind of value
they are holding.

```humble run
main:
    let name be "Joel"
    let score be 42
    say "Hello, " + name + "!"
    say name + " scored " + text of score + " points."
    say "Ready? " + text of yes
    say length of name
done
```

```output
Hello, Joel!
Joel scored 42 points.
Ready? yes
4
```

That last line measures the name: `length of name` counts its
letters, and `Joel` has four. Measuring leads naturally to asking
questions, which is next.

## Asking questions about text

Just as often as building text, you need to ask about text you
already have. Is it empty? Does it start with a certain piece?
Does it contain a word somewhere inside? Programs make decisions
based on the answers: greet someone differently if their name is
empty, or search a message before showing it.

Each question reads like one you would ask a person, and each
answer is a truth, `yes` or `no`. `word is empty` asks whether
there is nothing there at all, and `word is not empty` asks the
opposite. `word starts with "x"` asks whether the text begins with
that piece. `word contains "x"` asks whether that piece appears
anywhere inside.

Empty text, written `""`, is a real value, not a mistake. A name
nobody typed in can honestly be empty, and `is empty` lets your
program notice and respond kindly instead of carrying on blindly.

```humble run
main:
    let message be "Hello there"
    say length of message
    say message starts with "Hello"
    say message contains "there"
    say message contains "goodbye"
    say message is empty
    say "" is empty
    if message is empty:
        say "There is no message."
    otherwise if message starts with "Hello":
        say "A friendly message."
    otherwise:
        say "Some other message."
    done
done
```

```output
11
yes
yes
no
no
yes
A friendly message.
```

## Letters and pieces of text

Sometimes the whole text is too much. You want one letter, perhaps
the first letter of a name for an initial, or a small piece from
the middle. Humble lets you ask for exactly that, in words.

Letters count from 1, the way people count. `letter 1 of name` is
the first letter and `letter 2 of name` is the second. There is
no letter 0, because people do not count that way, and Humble
would rather match people than older programming languages. Two
shortcuts save counting: `the first letter of word` and
`the last letter of word`. Each gives one letter, as text, so you
can say it or join it with other text.

Asking for a letter that is not there is checked. When the size
is known while compiling, the compiler stops you before the
program runs, naming the letter you asked for and how many
letters there are. When the size is only known while running, a
bounds check in the program stops it with a plain message. Either
way, you never get a random letter from beyond the end, and never
silence. A wrong letter is a bug, and bugs are cheaper when they
speak up early and clearly.

To take a piece rather than one letter, ask for a range:
`letters 2 to 4 of word` gives letters 2, 3, and 4, both ends
included. A backwards range, like `letters 3 to 2 of word`, gives
the empty piece. Asking for nothing gives nothing, rather than an
error, which makes some programs simpler to write. Spaces count
as letters too, because a space is a character like any other: in
`"a b"`, letter 2 is the space.

```humble run
main:
    let word be "humble"
    say letter 2 of word
    say the first letter of word
    say the last letter of word
    say letters 2 to 4 of word
    say letters 1 to 3 of word
    say length of letters 3 to 2 of word
done
```

```output
u
h
e
umb
hum
0
```

## Splitting text apart and joining it back

Useful text often arrives joined up: names separated by commas,
words separated by spaces. To work with the pieces one at a time,
split the text apart. Later you may join pieces back into one
message, perhaps with a different separator than they started with.

`split word by ","` breaks text at every comma and gives a list
of the pieces. Lists get their own chapter next, but you know
enough already: `how many in parts` counts the pieces, and
`join parts with " and "` glues a list of text back into one
piece, putting the separator between pieces, never before the
first or after the last. Joining an empty list of text gives empty
text: no pieces, so nothing at all.

Empty pieces are kept, honestly. Splitting `"a,,b,"` by a comma
gives four pieces: `"a"`, `""`, `"b"`, and a trailing `""`. Humble
does not quietly throw pieces away, because a missing piece in
your data is information. If empty pieces bother your program, it
can check them with `is empty` and decide what to do. Splitting
by empty text, `split word by ""`, is an error: there is no
sensible place to cut, so the compiler tells you plainly.

```humble run
main:
    let parts be split "Joel,Erin,Angel" by ","
    say how many in parts
    say join parts with " and "
    let messy be split "a,,b," by ","
    say how many in messy
    say join messy with "|"
done
```

```output
3
Joel and Erin and Angel
4
a||b|
```

That last line shows the empty pieces as two bars side by side,
with a bar at the end for the trailing piece. Nothing was hidden.
Joining with a visible separator like `|` is a handy trick while
learning or hunting a bug, because empty pieces become easy to spot.

## Reshaping text: case, trimming, and replacing

Text often arrives untidy: a name in shouting capitals, spaces
around a label, a cat where a dog should be. Reshaping tools tidy
text without picking it apart letter by letter.

`upper case of word` gives capital letters and `lower case of
word` gives small letters. Digits, spaces, and punctuation pass
through unchanged. `trim word` removes spaces, tabs, and newlines
from both ends but leaves the middle alone, so `"  hello there  "`
trims to `"hello there"`. Trimming is the right first step for
text a person typed, because stray spaces at the edges are almost
never meaningful. `replace "old" with "new" in word` replaces
every occurrence, not just the first. If the old piece never
appears, the text comes back unchanged: replacing something that
is not there is not a disaster, so Humble does not treat it as one.

None of these tools change the original text. Each gives you a
new piece, and the old piece stays as it was. That makes
reshaping safe to experiment with: try the tidy version, look at
it, and keep the original if you prefer it.

```humble run
main:
    say upper case of "humble"
    say lower case of "HuMbLe"
    say trim "  hello there  "
    say replace "cat" with "dog" in "cat and cat"
    say replace "cat" with "dog" in "bird"
    say upper case of trim "  quiet please  "
done
```

```output
HUMBLE
humble
hello there
dog and dog
bird
QUIET PLEASE
```

That last line chains two tools: trim first, then upper case the
result. When a line gets hard to read aloud, split it into two
steps with a named value in between. Readability beats cleverness.

## A small task that works with text

All of this becomes more useful inside a task, because then you
can reuse it. This task tidies a name and greets the person. It
trims stray spaces, checks the name is not empty, and builds the
greeting by joining pieces. The empty case gets a kind answer
instead of a greeting to nobody.

```humble run
to greet a person:
    let tidy be trim person
    if tidy is empty:
        give back "Hello, stranger!"
    done
    give back "Hello, " + tidy + "!"
done

main:
    say greet("  Joel  ")
    say greet("Erin")
    say greet("   ")
done
```

```output
Hello, Joel!
Hello, Erin!
Hello, stranger!
```

## Common mistakes

Every beginner makes these, and the error messages are written to
help you fix them, not to scold you. They name the problem, and
most say how to fix it.

Joining text and a number directly, like `say "age " + 40`, is
refused, because Humble will not silently convert kinds:

```text
Line 2: I cannot add text and number. Add two numbers, or join two pieces of text.
```

The fix is `say "age " + text of 40`, saying out loud that the
number should be written as text.

Asking for letter 0, like `say letter 0 of word`, forgets that
letters count from 1:

```text
Line 3: Letters count from 1, so there is no letter 0.
```

Asking past the end, like `say letter 4 of word` when the word is
`"cat"`, is caught before the program runs:

```text
Line 3: There is no letter 4 in that text: it has 3 letter(s), counting from 1.
```

Splitting by nothing, like `split "a,b" by ""`, makes no sense:

```text
Line 2: Splitting by empty text makes no sense. Give the piece to split on, like a comma.
```

One mistake produces no error, just odd output: forgetting the
space inside `"Hello, "` when joining. If your message reads
`Hello,Joel!`, check the pieces. The space has to live somewhere,
and only you can put it there.

## Exercises

Try each exercise before reading its answer. If yours prints the
same output by a slightly different route, that is a win.

**Exercise 1.** Split `"Joel Alan Horrell"` into words by splitting
on a space, print how many words there are, then join the words
back together with dashes between them.

Answer:

```humble run
main:
    let words be split "Joel Alan Horrell" by " "
    say how many in words
    say join words with "-"
done
```

```output
3
Joel-Alan-Horrell
```

**Exercise 2.** Print the initials of `"Erin Skinner"`. Split the
name into words, then use the first letter of `item 1 in words`
and the first letter of `the last of words`, which the next
chapter explains fully.

Answer:

```humble run
main:
    let words be split "Erin Skinner" by " "
    let first_word be item 1 in words
    let last_word be the last of words
    say the first letter of first_word + "." + the first letter of last_word + "."
done
```

```output
E.S.
```

**Exercise 3.** A messy label arrives as `"  humble pie  "`. Trim
it, replace `pie` with `cake`, print the result in upper case,
then print how long the tidied label is.

Answer:

```humble run
main:
    let tidy be replace "pie" with "cake" in trim "  humble pie  "
    say upper case of tidy
    say length of tidy
done
```

```output
HUMBLE CAKE
11
```

## Recap

Text joins with `+`, and `text of` writes a number or truth out
as text when a message needs one. `length of`, `is empty`,
`starts with`, and `contains` ask questions with yes-or-no answers.
Letters count from 1, with `the first letter of` and `the last
letter of` as shortcuts, and `letters 2 to 4 of` takes a piece
with both ends included. Going past the end is checked, never
silently wrong. `split` breaks text into a list, keeping empty
pieces honestly, and `join` puts a list back together. `upper case
of`, `lower case of`, `trim`, and `replace ... with ... in ...`
reshape text into a new piece, leaving the original alone. And
the honest limit stays: version 0.3.0 counts plain ASCII letters,
until real Unicode text lands.

Next: [Lists](08-lists.md)
