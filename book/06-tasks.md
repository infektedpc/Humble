# Tasks

A task is a named piece of work. You have already met one: the
`grade` task in chapter 4, which took a score and gave back a letter.
This chapter explains tasks properly, because they are how programs
grow without turning into one long tangle.

Why bother? Three reasons. First, reuse: write the work once, use it
in ten places, and fix it in one place when it is wrong. Second,
naming: a well-named task lets the rest of the program read like a
summary. `say grade(95)` tells you what is happening without making
you wade through the decision again. Third, testing: a small task
can be tried on its own with a few values, including the awkward
boundary ones, before it is trusted inside a bigger program.

A program is a set of tasks plus one `main:`, which is where running
starts. Tasks are usually written above `main:`, in the order a
reader might want to meet them. Each program in this chapter stands
alone, so a task defined in one program does not carry into the
next; that is why `double` appears more than once.

## Writing and calling a task

A task header reads like a sentence. `to greet a person:` has one
parameter, `person`: the name the task will use for the value it is
handed. The task's own name is one word, the word right after `to`.
Filler words (`a`, `the`, `by`, `with`, and a few more) are dropped,
so the header can read naturally without those words becoming
parameters. The body follows, indented, and a `done` ends the task.
`give back` returns a value to whoever called the task, and ends
that call at once: lines after a `give back` that has run do not
run.

```humble run
to double a number:
    give back number * 2
done

main:
    say double(21)
    say double(double(5))
done
```

```output
42
20
```

Calling a task looks like `double(21)`: the name, then the value in
parentheses. That value is called the argument. The parameter is
the name inside the task; the argument is the actual value handed
over in one particular call. In `double(21)`, the argument is 21, so
inside the task `number` is 21, and `number * 2` is 42, which is
given back and then said by `main:`.

The second line shows a call inside a call. `double(5)` gives back
10, and that 10 becomes the argument to the outer `double`, giving
20. Work from the inside out when you read such a line, and do not
be shy about splitting it into two steps with a `let` if that reads
more clearly. Short is not the same as clear.

Notice what the task does not do: it does not `say` anything. It
works out an answer and gives it back, and the caller decides what
to do with it: say it, store it, or feed it into another task. Tasks
that give back answers are easy to reuse, because they make no
assumptions about where the answer goes.

## More than one value in

A task can take several parameters. Separate the arguments with
commas when calling, and they are matched to the parameters in
order: first argument to first parameter, and so on.

```humble run
to area a width and a height:
    give back width * height
done

to divide a top by a bottom:
    give back top / bottom
done

main:
    say area(6, 7)
    say divide(20, 4)
    say divide(4, 20)
done
```

```output
42
5
0
```

Order matters. `divide(20, 4)` is 5, but `divide(4, 20)` is 0,
because whole-number division of 4 by 20 gives 0 with a remainder,
as chapter 3 explained. The header `to divide a top by a bottom:`
is doing real work here: it reminds every reader which value is
which. Choose parameter names that carry meaning. `top` and
`bottom` prevent a mix-up that `first` and `second` would invite.

In v0.3 a task may take at most six parameters. That limit is
honest, not a challenge: if a task seems to need more, it is
probably doing two jobs, and splitting it into two tasks will read
better anyway. Later chapters show how records bundle related
values together, which is the other answer to a long parameter list.

The compiler also works out what kind of value each parameter must
be, from how the task uses it. `number` in `double` is multiplied,
so it must be a number, and calling `double("hi")` is refused with a
plain message, shown in Common mistakes below. You may say the kind
out loud in the header when it helps the reader, as in
`to shout a word as text:`, but usually the compiler can tell.

## Tasks that do something instead

Not every task gives back a value. Some tasks exist to do something:
say a message, for instance. Such a task simply has no `give back`,
and calling it is a line on its own.

```humble run
to cheer:
    say "hooray"
done

to greet a person:
    if person is "Joel":
        give back "Hello, Joel"
    otherwise:
        give back "Hello, stranger"
    done
done

main:
    cheer()
    say greet("Joel")
    say greet("Sam")
done
```

```output
hooray
Hello, Joel
Hello, stranger
```

`cheer` takes no parameters, so the call is `cheer()`, with empty
parentheses. The parentheses still matter: they are what makes the
line a call rather than a stray word.

Because `cheer` gives back nothing, there is nothing to `say` or
store from it. Writing `say cheer()` is an error, and a fair one:
the compiler is pointing out that you asked for a value where none
exists. Decide for each task whether it answers a question (give
back a value) or does a job (say things, and give back nothing).
Tasks that try to do both are harder to reuse, because the caller
cannot get the answer without also getting the noise.

## Building bigger tasks from smaller ones

Tasks can call other tasks. That is how small, tested pieces become
bigger pieces without any piece getting complicated.

```humble run
to double a number:
    give back number * 2
done

to quadruple a number:
    give back double(double(number))
done

main:
    say quadruple(5)
    say double(quadruple(2))
    let answer be quadruple(10)
    say answer
done
```

```output
20
16
40
```

`quadruple` does not repeat the doubling work; it uses `double`
twice. If doubling ever needed to change, there would be one place
to change it. This layering is the main way programs stay
manageable as they grow: each task does one job, names it well, and
leans on tasks below it for the details.

The last two lines of `main:` show the other thing a caller can do
with a given-back value: name it with `let` and use it later. A call
is an expression, like `2 + 3`, so its result can go anywhere a
value of that kind can go.

## Names inside tasks stay inside

Names declared inside a task belong to that task. A `let` inside
`double` cannot be seen in `main:`, and two tasks can each have a
name called `answer` without interfering. Even `main:` can have its
own `answer` while a task has one too. This privacy is a gift: you
can name things for the job at hand without worrying about every
other task in the program.

Parameters are protected in a similar way. A parameter cannot be
`set`; the task receives a value, and the caller's value is not the
task's to change. If the task needs a working copy that changes,
make one with `changeable`, as this countdown does.

```humble run
to countdown a start:
    changeable count be start
    repeat while count is more than 0:
        say count
        set count to count - 1
    done
    give back start
done

main:
    say countdown(3)
done
```

```output
3
2
1
3
```

The task counts down using its own `count`, and `start` is still 3
at the end, which is why the last line says 3. Trying to
`set start to start - 1` instead would be refused, with the message
shown below. Making a `changeable` copy is the standard pattern
whenever a task needs to chew through a value it was handed.

## Tasks that call themselves: recursion

A task may call itself. That is recursion, and it suits problems
that contain a smaller copy of themselves. The factorial of a
number, written with an exclamation mark in maths, is the product of
all the whole numbers from 1 up to it: 5! is 5 × 4 × 3 × 2 × 1,
which is 120. Notice that 5! is 5 times 4!, and 4! is 4 times 3!,
and so on down to 1!, which is simply 1. Each step is the same job
on a smaller number, which is recursion's home ground.

```humble run
to factorial a number:
    if number is at most 1:
        give back 1
    done
    give back number * factorial(number - 1)
done

main:
    say factorial(5)
    say factorial(10)
    say factorial(1)
    say factorial(0)
done
```

```output
120
3628800
1
1
```

Every recursive task needs two parts. The base case is where the
calling stops: here, a number of 1 or less gives back 1 directly,
without calling again. The recursive step handles the rest by
calling the task on a smaller value: `factorial(number - 1)`. The
value must genuinely get smaller, or at least closer to the base
case, on every call. Leave out the base case, or call with the same
value, and the task calls itself forever, until the computer runs
out of room for all those unfinished calls. It is the same trap as
the infinite repeat in chapter 5, wearing a different hat: something
must move towards stopping.

Follow `factorial(3)` by hand. It needs 3 × `factorial(2)`, which
needs 2 × `factorial(1)`, which gives back 1 at once. Then the
answers unwind: 2 × 1 is 2, and 3 × 2 is 6. Each call waits,
holding its own `number`, while the smaller call finishes. That
waiting pile is why the names-inside-tasks rule matters: every call
has its own `number`, and they do not overwrite each other.

Recursion is not always the clearest tool. The product exercise in
chapter 5 computed 720 with a repeat and a `changeable` product,
and for that job the repeat arguably reads better. Reach for
recursion when the problem is naturally self-similar, like
factorial, and for a repeat when you are simply doing the same thing
a number of times. Chapter 10 adds `needs` and `promises`, a way for
a task to state what it requires and what it guarantees; chapter 11
covers `lend` and `give`, which say who owns a value passed to a
task. Both build on what you have here.

## Common mistakes

The offending line comes first, then the compiler's exact message.

Calling with the wrong number of values. Writing `say double(1, 2)`
when `double` takes one parameter gives:

```text
Line 5: 'double' needs 1 value(s) but got 2.
```

Too few is refused the same way. Writing `say area(6)` gives:

```text
Line 5: 'area' needs 2 value(s) but got 1.
```

A misspelled task name is caught too. Writing `say tripple(3)` when
no such task exists gives:

```text
Line 2: I do not know any instructions called 'tripple'. Start them with: to tripple ...:
```

Setting a parameter is refused. Writing `set number to number * 2`
inside `double` gives:

```text
Line 2: 'number' is a parameter, so it cannot be set. If this task should change it, declare it changeable in the task header, like: to change a changeable number as number:
```

That header form is for a task that truly should change the
caller's value, and later chapters cover it. For `double`, which
should not touch its caller, the fix inside the task is a
`changeable` copy under a new name, as the countdown showed.

Passing the wrong kind of value is refused. Writing
`say double("hi")` gives:

```text
Line 5: 'double' expects number to be number, but this value is text.
```

Saying the result of a task that gives back nothing, writing
`say cheer()`, gives:

```text
Line 5: That task gives back nothing, so there is nothing to say.
```

And a parameter cannot use one of Humble's own words. Writing
`to double a letter:` gives:

```text
Line 1: 'letter' is a Humble word, so it cannot be a parameter name.
```

Pick another name; the reference lists all the reserved words.

## Exercises

**Exercise 1.** Write a task `to square a number:` that gives back
the number multiplied by itself, and use it three times in `main:`,
for 3, 7 and 12.

**Exercise 2.** Write a task that takes two numbers and gives back
the bigger of the two, using an `if` from chapter 4. Test it with
the bigger number first, then second, then with two equal numbers,
and decide what it should give back when they are equal.

**Exercise 3.** Write a recursive task that adds up the numbers
from 1 to a given number: the sum up to 5 is 15. Think about the
base case first. What is the sum up to 0, and how does the sum up to
a number relate to the sum up to one less?

### Answers

**Answer 1.** One task, three calls, three answers. This is reuse
in its simplest form.

```humble run
to square a number:
    give back number * number
done

main:
    say square(3)
    say square(7)
    say square(12)
done
```

```output
9
49
144
```

**Answer 2.** When the numbers are equal, either answer is the same
value, so giving back the second is fine. The equal test is still
worth running, to be sure nothing surprising happens.

```humble run
to bigger a first and a second:
    if first is more than second:
        give back first
    otherwise:
        give back second
    done
done

main:
    say bigger(9, 4)
    say bigger(4, 9)
    say bigger(6, 6)
done
```

```output
9
9
6
```

**Answer 3.** The sum up to 0 is 0, and the sum up to a number is
that number plus the sum up to one less. Those two sentences are
the whole task.

```humble run
to sum a number:
    if number is at most 0:
        give back 0
    done
    give back number + sum(number - 1)
done

main:
    say sum(5)
    say sum(10)
    say sum(0)
done
```

```output
15
55
0
```

Notice that `sum(10)` gives 55, the same answer the repeat built up
in chapter 5. Two honest ways to the same answer; choosing between
them is a matter of which reads clearer for the job.

## Recap

Tasks name work, take values, and give one value back, or do a job
and give back nothing. The header reads like a sentence, with filler
words dropped; arguments are matched to parameters in order, at most
six of them in v0.3. Names inside a task stay inside, parameters
cannot be set, and a `changeable` copy is the way to work on a
handed-in value. A task may call itself, provided there is a base
case and every call moves closer to it.

Next: [Text](07-text.md)
