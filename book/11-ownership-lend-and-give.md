# Ownership: lend and give

Here is a question most languages never make you answer: when you
hand a value to a task, who owns it afterwards?

It sounds abstract. It is not. Think of lending a friend your
ladder. You still own it; they use it and bring it back. Now think
of giving a friend your ladder. It is theirs. If you climb up to
your roof the next day expecting the ladder to be in your garage,
you have a problem — and the problem is not the ladder's fault.
You forgot what you did.

Programs have the same confusion, with worse consequences: a
value used after it was handed away, two parts of a program both
believing they are in charge of the same list, changes appearing
"by magic" because somebody else held the same thing. Rust made
this question famous by making the compiler track ownership
exactly. Humble borrows the idea and says it in human words:
**lend** and **give**.

This chapter is the basic, honest form of that idea. Humble v0.3
has no lifetimes and no full borrow checker yet — that is
roadmap, and the end of this chapter says plainly what that
means. What v0.3 does have is enough to catch the classic
mistake: using a value after you gave it away.

## Passing a value normally lends it

When you pass a value to a task in the ordinary way, you are
lending it. The task may look at it and work with it, but you
keep it, and you can use it again afterwards. You can also write
the lending explicitly with `lend`. It means exactly the same
thing as the plain form; it just says your intention out loud,
for the next reader. Both forms appear here:

```humble run
to shout a word:
    give back word + "!"
done

main:
    let name be "humble"
    say shout(name)
    say shout(lend name)
    say shout(lend name)
    say name
done
```

```output
humble!
humble!
humble!
humble
```

Each time, the task borrowed `name`, made a louder copy, and
handed the copy back. Your `name` never left your hands.

Lend as many times as you like. Lending does not wear a value
out, and the compiler never complains about a lend. Reach for the
explicit word when the distinction matters to a reader — for
example, in a stretch of code where some values are lent and
others are given, writing both words keeps the pattern visible.

Note that `lend` needs the name of a value. `lend "humble"` is an
error, because there is no owner to lend *from* — a literal is
just a value, passed plainly. The compiler tells you so, in so
many words, in the common mistakes below.

## Handing it over for good: give

`give` is the other choice. It hands ownership over:

```humble run
to shout a word:
    give back word + "!"
done

main:
    let name be "humble"
    say shout(give name)
done
```

```output
humble!
```

So far, so similar. The difference shows up if you try to use
`name` after that line. Add `say name` at the end of `main` and
the program will not compile at all. The compiler remembers that
you gave `name` away, and it stops you before the program runs —
not with a crash, not with garbage output, but with a sentence
explaining what you did. That message is quoted in full below;
it is worth reading once so you recognise it forever.

Why would you ever give, if lending is safer? Because sometimes
handing over is the truth of what your program means. A task that
takes charge of a list — sorting it, storing it, building on it —
should own it, and the caller should stop fiddling with it.
Writing `give` documents that transfer, and the compiler then
guards it: nobody, including future you, can quietly keep using
the old name and create two competing owners. One owner at a
time is the whole idea. When ownership moves, the old name goes
quiet.

Numbers and truths follow the same rule as text and lists, even
though they are small. `give count` gives `count` away, and using
`count` afterwards is the same compile-time error. The rule is
uniform on purpose: you never have to remember which kinds of
value are "special."

## Giving a list, lending a list

Lists make the difference tangible, because a list is a thing
that grows. Here a task counts a lent list, and the caller goes
on using it:

```humble run
to count_names a names as list of text:
    give back how many in names
done

main:
    changeable names be a list of "Joel", "Erin"
    say count_names(lend names)
    add "Angel" to names
    say count_names(lend names)
done
```

```output
2
3
```

Had that last call been `count_names(give names)`, the count
would still be taken — but `names` would be finished as far as
`main` is concerned, and any later use of it would be the
compile-time error from the common mistakes below. Lend a list
you still need; give a list you are handing over for good.

Records — the next chapter's topic — follow exactly the same
rules: lend a record to keep it, give a record to hand it over.
There is one ownership story in Humble, not one per kind of
value.

## Reviving a changeable name

Giving a value away retires the *name*, not the idea of the name.
If the name was declared `changeable`, you can put a fresh value
into it with `set`, and it lives again:

```humble run
to shout a word:
    give back word + "!"
done

main:
    changeable name be "humble"
    say shout(give name)
    set name to "again"
    say name
done
```

```output
humble!
again
```

This is the one way back, and it makes sense: the old value is
gone, but a changeable name is a labelled shelf, and you may put
a new thing on the shelf. A `let` name cannot be revived, because
a `let` name was never a shelf — it was the value itself, said
once.

## Letting a task change your value

So far, tasks have only looked at what they were lent. Sometimes
you want a task to *change* your value: add to your list, update
a field of your record. For that, the task declares the parameter
`changeable`:

```humble run
to grow a changeable items as list of text:
    add "Angel" to items
done

main:
    changeable names be a list of "Joel", "Erin"
    grow(names)
    say how many in names
    say the last of names
done
```

```output
3
Angel
```

Read the header as a sentence: "to grow a changeable items."
That word `changeable` is a warning label on the task: *calling
me will change what you pass.* In return, the compiler holds
both sides to it. Inside the task, only a `changeable` parameter
may be changed — adding to an ordinary parameter is a
compile-time error. And at the call site, you must pass a
`changeable` value by its plain name, so the change lands
somewhere you actually own. Passing a `let` value, or a literal,
to a task that may change it is refused before the program runs.

This is ownership doing quiet, practical work. No task can reach
into your values and alter them unless its header says so, in a
word you can see before you call it.

## Shared when named: the honest part

Now the part where this book owes you complete honesty, because
v0.3 ownership is the basic form, not the finished one.

Lists and records are **shared when named or lent**. If you write
`let same be names`, then `same` and `names` are two names for
one list, not two lists. Adding through one name is seen through
the other:

```humble run
main:
    changeable names be a list of "Joel"
    let same be names
    add "Erin" to names
    say how many in same
    say the last of same
done
```

```output
2
Erin
```

Sometimes that sharing is exactly what you want. Sometimes it
surprises. Naming a list or record does not copy it — and the
compiler now says so out loud. Compiling that program prints a
warning (the program still runs, exactly as shown):

```text
Line 3: warning: this will be an error in v0.4: 'same' would be a second name for the list 'names', and a list has one owner. Lend it for a look, give it to hand it over, or write 'a copy of names' for a second list.
```

That warning is the fuller ownership system arriving in stages:
first it measures, then it warns, and only later — in v0.4 —
does a second name for one list become an error. Until then the
defence is awareness, plus reading the warnings.

When you really want a second list, say so: `a copy of names` is
always a deep copy — the items, and anything inside them, are
copied too, so the two lists can change independently:

```humble run
main:
    changeable names be a list of "Joel"
    changeable copied be a copy of names
    add "Erin" to copied
    say how many in names
    say how many in copied
done
```

```output
1
2
```

And when a task should *keep* what it is passed — storing it in a
list or record of its own — its header says `given`:

```humble run
record Node:
    children is a list of Node
done

to add_child a changeable parent as Node and a given child as Node:
    add child to parent's children
done

main:
    changeable kids be an empty list of Node
    changeable root be a Node with children kids
    changeable leaf_kids be an empty list of Node
    let leaf be a Node with children leaf_kids
    add_child(root, give leaf)
    say how many in root's children
done
```

```output
1
```

Passing `leaf` plainly, or lending it, to `add_child` is refused
with a plain message teaching `give leaf`, a fresh value, or
`a copy of leaf`. The header told the truth again: this task
keeps what it is given.

Related honest limits, stated once and plainly:

- There are **no lifetimes** yet. In Rust, a borrow has a
  lifetime the compiler checks, so a lent value can be stored in
  other structures for exactly as long as it lives. In Humble
  v0.3, a lent value cannot be stored anywhere that outlives the
  call — because there is nowhere to store it. That is a real
  limit, and it keeps programs simpler than Rust's, for now.
- Moves are checked in straight-line order and **conservatively
  across blocks**. If you `give` a value inside an `if`, the
  compiler treats the name as given away afterwards, even if that
  branch might not have run. Conservative means it may refuse a
  program that would have been fine; it will not accept one that
  uses a given-away value.
- Freeing has begun, quietly. A fresh value with one provable
  owner — joined text, a list, a record that never escapes its
  task — is freed when its scope ends. Shared or escaping values
  still leak for now; they are exactly what the warnings above
  are about, and they get freed once every value has one owner.

The wording will stay `lend` and `give` as the checker grows.
What you learn here is the permanent vocabulary; the compiler
will simply become stricter and cleverer behind it.

## Common mistakes

**Using a value after giving it away.** This is the mistake the
whole chapter exists to catch. After `say shout(give name)`, a
further `say name` produces:

```text
Line 7: 'name' was already given away, so it cannot be used again. Lend it instead of giving it if you still need it afterwards.
```

Notice the message does not just scold; it suggests the fix. If
you still need the value, you meant to lend it. (Your line number
will point at your own second use.)

**Giving the same value twice.** Passing `give name` twice in one
call — `join_two(give name, give name)` — is the same error: the
first give already handed it over. One owner, one handover.

**Lending a literal.** `say shout(lend "humble")` is refused:

```text
Line 5: After 'lend' I need the name of a value, like: lend name
```

Lending and giving are things an owner does with a named value.
A literal has no owner; pass it plainly.

**Passing a `let` value to a task that may change it.** If `grow`
above is called with a list declared by `let`, the compiler
refuses:

```text
Line 6: 'grow' may change items, so it needs a changeable value it is allowed to change. Declare the value with 'changeable ... be ...' and pass its plain name.
```

Either declare your list `changeable`, because you do want it
grown, or do not call a task whose header warns you it changes
things. The header told the truth; believe it.

**Trying to change an ordinary parameter.** Inside a task,
`add "Angel" to items` where `items` is an ordinary parameter is
refused at compile time, because the caller only lent that list
for looking:

```text
Line 2: 'items' is a parameter, so nothing can be added to it. If this task should grow it, declare it changeable in the task header, like: to grow a changeable items as list of text:
```

If the task truly needs to change it, say so in the header with
`changeable`, and let callers decide with open eyes.

## Exercises

1. Write a task `greet` that gives back `"Hello, "` joined to a
   name. Call it twice with the same lent name, then say the name
   itself — three lines of output.
2. Write a program that gives a list of names to a counting task,
   then revives the same changeable name with a fresh one-item
   list and says how many are in it now.
3. Write a task `add_fruit` that takes a changeable list of text
   and adds `"pear"` to it. Start with a list holding `"apple"`,
   call the task, and say how many fruits you have and what the
   last one is.

### Answers

Exercise 1 — lending twice costs nothing; the name is still
yours at the end:

```humble run
to greet a person:
    give back "Hello, " + person
done

main:
    let name be "Joel"
    say greet(lend name)
    say greet(lend name)
    say name
done
```

```output
Hello, Joel
Hello, Joel
Joel
```

Exercise 2 — give the old list away, then put a fresh list on the
same changeable shelf:

```humble run
to count_names a names as list of text:
    give back how many in names
done

main:
    changeable names be a list of "Joel", "Erin", "Angel"
    say count_names(give names)
    set names to a list of "Humble"
    say how many in names
    say the first of names
done
```

```output
3
1
Humble
```

Exercise 3 — the header warns that the caller's list will change,
and it does:

```humble run
to add_fruit a changeable fruits as list of text:
    add "pear" to fruits
done

main:
    changeable fruits be a list of "apple"
    add_fruit(fruits)
    say how many in fruits
    say the last of fruits
done
```

```output
2
pear
```

## Recap

- Passing a value normally lends it; `lend name` says so out
  loud. You keep the value and may use it again.
- `give name` hands ownership over. Using the name afterwards is
  a compile-time error that suggests lending instead.
- A `changeable` name can be revived with `set` after a give; a
  `let` name cannot.
- A `changeable` parameter lets a task change the caller's value,
  and the caller must pass a changeable value by its plain name.
- Honest limits: no lifetimes yet, moves checked conservatively
  across blocks, lists and records shared when named, nothing
  freed yet. The words `lend` and `give` are permanent.

Next: [Records](12-records.md)
