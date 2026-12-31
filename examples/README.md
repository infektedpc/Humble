# Humble examples

Every program here is a test: the suite compiles it, runs it,
and checks its exact output against `expected/`. Module-only files
have no `main:` and are used by other examples.

| Example | What it shows | Run it |
|---|---|---|
| [arguments.hum](arguments.hum) | The words given to the program when it starts. | `./humble run examples/arguments.hum -- Joel Erin` |
| [bank_account.hum](bank_account.hum) | A bank account that cannot go below zero. Withdrawing more than | `./humble run examples/bank_account.hum` |
| [choices.hum](choices.hum) | Choices are a fixed set of cases. Maybe is some value or nothing. | `./humble run examples/choices.hum` |
| [contracts.hum](contracts.hum) | Contracts: needs says what a task requires, promises says what | `./humble run examples/contracts.hum` |
| [countdown.hum](countdown.hum) | Changeable values, a while-style repeat, and a counted repeat. | `./humble run examples/countdown.hum` |
| [decisions.hum](decisions.hum) | Choosing with if, otherwise if, and otherwise. | `./humble run examples/decisions.hum` |
| [fibonacci.hum](fibonacci.hum) | The Fibonacci numbers, built up one at a time. | `./humble run examples/fibonacci.hum` |
| [files.hum](files.hum) | Reading and writing files gives an outcome: worked value, or | `./humble run examples/files.hum` |
| [fizzbuzz.hum](fizzbuzz.hum) | FizzBuzz, the way you would say it out loud. | `./humble run examples/fizzbuzz.hum` |
| [greet.hum](greet.hum) | A task with a contract: what it needs, and what it promises. | `./humble run examples/greet.hum` |
| [greetings.hum](greetings.hum) | A file other programs can use. It has no main: of its own. | module only |
| [guessing_game.hum](guessing_game.hum) | The logic of a guessing game, without asking for input yet: | `./humble run examples/guessing_game.hum` |
| [hello.hum](hello.hum) | The smallest Humble program. | `./humble run examples/hello.hum` |
| [lexer_demo.hum](lexer_demo.hum) | Stage 1 has started: the compiler is being written in Humble. | `./humble run examples/lexer_demo.hum` |
| [lists.hum](lists.hum) | Lists hold one kind of value. Items count from 1, like people count. | `./humble run examples/lists.hum` |
| [math.hum](math.hum) | Arithmetic reads the way you would say it. Division gives a whole | `./humble run examples/math.hum` |
| [maybe_outcome.hum](maybe_outcome.hum) | Maybe is some value or nothing. Outcome is worked value or | `./humble run examples/maybe_outcome.hum` |
| [multiplication_table.hum](multiplication_table.hum) | A multiplication table, with a repeat inside a repeat. | `./humble run examples/multiplication_table.hum` |
| [ownership.hum](ownership.hum) | Lending lets you keep using a value. Giving hands it over for good; | `./humble run examples/ownership.hum` |
| [palindrome.hum](palindrome.hum) | Reading a word backwards, letter by letter. | `./humble run examples/palindrome.hum` |
| [people.hum](people.hum) | Records in a list: finding the oldest person. | `./humble run examples/people.hum` |
| [primes.hum](primes.hum) | Prime numbers up to 30, by trying every possible divisor. | `./humble run examples/primes.hum` |
| [records.hum](records.hum) | Records bundle named fields together, like a form with labelled boxes. | `./humble run examples/records.hum` |
| [recursion.hum](recursion.hum) | A task may call itself. Each call handles a smaller piece. | `./humble run examples/recursion.hum` |
| [repeats.hum](repeats.hum) | Three ways to repeat: while something is true, a set number of | `./humble run examples/repeats.hum` |
| [safe_divide.hum](safe_divide.hum) | The contract says the bottom number may not be zero. | `./humble run examples/safe_divide.hum` |
| [searching.hum](searching.hum) | Searching a list. The answer is a maybe: some position, or nothing. | `./humble run examples/searching.hum` |
| [sorting.hum](sorting.hum) | Sorting small numbers by counting: walk the possible values in | `./humble run examples/sorting.hum` |
| [strings.hum](strings.hum) | Building messages out of text and numbers. | `./humble run examples/strings.hum` |
| [tasks.hum](tasks.hum) | Tasks are named pieces of work. They take values and give one back. | `./humble run examples/tasks.hum` |
| [temperature.hum](temperature.hum) | Celsius to Fahrenheit. Numbers are whole, so answers are whole too. | `./humble run examples/temperature.hum` |
| [text.hum](text.hum) | Fuller text work. Letters count from 1, like list items. | `./humble run examples/text.hum` |
| [todo_list.hum](todo_list.hum) | A to-do list you can add to, printed with numbers like a person would. | `./humble run examples/todo_list.hum` |
| [truth.hum](truth.hum) | Truth values are yes and no, and they combine with and, or, not. | `./humble run examples/truth.hum` |
| [using_modules.hum](using_modules.hum) | Bring in the tasks and records from greetings.hum, next to this file. | `./humble run examples/using_modules.hum` |
| [word_count.hum](word_count.hum) | Counting the words in a sentence, and finding the longest. | `./humble run examples/word_count.hum` |
