# Files and arguments

`read the file "notes.txt"` gives an outcome: worked text, or
failed with the system's reason. `write contents to the file
"copy.txt"` gives an outcome too. File trouble never crashes the
program, and the outcome must be looked at — using either form as
a bare statement is a compile-time error.

`the arguments` is the list of words given to the program when it
started, not counting the program's own name.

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

```humble run
main:
    say how many in the arguments
    for each word in the arguments:
        say "hello " + word
    done
done
```

```output
0
```

## Try it

Run the arguments program with `./humble run` and some words after `--`.

## Recap

Files answer with outcomes, and `the arguments` holds the starting words.

Next: [Bigger programs, and where next](14-bigger-programs-and-where-next.md)
