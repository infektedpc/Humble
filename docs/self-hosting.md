# Self-hosting

Like Tok, Humble should end up written in Humble. Explicit stages:

- **Stage 0 — bootstrap compiler (now, v0.3).** Python stdlib
  compiler, examples, tests. Proves the language core and the
  assembly output.
- **Stage 1 — Humble-in-Humble compiler (complete).** The compiler
  rewritten as a Humble program, compiled by stage 0:
  `selfhost/lexer.hum` prints a `.hum` file's tokens,
  `selfhost/parser.hum` builds its syntax tree and prints it
  indented (parsing lives in the shared `selfhost/syntax.hum`
  module), and `selfhost/compiler.hum` is the assembly writer. It
  works out kinds the way stage 0 does, checks ownership (including
  `given` parameters), emits the same ownership warnings as assembly
  comments and the same shallow single-owner frees, and
  unknown names, follows `use` files, checks contracts at run
  time (stage 0 also proves the simple ones early; behaviour when
  one breaks is the same), and prints x86-64 assembly in stage 0's
  shape, run-time helpers included as data in
  `selfhost/runtime.hum`. It compiles every example and all 100
  corpus programs to the exact expected output, and reports
  problems plainly with no partial assembly.
- **Stage 2 — self-compile proof (done).** Stage 1 compiles
  `compiler.hum`; the resulting compiler compiles `compiler.hum`
  again, and the two assemblies are byte-identical — a fixpoint.
  Its comments differ slightly from stage 0's, so the comparison
  is stage 1 against itself, not against the bootstrap. From here
  Humble can be developed in Humble, with stage 0 as the bootstrap
  seed and the reference for the plainest error messages.

```sh
./humble run selfhost/lexer.hum -- examples/hello.hum
./humble run selfhost/parser.hum -- examples/hello.hum
# program
#   main (line 2)
#     say (line 3)
#       text "Hello, world!" (line 3)
./humble build selfhost/compiler.hum -o humble1
./humble1 examples/hello.hum > hello.s && cc hello.s -o hello && ./hello
# Hello, world!
./humble1 selfhost/compiler.hum > stage2.s && cc stage2.s -o humble2
./humble2 selfhost/compiler.hum > stage2-again.s
cmp stage2.s stage2-again.s   # identical: it compiles itself
```

Language features self-hosting needed, all landed by v0.3: text
handling, lists, choices with maybe/outcome, file reading/writing,
records, and modules. Writing the lexer also found and fixed a
real parser bug in stage 0 — dogfooding works.

Design choices keeping the path open: line-oriented grammar with a
tiny keyword set, deterministic assembly, explicit value kinds, no
hidden runtime, and no feature only a Python host could implement.
