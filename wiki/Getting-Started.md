# Getting started

You need Python 3 and a C compiler (`cc`).

```sh
git clone https://github.com/infektedpc/Humble.git
cd Humble
./humble run examples/hello.hum
./humble compile examples/greet.hum
./humble build examples/fizzbuzz.hum -o fizzbuzz && ./fizzbuzz
python3 -m unittest discover tests
```

```humble run
main:
    say "Hello, world!"
done
```

```output
Hello, world!
```

Save that as `mine.hum`, run `./humble run mine.hum`, and pass
words after `--` to fill `the arguments`. Next:
[[Language-Tour]].
