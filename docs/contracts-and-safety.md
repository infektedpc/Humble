# Contracts and safety

Security is Humble's second principle, after readability. Safe is
the default; danger has to be said out loud, and mostly it cannot
be said at all yet.

## Contracts

```humble run
to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    give back "Hello, " + person
done

main:
    let name be "Joel"
    say greet(lend name)
    say greet(name)
done
```

```output
Hello, Joel
Hello, Joel
```

- `needs` is checked on entry; `promises` is checked about
  `the result` before every `give back`.
- Simple contracts are **proved at compile time**: constants,
  tautologies, literal or immutable arguments at every call site,
  `promises ... starts with` when the returned text is built with
  that prefix, known list sizes, and similar shapes. A proven
  contract emits only an assembly comment.
- Anything unproven gets a **run-time check in the assembly** that
  prints `Contract broken in divide: needs bottom is not 0 (line 6)`
  and exits nonzero. A contract is never silently skipped.

This is deliberately weaker than Rattle's machine-checked
dependent types. The direction is to grow the prover until
run-time checks are the rare exception, without making contracts
harder to read than `needs bottom is not 0`.

## Checked everywhere

- Changing a value that is not `changeable`.
- Using a value after `give` (see [ownership](ownership.md)).
- Unknown names and tasks; mixing kinds (`"a" + 1`).
- List and letter bounds, counting from 1.
- Division by zero and signed overflow, checked in the emitted
  assembly — no silent wraparound, including `INT_MIN / -1`.
- `when` must handle every case.
- File outcomes must be looked at; file trouble never crashes.

## Honest limits

No lifetimes or full borrow checker yet; moves are checked
straight-line and conservatively across blocks. Joined text, lists,
records and maybe/outcome boxes with a single provable owner are
freed shallowly; shared or escaping values still leak. Lists and
records are shared when named or lent, with plain warnings for the
patterns v0.4 will refuse. Text counts
bytes, which equals letters only for plain ASCII. One target:
x86-64 Linux. See [roadmap](roadmap.md).
