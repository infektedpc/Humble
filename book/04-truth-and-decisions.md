# Truth and decisions

Truth values are `yes` and `no`. They combine with `and`, `or` and
`not`. `if` chooses; `otherwise if` offers another choice;
`otherwise` is what happens when nothing else matched. The whole
choice ends with `done`.

```humble run
main:
    let raining be yes
    let cold be no
    say raining and cold
    say raining or cold
    say not raining
done
```

```output
no
yes
no
```

```humble run
to grade a score:
    if score is at least 90:
        give back "A"
    otherwise if score is at least 80:
        give back "B"
    otherwise:
        give back "keep practising"
    done
done

main:
    say grade(95)
    say grade(84)
    say grade(50)
done
```

```output
A
B
keep practising
```

## Try it

Write a task that says whether a number is even, using `%`.

## Recap

`yes`/`no`, `and`/`or`/`not`, and `if`/`otherwise` make decisions read like sentences.

Next: [Repeating yourself](05-repeating-yourself.md)
