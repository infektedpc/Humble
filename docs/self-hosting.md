# Self-hosting

Like Tok, Humble should end up written in Humble. Explicit stages:

- **Stage 0 — bootstrap compiler (now, v0.3).** Python stdlib
  compiler, examples, tests. Proves the language core and the
  assembly output.
- **Stage 1 — Humble-in-Humble compiler (started).** The compiler
  rewritten as a Humble program, compiled by stage 0. Two pieces
  done, sharing `selfhost/tokens.hum`: `selfhost/lexer.hum` prints
  a `.hum` file's tokens, and `selfhost/parser.hum` builds its
  syntax tree and prints it indented, one node per line. The
  parser mirrors the stage 0 grammar — line-oriented statements,
  `done` blocks, the same expression precedence — and reports
  plain problems with line numbers, including a `when` that
  forgets a case. It parses every example, the 100-program
  corpus, module files with no `main:`, and its own source. It
  checks shape only: kinds, ownership, contracts, unknown names
  and following `use` files remain stage 0's job. Next: the
  assembly writer, in Humble.
- **Stage 2 — self-compile proof.** The stage-1 compiler compiles
  itself; its output assembly must match what stage 0 produced for
  the same source. Deterministic output makes this checkable byte
  for byte. From then on, Humble is developed in Humble and stage 0
  is only a bootstrap seed.

```sh
./humble run selfhost/lexer.hum -- examples/hello.hum
./humble run selfhost/parser.hum -- examples/hello.hum
# program
#   main (line 2)
#     say (line 3)
#       text "Hello, world!" (line 3)
```

Language features self-hosting needed, all landed by v0.3: text
handling, lists, choices with maybe/outcome, file reading/writing,
records, and modules. Writing the lexer also found and fixed a
real parser bug in stage 0 — dogfooding works.

Design choices keeping the path open: line-oriented grammar with a
tiny keyword set, deterministic assembly, explicit value kinds, no
hidden runtime, and no feature only a Python host could implement.
