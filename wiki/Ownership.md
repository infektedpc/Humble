# Ownership: lend and give

Rust's ownership idea in human words:

- `lend name` — borrow; keep using it afterwards.
- `give name` — move; using it afterwards is a compile-time error
  in plain English, suggesting you lend instead.

Lists and records follow the same rules. A `changeable` parameter
may be changed by the task; the caller must pass a changeable
value, checked at compile time. A `given` parameter is kept by the
task, so the caller must give it, pass a fresh value, or pass
`a copy of` it (a deep copy).

Honest limits: no lifetimes or full borrow checker yet, and lists
and records are shared when named or lent. Freeing has begun for
fresh values with a single provable owner (both compiler stages),
and the compiler warns in plain English about second names, stored
lends and shared mutation -- the patterns v0.4 will refuse --
while still running the program. The self-hosted compiler is at
zero warnings. The wording stays `lend` and `give` as the checker
grows.
