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

## Honest limits

This is the basic form. There are no lifetimes yet: a lent value
cannot be stored anywhere that outlives the call, because there is
nowhere to store it. Lists and records are shared when named or
lent, so changing through one name is seen through the others, and
nothing is freed yet. A real borrow checker with lifetimes is on
the [roadmap](roadmap.md); the wording will stay `lend` and `give`.
