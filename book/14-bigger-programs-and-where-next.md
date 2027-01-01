# Bigger programs, and where next

You now have the whole core of Humble v0.3: values, numbers,
decisions, repeats, tasks, text, lists, choices, maybe and outcome,
contracts, ownership, records, files and arguments. That is enough
to write programs that do real work — and to write them so another
person can read them aloud and follow along.

Bigger programs are not made of bigger ideas. They are the same
small ideas, arranged well: a task for each job, a record for each
thing, a choice for each set of possibilities, an outcome wherever
something can fail, a contract wherever a promise matters. When a
program outgrows one comfortable file, modules split it across
files without changing how it reads. Two bigger programs from
before are here to read aloud, then three more combining several
chapters at once. If you can follow them, the language is doing its
job — and so are you.

## Splitting a program across files

Why split at all? Because a file you can hold in your head is a
file you can fix. That is what `use "greetings.hum"` does: a `use`
line at the very top of a file, before anything else, brings in that
file's tasks, records and choices as if they were written in your
program. The path is relative to the file doing the using, so used
files can use files beside themselves. A used file has no `main:`
of its own — only the program file does — and each file is brought
in once, in the order the `use` lines are written.

Here is the shape of it. One file holds the record and the task:

```text
# greetings.hum — a file other programs can use. No main: here.
record Person:
    name is text
    age is a number
done

to greet a person:
    needs person's age is at least 0
    give back "Hello, " + person's name
done
```

And the program file uses it, then carries on as if `Person` and
`greet` were its own:

```text
# using_modules.hum
use "greetings.hum"

main:
    let joel be a Person with name "Joel" and age 40
    say greet(lend joel)
    say joel's age
done
```

These fragments live in the examples folder as
`examples/using_modules.hum` and `examples/greetings.hum`, where
the test suite runs them together. They are plain text here because
a book program runs on its own, with no sibling files beside it — a
`use` needs its other file, and honesty beats pretending. Try them
from the examples folder, then split one of your own programs the
same way and check nothing else had to change. That is the test of
a good split.

## First bigger program: FizzBuzz

FizzBuzz is a classic: small, but it makes a program decide,
repeat and print at once. Count from 1 to 15; multiples of 15 say
"FizzBuzz", of 3 say "Fizz", of 5 say "Buzz", and everything else
says itself. Order matters — 15 is a multiple of 3 and 5 too, so it
is asked about first:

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

The `%` is the remainder after division, so `i % 3 is 0` reads as
"i divides by 3 with nothing left over". No clever trick: the
program states the rules as a person would explain them.

## Second bigger program: finding primes

A prime is a whole number bigger than 1 that nothing smaller
divides evenly. The task answers yes or no for one number: too
small is no; otherwise try divisors from 2 up while the divisor
squared is no more than the number, since past that any divisor
would already have shown up paired with a smaller one. Then
`main:` asks about each number from 2 to 20:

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

Copy this shape: one task answering one question, a short `main:`
asking it. If the answer were wrong, you would know which task to
read. Tasks are paragraphs with names.

## Records, choices and maybe, together

Real things have several facts, some possibly missing, and a state
they can be in. A reading list shows all three: each book is a
record with a title, a page count, a shelf — a choice, since a book
is finished, being read, or waiting, never two at once — and a note
that is a maybe, because most books do not have one yet:

```humble run
choice Shelf:
    finished
    reading
    waiting
done

record Book:
    title is text
    pages is a number
    shelf is Shelf
    note is maybe text
done

main:
    let books be a list of a Book with title "Dune" and pages 412 and shelf finished and note some "loved it", a Book with title "Emma" and pages 474 and shelf reading and note nothing, a Book with title "Middlemarch" and pages 880 and shelf waiting and note nothing
    changeable count be 0
    for each book in books:
        say book's title + " - " + text of book's pages + " pages"
        when book's shelf is:
            finished:
                say "  finished"
                set count to count + 1
            reading:
                say "  on the go"
            waiting:
                say "  still waiting"
        done
        when book's note is:
            some note:
                say "  note: " + note
            nothing:
                say "  no note yet"
        done
    done
    say "finished: " + text of count
done
```

```output
Dune - 412 pages
  finished
  note: loved it
Emma - 474 pages
  on the go
  no note yet
Middlemarch - 880 pages
  still waiting
  no note yet
finished: 1
```

Each `when` must handle every case. Add a fourth shelf one day and
the compiler names the missing case instead of letting those books
fall through silently. That is the quiet superpower of choices: the
program cannot forget a possibility without being told.

## Text and lists, together

A compiler is mostly text, and so are many useful programs.
Splitting a sentence into words and walking the list for the
longest word and a count of long ones is already a small tool:

```humble run
main:
    let sentence be "humble programs read like plain english"
    let words be split sentence by " "
    say how many in words
    changeable longest be ""
    changeable long_count be 0
    for each word in words:
        if length of word is more than length of longest:
            set longest to word
        done
        if length of word is more than 4:
            set long_count to long_count + 1
        done
    done
    say "longest: " + longest
    say "long words: " + text of long_count
    say upper case of join words with "-"
done
```

```output
6
longest: programs
long words: 4
HUMBLE-PROGRAMS-READ-LIKE-PLAIN-ENGLISH
```

Feed it a sentence from a file instead — you know how — and it is
a word counter for real writing. Bigger programs grow by pointing
the pieces you have at real input, not by new magic.

## Contracts and outcomes, together

The last combination is about trust. An account should never go
below zero, and withdrawing too much is a failed outcome, not a
crash. A contract requires the amount to be more than 0, checked
every time. The account is a changeable parameter, because
withdrawing changes it, passed by its plain name:

```humble run
record Account:
    owner is text
    balance is a number
done

to withdraw an amount from a changeable account as Account:
    needs amount is more than 0
    if amount is more than account's balance:
        give back failed "not enough money"
    done
    set account's balance to account's balance - amount
    give back worked account's balance
done

main:
    changeable account be an Account with owner "Erin" and balance 120
    when withdraw(45, account) is:
        worked balance:
            say "balance now " + text of balance
        failed problem:
            say problem
    done
    when withdraw(200, account) is:
        worked balance:
            say "balance now " + text of balance
        failed problem:
            say problem
    done
    say account's owner + " still has " + text of account's balance
done
```

```output
balance now 75
not enough money
Erin still has 75
```

The second withdrawal failed politely and changed nothing: say
what you need with `needs`, answer with an outcome, let the caller
decide. Programs built this way are hard to surprise.

## Common mistakes

**Using a file that is not there.** A `use` names a real file beside
your program. Misspell it, or forget to save it, and the compiler
says where it looked:

```text
Line 1: I cannot find the file 'no-such-module.hum' to use. I looked for no-such-module.hum next to this program.
```

**Putting `main:` in a used file.** Only the program file has one.
Tasks, records and choices go in used files:

```text
Line 1 in helper.hum: helper.hum is used by another file, so it cannot have a 'main:' part. Put 'main:' in the program file and tasks, records and choices in used files.
```

**Files using each other in a circle.** Neither can come first.
Move the shared pieces into a third file both can use:

```text
Line 1 in b.hum: These files use each other in a circle: this program -> a.hum -> b.hum -> a.hum. Break the circle so each file is used by files above it, not below it.
```

**Using a value after giving it away.** `give` hands ownership over;
`lend` is the one that lets you keep using the value afterwards:

```text
Line 7: 'name' was already given away, so it cannot be used again. Lend it instead of giving it if you still need it afterwards.
```

**Breaking a contract.** Contracts are never silently skipped;
breaking one stops the program with the contract named:

```text
Contract broken in divide: needs bottom is not 0 (line 2)
```

**Mixing text and numbers.** After `text of`, a number is text and
cannot be multiplied — do the arithmetic first, in parentheses, as
in `text of (price * stock)`:

```text
Line 12: '*' works on numbers, not text and number.
```

## Exercises

Try each one before reading the answer. Every answer is a complete
program that runs exactly as shown.

**Exercise 1.** Add up every number from 1 to 20 that is a multiple
of 3 or a multiple of 5, and say the total. One repeat, one
decision, one changeable total.

Answer:

```humble run
main:
    changeable total be 0
    repeat with n from 1 to 20:
        if n % 3 is 0 or n % 5 is 0:
            set total to total + n
        done
    done
    say total
done
```

```output
98
```

**Exercise 2.** Grade a score: 90 and up is "A", 80 and up "B", 70
and up "C", otherwise "keep practising". Guard it with contracts
(0 to 100 only), then grade a list of scores.

Answer:

```humble run
to grade a score:
    needs score is at least 0
    needs score is at most 100
    if score is at least 90:
        give back "A"
    otherwise if score is at least 80:
        give back "B"
    otherwise if score is at least 70:
        give back "C"
    otherwise:
        give back "keep practising"
    done
done

main:
    let scores be a list of 95, 83, 71, 40
    for each score in scores:
        say text of score + " is " + grade(score)
    done
done
```

```output
95 is A
83 is B
71 is C
40 is keep practising
```

**Exercise 3.** A shop keeps items as records: name, price, stock.
Say what each item's stock is worth, then the total. Remember the
parentheses lesson.

Answer:

```humble run
record Item:
    name is text
    price is a number
    stock is a number
done

main:
    let items be a list of an Item with name "apples" and price 2 and stock 10, an Item with name "bread" and price 3 and stock 5, an Item with name "milk" and price 4 and stock 3
    changeable total be 0
    for each entry in items:
        set total to total + entry's price * entry's stock
        say entry's name + ": " + text of (entry's price * entry's stock)
    done
    say "total value " + text of total
done
```

```output
apples: 20
bread: 15
milk: 12
total value 47
```

## Where next

Browse the examples folder: 35 runnable programs, each one a test,
from a guessing game to sorting and searching. Read one aloud, then
change it — a different limit, an extra field, a kinder failed
message. Changing working programs is how the pieces become yours.

Know the honest limits of v0.3, stated plainly rather than hidden:
no asking the user for input yet, no maps or generics, no floating
point, text counts bytes (letters only for plain ASCII), joined
only single-owner text, lists and records are freed yet and they
are shared when named or lent (with warnings v0.4 will turn into
errors), contracts are proved only in simple cases with run-time
checks for the rest, and the one target is x86-64 Linux. None of
that stops you writing real programs today.

The biggest roadmap item is Humble itself. Today's compiler is a
Python bootstrap compiling straight to readable assembly; like Tok,
a sister language that is written in itself, Humble should end up
written in Humble — and now it is. Stage 1
is complete: the lexer, which reads a `.hum` file and prints its
tokens, the parser, which builds and prints its syntax tree, and
the assembly writer, which checks a program and prints its
assembly, are all written in Humble in `selfhost/`, using the
files, arguments, records and lists from these last chapters.
Stage 2 is the proof, and it passes: the Humble-written compiler
compiles itself, and the result compiles it again to
byte-identical assembly. From here on, Humble grows in Humble.

## Recap

Bigger programs are small ideas arranged well: a task per job, a
record per thing, a choice per set of possibilities, an outcome
where something can fail, a contract where a promise matters, and
`use "file.hum"` when a program outgrows one file. Humble is
growing toward Rust's safety and Rattle's checked contracts, in
plain English, straight to assembly, with the compiler being
rewritten in Humble — and it already compiles itself.

Thank you for reading this far. Now write a program that reads
like you would explain it — in Humble, that is the same thing.
Where next is wherever your next program takes you: the examples to
tinker with, the reference to check a form, the roadmap to see what
is coming, and your own ideas, which were the point all along.

Next: [Appendix](15-appendix.md)
