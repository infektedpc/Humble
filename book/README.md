# How to Program in Humble

A beginner-to-advanced tour of Humble, the programming language
that reads like plain English, is secure by default, and compiles
straight down to assembly.

Every program in this book is run by the test suite, with its exact
output checked. If the book and the compiler ever disagree, the
tests fail — the book cannot quietly go stale.

## Chapters

1. [Your first program](01-your-first-program.md)
2. [Values that change, and values that do not](02-values-that-change-and-values-that-do-not.md)
3. [Numbers and arithmetic](03-numbers-and-arithmetic.md)
4. [Truth and decisions](04-truth-and-decisions.md)
5. [Repeating yourself](05-repeating-yourself.md)
6. [Tasks](06-tasks.md)
7. [Text](07-text.md)
8. [Lists](08-lists.md)
9. [Choices, maybe and outcome](09-choices-maybe-and-outcome.md)
10. [Contracts: needs and promises](10-contracts-needs-and-promises.md)
11. [Ownership: lend and give](11-ownership-lend-and-give.md)
12. [Records](12-records.md)
13. [Files and arguments](13-files-and-arguments.md)
14. [Bigger programs, and where next](14-bigger-programs-and-where-next.md)

## Before you start

You need Python 3 and a C compiler (`cc`) to assemble and link:

```sh
./humble run examples/hello.hum
```

Then write your own file, say `mine.hum`, and run it the same way.
