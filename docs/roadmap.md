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

## Next

1. Stage 1 continued: assembly writer in Humble, then the
   stage-2 self-compile proof.
2. Asking the user for input (arguments and files work today).
3. Freeing joined text, lists, records and boxes; ownership-aware
   cleanup instead of the current documented leak.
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
