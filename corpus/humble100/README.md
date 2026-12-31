# Humble corpus 100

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
| arguments | 6 |
| arithmetic | 21 |
| changeable | 16 |
| changeable-param | 3 |
| choice | 7 |
| comparison | 8 |
| contract-needs | 13 |
| contract-numeric | 6 |
| contract-promises | 9 |
| contract-text | 3 |
| decision | 23 |
| file-read | 6 |
| file-write | 5 |
| for-each | 15 |
| list | 27 |
| list-count | 5 |
| list-search | 4 |
| list-sort | 2 |
| logic | 4 |
| maybe | 7 |
| multi-param | 10 |
| nested-loop | 6 |
| outcome | 11 |
| ownership-give | 4 |
| ownership-lend | 7 |
| record | 12 |
| recursion | 8 |
| repeat-range | 7 |
| repeat-times | 3 |
| repeat-while | 4 |
| task | 42 |
| text | 26 |
| text-case | 5 |
| text-join | 4 |
| text-letter | 7 |
| text-replace | 2 |
| text-slice | 2 |
| text-split | 4 |
| text-trim | 2 |
| truth | 3 |
| when | 25 |
