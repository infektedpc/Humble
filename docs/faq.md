# Frequently asked questions

**Why another language?** Rust's safety and Rattle's checked
contracts are the right ideas in hard-to-read clothing. Humble
keeps the ideas and changes the clothing: plain English, straight
to assembly.

**Is it finished?** No. v0.3 is a growing core with honest limits
in the spec: no input yet, no generics or abilities, no lifetimes,
simple contract proving, x86-64 Linux only, and a documented
memory leak. What exists is tested, including every example and
every program in the book.

**Why do lists count from 1?** Because people count from 1.
`item 1` is the first item; there is no item 0.

**Why no fractions?** Exactness first. Whole numbers cannot
surprise you; fractions will arrive when they can be just as
honest.

**What does the compiler run on?** Stage 0 is Python 3, standard
library only, and needs `cc` to assemble and link. The programs it
makes are native executables. Stage 1, the compiler in Humble
itself, is complete: lexer, parser and assembly writer in
Humble, and it compiles itself to byte-identical assembly.

**Can I read the assembly?** Yes — that is the point. Every task
is a labelled block with comments saying what the Humble meant.

```humble run
main:
    say "Hello, world!"
done
```

```output
Hello, world!
```

**What licence?** GPL-3.0-or-later.
