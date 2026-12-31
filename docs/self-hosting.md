# Self-hosting

Like Tok, Humble should end up written in Humble. Explicit stages:

- **Stage 0 — bootstrap compiler (now, v0.3).** Python stdlib
  compiler, examples, tests. Proves the language core and the
  assembly output.
- **Stage 1 — Humble-in-Humble compiler (started).** The compiler
  rewritten as a Humble program, compiled by stage 0. First piece
  done: `selfhost/lexer.hum`, a lexer written in Humble that reads
  a `.hum` file named in the arguments and prints its tokens,
  tested exactly against the examples. Next: the parser, then the
  assembly writer, in Humble.
- **Stage 2 — self-compile proof.** The stage-1 compiler compiles
  itself; its output assembly must match what stage 0 produced for
  the same source. Deterministic output makes this checkable byte
  for byte. From then on, Humble is developed in Humble and stage 0
  is only a bootstrap seed.

```sh
./humble run selfhost/lexer.hum -- examples/hello.hum
```

Language features self-hosting needed, all landed by v0.3: text
handling, lists, choices with maybe/outcome, file reading/writing,
records, and modules. Writing the lexer also found and fixed a
real parser bug in stage 0 — dogfooding works.

Design choices keeping the path open: line-oriented grammar with a
tiny keyword set, deterministic assembly, explicit value kinds, no
hidden runtime, and no feature only a Python host could implement.
