# Examples

The repository's `examples/` folder holds 35 runnable programs,
each one a test with its exact expected output recorded:

hello, greet, math, decisions, repeats, countdown, tasks,
recursion, fibonacci, primes, fizzbuzz, text, strings, truth,
lists, todo list, word count, searching, sorting, choices,
maybe/outcome, contracts, safe divide, ownership, records,
people, bank account, files, arguments, modules, temperature,
guessing game, palindrome, multiplication table, and a pointer
to the stage-1 lexer and parser written in Humble itself.

```sh
./humble run examples/primes.hum
./humble run examples/arguments.hum -- Joel Erin
./humble run selfhost/lexer.hum -- examples/hello.hum
./humble run selfhost/parser.hum -- examples/hello.hum
```

`examples/manifest.json` lists every example; the test suite
discovers, compiles, runs and checks each one.
