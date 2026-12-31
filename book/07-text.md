# Text

Text joins with `+`. `length of`, `starts with`, `contains` and
`is empty` ask questions about it. Letters count from 1, like list
items. `split` breaks text into a list, `join` puts a list back
together, and `upper case of`, `lower case of`, `trim` and
`replace ... with ... in ...` reshape it. `text of` writes a number
or truth out as text, for building messages.

Text work counts plain ASCII letters for now; that honesty note
stays until real Unicode text lands.

```humble run
main:
    let name be "Joel"
    say "Hello, " + name + "!"
    say length of name
    say letter 1 of name
    say the last letter of name
done
```

```output
Hello, Joel!
4
J
l
```

```humble run
main:
    let parts be split "Joel,Erin,Angel" by ","
    say how many in parts
    say join parts with " and "
    say upper case of "humble"
    say replace "cat" with "dog" in "cat and cat"
done
```

```output
3
Joel and Erin and Angel
HUMBLE
dog and dog
```

## Try it

Split your full name into words and print how many there are.

## Recap

Text is built, measured, split and joined in plain phrases.

Next: [Lists](08-lists.md)
