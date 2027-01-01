# Ownership: lend and give

Rust's ownership idea, in human words. Passing a value normally
lends it. Two explicit forms say what you mean:

- `lend name` — borrow. The caller keeps the value and can use it
  afterwards.
- `give name` — move. Ownership hands over; using `name` afterwards
  is a compile-time error:

```text
Line 4: 'name' was already given away, so it cannot be used again.
Lend it instead of giving it if you still need it afterwards.
```

Setting a fresh value into a `changeable` name revives it after a
`give`. Lists and records follow the same rules as text.

A task may take a `changeable` parameter it is allowed to change —
add to a list, set a record field, set the parameter itself. The
caller must pass a changeable value by its plain name, checked at
compile time. Ordinary parameters cannot be changed.

A task may instead take a `given` parameter it keeps:

```text
to add_child a changeable parent as Node and a given child as Node:
    add child to parent's children
done
```

The caller must `give` the value, pass a fresh one, or pass
`a copy of` it — a deep copy, always. A plain or lent name is a
plain compile-time error teaching those three forms. Reading and
changing through an owner also works: `joel's home's city`,
`add "x" to bag's items`, `add "y" to item 1 in rows`, and
`set the city of the home of item 1 in people to "Moved"`, when
the root value is changeable.

## Honest limits

This is the basic form. There are no lifetimes yet. Lists and
records are shared when named or lent, so changing through one
name is seen through the others. Freeing has begun (v0.4 phases
0-3): a fresh value with a single provable owner -- joined text,
a list, a record or a box that never escapes its task -- is freed
at scope end, on `give back`, and when its changeable name is set
to a fresh value. Freeing is shallow for now and shared or
escaping values still leak. `humble compile program.hum
--ownership-report` measures would-be v0.4 ownership findings
without refusing anything, and compiling, building or running a
program now prints a plain warning for each pattern v0.4 will
refuse -- a second name for a list or record, storing a lent
value, using a value after storing it, changing through a second
name, giving back a lent value, passing one value changeably and
also as another argument. The program still runs exactly as
before; the warnings are the checker arriving in stages. The
self-hosted compiler is rewritten to zero warnings, and stage 1
emits the same warnings (as assembly comments) and the same
shallow frees as stage 0, with the stage-2 fixpoint byte-identical.
Phase 4 turns the warnings into errors. A real
borrow checker is on the [roadmap](roadmap.md); the wording will
stay `lend` and `give`. See
[v04-ownership-design.md](v04-ownership-design.md).
