# Preface: how to use this book

Welcome. This book teaches programming from the beginning, using a
small language called Humble. You do not need to have programmed
before. You do not need mathematics beyond ordinary counting and
arithmetic, and you do not need to know another language first. If
you can read this page, you can read the programs in this book —
that is rather the point of Humble.

## Who this book is for

This book is for true beginners: people who have never written a
program, people who tried once and bounced off a wall of brackets
and semicolons, and people who can use a computer happily but have
never asked it to do something new. It assumes nothing except
curiosity and a computer you can type commands on.

It is also honest reading for experienced programmers who want to
see what a language looks like when readability comes first. But
they are guests here. Every new idea is introduced in plain words,
with a small program you can run, before the next idea arrives.
Nothing is explained by saying "as you know from C" or "like in
Python", because a first language should not need a second one to
explain it.

## What Humble is

Humble is a programming language whose programs read as plain
English. A program says what it does in sentences a person can read
aloud: `let name be "Joel"`, `say "Hello, " + name`,
`repeat 5 times:`, `needs bottom is not 0`. There are no braces and
no semicolons. Blocks end with a line that just says `done`.

Three principles govern the language, in this order:

1. **Readable first.** If a beginner cannot read a program aloud
   and roughly follow it, the design is wrong, however clever it
   is. Plain words win over short symbols every time.
2. **Secure second.** Values cannot change unless you declare them
   `changeable`. Ownership — who may use a value, and whether it is
   lent or given away — is checked. Arithmetic is checked, so
   dividing by zero or overflowing a number stops the program with
   a plain message instead of quietly producing nonsense. Mistakes
   the compiler can catch are caught before the program runs, and
   explained in plain English with a line number.
3. **Speed third.** Humble compiles straight down to assembly, the
   low-level instructions your processor runs, and from there to a
   native executable. There is no interpreter and no virtual
   machine in the output. But speed never buys its way past
   readability or security: the generated assembly is deliberately
   straightforward and commented, so a human can read that too.

Humble borrows its ambitions from two languages. From Rust it takes
the ideas that values have owners, that lending and giving away are
different things, that some values may be absent and some operations
may fail — and that the language should make you handle those cases
instead of crashing. From Rattle, a research language, it takes
contracts: a task can say what it `needs` before it starts and what
it `promises` about its result, and those statements are checked,
never silently skipped. Humble's contribution is saying all of that
in words a beginner already knows.

Here is the whole idea in four lines:

```humble run
main:
    let name be "reader"
    say "Welcome, " + name + "."
done
```

```output
Welcome, reader.
```

## How the chapters work

Read the chapters in order. Each one builds on the ones before it,
introduces a small number of new ideas, and ends with a recap of
what you can now do. Later chapters — contracts, ownership,
records, files — assume the earlier ones, so skipping ahead will
feel like joining a conversation halfway through.

Every full program in this book is run by the project's test suite,
and its exact output is checked. If the book and the compiler ever
disagree, the tests fail, so the book cannot quietly go stale. When
you see a program followed by its output, that output is what the
compiler really produces today, not what someone hoped it would
produce when they wrote the page.

Each chapter also has exercises to try yourself, with answers you
can check against, and a note of the common mistakes beginners make
with that chapter's ideas. Do the exercises. Reading programs is
necessary, but typing them, changing them, and breaking them is how
they become yours. When you break something — you will, everyone
does — read the error message slowly. Humble's errors are written
to be read: they name the line, say what is wrong in plain English,
and usually say how to fix it. The appendix at the end of this book
collects those messages and explains each one.

Short fragments of code inside a sentence are illustrations, not
complete programs. Only the full programs, each followed by its
output, are meant to be copied and run as they stand.

## What you need, and running a program

You need two things: Python 3, which runs the current compiler, and
a C compiler, `cc`, which assembles and links the assembly Humble
produces into an executable. Humble currently targets x86-64 Linux.

From the Humble folder, run a program like this:

```text
./humble run examples/hello.hum
```

That compiles the program to assembly, builds an executable, and
runs it. To write your own, save a file — say `mine.hum` — and run
it the same way: `./humble run mine.hum`. Words after `--` are
handed to your program as its arguments, which a later chapter
explains. If you want to see the assembly your program became,
`./humble compile mine.hum` writes it out, commented, for you to
read. You never need to read it; it is there because nothing about
Humble should be magic you cannot inspect.

## An honest word about status

Humble is at version 0.3.0, and this book teaches exactly that
version — no more, no less. The core is real and growing: numbers,
text, lists, choices, records, files, modules, contracts and
ownership all work today, compile to native code, and are covered
by the test suite. But it is a young language, and this book will
not pretend otherwise.

Some honest limits, stated now so nothing surprises you later.
There are no decimal numbers yet, on purpose: whole numbers first,
exactness first. There is no way to ask the person at the keyboard
a question yet, though programs can receive arguments and read and
write files. Text counting counts bytes, which equals letters only
for plain ASCII. Memory for joined text, lists and records is not
freed yet, so very long-running programs will use more memory than
they should. Contracts are proved automatically only in simple
cases; the rest are checked while the program runs, and a broken
contract stops the program with a plain message rather than being
ignored. These are known gaps with a roadmap, not secrets.

The compiler you will use is a bootstrap compiler, written in
Python, whose job is to prove the language and then be replaced.
Self-hosting has started: the first piece of a Humble compiler
written in Humble itself — a lexer, the part that reads a program
and breaks it into words, numbers and symbols, and a parser, the
part that builds the syntax tree — already exist and are tested;
the parser reads its own source. The assembly writer comes next,
and after that
the Humble-written compiler must compile itself and match the
bootstrap's output byte for byte. You are learning a language that
is learning to build itself.

None of that should slow you down. Everything in this book runs
today. Start with chapter 1,
[Your first program](01-your-first-program.md), type the program,
run it, change the greeting to your own name — and you are
programming.
