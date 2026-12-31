# Records

A record bundles named fields, like a form with labelled boxes.
Each field says its kind out loud. Making one names every field;
a missing, extra or wrong-kind field is an error naming the field.
Read fields as `joel's name` or `the name of joel`. Change a field
with `set` only when the record is `changeable`.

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

```humble run
record Person:
    name is text
    age is a number
done

main:
    let people be a list of a Person with name "Joel" and age 40, a Person with name "Erin" and age 39
    for each person in people:
        say person's name
    done
done
```

```output
Joel
Erin
```

## Try it

Add a `nickname is maybe text` field and make a person with `nickname nothing`.

## Recap

Records bundle named, kind-checked fields that read like English.

Next: [Files and arguments](13-files-and-arguments.md)
