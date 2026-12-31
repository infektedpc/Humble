# Getting started

You need Python 3 and a C compiler (`cc`) to assemble and link.
Humble itself has no dependencies: the bootstrap compiler is Python
standard library only, and the programs it makes are native
executables with no virtual machine and no garbage collector.

```sh
git clone https://github.com/infektedpc/Humble.git
cd Humble
./humble run examples/hello.hum
./humble run examples/greet.hum
./humble compile examples/greet.hum     # print the assembly
./humble build examples/fizzbuzz.hum -o fizzbuzz && ./fizzbuzz
python3 -m unittest discover tests      # the whole test suite
```

Your first program:

```humble run
main:
    say "Hello, world!"
done
```

```output
Hello, world!
```

Save that as `mine.hum` and run `./humble run mine.hum`. Words
after `--` become `the arguments` inside the program:

```sh
./humble run examples/arguments.hum -- Joel Erin
```

Next: the [language tour](language-tour.md), or the book,
[How to Program in Humble](../book/README.md).
