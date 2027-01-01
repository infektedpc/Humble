# Changelog

The full changelog lives in [docs/changelog.md](docs/changelog.md).

## Unreleased

v0.4 ownership phases 0-2 (stage 0): `humble compile
--ownership-report` measures aliasing, stored lends, shared
mutation and return-of-lent without refusing anything; fresh
values with a single provable owner (joined text, lists, records,
boxes that never escape) are freed shallowly at scope end, on
`give back`, and on `set` to a fresh value; and compiling,
building or running now prints a plain warning for each pattern
v0.4 will refuse (second names, stored lends, use after storing,
shared mutation, return of lent, one value passed changeably and
also as another argument). Examples, corpus and book are at zero
warnings except two book snippets that teach the pattern and
quote their warning; the self-hosted compiler still warns 59
times, which is phase 3's rewrite list. No program changes
meaning and no new errors. Design:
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
