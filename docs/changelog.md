# Changelog

## Unreleased

- v0.4 ownership phases 0-3: `--ownership-report` measurement;
  shallow freeing of fresh values with a single provable owner;
  plain warnings for the patterns v0.4 will refuse; `given`
  parameters, `a copy of` (deep), nested field reads
  (`joel's home's city`) and through-owner add/set; the
  self-hosted compiler rewritten to zero warnings; stage-1
  warning/freeing parity and the stage-2 fixpoint byte-identical.
  Examples, corpus and book at zero warnings except one taught,
  quoted book warning (ch11). Existing programs keep their
  meaning; warnings are still warnings until phase 4. Design:
  `v04-ownership-design.md`.

## 0.3.0

- Records with named, kind-checked fields; `joel's name` reading.
- Modules: `use "file.hum"`, cycles and clashes as plain errors.
- `the arguments`, `text of` a number or truth, changeable
  parameters, the `\r` escape.
- Stage 1 started: `selfhost/lexer.hum`, a lexer written in
  Humble, compiled by stage 0 and tested exactly.
- Stage 1 continued: `selfhost/parser.hum`, a parser written in
  Humble sharing `selfhost/tokens.hum` with the lexer. It prints
  the syntax tree, mirrors stage 0 precedence, and parses every
  example, the 100-program corpus, and its own source.
- Stage 1 complete: `selfhost/compiler.hum`, the assembly writer
  written in Humble over the shared `selfhost/syntax.hum` parser
  module, with run-time helpers as data in `selfhost/runtime.hum`.
  It compiles every example and all 100 corpus programs to the
  exact expected output.
- Stage 2 proven: stage 1 compiles `compiler.hum`, and the result
  compiles it again to byte-identical assembly.
- Fixed a parser bug the lexer exposed: a nested `if` closed by
  `done` no longer steals an outer `otherwise`.

## 0.2.0

- Lists counting from 1, bounds-checked, `for each`.
- Fuller text: letters, slices, split/join, case, trim, replace.
- Choices, maybe and outcome with exhaustive `when`.
- File reading and writing as outcomes; never crashes.

## 0.1.0

- First core: tasks, `let`/`changeable`, decisions, repeats,
  `needs`/`promises` contracts (proved or checked, never skipped),
  `lend`/`give` ownership, checked division and overflow,
  plain-English errors, commented x86-64 assembly output.
