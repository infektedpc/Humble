# Files and arguments

So far, everything your programs knew was written inside the program
itself. Names, numbers and lists were all decided before the program
started, and when the program finished, everything it worked out was
gone. That is fine for learning, but real programs need two more
things. They need to keep something after they finish, and they need
to be told something when they start.

Files give you the first of those. A program can write text into a
file, and a later run — or a different program entirely — can read
that text back. Arguments give you the second. When somebody starts
your program, they can hand it a few words, and your program can
decide what to do with them: greet a name, open a chosen file, repeat
a message.

One honest limit before we start: Humble v0.3 cannot yet ask the user
a question while it runs. There is no "type something and press
enter" yet. Arguments and files are how information gets in and out
for now, and as you will see, they go a long way.

## Writing a file, then reading it back

Why start with writing? Because a program that writes its own file
first always has something to read, wherever it runs. That makes it
a safe way to learn both halves together.

`write "hello from Humble" to the file "humble-book.txt"` writes that
text into a file with that name. `read the file "humble-book.txt"`
reads the whole file back as one piece of text.

Neither of these gives you the plain answer directly. Both give you
an *outcome*, the same idea from the chapter on choices, maybe and
outcome. Writing gives an outcome truth: it worked, or it failed with
a reason. Reading gives an outcome text: it worked and here is the
contents, or it failed and here is why. File trouble never crashes
the program. A missing file, a folder you cannot write to, a disk
that is full — all of these come back as `failed` with the system's
reason in plain words, and your program decides what to do next.

That is why both results below are named with `let` and then looked
at with `when`, handling both cases every time:

```humble run
main:
    let written be write "hello from Humble" to the file "humble-book.txt"
    when written is:
        worked ok:
            say "written"
        failed problem:
            say "could not write: " + problem
    done
    let contents be read the file "humble-book.txt"
    when contents is:
        worked text:
            say text
        failed problem:
            say "could not read: " + problem
    done
done
```

```output
written
hello from Humble
```

Read it aloud and it says what it does. Write the greeting. If that
worked, say so; if it failed, say why. Then read the file back. If
that worked, say the text; if it failed, say why. The names `ok`,
`text` and `problem` are yours to choose — they hold whatever was
inside the outcome, ready to use in that branch.

A few things worth knowing about the file itself. The name
`"humble-book.txt"` is a path, and a plain name like that means "in
the folder the program is running in" — the current folder, not
necessarily the folder the program file lives in. Writing replaces
the file's whole contents; it does not add to the end. If the file
does not exist yet, writing creates it. And only text can be
written, so if you want to save a number, turn it into text first
with `text of`, as in `write text of count to the file "count.txt"`.

Running this chapter's examples leaves real files behind —
`humble-book.txt` here, and `shopping.txt`, `note.txt`, and
`diary.txt` further on — in whatever folder you ran them from.
That is the point of files: they stay on disk after the program
ends. Open them to see exactly what your program wrote, and
delete them whenever you like; nothing else needs them.

## When the file is not there

Reading a file that does not exist is not a disaster. It is an
ordinary `failed` outcome, and handling it well is most of what
makes a program feel polite instead of fragile. This program asks
for a file that is not there, on purpose, so you can see the failed
branch do its job:

```humble run
main:
    let contents be read the file "no-such-file-here.txt"
    when contents is:
        worked text:
            say text
        failed problem:
            say "could not read: " + problem
    done
done
```

```output
could not read: No such file or directory
```

The reason after the colon comes from the system, in its own words.
Your program did not stop, print a stack of blame, or pretend the
file was empty. It told the truth and carried on. In a bigger
program, that failed branch is where you might offer a sensible
default instead: "no saved notes yet, starting fresh" is a much
kinder message than a crash, and it is exactly the same shape of
code.

Notice what this means for how you write file code. You never have
to guess whether a file exists before reading it, and there is no
separate "check first" step to forget. You ask, and the answer
tells you. The `when` makes sure you thought about both answers,
because leaving one out is an error, as the common mistakes below
show.

## Files with more than one line

A file is one piece of text, but that text can contain line breaks.
Inside a piece of text, `\n` means "start a new line here". So a
shopping list can be written as one text with breaks in it, read
back, and split into separate lines with the `split` you learned in
the text chapter. Splitting by `"\n"` gives you a list with one
entry per line, ready for `for each`:

```humble run
main:
    let written be write "apples\nbread\nmilk" to the file "shopping.txt"
    when written is:
        worked ok:
            say "saved"
        failed problem:
            say "could not write: " + problem
    done
    let contents be read the file "shopping.txt"
    when contents is:
        worked text:
            let entries be split text by "\n"
            say how many in entries
            for each entry in entries:
                say "- " + entry
            done
        failed problem:
            say "could not read: " + problem
    done
done
```

```output
saved
3
- apples
- bread
- milk
```

This little pattern — write lines, read them back, split, walk the
list — is the seed of a lot of real programs. A to-do list, a diary,
a list of names: all of them are lines in a file. Going the other
way, `join` turns a list of text back into one piece with breaks
between the entries, ready to write: `join entries with "\n"`.

One caution, from the text chapter: letters are counted in bytes,
which matches letters only for plain ASCII text. For shopping lists
in plain English that is fine. Just know the limit is there until
proper Unicode text arrives.

## Arguments: words given at the start

Now for the other direction: telling a program something when it
starts. When you run a program like this, the words after `--` are
handed to the program:

```text
./humble run greet.hum -- Joel Erin
```

Inside the program, those words are `the arguments`: a list of text,
in the order they were given, not counting the program's own name.
Everything you know about lists applies. `how many in the arguments`
counts them, `the first of the arguments` is the first word, and
`for each` walks them all.

The important habit is to handle being given *no* words gracefully.
Somebody will run your program with no arguments sooner or later —
probably you, five minutes after writing it — and "the first of an
empty list" has no good answer. So check first, and say something
helpful:

```humble run
main:
    say how many in the arguments
    if the arguments is empty:
        say "no names given yet"
        say "try giving me a name or two"
    otherwise:
        say "hello " + join the arguments with " and "
    done
done
```

```output
0
no names given yet
try giving me a name or two
```

That output is what you get with no words after `--`, which is how
this book's programs are tested. Run it yourself with
`./humble run` and a name or two after `--`, and the count changes
and the greeting uses your names, joined with " and ".

Two honest notes about arguments. First, they are always text, even
when they look like numbers: `-- 42` gives you the text `"42"`, not
the number 42, and v0.3 has no way yet to turn that text back into a
number. Second, `arguments` is one of Humble's own words, so you
cannot use it as a name for something else. The compiler will tell
you plainly if you try.

## Putting it together: let the argument choose the file

Files and arguments belong together. A very common shape is: "read
the file named in the first argument, and if no file was named, use
a default." This program writes a small note first, so the default
file definitely exists, then chooses which file to read:

```humble run
main:
    let written be write "a note to my future self" to the file "note.txt"
    when written is:
        worked ok:
            say "note saved"
        failed problem:
            say "could not write: " + problem
    done
    changeable path be "note.txt"
    if the arguments is not empty:
        set path to the first of the arguments
    done
    let contents be read the file path
    when contents is:
        worked text:
            say text
        failed problem:
            say "could not read " + path + ": " + problem
    done
done
```

```output
note saved
a note to my future self
```

With no arguments, it reads the note it just wrote. Run it with a
file name after `--` and it reads that file instead — and if that
file is missing, the failed branch names the file and the reason,
which is exactly the message you would want. Notice `path` is
`changeable`, because the argument may replace the default. That is
the whole trick: start with a sensible default, let the argument
override it, and handle both outcomes of the read.

## Common mistakes

**Forgetting to look at the outcome.** Writing or reading as a bare
statement, hoping for the best, is not allowed:

```text
main:
    write "hi" to the file "x.txt"
done
```

```text
Line 2: Reading and writing files can fail, so the outcome must be looked at. Name it and use 'when', like: let result be read the file "notes.txt" then check worked/failed.
```

**Saying the outcome itself.** An outcome might not hold a value, so
it cannot be said directly. Look inside with `when` first:

```text
Line 3: An outcome text might not hold a value. Look inside first with 'when', then say what you find.
```

**Handling only the good news.** A `when` that forgets the `failed`
case is an error naming what is missing:

```text
Line 3: This 'when' does not handle every case of outcome text: missing 'failed'. Every case must be handled, so nothing is silently ignored.
```

**Writing a number instead of text.** Only text goes into a file.
Use `text of` to turn a number or truth into text first:

```text
Line 2: Only text can be written to a file for now.
```

**Reaching for the first argument without checking.** Items count
from 1, and there may be no items at all:

```text
Line 2: Items count from 1, so there is no item 0.
```

That error is about `item 0`, but the same thinking applies to
`the first of the arguments` when the list is empty: check
`the arguments is empty` first, as the programs above do.

**Naming something `arguments`.** It is Humble's word for the
starting words:

```text
Line 2: 'arguments' is a Humble word, so it cannot be a name.
```

## Exercises

Try each one before reading the answer. Every answer is a complete
program that runs as shown, with no arguments and no files waiting
for it — file programs write their own file first, just like the
chapter.

**Exercise 1.** Write a diary entry of two lines to a file, read it
back, and say how many lines it has.

Answer:

```humble run
main:
    let written be write "dear diary\ntoday I learned files" to the file "diary.txt"
    when written is:
        worked ok:
            say "diary saved"
        failed problem:
            say "could not write: " + problem
    done
    let contents be read the file "diary.txt"
    when contents is:
        worked text:
            let lines be split text by "\n"
            say how many in lines
            for each line in lines:
                say line
            done
        failed problem:
            say "could not read: " + problem
    done
done
```

```output
diary saved
2
dear diary
today I learned files
```

**Exercise 2.** Greet the first argument by name. If no argument was
given, greet a stranger instead — no crash, no empty greeting.

Answer:

```humble run
main:
    if the arguments is empty:
        say "hello, stranger"
    otherwise:
        say "hello, " + the first of the arguments
    done
done
```

```output
hello, stranger
```

Run it with a name after `--` and the greeting uses that name.

**Exercise 3.** Try to read a settings file that may not exist. If
it is missing, say you are using the default settings, and carry on
as if that were perfectly normal — because it is.

Answer:

```humble run
main:
    let contents be read the file "settings.txt"
    when contents is:
        worked text:
            say "settings: " + text
        failed problem:
            say "no settings file yet, using defaults"
    done
    say "ready"
done
```

```output
no settings file yet, using defaults
ready
```

Notice the answer does not even need the `problem` reason. Naming
it in the `failed` branch is required, but using it is up to you.
When the message is for a person, a kind sentence often beats the
system's wording; when you are debugging, the reason is gold.

## Recap

Files answer with outcomes: writing gives an outcome truth, reading
gives an outcome text, and both must be looked at with `when`,
handling `worked` and `failed`. File trouble never crashes the
program; the failed branch carries the system's reason, and you
decide what it means. Writing replaces a file's whole contents with
text — use `text of` for numbers — and lines inside the text split
and join with `"\n"`. `the arguments` holds the words given at
start-up as a list of text; always handle the empty case kindly,
because somebody will run your program with no words. There is no
asking the user questions yet — arguments and files are the way in
and out for now.

Next: [Bigger programs, and where next](14-bigger-programs-and-where-next.md)
