#!/usr/bin/env python3
"""Generate + verify the Humble 100-program corpus for transpiler testing.

Writes humble100/p001.hum..p100.hum, humble100/expected/pNNN.txt,
humble100/manifest.json and humble100/README.md, running every program
with ../../humble (relative to this file: ../humble) to capture expected
output. Deterministic: no input, randomness or time in any program.
File programs run in a temp cwd so their scratch files never land in
the corpus. Re-running regenerates identical output.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
HUMBLE = HERE.parent / "humble"
OUT = HERE / "humble100"

# Each entry: (features, args, source). Sources use only documented
# Humble v0.3 forms (docs/reference.md); no modules, one file each.
P = []
def add(features, src, args=None):
    P.append((features, args or [], src.strip() + "\n"))

# ---- 001-010 arithmetic, comparisons, logic, decisions ----
add(["arithmetic", "comparison"], """
# Precedence, division and remainder.
main:
    say 2 + 3 * 4
    say (2 + 3) * 4
    say 47 / 6
    say 47 % 6
    say 100 - 58 + 9
    say 6 * 7 - 2
    say 17 is more than 5
    say 17 is at most 17
done
""")
add(["arithmetic", "comparison"], """
# Negative values built by subtraction; division truncates toward zero.
main:
    let debt be 0 - 23
    say debt
    say debt / 5
    say debt % 5
    say debt is less than 0
    say debt + 23
    say (0 - 8) * (0 - 3)
done
""")
add(["comparison", "logic", "truth"], """
# Symbol comparisons mixed with word comparisons.
main:
    say 10 == 10
    say 10 != 9
    say 7 > 12
    say 7 <= 7
    say 7 >= 8
    say 3 < 4 and 9 is more than 2
    say 3 is 4 or 9 is 9
    say not (5 is 5)
done
""")
add(["logic", "truth", "decision"], """
# Truth values deciding a small plan.
main:
    let raining be yes
    let windy be no
    let has_coat be yes
    say raining and windy
    say raining or windy
    say not windy
    if raining and has_coat:
        say "coat on, go out"
    otherwise:
        say "stay in"
    done
    if windy or not raining:
        say "kite weather"
    otherwise:
        say "no kite today"
    done
done
""")
add(["decision", "comparison", "task"], """
# Grading bands with otherwise-if chains.
to grade a score:
    if score is at least 90:
        give back "A"
    otherwise if score is at least 75:
        give back "B"
    otherwise if score is at least 60:
        give back "C"
    otherwise if score is at least 45:
        give back "D"
    otherwise:
        give back "try again"
    done
done

main:
    say grade(97)
    say grade(75)
    say grade(61)
    say grade(45)
    say grade(12)
done
""")
add(["decision", "arithmetic", "text"], """
# Ticket prices by age, described in words.
to ticket an age:
    if age is less than 5:
        give back "free"
    otherwise if age is at most 17:
        give back "child " + text of 6
    otherwise if age is at least 65:
        give back "senior " + text of 8
    otherwise:
        give back "adult " + text of 12
    done
done

main:
    say ticket(3)
    say ticket(17)
    say ticket(40)
    say ticket(65)
    say ticket(90)
done
""")
add(["arithmetic", "changeable", "decision"], """
# A changeable balance updated step by step.
main:
    changeable balance be 120
    set balance to balance - 35
    say balance
    set balance to balance + 18
    say balance
    set balance to balance / 3
    say balance
    if balance is more than 30:
        say "comfortable"
    otherwise:
        say "tight"
    done
done
""")
add(["arithmetic", "comparison", "logic"], """
# Checking a number three ways at once.
main:
    let n be 84
    say n % 2 is 0
    say n % 3 is 0 and n % 7 is 0
    say n is more than 50 and n is less than 100
    say n / 4
    say n - n / 4 * 4
    if n % 2 is 0 and n % 5 is not 0:
        say "even, not a multiple of five"
    done
done
""")
add(["decision", "text", "comparison"], """
# Comparing text for equality and emptiness.
main:
    let answer be "humble"
    say answer is "humble"
    say answer is not "tok"
    say answer is empty
    say "" is empty
    if answer is "humble":
        say "correct"
    otherwise:
        say "wrong"
    done
done
""")
add(["arithmetic", "task", "multi-param"], """
# Multi-parameter arithmetic tasks calling each other.
to add_three a first and a second and a third:
    give back first + second + third
done

to average_three a first and a second and a third:
    give back add_three(first, second, third) / 3
done

main:
    say add_three(10, 20, 12)
    say average_three(10, 20, 12)
    say average_three(90, 80, 100)
    say add_three(1, 2, 3) * add_three(4, 5, 6)
done
""")

# ---- 011-020 tasks and contracts (numeric and text) ----
add(["task", "contract-needs", "contract-promises", "contract-numeric", "multi-param"], """
# Clamping a value inside a range, promised both ways.
to clamp a value and a low and a high:
    needs low is at most high
    promises the result is at least low
    promises the result is at most high
    if value is less than low:
        give back low
    done
    if value is more than high:
        give back high
    done
    give back value
done

main:
    say clamp(5, 1, 10)
    say clamp(0 - 3, 1, 10)
    say clamp(99, 1, 10)
    say clamp(7, 7, 7)
done
""")
add(["task", "contract-needs", "contract-promises", "contract-numeric", "multi-param"], """
# Safe division guarded by a needs contract.
to divide a top by a bottom:
    needs bottom is not 0
    promises the result * bottom is at most top
    give back top / bottom
done

main:
    say divide(100, 4)
    say divide(47, 6)
    say divide(9, 3)
done
""")
add(["task", "contract-needs", "contract-promises", "contract-text", "ownership-lend"], """
# A greeting that promises its opening word.
to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    promises the result contains person
    give back "Hello, " + person + "!"
done

main:
    let name be "Erin"
    say greet(lend name)
    say greet("Joel")
    say greet("Angel")
done
""")
add(["task", "contract-needs", "contract-promises", "contract-text", "text-case"], """
# Shouting promises an exclamation mark and non-empty text.
to shout a word as text:
    needs word is not empty
    promises the result is not empty
    promises the result contains "!"
    give back upper case of word + "!"
done

main:
    say shout("humble")
    say shout("tok")
    say shout("quiet please")
done
""")
add(["task", "contract-needs", "contract-promises", "contract-numeric", "multi-param"], """
# A percentage that promises to stay within bounds.
to percent a part and a whole:
    needs whole is more than 0
    needs part is at least 0
    needs part is at most whole
    promises the result is at least 0
    promises the result is at most 100
    give back part * 100 / whole
done

main:
    say percent(1, 4)
    say percent(3, 4)
    say percent(50, 50)
    say percent(0, 9)
done
""")
add(["task", "contract-needs", "contract-promises", "contract-numeric"], """
# Doubling promises growth for positive input.
to double a number:
    needs number is more than 0
    promises the result is more than number
    promises the result is number * 2
    give back number + number
done

main:
    say double(1)
    say double(21)
    say double(double(5))
done
""")
add(["task", "contract-needs", "contract-promises", "contract-text", "text"], """
# A label with a promised shape.
to label a word as text:
    needs word is not empty
    promises the result starts with "label: "
    promises the result is not empty
    give back "label: " + word
done

main:
    say label("fragile")
    say label("this side up")
    say length of label("x")
done
""")
add(["task", "multi-param", "arithmetic"], """
# Rectangle measurements from two parameters.
to area a width and a height:
    give back width * height
done

to perimeter a width and a height:
    give back 2 * (width + height)
done

main:
    say area(6, 7)
    say perimeter(6, 7)
    say area(12, 5)
    say perimeter(12, 5)
    say area(3, 3) + perimeter(3, 3)
done
""")
add(["task", "contract-needs", "contract-promises", "contract-numeric", "decision"], """
# Absolute value promised non-negative.
to absolute a number:
    promises the result is at least 0
    if number is less than 0:
        give back 0 - number
    done
    give back number
done

main:
    say absolute(0 - 42)
    say absolute(17)
    say absolute(0)
    say absolute(0 - 1) + absolute(1)
done
""")
add(["task", "multi-param", "contract-needs", "contract-promises", "contract-numeric", "decision"], """
# The larger of two, then the largest of three.
to larger a first and a second:
    promises the result is at least first
    promises the result is at least second
    if first is at least second:
        give back first
    done
    give back second
done

main:
    say larger(3, 9)
    say larger(9, 3)
    say larger(larger(4, 15), 8)
    say larger(6, 6)
done
""")

# ---- 021-028 recursion ----
add(["recursion", "contract-needs", "task"], """
# Factorial by recursion.
to factorial a number:
    needs number is at least 0
    if number is at most 1:
        give back 1
    done
    give back number * factorial(number - 1)
done

main:
    say factorial(0)
    say factorial(1)
    say factorial(5)
    say factorial(8)
done
""")
add(["recursion", "task"], """
# Fibonacci numbers by recursion.
to fib a number:
    if number is at most 1:
        give back number
    done
    give back fib(number - 1) + fib(number - 2)
done

main:
    repeat with i from 0 to 10:
        say fib(i)
    done
done
""")
add(["recursion", "task", "arithmetic"], """
# Summing 1..n and triangular numbers by recursion.
to sum_to a number:
    if number is at most 0:
        give back 0
    done
    give back number + sum_to(number - 1)
done

main:
    say sum_to(1)
    say sum_to(10)
    say sum_to(100)
    say sum_to(7) + sum_to(3)
done
""")
add(["recursion", "task", "multi-param", "contract-needs"], """
# Powers by recursion.
to power a base to an exponent:
    needs exponent is at least 0
    if exponent is 0:
        give back 1
    done
    give back base * power(base, exponent - 1)
done

main:
    say power(2, 10)
    say power(3, 4)
    say power(5, 0)
    say power(10, 3)
done
""")
add(["recursion", "task", "multi-param", "arithmetic"], """
# Greatest common divisor by Euclid's recursion.
to gcd a first and a second:
    if second is 0:
        give back first
    done
    give back gcd(second, first % second)
done

main:
    say gcd(48, 36)
    say gcd(17, 5)
    say gcd(100, 75)
    say gcd(270, 192)
done
""")
add(["recursion", "task", "arithmetic"], """
# Digit sum by recursion on division and remainder.
to digit_sum a number:
    if number is less than 10:
        give back number
    done
    give back number % 10 + digit_sum(number / 10)
done

main:
    say digit_sum(7)
    say digit_sum(12345)
    say digit_sum(999)
    say digit_sum(1000000)
done
""")
add(["recursion", "task", "decision"], """
# Collatz steps until reaching one.
to collatz a number:
    if number is 1:
        give back 0
    done
    if number % 2 is 0:
        give back 1 + collatz(number / 2)
    done
    give back 1 + collatz(number * 3 + 1)
done

main:
    say collatz(1)
    say collatz(6)
    say collatz(27)
done
""")
add(["recursion", "task", "text", "text-letter", "multi-param"], """
# Reversing text recursively, one letter at a time.
to backwards_from a word as text and a place:
    if place is less than 1:
        give back ""
    done
    give back letter place of word + backwards_from(lend word, place - 1)
done

to backwards a word as text:
    give back backwards_from(lend word, length of word)
done

main:
    say backwards("humble")
    say backwards("racecar")
    say backwards("ab")
    say backwards("x")
done
""")

# ---- 029-038 repeats, all forms, nesting ----
add(["repeat-range", "changeable", "arithmetic"], """
# Counting up and summing with a range repeat.
main:
    changeable total be 0
    repeat with i from 1 to 10:
        set total to total + i
    done
    say total
    changeable squares be 0
    repeat with i from 1 to 5:
        set squares to squares + i * i
    done
    say squares
done
""")
add(["repeat-while", "changeable"], """
# Countdown with a while repeat.
main:
    changeable count be 5
    repeat while count is more than 0:
        say count
        set count to count - 1
    done
    say "lift off"
done
""")
add(["repeat-times", "text"], """
# Repeating a fixed number of times, with and without a counter.
main:
    repeat 3 times:
        say "tick"
    done
    repeat 4 times as i:
        say i
    done
done
""")
add(["for-each", "list", "text"], """
# Walking a list of names.
main:
    let names be a list of "Joel", "Erin", "Angel"
    for each name in names:
        say "hello " + name
    done
    say how many in names
done
""")
add(["nested-loop", "repeat-range", "arithmetic"], """
# A small multiplication table from nested ranges.
main:
    repeat with row from 1 to 4:
        repeat with col from 1 to 4:
            say text of row + "x" + text of col + "=" + text of (row * col)
        done
    done
done
""")
add(["nested-loop", "repeat-times", "text"], """
# Building rows of stars with nested repeats.
main:
    repeat with row from 1 to 5:
        changeable line be ""
        repeat row times:
            set line to line + "*"
        done
        say line
    done
done
""")
add(["repeat-range", "decision", "arithmetic"], """
# Fizz-buzz style decisions inside a range repeat.
main:
    repeat with n from 1 to 15:
        if n % 15 is 0:
            say "fizzbuzz"
        otherwise if n % 3 is 0:
            say "fizz"
        otherwise if n % 5 is 0:
            say "buzz"
        otherwise:
            say n
        done
    done
done
""")
add(["repeat-while", "changeable", "arithmetic"], """
# Doubling until passing a limit.
main:
    changeable value be 3
    changeable steps be 0
    repeat while value is less than 1000:
        set value to value * 2
        set steps to steps + 1
    done
    say value
    say steps
done
""")
add(["nested-loop", "for-each", "list", "list-count"], """
# Counting matching pairs across two lists.
main:
    let left be a list of 1, 2, 3, 2
    let right be a list of 2, 2, 5
    changeable matches be 0
    for each a in left:
        for each b in right:
            if a is b:
                set matches to matches + 1
            done
        done
    done
    say matches
done
""")
add(["repeat-range", "decision", "task", "truth", "repeat-while"], """
# Primes up to 30 using a helper task in a range repeat.
to prime a number:
    if number is less than 2:
        give back no
    done
    changeable divisor be 2
    repeat while divisor * divisor is at most number:
        if number % divisor is 0:
            give back no
        done
        set divisor to divisor + 1
    done
    give back yes
done

main:
    repeat with n from 2 to 30:
        if prime(n):
            say n
        done
    done
done
""")

# ---- 039-050 lists: searching, sorting, counting patterns ----
add(["list", "for-each", "task", "contract-needs", "ownership-lend"], """
# Totalling a list passed by lending.
to total a numbers as list of number:
    needs how many in numbers is more than 0
    changeable sum be 0
    for each number in numbers:
        set sum to sum + number
    done
    give back sum
done

main:
    let scores be a list of 10, 20, 12, 8
    say total(lend scores)
    say total(a list of 1, 2, 3)
    say how many in scores
done
""")
add(["list", "list-count", "for-each", "decision"], """
# Counting evens, odds and big values.
main:
    let numbers be a list of 4, 7, 10, 15, 22, 9, 30
    changeable evens be 0
    changeable big be 0
    for each number in numbers:
        if number % 2 is 0:
            set evens to evens + 1
        done
        if number is more than 12:
            set big to big + 1
        done
    done
    say evens
    say how many in numbers - evens
    say big
done
""")
add(["list", "for-each", "decision", "changeable"], """
# Largest and smallest in a list.
main:
    let numbers be a list of 14, 3, 27, 8, 27, 1, 19
    changeable biggest be the first of numbers
    changeable smallest be the first of numbers
    for each number in numbers:
        if number is more than biggest:
            set biggest to number
        done
        if number is less than smallest:
            set smallest to number
        done
    done
    say biggest
    say smallest
    say biggest - smallest
done
""")
add(["list", "list-search", "maybe", "when", "task", "ownership-lend"], """
# Searching text in a list; the answer is a maybe position.
to find a wanted in a names as list of text:
    repeat with i from 1 to how many in names:
        if item i in names is wanted:
            give back some i
        done
    done
    give back nothing
done

main:
    let names be a list of "Joel", "Erin", "Angel", "Rocky"
    when find("Angel", lend names) is:
        some place:
            say "Angel is number " + text of place
        nothing:
            say "Angel is not there"
    done
    when find("Nobody", lend names) is:
        some place:
            say "Nobody is number " + text of place
        nothing:
            say "Nobody is not there"
    done
done
""")
add(["list", "list-sort", "nested-loop", "for-each"], """
# Counting sort: print each value as often as it appears.
main:
    let numbers be a list of 5, 2, 9, 2, 7, 5, 1, 9, 2
    changeable sorted be an empty list of number
    repeat with value from 0 to 9:
        for each number in numbers:
            if number is value:
                add number to sorted
            done
        done
    done
    for each number in sorted:
        say number
    done
done
""")
add(["list", "changeable", "repeat-range"], """
# Reversing a list by walking it backwards.
main:
    let numbers be a list of 10, 20, 30, 40
    changeable reversed be an empty list of number
    changeable i be how many in numbers
    repeat while i is at least 1:
        add item i in numbers to reversed
        set i to i - 1
    done
    for each number in reversed:
        say number
    done
    say the first of reversed
    say the last of reversed
done
""")
add(["list", "list-count", "for-each", "decision"], """
# Filtering a list down to the values that pass.
main:
    let numbers be a list of 3, 12, 7, 20, 1, 15, 9
    changeable kept be an empty list of number
    for each number in numbers:
        if number is at least 10:
            add number to kept
        done
    done
    say how many in kept
    for each number in kept:
        say number
    done
done
""")
add(["list", "text", "text-join", "changeable"], """
# Growing a text list and joining it back together.
main:
    changeable names be a list of "Joel", "Erin"
    add "Angel" to names
    add "Rocky" to names
    say how many in names
    say the first of names
    say item 3 in names
    say the last of names
    say join names with ", "
    say names contains "Erin"
    say names contains "Nobody"
done
""")
add(["list", "arithmetic", "for-each", "list-sort", "nested-loop"], """
# Average, spread and sorted order of a list of scores.
main:
    let scores be a list of 80, 90, 70, 100, 60
    changeable sum be 0
    for each score in scores:
        set sum to sum + score
    done
    say sum
    say sum / how many in scores
    say how many in scores
    repeat with value from 0 to 100:
        for each score in scores:
            if score is value:
                say score
            done
        done
    done
done
""")
add(["list", "list-count", "nested-loop"], """
# Counting how often one value appears, and duplicates overall.
main:
    let numbers be a list of 2, 5, 2, 8, 5, 2, 9
    changeable twos be 0
    for each number in numbers:
        if number is 2:
            set twos to twos + 1
        done
    done
    say twos
    changeable pairs be 0
    repeat with i from 1 to how many in numbers:
        repeat with j from 1 to how many in numbers:
            if i is less than j and item i in numbers is item j in numbers:
                set pairs to pairs + 1
            done
        done
    done
    say pairs
done
""")
add(["list", "repeat-range", "arithmetic"], """
# Pairwise sums of two lists by position.
main:
    let left be a list of 1, 2, 3, 4
    let right be a list of 10, 20, 30, 40
    repeat with i from 1 to how many in left:
        say item i in left + item i in right
    done
done
""")
add(["list", "decision", "text"], """
# Empty-list handling and growing from nothing.
main:
    changeable todo be an empty list of text
    say todo is empty
    say how many in todo
    add "write corpus" to todo
    add "transpile it" to todo
    say todo is empty
    for each job in todo:
        say job
    done
done
""")

# ---- 051-060 text operations ----
add(["text", "text-split", "text-join", "text-trim", "list"], """
# Splitting a sentence and joining it differently.
main:
    let sentence be "  humble programs read like plain english  "
    let words be split trim sentence by " "
    say how many in words
    say the first of words
    say the last of words
    say join words with "-"
done
""")
add(["text", "text-trim", "text-case"], """
# Trimming spaces and changing case.
main:
    let messy be "   Humble Language   "
    say trim messy
    say upper case of trim messy
    say lower case of trim messy
    say length of trim messy
    say length of messy
done
""")
add(["text", "text-replace"], """
# Replacing words inside text.
main:
    let sentence be "the cat sat with another cat"
    say replace "cat" with "dog" in sentence
    say replace "sat" with "slept" in sentence
    say replace "zebra" with "horse" in sentence
done
""")
add(["text", "text-letter", "text-slice"], """
# Letters and slices, counting from one.
main:
    let word be "humble"
    say letter 1 of word
    say letter 3 of word
    say the first letter of word
    say the last letter of word
    say letters 2 to 4 of word
    say letters 1 to 3 of word + letters 4 to 6 of word
done
""")
add(["text", "comparison", "logic"], """
# Starts-with, contains and length checks.
main:
    let word be "transpiler"
    say length of word
    say word starts with "trans"
    say word starts with "pile"
    say word contains "pile"
    say word contains "tok"
    say word is not empty and length of word is more than 5
done
""")
add(["text", "text-letter", "repeat-while", "changeable"], """
# Reversing a word letter by letter.
main:
    let word be "stressed"
    changeable reversed be ""
    changeable i be length of word
    repeat while i is at least 1:
        set reversed to reversed + letter i of word
        set i to i - 1
    done
    say reversed
    say reversed is "desserts"
done
""")
add(["text", "text-letter", "list-count", "decision"], """
# Counting vowels in a word.
main:
    let word be "humble language"
    changeable vowels be 0
    repeat with i from 1 to length of word:
        let letter_here be letter i of word
        if letter_here is "a" or letter_here is "e" or letter_here is "i" or letter_here is "o" or letter_here is "u":
            set vowels to vowels + 1
        done
    done
    say vowels
    say length of word
done
""")
add(["text", "text-split", "for-each", "decision"], """
# Finding the longest word in a sentence.
main:
    let words be split "a humble program reads like plain english words" by " "
    changeable longest be ""
    for each word in words:
        if length of word is more than length of longest:
            set longest to word
        done
    done
    say longest
    say length of longest
    say how many in words
done
""")
add(["text", "text-split", "text-letter", "text-case", "for-each"], """
# Initials from a full name.
main:
    let parts be split "joel alan horrell" by " "
    changeable initials be ""
    for each part in parts:
        set initials to initials + upper case of letter 1 of part
    done
    say initials
    say how many in parts
done
""")
add(["text", "text-case", "text-slice", "text-letter", "task"], """
# Capitalising the first letter of a word.
to capitalise a word as text:
    if word is empty:
        give back word
    done
    give back upper case of letter 1 of word + letters 2 to length of word of word
done

main:
    say capitalise("humble")
    say capitalise("tok")
    say capitalise("a")
done
""")

# ---- 061-068 records ----
add(["record", "changeable"], """
# A person record, read and updated.
record Person:
    name is text
    age is a number
done

main:
    changeable joel be a Person with name "Joel" and age 40
    say joel's name
    say the age of joel
    set joel's age to joel's age + 1
    say joel's age
done
""")
add(["record", "task", "ownership-lend", "contract-needs"], """
# A task that reads a lent record.
record Book:
    title is text
    pages is a number
done

to describe a book as Book:
    needs book's pages is more than 0
    give back book's title + " has " + text of book's pages + " pages"
done

main:
    let guide be a Book with title "Humble Guide" and pages 212
    say describe(lend guide)
    say guide's title
done
""")
add(["record", "list", "for-each", "decision"], """
# Records in a list: finding the oldest person.
record Person:
    name is text
    age is a number
done

main:
    let people be a list of a Person with name "Joel" and age 40, a Person with name "Erin" and age 39, a Person with name "Angel" and age 41
    changeable oldest be the first of people
    for each person in people:
        if person's age is more than oldest's age:
            set oldest to person
        done
    done
    say oldest's name
    say oldest's age
done
""")
add(["record", "arithmetic", "task", "multi-param"], """
# Points and Manhattan distance.
record Point:
    x is a number
    y is a number
done

to distance a first as Point and a second as Point:
    changeable across be first's x - second's x
    if across is less than 0:
        set across to 0 - across
    done
    changeable down be first's y - second's y
    if down is less than 0:
        set down to 0 - down
    done
    give back across + down
done

main:
    let home be a Point with x 2 and y 3
    let shop be a Point with x 7 and y 1
    say distance(lend home, lend shop)
    say home's x + shop's y
done
""")
add(["record", "list", "for-each", "arithmetic"], """
# Inventory records totalling their value.
record Item:
    label is text
    price is a number
    stock is a number
done

main:
    let items be a list of an Item with label "pen" and price 2 and stock 10, an Item with label "book" and price 15 and stock 3, an Item with label "mug" and price 8 and stock 5
    changeable worth be 0
    for each entry in items:
        say entry's label + ": " + text of (entry's price * entry's stock)
        set worth to worth + entry's price * entry's stock
    done
    say worth
done
""")
add(["record", "list", "maybe", "when"], """
# A record with a list field and a maybe field.
record Person:
    name is text
    tags is a list of text
    nickname is maybe text
done

main:
    let joel be a Person with name "Joel" and tags a list of "humble", "tok" and nickname nothing
    let erin be a Person with name "Erin" and tags an empty list of text and nickname some "E"
    say joel's name
    say how many in joel's tags
    say join joel's tags with " and "
    when joel's nickname is:
        some short:
            say short
        nothing:
            say "no nickname"
    done
    when erin's nickname is:
        some short:
            say short
        nothing:
            say "no nickname"
    done
done
""")
add(["record", "changeable", "changeable-param", "outcome", "when", "task"], """
# Withdrawing from an account record a task may change.
record Account:
    owner is text
    balance is a number
done

to withdraw an amount from a changeable account as Account:
    needs amount is more than 0
    if amount is more than account's balance:
        give back failed "not enough money"
    done
    set account's balance to account's balance - amount
    give back worked account's balance
done

main:
    changeable account be an Account with owner "Joel" and balance 100
    when withdraw(30, account) is:
        worked balance:
            say balance
        failed problem:
            say problem
    done
    when withdraw(500, account) is:
        worked balance:
            say balance
        failed problem:
            say problem
    done
    say account's owner + " has " + text of account's balance
done
""")
add(["record", "choice", "when"], """
# A record whose field is a choice.
choice Size:
    small
    medium
    large
done

record Shirt:
    colour is text
    size is Size
done

main:
    let shirt be a Shirt with colour "blue" and size large
    say shirt's colour
    say shirt's size
    when shirt's size is:
        small:
            say "snug"
        medium:
            say "regular"
        large:
            say "roomy"
    done
done
""")

# ---- 069-074 choices and when ----
add(["choice", "when"], """
# A colour choice handled exhaustively.
choice Colour:
    red
    green
    blue
done

main:
    let favourite be green
    say favourite
    when favourite is:
        red:
            say "warm"
        green:
            say "go"
        blue:
            say "calm"
    done
    let other be Colour.blue
    say other
    when other is:
        red:
            say "warm"
        green:
            say "go"
        blue:
            say "calm"
    done
done
""")
add(["choice", "when", "task", "decision"], """
# A task returning a choice based on temperature.
choice Weather:
    freezing
    mild
    hot
done

to feel a degrees:
    if degrees is at most 0:
        give back freezing
    otherwise if degrees is at most 25:
        give back mild
    otherwise:
        give back hot
    done
done

main:
    repeat with degrees from 0 - 5 to 35:
        if degrees % 10 is 5 or degrees is 0 or degrees is 0 - 5:
            say degrees
            say feel(degrees)
        done
    done
    when feel(30) is:
        freezing:
            say "coat"
        mild:
            say "jumper"
        hot:
            say "shade"
    done
done
""")
add(["choice", "when", "list", "for-each"], """
# A list of choices, each handled with when.
choice Direction:
    north
    south
    east
    west
done

main:
    let route be a list of north, east, north, west
    say how many in route
    for each step in route:
        when step is:
            north:
                say "up"
            south:
                say "down"
            east:
                say "right"
            west:
                say "left"
        done
    done
done
""")
add(["choice", "when", "task"], """
# Order status moving through its cases.
choice Status:
    placed
    packed
    shipped
    delivered
done

to describe a status as Status:
    when status is:
        placed:
            give back "we have your order"
        packed:
            give back "in a box"
        shipped:
            give back "on its way"
        delivered:
            give back "at your door"
    done
done

main:
    say describe(placed)
    say describe(shipped)
    say describe(delivered)
done
""")
add(["choice", "when", "comparison"], """
# Comparing choices for equality.
choice Season:
    spring
    summer
    autumn
    winter
done

main:
    let now be autumn
    say now is autumn
    say now is winter
    say now is not spring
    when now is:
        spring:
            say "plant"
        summer:
            say "swim"
        autumn:
            say "harvest"
        winter:
            say "rest"
    done
done
""")
add(["choice", "when", "changeable", "repeat-times"], """
# A traffic light cycling through its cases.
choice Light:
    red
    green
    amber
done

main:
    changeable light be red
    repeat 6 times:
        say light
        when light is:
            red:
                set light to green
            green:
                set light to amber
            amber:
                set light to red
        done
    done
done
""")

# ---- 075-082 maybe and outcome ----
add(["maybe", "when", "task", "text-letter"], """
# The first letter of a word, maybe.
to opening a word as text:
    if word is empty:
        give back nothing
    done
    give back some letter 1 of word
done

main:
    when opening("humble") is:
        some start:
            say start
        nothing:
            say "empty"
    done
    when opening("") is:
        some start:
            say start
        nothing:
            say "empty"
    done
done
""")
add(["outcome", "when", "task", "decision"], """
# Division as an outcome instead of a crash.
to divide a top by a bottom:
    if bottom is 0:
        give back failed "cannot divide by zero"
    done
    give back worked top / bottom
done

main:
    when divide(84, 4) is:
        worked answer:
            say answer
        failed problem:
            say problem
    done
    when divide(84, 0) is:
        worked answer:
            say answer
        failed problem:
            say problem
    done
done
""")
add(["maybe", "when", "list", "list-search", "task"], """
# Looking up a score by position, maybe.
to score_at a place in a scores as list of number:
    if place is less than 1 or place is more than how many in scores:
        give back nothing
    done
    give back some item place in scores
done

main:
    let scores be a list of 70, 85, 92
    when score_at(2, lend scores) is:
        some score:
            say score
        nothing:
            say "no such score"
    done
    when score_at(9, lend scores) is:
        some score:
            say score
        nothing:
            say "no such score"
    done
    when score_at(0, lend scores) is:
        some score:
            say score
        nothing:
            say "no such score"
    done
done
""")
add(["outcome", "when", "task", "text"], """
# Parsing a known word into a number, as an outcome.
to parse a word as text:
    if word is "42":
        give back worked 42
    otherwise if word is "7":
        give back worked 7
    done
    give back failed "not a number I know: " + word
done

main:
    when parse("42") is:
        worked number:
            say number
        failed problem:
            say problem
    done
    when parse("banana") is:
        worked number:
            say number
        failed problem:
            say problem
    done
done
""")
add(["maybe", "when", "decision", "changeable"], """
# A maybe value stored, checked and replaced.
main:
    changeable nickname as maybe text be nothing
    say nickname is nothing
    say nickname is some
    set nickname to some "Dr"
    say nickname is some
    when nickname is:
        some short:
            say short
        nothing:
            say "none"
    done
done
""")
add(["outcome", "when", "task", "text", "decision"], """
# Validating a name as an outcome.
to check_name a name as text:
    if name is empty:
        give back failed "name is empty"
    done
    if length of name is less than 2:
        give back failed "name is too short"
    done
    give back worked "welcome " + name
done

main:
    when check_name("Joel") is:
        worked greeting:
            say greeting
        failed problem:
            say problem
    done
    when check_name("J") is:
        worked greeting:
            say greeting
        failed problem:
            say problem
    done
    when check_name("") is:
        worked greeting:
            say greeting
        failed problem:
            say problem
    done
done
""")
add(["maybe", "when", "record", "list", "list-search"], """
# Finding a record in a list, maybe.
record Person:
    name is text
    age is a number
done

to find_person a wanted in a people as list of Person:
    for each person in people:
        if person's name is wanted:
            give back some person
        done
    done
    give back nothing
done

main:
    let people be a list of a Person with name "Joel" and age 40, a Person with name "Erin" and age 39
    when find_person("Erin", lend people) is:
        some person:
            say person's name + " is " + text of person's age
        nothing:
            say "not found"
    done
    when find_person("Angel", lend people) is:
        some person:
            say person's name
        nothing:
            say "not found"
    done
done
""")
add(["outcome", "when", "task", "arithmetic", "decision"], """
# Square-root-ish check: exact roots only, as an outcome.
to exact_root a number:
    repeat with guess from 0 to 20:
        if guess * guess is number:
            give back worked guess
        done
    done
    give back failed "no exact root up to 20"
done

main:
    when exact_root(144) is:
        worked root:
            say root
        failed problem:
            say problem
    done
    when exact_root(50) is:
        worked root:
            say root
        failed problem:
            say problem
    done
    when exact_root(0) is:
        worked root:
            say root
        failed problem:
            say problem
    done
done
""")

# ---- 083-088 ownership: lend, give, changeable parameters ----
add(["ownership-lend", "ownership-give", "task", "text"], """
# Lending keeps a value; giving hands it over.
to shout a word:
    give back word + "!"
done

main:
    let name be "humble"
    say shout(lend name)
    say name
    say shout(give name)
done
""")
add(["ownership-lend", "ownership-give", "list", "task"], """
# Lending then giving a list.
to describe a names as list of text:
    give back text of (how many in names) + " names, first is " + the first of names
done

main:
    let names be a list of "Joel", "Erin", "Angel"
    say describe(lend names)
    say how many in names
    say describe(give names)
done
""")
add(["ownership-lend", "ownership-give", "record", "task"], """
# Lending then giving a record.
record Person:
    name is text
    age is a number
done

to introduce a person as Person:
    give back "this is " + person's name
done

main:
    let joel be a Person with name "Joel" and age 40
    say introduce(lend joel)
    say joel's age
    say introduce(give joel)
done
""")
add(["changeable-param", "list", "task", "changeable"], """
# A task allowed to add to the caller's list.
to add_pair a changeable names as list of text:
    add "Angel" to names
    add "Rocky" to names
done

main:
    changeable names be a list of "Joel", "Erin"
    add_pair(names)
    say how many in names
    say join names with ", "
done
""")
add(["changeable-param", "record", "task", "changeable"], """
# A task allowed to change a record field.
record Counter:
    label is text
    hits is a number
done

to bump a changeable counter as Counter:
    set counter's hits to counter's hits + 1
done

main:
    changeable counter be a Counter with label "visits" and hits 0
    bump(counter)
    bump(counter)
    bump(counter)
    say counter's label
    say counter's hits
done
""")
add(["ownership-give", "changeable", "task", "text"], """
# Giving a changeable value away, then reviving the name.
to shout a word:
    give back word + "!"
done

main:
    changeable word be "first"
    say shout(give word)
    set word to "second"
    say shout(lend word)
    say word
done
""")

# ---- 089-094 files: write then read own unique temp file ----
# (filenames filled in by program number at generation time via {n})
add(["file-write", "file-read", "outcome", "when"], """
# Writing a file and reading it back.
main:
    let written be write "hello from program {n}" to the file "humble100-p{n}.txt"
    when written is:
        worked ok:
            say "written"
        failed problem:
            say "could not write"
    done
    let contents be read the file "humble100-p{n}.txt"
    when contents is:
        worked text:
            say text
        failed problem:
            say "could not read"
    done
done
""")
add(["file-write", "file-read", "outcome", "when", "text-split", "text-join", "list"], """
# Writing joined names, reading and splitting them back.
main:
    let names be a list of "Joel", "Erin", "Angel"
    let written be write join names with "," to the file "humble100-p{n}.txt"
    when written is:
        worked ok:
            say "written " + text of (how many in names)
        failed problem:
            say "could not write"
    done
    let contents be read the file "humble100-p{n}.txt"
    when contents is:
        worked text:
            let returned be split text by ","
            say how many in returned
            say join returned with " and "
        failed problem:
            say "could not read"
    done
done
""")
add(["file-write", "file-read", "outcome", "when", "arithmetic", "text"], """
# Writing a computed number as text and reading it back.
main:
    let answer be 6 * 7
    let written be write "the answer is " + text of answer to the file "humble100-p{n}.txt"
    when written is:
        worked ok:
            say "written"
        failed problem:
            say "could not write"
    done
    let contents be read the file "humble100-p{n}.txt"
    when contents is:
        worked text:
            say text
            say length of text
            say text contains "42"
        failed problem:
            say "could not read"
    done
done
""")
add(["file-read", "outcome", "when"], """
# Reading a file that is not there fails politely.
main:
    let missing be read the file "humble100-p{n}-missing.txt"
    when missing is:
        worked text:
            say text
        failed problem:
            say "could not read, as expected"
    done
    say "program carried on"
done
""")
add(["file-write", "file-read", "outcome", "when", "changeable"], """
# Overwriting the same file and reading the newer contents.
main:
    let first be write "first version" to the file "humble100-p{n}.txt"
    when first is:
        worked ok:
            say "wrote first"
        failed problem:
            say "could not write"
    done
    let second be write "second version, longer" to the file "humble100-p{n}.txt"
    when second is:
        worked ok:
            say "wrote second"
        failed problem:
            say "could not write"
    done
    let contents be read the file "humble100-p{n}.txt"
    when contents is:
        worked text:
            say text
        failed problem:
            say "could not read"
    done
done
""")
add(["file-write", "file-read", "outcome", "when", "record", "text"], """
# Writing a record summary to a file and reading it back.
record Person:
    name is text
    age is a number
done

main:
    let joel be a Person with name "Joel" and age 40
    let summary be joel's name + " is " + text of joel's age
    let written be write summary to the file "humble100-p{n}.txt"
    when written is:
        worked ok:
            say "written"
        failed problem:
            say "could not write"
    done
    let contents be read the file "humble100-p{n}.txt"
    when contents is:
        worked text:
            say text
            say text starts with "Joel"
        failed problem:
            say "could not read"
    done
done
""")

# ---- 095-100 arguments (manifest supplies args) ----
add(["arguments", "for-each", "text"], """
# Greeting each argument.
main:
    say how many in the arguments
    for each word in the arguments:
        say "hello " + word
    done
done
""", args=["Joel", "Erin", "Angel"])
add(["arguments", "text-join", "text-replace", "list"], """
# Joining all arguments into one line.
main:
    say join the arguments with " "
    say replace "meets" with "and" in join the arguments with " "
    say how many in the arguments
done
""", args=["humble", "meets", "tok"])
add(["arguments", "decision", "list"], """
# First and last argument, guarded by the count.
main:
    if how many in the arguments is more than 0:
        say the first of the arguments
        say the last of the arguments
    otherwise:
        say "no arguments"
    done
    say how many in the arguments
done
""", args=["alpha", "beta", "gamma", "delta"])
add(["arguments", "list-search", "maybe", "when", "task"], """
# Searching the arguments for a wanted word.
to find a wanted in a words as list of text:
    repeat with i from 1 to how many in words:
        if item i in words is wanted:
            give back some i
        done
    done
    give back nothing
done

main:
    let given be the arguments
    when find("tok", lend given) is:
        some place:
            say "tok is argument " + text of place
        nothing:
            say "tok not given"
    done
    when find("rust", lend given) is:
        some place:
            say "rust is argument " + text of place
        nothing:
            say "rust not given"
    done
done
""", args=["humble", "tok", "pluto"])
add(["arguments", "for-each", "text-case", "arithmetic"], """
# Shouting each argument and totalling their lengths.
main:
    changeable total be 0
    for each word in the arguments:
        say upper case of word
        set total to total + length of word
    done
    say total
done
""", args=["red", "green", "blue"])
add(["arguments", "repeat-range", "list"], """
# Numbering the arguments by position.
main:
    repeat with i from 1 to how many in the arguments:
        say text of i + ". " + item i in the arguments
    done
done
""", args=["first", "second", "third"])

def main():
    assert len(P) == 100, f"expected 100 programs, have {len(P)}"
    (OUT / "expected").mkdir(parents=True, exist_ok=True)
    manifest = []
    hashes = set()
    coverage = Counter()
    failures = []
    with tempfile.TemporaryDirectory() as scratch:
        for idx, (features, args, src) in enumerate(P, start=1):
            name = f"p{idx:03d}"
            src = src.replace("{n}", f"{idx:03d}")
            digest = hashlib.sha256(src.encode()).hexdigest()
            assert digest not in hashes, f"duplicate source at {name}"
            hashes.add(digest)
            (OUT / f"{name}.hum").write_text(src)
            cmd = [str(HUMBLE), "run", str(OUT / f"{name}.hum")]
            if args:
                cmd += ["--"] + args
            run = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True, timeout=60)
            if run.returncode != 0 or not run.stdout:
                failures.append((name, run.returncode, run.stdout, run.stderr))
                continue
            (OUT / "expected" / f"{name}.txt").write_text(run.stdout)
            entry = {"file": f"{name}.hum", "expected": f"expected/{name}.txt",
                     "features": features}
            if args:
                entry["args"] = args
            manifest.append(entry)
            coverage.update(features)
    if failures:
        for name, code, out, err in failures:
            print(f"FAIL {name} exit={code}\nstdout:{out}\nstderr:{err}", file=sys.stderr)
        print(f"{len(failures)} failures", file=sys.stderr)
        return 1
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    rows = "\n".join(f"| {feat} | {count} |" for feat, count in sorted(coverage.items()))
    readme = f"""# Humble corpus 100

100 small, self-contained Humble programs (`p001.hum` .. `p100.hum`) for
transpiler testing (humble2tok): transpile each program, run the result,
and compare its output with `expected/pNNN.txt`. Every program is a
single file with no modules, is deterministic (no input, randomness or
time), and uses only documented Humble v0.3 forms
(`../../docs/reference.md`).

`manifest.json` lists each program with its expected-output file, its
feature tags, and `args` for the few programs that take arguments
(p095-p100; pass them after `--`).

## Verify on the Humble side

From this folder (`~/workspace/humble/corpus/humble100`), run one program and compare with its expected output:

```sh
../../humble run p001.hum
diff <(../../humble run p001.hum) expected/p001.txt
../../humble run p095.hum -- Joel Erin Angel   # args from manifest.json
```

File programs (p089-p094) write and read their own uniquely named
scratch file (`humble100-pNNN.txt`) in the current directory, so run
them from a scratch directory if you want to keep this folder clean;
p092 deliberately reads a missing file and prints a fixed message.

The corpus was generated and verified by `../generate_humble100.py`,
which runs every program with `./humble run` (in a temp directory,
with manifest args) and captures stdout as the expected output.
Re-running it regenerates the corpus and re-verifies all 100.

## Feature coverage

Counts are programs carrying each feature tag in `manifest.json`
(a program usually carries several tags).

| Feature | Programs |
| --- | ---: |
{rows}
"""
    (OUT / "README.md").write_text(readme)
    print(f"wrote {len(manifest)} programs, all verified")
    for feat, count in sorted(coverage.items()):
        print(f"{feat}: {count}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
