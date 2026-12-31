"""Tok <-> Humble transpiler tests.

Round-trip: every example and every corpus program goes
Humble -> Tok -> Humble, compiles, runs, exact expected output.
Tok samples (from the Tok spec's examples, Erinsahootie/tok-lang
aff0a70f) go Tok -> Humble, compile, run, expected output.
Unsupported constructs must fail with a plain named error.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from cross import TranspileError, humble2tok, tok2humble  # noqa: E402


def run_humble(source, args=()):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "p.hum")
        open(path, "w").write(source)
        os.makedirs(os.path.join(d, "examples"), exist_ok=True)
        open(os.path.join(d, "examples", "hello.tok"), "w").write(
            'fn main() !io {\n  print("hello from tok\\n")\n}\n')
        r = subprocess.run([os.path.join(ROOT, "humble"), "run", "p.hum",
                            "--"] + list(args),
                           cwd=d, capture_output=True, text=True)
        return r


class RoundTrip(unittest.TestCase):
    def check_manifest(self, base):
        man = json.load(open(os.path.join(ROOT, base, "manifest.json")))
        count = 0
        for entry in man:
            if entry.get("module_only"):
                continue
            count += 1
            src = open(os.path.join(ROOT, base, entry["file"])).read()
            expected = open(os.path.join(
                ROOT, base, entry["expected"])).read()
            tok = humble2tok(src, os.path.join(ROOT, base),
                             os.path.join(ROOT, base, entry["file"]))
            hum = tok2humble(tok)
            r = run_humble(hum, entry.get("args", []))
            self.assertEqual(r.returncode, 0,
                             f"{entry['file']}: {r.stderr}\n{hum}")
            self.assertEqual(r.stdout, expected, entry["file"])
        return count

    def test_examples_round_trip(self):
        self.assertEqual(self.check_manifest("examples"), 35)

    def test_corpus100_round_trip(self):
        self.assertEqual(self.check_manifest("corpus/humble100"), 100)


TOK_SAMPLES = [
    ("hello", '''fn main() !io {
  print("hello from tok\\n")
}
''', "hello from tok\n"),
    ("fib", '''fn fib(n:i64) -> i64 {
  if n < 2 { ret n }
  ret fib(n-1) + fib(n-2)
}
fn sum(xs:[]i64) -> i64 {
  s := 0
  for x in xs { s += x }
  ret s
}
fn main() !io {
  for i in 0..11 {
    print(fib(i))
    print(" ")
  }
  print("\\n")
  print("sum=")
  print(sum([10, 20, 12]))
  print("\\n")
}
''', "0 1 1 2 3 5 8 13 21 34 55 \nsum=42\n"),
    ("fizzbuzz", '''fn main() !io {
  for i in 1..16 {
    if i % 15 == 0 { print("FizzBuzz\\n") }
    else if i % 3 == 0 { print("Fizz\\n") }
    else if i % 5 == 0 { print("Buzz\\n") }
    else { print(i); print("\\n") }
  }
}
''', "1\n2\nFizz\n4\nBuzz\nFizz\n7\n8\nFizz\nBuzz\n11\nFizz\n13\n14\nFizzBuzz\n"),
    ("structs-enums-match", '''struct Point { x:i64, y:i64 }
struct Named { name:[]u8, at:Point }
enum Shape { Circle(i64), Rect(Point), Empty }
fn area(s:Shape) -> i64 {
  ret match s {
    Circle(r) => r * r,
    Rect(p) => p.x * p.y,
    Empty => 0
  }
}
fn main() !io {
  home := Named{name:"home", at:Point{x:3, y:4}}
  print(home.name); print(" ")
  print(home.at.x + home.at.y); print(" ")
  shapes := alloc(Shape, 3)
  shapes[0] = Shape.Circle(3)
  shapes[1] = Shape.Rect(home.at)
  shapes[2] = Shape.Empty
  total := 0
  for s in shapes { total += area(s) }
  print(total); print("\\n")
}
''', "home 7 21\n"),
    ("errors", '''fn div(a:i64, b:i64) -> !i64 {
  if b == 0 { ret err(1) }
  ret ok(a / b)
}
fn calc() -> !i64 {
  x := div(20, 2)?
  y := div(x, 5)?
  ret ok(y + 100)
}
fn main() !io {
  print(match calc() { Ok(v) => v, Err(e) => 0 - e })
  print(" ")
  print(match div(1, 0) { Ok(v) => v, Err(e) => e })
  print("\\n")
}
''', "102 1\n"),
    ("promises", '''fn clamp(x:i64, cap:i64) -> i64
  promise cap >= 0 && cap <= 1000000
  ensures ret <= cap && ret >= 0
{
  if x < 0 { ret 0 }
  if x > cap { ret cap }
  ret x
}
fn main() !io {
  print(clamp(50, 10))
  print(" ")
  print(clamp(0 - 5, 10))
  print("\\n")
}
''', "10 0\n"),
    ("strings-index", '''fn count_vowels(s:[]u8) -> i64 {
  n := 0
  for c in s {
    if c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u' {
      n += 1
    }
  }
  ret n
}
fn main() !io {
  word := "assembly"
  print(word)
  print(" len=")
  print(len(word))
  print(" vowels=")
  print(count_vowels(word))
  print("\\n")
}
''', "assembly len=8 vowels=2\n"),
]


class TokSamples(unittest.TestCase):
    def test_samples(self):
        for name, src, expected in TOK_SAMPLES:
            with self.subTest(name):
                hum = tok2humble(src)
                r = run_humble(hum)
                self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}\n{hum}")
                self.assertEqual(r.stdout, expected, name)

    def test_promises_become_needs_promises(self):
        hum = tok2humble(TOK_SAMPLES[5][1])
        self.assertIn("needs cap is at least 0", hum)
        self.assertIn("promises the result is at most cap", hum)


class ContractsToTok(unittest.TestCase):
    def test_numeric_contracts_become_promise_ensures(self):
        tok = humble2tok('''to clamp a value and a low and a high:
    needs low is at most high
    promises the result is at least low
    promises the result is at most high
    if value is less than low:
        give back low
    done
    give back value
done

main:
    say clamp(5, 1, 10)
done
''')
        self.assertIn("promise", tok)
        self.assertIn("ensures", tok)
        self.assertIn("ret >= low", tok)

    def test_text_contract_runtime_checked_with_marker(self):
        tok = humble2tok('''to greet a person:
    needs person is not empty
    promises the result starts with "Hello"
    give back "Hello, " + person
done

main:
    say greet("Joel")
done
''')
        self.assertIn("// humble-needs: person is not empty", tok)
        self.assertIn("contract broken: needs", tok)
        hum = tok2humble(tok)
        self.assertIn("needs person is not empty", hum)
        self.assertIn('promises the result starts with "Hello"', hum)

    def test_ownership_markers_round_trip(self):
        hum = tok2humble(humble2tok('''to shout a word:
    give back word + "!"
done

main:
    let name be "humble"
    say shout(lend name)
    say shout(give name)
done
'''))
        self.assertIn("shout(lend name)", hum)
        self.assertIn("shout(give name)", hum)


class Unsupported(unittest.TestCase):
    def test_tok_floats_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn main() !io { print(1.5) }\n")
        self.assertIn("float", str(ctx.exception))

    def test_tok_closures_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn apply(f:fn(i64) -> i64, x:i64) -> i64 { ret f(x) }\n"
                       "fn main() !io { print(1) }\n")
        self.assertIn("closure", str(ctx.exception))

    def test_tok_break_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn main() !io { for true { break } }\n")
        self.assertIn("break", str(ctx.exception))

    def test_tok_bitwise_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn main() !io { print(6 & 3) }\n")
        self.assertIn("bitwise", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
