# Humble v0.4 ownership and borrow checker — design scope

> **Status: PHASES 0-3 IMPLEMENTED; phase 4 remains design.**
> Joel approved the recommendations (D1-D8) on 2026-12-31
> ("do what you suggested"), then said go for phase 2 and go for
> phase 3 on 2027-01-01. Phase 0 (`--ownership-report`), phase 1
> (shallow freeing of fresh values with a single provable owner:
> scope end, `give back`, `set` to a fresh value, said-once joined
> text; no new errors, no meaning change), phase 2 (plain warnings
> for the patterns phase 4 will refuse) and phase 3 are done and
> tested. Phase 3 landed the design-approved plain phrases only:
> `given` parameters (the task keeps the value; callers must give,
> pass fresh, or pass a copy), `a copy of` (always deep), nested
> field reads (`joel's home's city`), and through-owner add/set
> (`add x to state's out`, `add y to item 1 in rows`,
> `set the moved of item index in env to yes`). `given`/`copy` are
> contextual, not reserved words (corpus p098 names a value
> `given`). The self-hosted compiler was rewritten from 59
> warnings to zero (env parameters changeable, field aliases
> become add-through-owner, `add_child` and kin take `given`
> children, copies where a second value is honestly needed), and
> stage 1 now emits the same warnings (as assembly comments, its
> only voice) and the same shallow frees as stage 0. The stage-2
> fixpoint passes byte-identical. Examples, corpus and
> book/docs/wiki snippets are at zero warnings except one book
> snippet that teaches the pattern and quotes its warning (ch11
> shared names; ch12's nested `home` was resolved by reading
> through the owner). Lists and records are still shared when
> named or lent, warnings are still warnings, and
> shared/escaping/nested values still leak: that is phase 4.
> Self-compile timing, stated plainly: stage 1 compiling
> `compiler.hum` is about 0.24s median in the sandbox, against
> about 0.11s before the rewrite. The reason is honest copies at
> ownership boundaries (peeked lines/tokens, env copies, child
> copies) until phase 4's checker lets lends be returned and
> stored safely; correctness first, and the slowdown is named
> here rather than hidden.
>
> Phase 0 checker-truth counts (heap kinds only; text excluded
> per D4). Examples (35 runnable): bare_alias 1, field_alias 1,
> changeable_param_task 1, add_statement 3, stored_local 1.
> Corpus humble100 (100): bare_alias 1, field_alias 1,
> stored_lent 1, changeable_param_task 3, add_statement 9.
> Book snippets (124): bare_alias 2, field_alias 2,
> changeable_param_task 4, add_statement 12. Selfhost via
> `compiler.hum` entry (includes syntax/tokens modules):
> changeable_param_task 52, add_statement 1052, bare_alias 2,
> field_alias 21, stored_lent 10, stored_local 19,
> shared_mutation 14, return_lent 10, use_after_store 2,
> call_alias_exclusive 0. Against section 3's syntactic counts:
> beginner heap aliasing is far smaller than the syntactic
> over-count (95 bare aliases were mostly text/number), and the
> selfhost mass is exactly where section 3 said it was.
>
## 1. The problem, in one paragraph

v0.3 ownership is a *correctness* system, not a *memory* system.
`lend` and `give` are checked (use-after-give is a plain compile
error), `changeable` parameters are checked, and then every
joined text, list, record and maybe/outcome box is allocated with
`malloc` and never freed (SPEC "honest gaps"; `humble.py` has 11
`call malloc` sites, 1 `realloc`, 1 `calloc`, and no `free`
anywhere; `selfhost/runtime.hum` mirrors this). Worse for the
future: lists and records are **shared when named or lent**, so
`let same be names` makes two names for one list and a change
through either is seen through both (book ch11 teaches this
honestly). You cannot bolt deterministic freeing onto that:
the moment one name's scope ends and frees the list, the other
name dangles. And you cannot bolt a Rust-style borrow checker
onto it without breaking programs that rely on shared mutation.
v0.4 has to pick a model, say what breaks, and migrate the book,
the corpus, and — hardest — the self-hosted compiler, which is
built out of exactly the patterns in question.

The design principles do not change, in order: **readability,
then security, then speed** (docs/roadmap.md). A model that is
safe but makes beginners cry loses. A model that is friendly but
leaks or dangles loses. The vocabulary stays `lend` and `give`;
book ch11 already promises readers "the wording will stay `lend`
and `give` as the checker grows."

## 2. Where v0.3 actually stands

### 2.1 The rules today

- Passing a value plainly lends it; `lend name` says so out loud;
  `give name` moves it, and using `name` afterwards is a compile
  error ("'name' was already given away, so it cannot be used
  again. Lend it instead of giving it if you still need it
  afterwards."). Setting a fresh value into a `changeable` name
  revives it after a `give`. (SPEC "Ownership: lend and give";
  book ch11.)
- Moves are checked in straight-line order and conservatively
  across blocks: a `give` inside an `if` poisons the name after
  the block even if the branch might not run. The checker lives
  in `humble.py` around the `moved` flag on each symbol
  (`humble.py:1681` Symbol dict, `:1717` use-after-give error,
  `:1722` give sets moved, `:2461` set revives).
- A `changeable` parameter (`to grow a changeable items as list
  of text:`) may add to the list, set a record field, or set the
  parameter itself. The caller must pass a `changeable` value by
  its plain name, checked at compile time. Ordinary parameters
  cannot be changed. This is already, in Rust terms, an
  exclusive mutable borrow — Humble just does not yet check the
  *exclusivity* half.
- There are no lifetimes, and a lent value cannot be stored
  anywhere that outlives the call "because there is nowhere to
  store it" — except, quietly, there is: you can `add` a lent
  record into a list, or put a lent list into a record field,
  and today that simply shares it. That quiet escape hatch is
  load-bearing in the self-hosted compiler (§3.3).
- Text is immutable. There is no operation that changes text in
  place; `+` joins into a fresh allocation. This fact matters
  enormously below: immutable values can be shared safely, only
  their *freeing* is hard.
- Numbers, truths and choices are small values (i64, bool, case
  number). They are copied by the machine whether we say so or
  not, yet `give count` still poisons `count` — uniformity is a
  deliberate teaching choice (book ch11).
- Representation (SPEC "How v0.3 compiles"): text is a length
  followed by letters; a list is count, capacity, pointer to
  items; maybe/outcome is a tag plus the value inside (a heap
  box when the payload is heap); a record is one 8-byte slot per
  field. Helpers are hand-written assembly over libc
  printing/memory/files only.

### 2.2 What "shared" buys today, and what it costs

Sharing is why the self-hosted compiler is writable at all in
v0.3. One `CompilerState` record is threaded as a `changeable`
parameter through nearly every task (19 such tasks in
`selfhost/compiler.hum`, 31 in `selfhost/syntax.hum`, 2 in
`selfhost/tokens.hum` — 52 of the 56 changeable-parameter tasks
in the whole tree). Inside those tasks, code routinely takes a
second name for a piece of the state and mutates through it:

```text
to emit a changeable state as CompilerState and a line:
    changeable out be state's out
    add line to out
done
```

`out` is an alias for the list inside `state`; `add` through
`out` grows `state`'s list. That is shared mutation as a
programming technique, used 85 times in the form
`let/changeable x be y's field` across selfhost, examples and
corpus, and in the tree-building heart of the parser:

```text
to add_child a changeable parent as Node and a child as Node:
    changeable kids be parent's children
    add child to kids
done
```

Here `child` arrives as an ordinary (lent) parameter and is
*stored* into the parent's children list — a lent value escaping
into a structure that outlives the call, the exact thing the
SPEC says cannot happen. It happens at 25 `add_child`
call sites in `syntax.hum` alone, plus direct `add … to kids`
in `wrap_node`/`pair_node` and friends. Any v0.4 model must
either bless this pattern in some form or pay to rewrite the
parser's tree building.

## 3. Breakage inventory (measured, not guessed)

Counts below are from grep over the tree at head `728db1c5`:
143 `.hum` files (36 examples, 101 corpus, 6 selfhost). Book
snippets are counted separately where noted. Patterns are
syntactic, so they over-count (a `let x be y` where `y` is a
number is harmless) — the point is the shape and where the mass
sits.

| Pattern | Occurrences | Files | Where the mass is |
|---|---|---|---|
| `lend name` | 28 | 20 | corpus 20, examples 7, selfhost 1 |
| `give name` as argument | 6 | 6 | spread thin |
| `changeable` parameter task | 56 | 7 | **selfhost 52**, corpus 3, examples 1 |
| `changeable x be …` declaration | 281 | 52 | everywhere |
| `add … to name` | 1,064 | 13 | **selfhost 1,052** (997 are `add … to lines` in runtime.hum building assembly text) |
| `set x …` / `set x's field …` | 263 | 44 | spread |
| `let/changeable x be y` (bare alias) | 95 | 32 | selfhost 56, corpus 26, examples 13 |
| `let/changeable x be y's field` | 85 | — | mostly selfhost |
| list literal bound to a name | 36 | 31 | examples/corpus |
| record literal bound to a name | 16 | 14 | examples/corpus |
| `give back name` (return a name) | 134 | 31 | selfhost-heavy |
| text join `a + "…"` | 413 | 45 | everywhere |

Reading the table honestly:

1. **Beginner code barely uses the dangerous patterns.**
   Examples + corpus together have 4 changeable-parameter tasks,
   12 `add` statements outside selfhost, and their bare aliases
   are mostly numbers/truths/choices (`let favourite be green`,
   corpus p069) or text. The one place shared mutation is
   *taught* is book ch11's honest-limits example
   (`let same be names`, add through `names`, see it through
   `same`) — which exists precisely to warn about it.
2. **The self-hosted compiler is the breakage.** 52
   changeable-parameter tasks, ~1,052 `add`s, 56 bare aliases,
   dozens of field aliases, and a syntax tree (`Node` with
   `children is a list of Node`, syntax.hum:16) built by storing
   lent children into parents. If v0.4 breaks selfhost, v0.4
   does not ship, because stage 1 must compile itself to the
   stage-2 fixpoint.
3. **Text joining is everywhere** (413 joins). Any model that
   makes text expensive or awkward to pass around will be felt
   in every program, starting with error messages built as
   `"line " + text of n + ": " + message` (compiler.hum:65).

### 3.1 Would selfhost survive aliasing-XOR-mutability?

Mostly yes, with named wounds. The dominant pattern —
one `changeable state` threaded down a call chain, mutated in
the callee, used by the caller after return — is exactly Rust's
`&mut` reborrow pattern and is legal under exclusivity as long
as the caller does not touch `state` *while* the callee holds
it, which straight-line code naturally satisfies. The wounds:

- **Field aliases** (`changeable out be state's out; add line to
  out`, compiler.hum:70; same shape at :87 `literals`, syntax
  add_child:70). Under a checker this is a mutable borrow of a
  field; legal only if `state` itself is not used until `out`
  is done. In `emit` that holds trivially. A checker needs
  field-level borrow tracking or a rewrite to
  `add line to state's out` (if the language allows adding
  through a field directly — today it does not, hence the
  alias). **Recommendation in §6: allow `add x to state's out`
  and `set` through fields, deleting most field aliases by
  making them unnecessary.**
- **Two changeable parameters that could alias.** Tasks like
  `gen_expr(state, env, node)` take `changeable state` plus
  ordinary `env`/`node`. Exclusivity is fine. But
  `add_child(parent, child)` with both records: if a caller ever
  passed the same node as both, exclusivity breaks. Call sites
  pass fresh nodes (`make_node`, `parse_expr(cursor)`,
  `wrap_node(...)`) or distinct locals (`then_node`, `stmt`).
  A checker must prove distinctness or forbid the call shape;
  fresh-temporary arguments are provably distinct, named ones
  need a rule (§6.4).
- **Storing lent values** (`add child to kids` where `child` is
  a lent parameter). This is the deepest wound. Under ownership,
  storing must *move*: the parameter should be a `give`
  parameter, i.e. `add_child` takes ownership of `child`. Call
  sites passing temporaries are already moves in spirit. Call
  sites passing named locals (`add_child(node, then_node)` then
  `add_child(then_node, stmt)`, syntax.hum:1023-1025) use the
  child *after* storing it — under move semantics that is
  use-after-give and needs restructuring (build children before
  attaching, or attach by a lent path). This is real surgery in
  parse_body/parse_statement, maybe a dozen sites.
- **`env` lists passed alongside `state`** (compiler.hum
  `expr_kind(state, env, node)` etc.): `env` is an ordinary
  parameter holding `list of Symbol`; infer/gen tasks also do
  `changeable env_ref be env` (compiler.hum:551, :1293) to
  mutate a copy of the header — wait, no: to mutate the *same*
  list through a second name, since only `changeable` lists can
  grow. That is shared mutation of a lent list, deliberately.
  Under exclusivity, `env` must become a `changeable` parameter
  (it is mutated: symbols are added as blocks are entered) and
  callers must hold it changeably. Mechanical, but it touches
  every infer/gen signature.
- **Cycles:** the syntax tree is a tree, state records point at
  lists of records that do not point back. No cycles exist in
  selfhost today. A model that forbids cycles costs selfhost
  nothing; a model that must *collect* cycles pays for a
  problem the biggest program does not have.

Verdict: selfhost survives a borrow checker with a bounded,
mechanical-plus-a-dozen-sites rewrite. It does **not** survive
value semantics (copy-on-write) without a performance and
semantics rewrite — `state` copied on every call would lose
mutations, which is the whole point of threading it.

## 4. The five candidate models

Each is judged on: beginner readability (plain-English errors),
assembly emission complexity, contract-proving interaction,
migration breakage (book/corpus/selfhost), selfhost impact,
performance, security.

### A. Rust-like borrow checker

`lend` = shared borrow (many readers, no writer), `changeable`
parameter = exclusive borrow (one writer, no other access),
`give` = move, owner frees at scope end. Lifetimes inferred,
never written (Humble has no syntax for them and should not
grow any; borrows may not be stored in records/lists at all in
v0.4 — see §6).

- *Readability:* the concepts map onto words beginners already
  have (lend/give/changeable). Errors can be sentences: "You
  lent 'names' to 'grow', which may change it, so you cannot
  also read 'names' on this line." The risk is the *volume* of
  errors in code that today just works, and second-order errors
  ("cannot lend because already lent changeably two calls up")
  that need careful message design.
- *Asm:* freeing is a `free` call at scope exits plus recursive
  free helpers per kind (list of records frees each record).
  Moderate, and the emitted comments can say `# free names (its
  scope ends)`. No run-time bookkeeping.
- *Contracts:* best interaction. Exclusivity means a `promises`
  about a changeable parameter cannot be invalidated by an alias
  mid-task; shared lends mean `needs` facts about a lent list
  stay true during the call. This is the only model that makes
  the prover *stronger*.
- *Breakage:* §3.1 — selfhost surgery, book ch11 rewrite,
  corpus/examples nearly untouched.
- *Performance:* zero overhead; frees are deterministic.
- *Security:* no use-after-free, no double-free, no data race
  surface if threads ever arrive. Strongest.

### B. Arena / region per task or program

Allocate everything from a bump arena; free the whole arena at
task return or program exit. No per-value checker.

- *Readability:* invisible — nothing to learn. But it teaches
  nothing, and `lend`/`give` become decoration.
- *Asm:* simplest freeing story (one arena reset), but every
  allocation site changes, and values that escape a task
  (returned lists, records stored in caller structures) need
  promotion to a longer-lived arena — the classic region
  inference problem, which is a borrow checker wearing a trench
  coat.
- *Contracts:* neutral; aliasing still invalidates promises.
- *Breakage:* none syntactically. Semantically, long-running
  programs still grow without bound inside one task (the
  compiler compiling a big file is one long task tree), so the
  leak is bounded by task, not solved.
- *Performance:* fast allocation, poor reclamation.
- *Security:* no dangling if regions are sound; unsound if
  escape analysis is wrong, and escape analysis is the hard part.

Verdict: good as an *implementation* trick for temporaries
(§6.7), bad as the language model.

### C. Hidden reference counting

Every heap value carries a count; naming/lending increments,
scope end decrements, zero frees. Shared mutation stays legal.

- *Readability:* invisible until it is not: cycles leak
  silently, and "why is my program using so much memory" has no
  plain-English answer. Beginners learn nothing about ownership;
  `give` becomes a lie (the value is not handed over, it is
  shared with a counter).
- *Asm:* every name binding, parameter pass, field store, list
  add and return needs incref/decref emission, including on
  contract-failure and bounds-check exit paths. The readable
  assembly gets noisy: `# names now has 3 owners`. Doable, ugly.
- *Contracts:* aliasing remains, so promises about mutated
  values stay unprovable in the interesting cases.
- *Breakage:* zero. That is its whole appeal.
- *Performance:* count traffic on every pass; text joins (413
  sites) pay constantly. Atomicity questions if threads arrive.
- *Security:* memory-safe except cycles leak (a DoS-shaped
  leak in long-running programs). No use-after-free.

Verdict: the "do nothing, but tidier" option. It spends the
v0.4 budget without buying the safety or the teaching.

### D. Copy-on-write / value semantics

Lists and records behave like numbers: naming copies (lazily,
copying only when one copy is mutated).

- *Readability:* beautiful mental model — "two names, two
  lists" — until mutation-through-parameter silently stops
  working: `grow(names)` grows its copy, caller's `names`
  unchanged. That breaks the changeable-parameter feature, the
  bank account example, and all 52 selfhost state-threading
  tasks. Keeping changeable parameters as the one sharing
  exception reintroduces aliasing through the back door.
- *Asm:* copy helpers per kind, deep-copy questions for nested
  records (is `tags` copied when a `Person` is?), COW needs a
  shared flag — reference counting again, plus copy logic.
- *Contracts:* strong (no aliasing except changeable params).
- *Breakage:* catastrophic for selfhost, moderate for book
  (ch11's shared example inverts), small for corpus.
- *Performance:* hidden copies of big lists/records; the syntax
  tree would copy on every `add_child` under naive COW.

Verdict: right model for a different language. Humble already
chose lending; COW un-chooses it.

### E. Hybrid: owned by default, shared only when said out loud

Single owner for lists/records/boxes; `lend` shared-read,
`changeable` parameter exclusive-write, `give` move — that is
model A — **plus** two pressure valves: immutable **text is
reference-counted invisibly** (it cannot form cycles and cannot
be mutated, so counting is safe and silent), and an explicit
future `shared` kind is reserved in the design (not in v0.4
syntax) for the day a program truly needs two owners, so nobody
has to fake it with aliases.

- *Readability:* A’s vocabulary, minus A’s sharpest edge: text,
  the value beginners pass around most, never produces a borrow
  error. `let same be name` for text just works, forever.
- *Asm:* A’s freeing for lists/records/boxes; text gets a count
  word in its header and incref/decref only at bind/pass/store
  of text. Joined-text temporaries can still be freed eagerly
  when the compiler proves single ownership (the common
  `"a" + b + "c"` chain).
- *Contracts:* A’s benefits; text immutability already made
  text contracts stable.
- *Breakage:* A’s breakage, minus every text alias (the bulk of
  the 95 bare aliases are text/number/truth).
- *Performance:* near A; text count traffic only.
- *Security:* A’s guarantees; text counting cannot cycle.

## 5. Recommendation

**Model E: owned lists/records/boxes with a borrow checker
behind the existing words; text reference-counted invisibly;
`shared` reserved, not shipped.**

It is the only option that (a) actually frees memory
deterministically, (b) makes contract proving stronger instead
of weaker, (c) keeps the book's vocabulary true, (d) leaves
beginner code almost untouched, and (e) gives selfhost a
bounded rewrite instead of a new architecture. B and C spend
effort to avoid the decision; D reverses a decision already
taught; pure A is E with unnecessary text friction.


## 6. The recommended model, in Humble words

### 6.1 Syntax changes: almost none

No new keywords in v0.4. The three existing forms gain precise
meanings:

- **Plain pass / `lend name`** — a shared lend. The task may
  read the value; it may not change it, store it, or give it
  away. Many shared lends of one value may exist at once. The
  caller may keep reading the value during the call, but may
  not change it until the call returns (today nothing stops
  `grow(names)` and a simultaneous read of `names` in the same
  expression; v0.4 orders them).
- **`changeable` parameter** — an exclusive lend. The task may
  change the value; while the call runs, the caller may not
  read or change it through any other name. This is the
  existing syntax and the existing caller rule (pass a
  `changeable` value by its plain name), plus exclusivity.
  There is deliberately **no** `lend changeable name` call-site
  form: the header already warns the caller, and book ch11
  teaches reading the header as the warning label. (Open
  decision D2.)
- **`give name`** — a move, as today, now also for storing:
  putting a list/record/box into another list, a record field,
  or a `give back` **moves** it. The receiving structure becomes
  the owner. Using the old name afterwards is the existing
  plain error.
- **`let same be names`** where `names` is a list/record/box —
  a move, exactly as if written `let same be give names`…
  except Humble has no such form today, so v0.4 must choose:
  either bare naming of a heap value moves (and `names` is
  poisoned), or bare naming is an error that teaches the two
  honest forms: `lend` for a look, `a copy of names` for a
  second list. **Recommendation: error, with the teaching
  message** (§6.3), because a silent move in a `let` line is
  the least readable option and book ch11 currently teaches the
  opposite. Text/number/truth/choice naming is unchanged
  (copy/count, never an error). (Open decision D1.)
- **`a copy of names`** — the one new phrase, if D1 chooses the
  error: a fresh list/record with the same items/fields
  (shallow: items that are themselves lists/records are lent
  into the copy — no, they cannot be stored lent; they are
  copied too, recursively, or the phrase is only for lists of
  small values/text in v0.4). Deep copy is the only version
  that is always sound; its cost is visible in the wording.
  (Open decision D3.)

Two small grammar relaxations that *remove* aliasing idioms:

- `add line to state's out` — adding through a record field,
  so `changeable out be state's out` aliases die of
  unnecessity. Same for `add x to item 2 in rows` if rows is a
  list of lists (bounds-checked as today).
- `set` already works through fields; no change.

### 6.2 Freeing rules

- The owner frees at scope end: end of task, end of block
  (`done`), or when a `changeable` name is set to a fresh value
  (the old value is freed first — the labelled shelf is emptied
  before the new thing goes on it).
- Freeing is deep and kind-directed: a list frees its items
  (recursively for lists/records/boxes, decref for text), then
  its item storage, then its header. A record frees each heap
  field, then itself. A maybe/outcome box frees its payload if
  present. The compiler emits a per-kind free helper once, with
  comments, e.g. `# free names: a list of text, its items first`.
- `give back value` moves ownership to the caller; nothing is
  freed. Returning a lent parameter or a field/item of a lent
  value is an error (§6.3) unless the kind is text/small
  (counted/copied, always safe to return).
- Temporaries (a list literal passed straight to a task, a
  joined text in a `say`) are owned by the statement and freed
  at statement end if not stored or returned. Joined text that
  is only read (compared, said, measured) is freed eagerly
  without count traffic when single ownership is obvious.
- Contract failure, bounds failure and other run-time stops:
  the program is exiting; v0.4 does not unwind frees on the
  stop path (the OS reclaims). This is stated in the SPEC so
  nobody mistakes it for a leak in normal running. (Open
  decision D6.)
- `the arguments` list is owned by `main`'s scope; its texts
  are counted like all text.

### 6.3 Error messages (the actual product)

Borrow checking lives or dies on these sentences. Drafts, in
the house style (line number, what happened, the fix):

```text
Line 4: 'same' would be a second name for the list 'names', and
a list has one owner. Lend it for a look, give it to hand it
over, or write 'a copy of names' for a second list.
```

```text
Line 9: 'names' is lent to 'grow', which may change it, so it
cannot also be read here. Read it after the call, or lend it to
a task that only looks.
```

```text
Line 12: 'child' is only lent to this task, so it cannot be
kept in 'parent'. If this task should keep it, the caller must
give it: declare the parameter so it is given, not lent.
```

(That last one forces a syntax question: how does a header say
"this parameter is given to me"? Today parameters are lent
unless changeable. Options: a `given` word in the header —
`to add_child a changeable parent as Node and a given child as
Node:` — plain English, one new word. Recommendation: yes,
`given`. Open decision D2.)

```text
Line 7: 'names' was already given away on line 5, so it cannot
be used again. Lend it instead of giving it if you still need
it afterwards.
```

(Existing message, plus the line where the give happened —
cheap, high value.)

```text
Line 15: this task gives back 'items', but 'items' is only
lent to it. Give back a copy, or have the caller give it to
you.
```

### 6.4 The checker, concretely

v0.4 does not need Rust's full generality. The restrictions
that keep it beginner-sized:

1. **Borrows are never stored.** A lent value may not be put in
   a list, record field, or box, and may not be given back.
   Therefore no lifetimes in types, no lifetime syntax, ever,
   in v0.4. (If `shared`/stored borrows are ever wanted, that
   is v0.5+ with its own design.)
2. **Borrows live for one call or one statement.** Shared and
   exclusive lends are checked at call sites and within a
   statement's expression tree. There is no borrow that spans
   statements except a `changeable` parameter inside its task
   (which is exclusive for the task's duration — the caller
   side is one call) and field/item access within a statement.
3. **Aliasing check is name-based and conservative**, extending
   today's `moved` flag: each symbol gains a state — owned,
   lent-shared (count), lent-changeable, given-away — and the
   checker walks statements in order, as it already does for
   moves. Two arguments to one call may not be the same heap
   name if either is changeable/given; a fresh temporary
   argument is always distinct. `f(names, names)` read/read is
   fine; `grow(names)` plus reading `names` in another argument
   of the same call is the §6.3 error.
4. **Field and item access borrow the container.** Reading
   `joel's name` shared-lends `joel` for the statement;
   `set joel's age …` and `add x to state's out` exclusively
   lend the container for the statement. Nested paths
   (`state's tasks`, then a field of an item) borrow the root
   name; v0.4 does not track disjoint fields (so
   `f(state's out, state)`-style calls are refused even when a
   smarter checker could allow them — conservative, documented,
   same spirit as conservative move checking today).
5. **Blocks:** lends do not cross `done`. A value given away
   inside an `if`/`repeat`/`when` block stays given away after
   it (today's conservative rule, kept). A `changeable` name set
   inside a block frees the old value at the `set`, not at
   block end.
6. **Recursion** needs nothing special: each call's lends are
   its own; exclusivity is per call frame. A recursive task
   taking `changeable state` re-lends exclusively down the
   chain, which is exactly the selfhost pattern.

### 6.5 Cycles, nesting, escaping

- **Cycles cannot be built.** Storing moves, borrows cannot be
  stored, and a value cannot be moved into itself or into a
  structure it already owns (the checker refuses
  `add names to names`-shapes by name; deeper cycles would
  require a stored borrow or a shared owner, neither of which
  exists). Therefore deep freeing always terminates and no
  collector is needed. This is a feature to say out loud in
  the book: "a list cannot contain itself, so tidying up
  always finishes."
- **Nested records/lists** free recursively; the per-kind free
  helper is generated from the declaration, so `Node` frees
  `children`, which frees each child `Node`, and so on. Depth
  is data depth; a pathological 100k-deep tree frees by
  recursion in the helper — same stack risk as printing or
  comparing it today, noted honestly.
- **Escaping returns:** only owned values (or text/small) may
  be given back. A task that builds a list and returns it moves
  it; a task that receives a list lent and wants to return it
  must copy or demand `given`. `make_node`/`wrap_node` already
  have the right shape.
- **Changeable parameters** keep today's caller rule and gain
  exclusivity; setting the parameter itself
  (`set items to an empty list of text`) frees the caller's old
  list and installs the new one in the caller's name — that is
  already the semantics, now with the free made explicit.
- **Text** is immutable and counted; letter access, slicing,
  split/join produce owned-or-counted text as today, with
  decref at scope end. String literals are immortal (count
  pinned), so `let name be "Joel"` costs nothing.

### 6.6 Contract proving interaction

Exclusivity is a prover upgrade: inside a task, a `changeable`
parameter's value can only change through that parameter, so
`needs` facts survive until the task itself breaks them, and
`promises` about the parameter or result cannot be invalidated
by a caller alias during the call. Shared lends freeze the lent
value for the call, so `needs how many in names is more than 0`
stays true while a reader task runs. The prover does not need
new machinery in v0.4; it needs the checker to *stop* the
aliasing that made its facts unsafe, and the SPEC to say which
contract facts are now stable. One caution: freeing at scope
end must not free a value a `promises` check still needs to
inspect — contract checks run before the frees of the scope
they guard. Ordering rule, stated once, tested.

### 6.7 Assembly emission

- New helpers: per-kind free functions, text incref/decref,
  emitted once with comments. Scope-end frees emitted at block
  exits and task exits, each commented with the name and why:
  `# free names (end of main; names owned it)`.
- Early `give back` frees everything owned in scope except the
  returned value, in reverse declaration order. This is the
  fiddliest emission change: every give-back site needs the
  live-owned set. The compiler already tracks symbols per
  scope; the set is computable at each site.
- Arena trick, optional and internal: statement temporaries
  that never escape may be freed in bulk at statement end
  instead of one by one. Only if profiling says frees hurt;
  readability of output argues for explicit frees first.
- Stage 1 (`runtime.hum`) must emit byte-identical assembly to
  stage 0 for the fixpoint, so every emission change is made
  twice, in Python and in Humble, and the fixpoint re-proved.
  This doubles the cost of emission work and is priced into
  §8.

## 7. Migration plan

Phased, warnings before errors, selfhost last-but-before-ship:

1. **Phase 0 — measure. DONE** (counts in the status banner). Add a hidden `--ownership-report`
   (stage 0 only) that walks a program and reports would-be
   v0.4 errors without failing. Run it over examples, corpus,
   book snippets and selfhost; publish the real breakage list
   in this document's successor. This replaces §3's syntactic
   counts with checker truth before any semantics change.
2. **Phase 1 — freeing without checking. DONE** (shallow, stage 0). Implement scope-end
   freeing for values the compiler can already prove single-
   owner (fresh literals, joined text, task-local lists never
   aliased). No program changes meaning; leaks shrink. This
   de-risks emission and the free helpers.
3. **Phase 2 — warnings. DONE** (59 selfhost warnings became
   phase 3's list; examples/corpus/book cleaned, taught book
   warnings quoted). v0.4 checker runs in warn mode:
   shared-mutation and stored-lend sites print plain warnings
   ("this will be an error in v0.4: …"), programs still run.
   Book and corpus are cleaned to zero warnings; examples too.
4. **Phase 3 — selfhost rewrite. DONE.** `env` parameters became
   changeable, field aliases became `add … to state's out`,
   `add_child` takes a `given child`, parse_body restructured,
   `given`/`a copy of`/nested reads/through-owner forms landed in
   both stages, stage 1 emits the same warnings and frees, and
   the stage-2 fixpoint is re-proved byte-identical. Selfhost is
   at zero ownership warnings.
5. **Phase 4 — errors on.** Warnings become errors; version
   bumps to v0.4.0; book ch11 rewritten (the honest-limits
   section becomes the exclusivity section; the shared example
   becomes the error example), SPEC/ownership.md/roadmap
   updated, changelog entry names every breaking change.
6. **Edition flag?** Recommendation: **no** permanent edition
   system. A temporary `--v03-ownership` escape hatch during
   phases 2–3 only, removed at phase 4, so the language does
   not carry two ownership models forever. Humble is young;
   one clean break, well announced, beats Rust-style editions
   at this scale. (Open decision D5.)

Order inside the tree: corpus/examples first (nearly free),
book second (teaching), selfhost third (surgery), stage-1
checker last (it must check the new selfhost). Transpilers
(tools/cross.py) need a pass: Tok has arena memory and no
borrow checker, so humble2tok output is unaffected semantically,
but tok2humble output may now be refused where Tok shared
freely — the 100/100 corpus proof must be re-run and any
failures documented as a transpiler limit or fixed by emitting
copies.

## 8. Effort and risks

Rough rounds (a round = one focused worker pass with full
suite, as in recent Humble work):

| Piece | Rounds | Notes |
|---|---|---|
| Phase 0 report + real breakage list | 1 | stage 0 only |
| Free helpers + scope-end freeing (stage 0) | 2–3 | early give-back sets are the fiddly part |
| Checker: borrow states, call-site exclusivity, stored-lend refusal | 2–3 | extends existing moved-flag walk |
| Text counting | 1 | header word, incref/decref sites |
| `given` parameter + `a copy of` + `add … to field` grammar | 1 | parser + checker + book |
| Book ch11 + SPEC + docs rewrite | 1 | snippets are tests; harness catches drift |
| Selfhost rewrite to zero warnings | 2–4 | parse_body surgery is the unknown |
| Stage-1 checker + emission parity + fixpoint | 3–5 | every stage-0 change, again, in Humble |
| Transpiler re-proof (100/100 both ways) | 1 | may surface tok2humble sharing |
| **Total** | **14–20 rounds** | phases 0–2 are shippable value alone |

Risks, honestly:

- **Error-message quality** is the product risk. A correct
  checker with confusing sentences fails the readability
  principle and teaches beginners to fear `lend`. Mitigation:
  every checker error gets a book common-mistake entry and a
  test quoting it, as today.
- **Selfhost rewrite could stall the fixpoint.** If stage 1
  cannot express its own checker cleanly, v0.4 ships stage-0-
  only and self-hosting regresses — unacceptable. Mitigation:
  phase 3 before phase 4; do not flip errors on until stage 1
  compiles itself under the new rules.
- **Conservative refusals** (disjoint fields, use-after-store
  restructuring) will refuse some fine programs. Documented,
  same as today's conservative moves; revisit only with
  evidence from real programs.
- **Freeing bugs are security bugs.** A double-free or
  use-after-free introduced by the compiler is worse than the
  leak it fixes. Mitigation: phase 1 freeing only where
  single-ownership is trivially provable; adversarial tests
  (give in branches, set-revive, early give-back, nested
  frees) before phase 4.
- **Performance:** frees and text counting add instructions;
  the compiler compiling itself is the benchmark that matters
  (stage-1 native corpus100 was 0.144s median, 2026-12-31).
  Re-measure at phase 4; a slowdown beyond ~10% on self-compile
  needs a stated reason.

## 9. Open decisions for Joel

Each with a recommendation; none blocks phase 0.

- **D1. Bare naming of a list/record** (`let same be names`):
  move silently, or error teaching lend/give/copy?
  *Recommend: error.* Silent moves in `let` lines are unreadable
  and contradict ch11 as taught.
- **D2. New header words:** `given child` for move-in
  parameters; any call-site `lend changeable` form?
  *Recommend: `given` yes; call-site form no* — the header is
  the warning label.
- **D3. `a copy of`:** deep copy always, or shallow for lists
  of small values only in v0.4? *Recommend: deep, always* —
  one meaning, cost visible in the words.
- **D4. Text counting invisible, or text moves like lists?**
  *Recommend: invisible counting.* Text is the beginner's main
  value; borrow errors on text would be constant friction for
  zero safety gain (immutable, acyclic).
- **D5. Edition/escape hatch:** temporary `--v03-ownership`
  during migration, removed at v0.4.0, or permanent editions?
  *Recommend: temporary only.*
- **D6. Run-time stop path:** skip frees on contract/bounds
  failure (OS reclaims), or unwind properly?
  *Recommend: skip, documented.* The program is exiting; unwind
  machinery costs readability everywhere else.
- **D7. `shared` kind:** reserve the word/design now, ship
  later if a real program needs two owners?
  *Recommend: reserve in design, do not ship syntax in v0.4.*
  If selfhost surgery hits a wall, this is the pressure valve
  to reconsider — with evidence, not speculation.
- **D8. Scope of v0.4:** ownership only, or bundle 7+ parameter
  stack spill (the other Gemini item) into the same release?
  *Recommend: ownership only;* stack spill is a small,
  independent v0.4.x. One breaking change per release.

## 10. What v0.4 does not do

No lifetimes in syntax. No stored borrows. No threads, so no
send/sync vocabulary. No generics/abilities (roadmap items 5–6
stay separate). No optimiser. No change to contracts' surface
language. No `shared` syntax. The words remain `lend`, `give`,
`changeable`, plus at most `given` and `a copy of` — two plain
phrases a beginner can guess.

---

*Next step if Joel approves the direction: phase 0,
`--ownership-report` over the whole tree, replacing §3's
syntactic counts with checker truth. No code in this document
has been written yet.*
