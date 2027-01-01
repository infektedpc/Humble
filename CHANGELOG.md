# Changelog

The full changelog lives in [docs/changelog.md](docs/changelog.md).

## Unreleased

v0.4 ownership phases 0-3: `humble compile
--ownership-report` measures aliasing, stored lends, shared
mutation and return-of-lent without refusing anything; fresh
values with a single provable owner (joined text, lists, records,
boxes that never escape) are freed shallowly at scope end, on
`give back`, and on `set` to a fresh value; compiling, building or
running prints a plain warning for each pattern v0.4 will refuse
(second names, stored lends, use after storing, shared mutation,
return of lent, one value passed changeably and also as another
argument); `given` parameters, `a copy of` (deep), nested field
reads and through-owner add/set landed; the self-hosted compiler
is rewritten to zero warnings; and stage 1 emits the same warnings
(as assembly comments) and shallow frees, with the stage-2
fixpoint byte-identical. Examples, corpus and book are at zero
warnings except one book snippet (ch11) that teaches the pattern
and quotes its warning. Existing programs keep their meaning;
warnings become errors in phase 4. Design:
`docs/v04-ownership-design.md`.

Stage 1 complete and stage 2 proven: the assembly writer written
in Humble itself (`selfhost/compiler.hum`, over the shared
`selfhost/syntax.hum` parser module and `selfhost/runtime.hum`
helpers) compiles every example and all 100 corpus programs to the
exact expected output, and compiles itself to byte-identical
assembly. Earlier in stage 1: the parser in Humble
(`selfhost/parser.hum`), parsing every example, the corpus, and
its own source.

## 0.3.0

Records, modules, arguments, changeable parameters, and stage 1
started: a lexer written in Humble itself.

## 0.2.0

Lists, fuller text, choices, maybe, outcome, files.

## 0.1.0

First core: tasks, contracts, ownership, checked arithmetic,
plain-English errors, commented assembly output.
