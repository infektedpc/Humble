# Ownership: lend and give

Rust's ownership idea in human words:

- `lend name` — borrow; keep using it afterwards.
- `give name` — move; using it afterwards is a compile-time error
  in plain English, suggesting you lend instead.

Lists and records follow the same rules. A `changeable` parameter
may be changed by the task; the caller must pass a changeable
value, checked at compile time.

Honest limits: no lifetimes or full borrow checker yet, lists and
records are shared when named or lent, and nothing is freed yet.
The wording stays `lend` and `give` as the checker grows.
