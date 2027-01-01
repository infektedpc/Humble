# Compiler internals

The stage-0 bootstrap compiler is `humble.py`: Python 3, standard
library only, about four thousand lines. It exists to prove the
language and to compile stage 1; it is a means to an end (see
[self-hosting](self-hosting.md)).

## Pipeline

1. **Load** — `use` files are merged depth-first, each once, in
   written order, so the merged program is deterministic. Errors
   keep their file and line.
2. **Parse** — line-oriented grammar, tiny keyword set. Task
   headers drop filler words. Blocks end with `done`.
3. **Infer** — parameter and return kinds are worked out from use;
   kind notes (`as text`, `as list of text`) pin them where said.
4. **Check** — kinds, ownership (`lend`/`give`), changeability,
   bounds that are known, exhaustive `when`, record fields.
5. **Prove or check contracts** — simple `needs`/`promises` are
   proved; the rest become run-time checks. Never skipped.
6. **Emit** — commented x86-64 GAS assembly, deterministic.

## Value layout

- Number and truth: one 64-bit slot. Choice: its case number.
- Text: a length followed by the letters.
- List: a count, room to grow, and a pointer to its items.
- Maybe/outcome: a tag and the value inside.
- Record: one 8-byte slot per field, in declaration order.

Joined text, lists, records and boxes with a single provable owner
are freed shallowly at scope end (both stages); shared or escaping
values are allocated and not freed
yet — a known leak, stated in the spec.

## Tests

```sh
python3 -m unittest discover tests
```

Language tests, error-message tests, every example in `examples/`
(compared with `examples/expected/`), and every runnable program in
the book, docs and wiki. Documentation cannot drift from the
compiler without a test failing.
