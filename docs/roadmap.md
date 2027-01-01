# Roadmap

Principles, in order: readability, then security, then speed.
Nothing below claims to exist before it does.

## Done

- v0.1: tasks, let/changeable, decisions, repeats, contracts,
  lend/give ownership, checked arithmetic, plain errors, assembly.
- v0.2: lists, fuller text, choices, maybe, outcome, files.
- v0.3: records, modules, arguments, changeable parameters,
  stage-1 lexer written in Humble.
- Stage 1 continued: parser written in Humble, sharing
  `selfhost/tokens.hum` with the lexer; parses every example,
  the corpus, and its own source.
- Stage 1 complete: assembly writer in Humble
  (`selfhost/compiler.hum`); compiles every example and all 100
  corpus programs to the exact expected output.
- Stage 2: self-compile fixpoint proven — stage 1 compiles itself
  to byte-identical assembly.
- v0.4 ownership phases 0-3: `--ownership-report` measurement,
  shallow freeing of fresh values with a single provable owner,
  plain warnings for the patterns v0.4 will refuse, `given`
  parameters, `a copy of` (deep), nested field reads and
  through-owner add/set, the self-hosted compiler rewritten to
  zero warnings, and stage-1 warning/freeing parity with the
  stage-2 fixpoint byte-identical. No meaning change for existing
  programs; examples, corpus and book at zero warnings except one
  taught, quoted book warning (ch11).

## Next

1. Grow stage 1 toward stage 0's plainest error messages and
   contract proving, now that it compiles itself.
2. Asking the user for input (arguments and files work today).
3. v0.4 ownership phase 4: warnings become errors, version bumps
   to v0.4.0, book ch11 rewritten. Deep freeing and text counting
   come with the checker.
4. Unicode text (today: bytes, equal to letters only for ASCII).
5. Generics and abilities (traits), in plain wording.
6. Lifetimes and a real borrow checker behind `lend`/`give`.
7. Stronger contract proving toward dependent types, so run-time
   checks become the rare exception.
8. More targets (ARM64 first) and an optimiser that never
   sacrifices readable output by default.
9. Packages beyond `use "file.hum"`, once modules have earned it.

## Deliberately not planned

Macros. If a feature would make programs harder to read, it does
not go in, no matter how clever it is.
