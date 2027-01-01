# Records

Sooner or later, every program meets a thing that is really
several values travelling together. A person has a name *and* an
age. A book has a title *and* an author *and* a page count. An
account has an owner *and* a balance.

Without records, programmers fake this with parallel lists: one
list of names, one list of ages, and a prayer that item 3 in each
list still describes the same person after somebody sorts one list
and forgets the other. Or they pass five separate values to every
task and hope the order never gets mixed up — is it
`greet(name, age)` or `greet(age, name)`? The compiler cannot
help, because as far as it knows, nothing ties those values
together.

A **record** ties them together. It is a form with labelled
boxes: you declare the boxes once, with the kind of value each
box holds, and from then on the compiler checks every form you
fill in. Rust calls this a struct. Humble calls it a record,
because that is what it is: a record of one thing, with named
fields.

## Declaring a record

A declaration names the record and lists its fields, each with
its kind said out loud:

```humble run
record Person:
    name is text
    age is a number
done

main:
    changeable joel be a Person with name "Joel" and age 40
    say joel's name
    say the age of joel
    set joel's age to 41
    say joel's age
done
```

```output
Joel
40
41
```

There is a lot of plain English in that small program, so let us
walk through it slowly.

`record Person:` opens the declaration, and `done` closes it,
like every block in Humble. Inside, each line is a field:
`name is text`, `age is a number`. The kind is always said out
loud — a record is a promise about shape, and the shape is
written down where everyone can see it. Record names start with
a capital letter, like `Person`, so they stand out from values.

Making one reads as a sentence: `a Person with name "Joel" and
age 40`. Every field is named, with its value beside it. That
naming is the safety: there is no position to get wrong, no
mystery order to memorise. If you swap the two values, the
compiler notices, because `"Joel"` is text and the `age` box
holds a number.

Reading a field also reads as English, in either of two forms:
`joel's name` or `the age of joel`. They mean the same thing;
use whichever reads better in the sentence you are writing.

Changing a field uses `set`, and only works when the record
value is `changeable` — the same rule as every other value in
Humble. `set joel's age to 41` works above because `joel` was
declared `changeable`. Had he been declared with `let`, the
compiler would refuse, with a message quoted below. You may also
write `set the age of joel to 41`; the two forms are twins.

Field order when making a record does not matter.
`a Person with age 40 and name "Joel"` is the same person. The
names do the work, so the order is free.

## Fields can hold anything

A field's kind can be any kind you have met: text, number,
truth, a list, a choice, a maybe, an outcome, even another
record. Here is a person with a list of tags and a nickname that
may or may not exist:

```humble run
record Person:
    name is text
    age is a number
    tags is a list of text
    nickname is maybe text
done

main:
    let joel be a Person with name "Joel" and age 40 and tags a list of "humble", "tok" and nickname nothing
    let erin be a Person with name "Erin" and age 39 and tags an empty list of text and nickname some "E"
    say joel's name
    say how many in joel's tags
    when erin's nickname is:
        some nickname:
            say nickname
        nothing:
            say "no nickname"
    done
done
```

```output
Joel
2
E
```

Notice `nickname nothing` and `nickname some "E"`. Because the
field's kind is declared — `maybe text` — the compiler knows
what `nothing` means here, and you do not need a kind note. The
declaration carries that information once, so every use is
simpler. That is a recurring bargain with records: say the shape
once, out loud, and the compiler helps everywhere afterwards.

One small parsing note, stated plainly: field values stop at the
word `and`, because `and` separates the fields. If a field value
itself needs `and` or `or` — a truth computed from two
conditions, say — wrap that value in parentheses so the compiler
knows where it ends:

```humble run
record User:
    name is text
    active is truth
done

main:
    let age be 20
    let has_id be yes
    let joel be a User with name "Joel" and active (age is at least 18 and has_id)
    say joel's active
done
```

```output
yes
```

The parentheses around `age is at least 18 and has_id` are what
let that inner `and` belong to the `active` field instead of
starting another field.

## Records in lists

Records and lists are natural partners: a list of people, a list
of books, a list of accounts. The parallel-lists prayer from the
start of this chapter becomes one list, where each item is a
whole person. And because each item carries all its fields,
questions about the whole list become easy to ask. Here we list
everyone, then find the oldest by walking the list and
remembering the best name and age so far:

```humble run
record Person:
    name is text
    age is a number
done

main:
    let people be a list of a Person with name "Joel" and age 40, a Person with name "Erin" and age 39, a Person with name "Angel" and age 41
    for each person in people:
        say person's name
        say person's age
    done
    changeable oldest_name be ""
    changeable oldest_age be 0
    for each person in people:
        if person's age is more than oldest_age:
            set oldest_name to person's name
            set oldest_age to person's age
        done
    done
    say "oldest:"
    say oldest_name
    say oldest_age
done
```

```output
Joel
40
Erin
39
Angel
41
oldest:
Angel
41
```

Try writing that with parallel lists and feel the difference.
Here, `person's age` is that person's age, and there is no index
arithmetic to get wrong. Notice we remember the oldest *name and
age*, not a second name for the oldest person: the list owns its
people, and chapter 11's warnings are already pointing at second
names for one record.

## Records and tasks

A record can be passed to a task, given back from a task, and
held in a list — it is a value like any other, and the ownership
rules from the last chapter apply unchanged: lend a record to
keep it, give a record to hand it over. As with the lists in
chapter 8, the plain form `greet(joel)` would lend too — `lend`
below is written out loud only to make the intention visible,
never because records require it.

Here one task takes a lent person, with a contract about the
person's age — contracts and records compose, because a field
read is just a value — and another task builds a record and
gives it back, so the caller receives a whole person, fields
and all:

```humble run
record Person:
    name is text
    age is a number
done

to greet a person:
    needs person's age is at least 0
    say "Hello, " + person's name
done

to make_person a name and an age:
    give back a Person with name name and age age
done

main:
    let joel be make_person("Joel", 40)
    greet(lend joel)
    say joel's age
done
```

```output
Hello, Joel
40
```

If a task needs to *change* a record it is passed — update a
balance, say — declare that parameter `changeable`, exactly as
with lists in the last chapter. The header then warns every
caller, and the caller must pass a changeable record by its
plain name. The third exercise below practises this.

## Records inside records

A field can hold another record, so big shapes are built from
small named pieces. A person has a home; a home is an address
with a city:

```humble run
record Address:
    city is text
done

record Person:
    name is text
    home is Address
done

main:
    let joel be a Person with name "Joel" and home an Address with city "Lake Havasu City"
    let home be joel's home
    say joel's name
    say home's city
done
```

```output
Joel
Lake Havasu City
```

Note the two steps at the end: first `let home be joel's home`,
then `home's city`. In v0.3 you read one field at a time, naming
the inner record before reading inside it. It is one extra line,
and it reads clearly — which, in Humble, is the point. The
compiler does warn about it, honestly: `home` is a second name
for the record inside `joel`, and chapter 11 explained that a
record will have one owner in v0.4:

```text
Line 12: warning: this will be an error in v0.4: 'home' would be a second name for the record in joel's home, and a record has one owner. Read it through 'joel', or write 'a copy of joel's home' for a second record.
```

The program still runs as shown; reading through the owner in
one step arrives with the rest of v0.4. Also note
`an Address`, not `a Address`: both `a` and `an` work, so write
whichever sounds right.

## The honest part: sharing

Records, like lists, are **shared when named or lent** in v0.3.
`let same be joel` does not copy the person; it gives the same
person a second name. Change a field through one name and the
other name sees the change. That is worth knowing, so a change
never seems to happen "by magic" — and the compiler now warns
about second names, as you saw with `home` above, because in
v0.4 a record will have one owner.

Two more plain limits. A whole record cannot be `say`d, and two
records cannot be compared with `is` — say and compare their
fields, which is what you meant anyway. And freeing has only
begun: a fresh record with one provable owner is freed at scope
end, while shared records still leak until v0.4 gives every
record one owner. None of these limits stops you building real
programs today; all are stated so you are never surprised.

## Common mistakes

The compiler checks every form you fill in, and its messages name
the field at fault. Suppose `Person` has fields `name` and `age`,
declared at the top of the file, and `main` starts at line 5.

**Forgetting a field.** Making a person with only a name —
`let joel be a Person with name "Joel"` — is refused:

```text
Line 6: A Person needs every field, but 'age' is missing. Write: a Person with name ... and age ...
```

The message even sketches the shape of the fix. Every field,
every time: a record with a missing box is not a record.

**Inventing a field.** Adding `and height 180` to that same line
is refused, because `Person` has no such box:

```text
Line 6: Person has no field called 'height'. Its fields are: name, age.
```

Asking for a field that does not exist — `say joel's height` —
gets the same helpful list of the fields that do exist. A typo
in a field name is caught here, not three tasks later.

**Giving a field twice.** `name "Joel" and name "Joe"` is
refused:

```text
Line 6: The field 'name' of Person is given twice. Give it once.
```

**The wrong kind in a box.** `age "forty"` puts text where a
number belongs:

```text
Line 6: The field 'age' of Person holds number, but this value is text.
```

This is the parallel-lists bug, caught at the door: the values
can never silently land in each other's boxes.

**Changing a `let` record.** If `joel` was declared with `let`,
then `set joel's age to 41` is refused:

```text
Line 7: 'joel' is not changeable, so its field 'age' cannot be set. Declare it with 'changeable joel be a Person with ...' if its fields need to change.
```

Decide at declaration time whether this person's fields will
change, and say so with `changeable` if they will. (Your line
numbers will point at your own lines, wherever they sit.)

**Saying a whole record.** `say joel` is refused, because a
record is several values and `say` prints one:

```text
Line 7: A whole record Person cannot be said at once. Say its fields, like: say the name of it.
```

Say the fields you mean. Your readers will thank you too.

## Exercises

1. Declare a `Book` record with a `title` (text), an `author`
   (text) and `pages` (a number). Make one book and say its
   title and page count.
2. Declare a `Person` record as in this chapter. Make a list of
   three people and say how many of them are at least 40 years
   old. (A changeable counter and a `for each` loop will do it.)
3. Declare an `Account` record with an `owner` (text) and a
   `balance` (a number). Write a task `deposit` that takes an
   amount and a changeable account and adds the amount to the
   balance. Start an account at 100, deposit 25, and say the new
   balance.

### Answers

Exercise 1 — three labelled boxes, filled by name:

```humble run
record Book:
    title is text
    author is text
    pages is a number
done

main:
    let book be a Book with title "How to Program in Humble" and author "Joel" and pages 200
    say book's title
    say book's pages
done
```

```output
How to Program in Humble
200
```

Exercise 2 — walk the list of whole people, counting as you go:

```humble run
record Person:
    name is text
    age is a number
done

main:
    let people be a list of a Person with name "Joel" and age 40, a Person with name "Erin" and age 39, a Person with name "Angel" and age 41
    changeable count be 0
    for each person in people:
        if person's age is at least 40:
            set count to count + 1
        done
    done
    say count
done
```

```output
2
```

Exercise 3 — the `changeable` parameter warns the caller, and
the caller's account really changes:

```humble run
record Account:
    owner is text
    balance is a number
done

to deposit an amount in a changeable account as Account:
    set account's balance to account's balance + amount
done

main:
    changeable account be an Account with owner "Joel" and balance 100
    deposit(25, account)
    say account's owner
    say account's balance
done
```

```output
Joel
125
```

## Recap

- A record bundles named fields, each with its kind said out
  loud: `name is text`, `age is a number`.
- Making one names every field exactly once, in any order;
  missing, extra, duplicated or wrong-kind fields are
  compile-time errors naming the field.
- Read fields as `joel's name` or `the name of joel`; change
  them with `set` only on a `changeable` record.
- Fields can hold any kind — lists, choices, maybe, outcome,
  other records. Records live in lists, pass to tasks, and come
  back from tasks, under the same lend/give rules as everything
  else.
- Honest limits: records are shared when named, a whole record
  cannot be said or compared, and nothing is freed yet.

Next: [Files and arguments](13-files-and-arguments.md)
