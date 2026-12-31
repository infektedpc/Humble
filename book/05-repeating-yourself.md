# Repeating yourself

Three repeats cover most work: `repeat while` something is true,
`repeat N times`, and `repeat with i from 1 to 10`. The counted
form includes both ends, like a person counting. `repeat 3 times
as i` counts 0, 1, 2, which is handy for positions in text.

```humble run
main:
    changeable total be 0
    repeat with i from 1 to 10:
        set total to total + i
    done
    say total
done
```

```output
55
```

```humble run
main:
    changeable count be 3
    repeat while count is more than 0:
        say count
        set count to count - 1
    done
    say "Lift off!"
done
```

```output
3
2
1
Lift off!
```

## Try it

Print the numbers from 1 to 20, but only the even ones.

## Recap

Repeats say how many times, or while what, in plain words.

Next: [Tasks](06-tasks.md)
