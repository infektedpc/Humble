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


FLOAT_SAMPLES = [
    ("arithmetic-printing", """fn main() !io {
  print(sqrt(2.0)); print(" "); print(sqrt(4.0)); print(" ")
  print(sqrt(0.25)); print(" "); print(sqrt(200.0)); print(" ")
  print(sqrt(0.0002)); print(" "); print(sqrt(1000000.0)); print("\n")
  print(round(0.0-2.5)); print(" "); print(round(0.0-3.5)); print(" ")
  print(round(2.4)); print(" "); print(round(2.6)); print(" ")
  print(floor(2.999)); print(" "); print(ceil(0.0-2.999)); print(" ")
  print(trunc(0.0-2.999)); print(" "); print(fabs(0.0-1.5)); print("\n")
  print(1.0/0.0); print(" "); print((0.0-1.0)/0.0); print(" ")
  print(0.0/0.0); print(" "); print(sqrt(0.0-1.0)); print(" ")
  print(fmin(0.0/0.0, 3.0)); print(" "); print(fmax(3.0, 0.0/0.0)); print("\n")
  print(0.0/0.0 == 0.0/0.0); print(" "); print(0.0/0.0 != 0.0/0.0); print(" ")
  print(0.0/0.0 < 1.0); print(" "); print(1.0/0.0 > 999999.0); print("\n")
  print(1.0/3.0); print(" "); print(2.0/3.0); print(" ")
  print(9.9999999); print(" "); print(100.0); print(" ")
  print(0.000001); print(" "); print(0.0000001); print(" ")
  print(0.0-0.0000001); print("\n")
  print(5.5 % 2.0); print(" "); print((0.0-5.5) % 2.0); print(" ")
  print(1e3 + 2.5e-1); print(" "); print(.5 + 1.); print("\n")
  print(i64(1.0/0.0)); print(" "); print(i64(0.0/0.0)); print("\n")
}
""",
     "1.414214 2.0 0.5 14.142136 0.014142 1000.0\n"
     "-2.0 -4.0 2.0 3.0 2.0 -2.0 -2.0 1.5\n"
     "inf -inf nan nan 3.0 3.0\n"
     "false true false true\n"
     "0.333333 0.666667 10.0 100.0 0.000001 0.0 -0.0\n"
     "1.5 -1.5 1000.25 1.5\n"
     "9223372036854775807 0\n"),
    ("params-struct-slice", """struct Point { x:f64, y:f64 }
enum Shape { Circle(f64), Empty }
fn area(s:Shape) -> f64 {
  ret match s {
    Circle(r) => 3.0 * r * r,
    Empty => 0
  }
}
fn scale(v:f64, k:i64) -> f64 { ret v * f64(k) }
fn twice(v:f64) -> f64 { ret v + v }
fn main() !io {
  p := Point{x:1.5, y:2}
  p.x += 0.25
  print(p.x + p.y); print(" ")
  print(scale(1.25, 4)); print(" ")
  print(twice(0.1)); print(" ")
  print(area(Shape.Circle(2.0))); print(" ")
  print(area(Shape.Empty)); print("\n")
  xs := [1, 2.5, 3]
  xs[1] *= 2.0
  s := 0.0
  for x in xs { s += x }
  print(s); print(" ")
  print(xs == [1.0, 5.0, 3.0]); print(" ")
  print(xs != [1.0, 5.0]); print("\n")
  ys := alloc(f64, 3)
  ys[0] = 0.5; ys[1] = 1.5; ys[2] += 2.25
  print(ys[0] + ys[1] + ys[2]); print("\n")
}
""", "3.75 5.0 0.2 12.0 0.0\n9.0 true true\n4.25\n"),
    ("promise-global-nested", """rate := 1.5
fn clamp(x:f64) -> f64
  promise x >= 0.0
  ensures ret <= 10.0
{
  if x > 10.0 { ret 10.0 }
  ret x
}
fn half_until(start:f64) -> f64 {
  x := start
  for x > 1.0 { x = x / 2.0 }
  ret x
}
fn main() !io {
  print(rate * 2.0); print(" ")
  print(clamp(12.5)); print(" ")
  print(half_until(100.0)); print("\n")
  grid := [[1.5, 2.5], [3.0]]
  print(grid[0][1] + grid[1][0]); print(" ")
  print(grid == [[1.5, 2.5], [3.0]]); print("\n")
  xs := [1.5, 2.5, 3.5, 4.5]
  ys := sub(xs, 1, 3)
  print(ys[0] + ys[1]); print(" ")
  print(len(ys)); print("\n")
}
""", "3.0 10.0 0.78125\n5.5 true\n6.0 2\n"),
    ("error-values-name-collision", """fn safe_div(a:f64, b:f64) -> !f64 {
  if b == 0.0 { ret err(1) }
  ret ok(a / b)
}
fn calc() -> !f64 {
  x := safe_div(7.0, 2.0)?
  ret ok(x + 1)
}
struct TokFloat { v:i64 }
fn main() !io {
  print(match calc() { Ok(v) => v, Err(e) => 0.0 }); print(" ")
  print(match safe_div(1.0, 0.0) { Ok(v) => v, Err(e) => 9.5 }); print("\n")
  t := TokFloat{v:3}
  print(t.v); print(" "); print(1.5); print("\n")
}
""", "4.5 9.5\n3 1.5\n"),
]


class Floats(unittest.TestCase):
    """Tok f64 -> exact rational record (docs/transpilers.md)."""

    def test_float_samples(self):
        for name, src, expected in FLOAT_SAMPLES:
            with self.subTest(name):
                hum = tok2humble(src)
                r = run_humble(hum)
                self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}\n{hum}")
                self.assertEqual(r.stdout, expected, name)

    def test_tok100_corpus_all_100(self):
        # Angel's 100 Tok programs (Joel's cross-check): every one
        # transpiles to Humble and runs with exact expected output.
        with open(os.path.join(
                ROOT, "corpus", "tok100", "manifest.json")) as f:
            man = json.load(f)
        entries = man["programs"]
        self.assertEqual(len(entries), 100)
        for entry in entries:
            with self.subTest(entry["name"]):
                with open(os.path.join(
                        ROOT, "corpus", "tok100", entry["program"])) as f:
                    src = f.read()
                hum = tok2humble(src)
                r = run_humble(hum)
                self.assertEqual(
                    r.returncode, 0, f"{entry['name']}: {r.stderr}\n{hum}")
                self.assertEqual(r.stdout, entry["expected_stdout"],
                                 entry["name"])

    def test_float_is_rational_record(self):
        hum = tok2humble("fn main() !io { print(1.5) }\n")
        self.assertIn("record TokFloat:", hum)
        self.assertIn("humble_float_make(3, 2)", hum)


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


CLOSURE_MISC_SAMPLES = [
    ("map-callback", """fn apply_each(xs:[]i64, f:fn(i64) -> i64) -> []i64 {
  out := alloc(i64, len(xs))
  for i in 0..len(xs) { out[i] = f(xs[i]) }
  ret out
}
fn main() !io {
  ys := apply_each([1, 2, 3], fn(x:i64) -> i64 { ret x * 10 })
  for y in ys { print(y); print(" ") }
  print("\\n")
}
""", "10 20 30 \n"),
    ("make-adder-counter", """fn make_adder(n:i64) -> fn(i64) -> i64 {
  ret fn(x:i64) -> i64 { ret x + n }
}
fn main() !io {
  add5 := make_adder(5)
  count := 0
  tick := fn() -> i64 { count += 1; ret count }
  print(add5(10)); print(" ")
  print(tick()); print(" "); print(tick()); print("\\n")
}
""", "15 1 2\n"),
    ("handler-array-and-fn-value", """fn double(x:i64) -> i64 { ret x * 2 }
fn main() !io {
  handlers := [double, fn(x:i64) -> i64 { ret x + 100 }]
  for h in handlers { print(h(21)); print(" ") }
  print("\\n")
}
""", "42 121 \n"),
    ("closure-captures-slice", """fn main() !io {
  clicks := [0]
  bump := fn(n:i64) { clicks[0] += n }
  bump(3); bump(4)
  print(clicks[0]); print("\\n")
}
""", "7\n"),
    ("break-continue", """fn main() !io {
  total := 0
  for i in 0..20 {
    if i % 2 == 1 { continue }
    if i > 10 { break }
    total += i
  }
  print(total); print("\\n")
}
""", "30\n"),
    ("bool-print", """fn main() !io {
  print(1 < 2); print(" "); print(2 < 1); print("\\n")
}
""", "true false\n"),
    ("globals-and-shadow", """x := 10
fn read_x() -> i64 { ret x }
fn main() !io {
  x := 3
  print(x); print(" "); print(read_x()); print("\\n")
}
""", "3 10\n"),
    ("slice-equality-arg", """fn same(a:[]i64, b:[]i64) -> bool { ret a == b }
fn main() !io {
  print(same([1, 2], [1, 2])); print(" ")
  print(same([1, 2], [1, 3])); print("\\n")
}
""", "true false\n"),
    ("byte-alloc-reverse", """fn main() !io {
  s := "abc"
  r := alloc(u8, len(s))
  for i in 0..len(s) { r[i] = s[len(s) - 1 - i] }
  print(r); print(" "); print(i64(s[0])); print("\\n")
}
""", "cba 97\n"),
    ("struct-copy", """struct Point { x:i64, y:i64 }
fn move(p:Point) -> Point { p.x = 99; ret p }
fn main() !io {
  a := Point{x:1, y:2}
  b := a
  b.x = 50
  c := move(a)
  print(a.x); print(" "); print(b.x); print(" ")
  print(c.x); print("\\n")
}
""", "1 50 99\n"),
    ("char-compare", """fn is_digit(c:u8) -> bool { ret c >= '0' && c <= '9' }
fn main() !io {
  print(is_digit('5')); print(" ")
  print(is_digit('x')); print("\\n")
}
""", "true false\n"),
    ("promise-each-sum-invariant", """fn total(xs:[]i64) -> i64
  promise len(xs) >= 0 && each(xs) >= 0
  ensures ret == sum(xs)
{
  s := 0
  for x in xs invariant s == seen { s += x }
  ret s
}
fn main() !io { print(total([4, 5, 6])); print("\\n") }
""", "15\n"),
    ("slice-param-writeback", """fn fill(xs:[]i64) { xs[0] = 42 }
fn main() !io {
  ys := [0]
  fill(ys)
  print(ys[0]); print("\\n")
}
""", "42\n"),
]


class ClosuresAndMisc(unittest.TestCase):
    def test_samples(self):
        for name, src, expected in CLOSURE_MISC_SAMPLES:
            with self.subTest(name):
                hum = tok2humble(src)
                r = run_humble(hum)
                self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}\n{hum}")
                self.assertEqual(r.stdout, expected, name)

    def test_struct_invariant_checked(self):
        src = """struct Vault { supply:i64 invariant supply >= 0 }
fn main() !io {
  v := Vault{supply:0 - 1}
  print(v.supply); print("\\n")
}
"""
        r = run_humble(tok2humble(src))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("needs", r.stderr + r.stdout)


class Unsupported(unittest.TestCase):
    def test_tok_float_transcendentals_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn main() !io { print(sin(1.5)) }\n")
        self.assertIn("sin", str(ctx.exception))

    def test_tok_float_to_int_implicit_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn take(n:i64) -> i64 { ret n }\n"
                       "fn main() !io { print(take(1.5)) }\n")
        self.assertIn("i64(...)", str(ctx.exception))

    def test_tok_float_literal_out_of_range_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn main() !io { print(1e30) }\n")
        self.assertIn("outside the range", str(ctx.exception))

    def test_tok_break_outside_loop_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("fn main() !io { break }\n")
        self.assertIn("break", str(ctx.exception))

    def test_tok_closure_too_many_params_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble(
                "fn main() !io { f := fn(a:i64, b:i64, c:i64, d:i64, "
                "e:i64, g:i64) -> i64 { ret a }; print(f(1,2,3,4,5,6)) }\n")
        self.assertIn("more than 5 parameters", str(ctx.exception))

    def test_tok_print_closure_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble(
                "fn main() !io { f := fn(x:i64) -> i64 { ret x }; "
                "print(f) }\n")
        self.assertIn("closure", str(ctx.exception))

    def test_tok_extern_named(self):
        with self.assertRaises(TranspileError) as ctx:
            tok2humble("extern fn puts(s:[]u8) -> i64\n"
                       "fn main() !io { print(1) }\n")
        self.assertIn("extern", str(ctx.exception))


BITWISE_WRAP_SAMPLES = [
    ("bit-and-or-xor-not", '''fn main() !io {
print(12&10); print(" "); print(12|10); print(" "); print(12^10)
print(" "); print(~0); print(" "); print(~(0-1)); print("\\n")
}
''', "8 14 6 -1 0\n"),
    ("shifts", '''fn main() !io {
print(1<<10); print(" "); print(1024>>3); print(" ")
print((0-16)>>2); print(" "); print((0-1)>>63); print(" ")
print(1<<65); print(" "); print(1<<(0-1)); print(" ")
print(8>>64); print("\\n")
}
''', "1024 128 -4 -1 2 -9223372036854775808 8\n"),
    ("bit-not-extremes", '''fn main() !io {
print(~9223372036854775807); print(" ")
print(~(0-9223372036854775807-1)); print("\\n")
}
''', "-9223372036854775808 9223372036854775807\n"),
    ("compound-bitwise", '''fn main() !io {
n:=727; c:=0
for n!=0 { c+=n&1; n>>=1 }
x:=0; x|=1<<5; x|=1<<2; x&=~(1<<2); x^=255; x<<=1
print(c); print(" "); print(x); print("\\n")
}
''', "7 446\n"),
    ("compound-field-index", '''struct Point { x:i64, y:i64 }
fn main() !io {
p:=Point{x:3,y:10}
p.x<<=4; p.y&=12; p.x+=p.y&6
xs:=[5,6,7]
xs[0]^=3; xs[1]<<=2; xs[2]+=xs[0]&1
print(p.x); print(" "); print(p.y); print(" ")
print(xs[0]); print(" "); print(xs[1]); print(" "); print(xs[2])
print("\\n")
}
''', "48 8 6 24 7\n"),
    ("wrap-add-sub-neg", '''fn main() !io {
print(9223372036854775807+1); print(" ")
print((0-9223372036854775807-1)-1); print(" ")
print(-(0-9223372036854775807-1)); print(" ")
x:=9223372036854775807; x+=1; print(x); print("\\n")
}
''', "-9223372036854775808 9223372036854775807 "
     "-9223372036854775808 -9223372036854775808\n"),
    ("wrap-mul", '''fn main() !io {
print(3037000500*3037000500); print(" ")
print(4294967296*4294967296); print(" ")
print(123456789*987654321); print("\\n")
}
''', "-9223372036709301616 0 121932631112635269\n"),
    ("literal-wrap", '''fn main() !io {
print(9223372036854775808); print(" ")
print(0xffffffffffffffff); print(" ")
print(18446744073709551616); print("\\n")
}
''', "-9223372036854775808 -1 0\n"),
    ("precedence", '''fn main() !io {
print(1+2<<3); print(" "); print(12&10|3); print(" ")
print(1<<2+1); print(" "); print(5&3==1); print("\\n")
}
''', "24 11 8 true\n"),
    ("conversions", '''fn main() !io {
print(i32(2147483648)); print(" "); print(i32(0-2147483649))
print(" "); print(u8(0-1)); print(" "); print(u8(300))
print(" "); print(i64('a')); print("\\n")
}
''', "-2147483648 2147483647 255 44 97\n"),
    ("lcg-checksum-shape", '''fn main() !io {
state:=12345
for i in 0..5 { state=(state*1103515245+12345)&2147483647; print(state%100); print(" ") }
print("\\n")
s:="humble"; h:=0
for c in s { h=(h*31+i64(c))&2147483647 }
print(h); print("\\n")
}
''', "6 75 24 73 78 \n941344859\n"),
]


class BitwiseWrap(unittest.TestCase):
    def test_samples(self):
        for name, src, expected in BITWISE_WRAP_SAMPLES:
            with self.subTest(name):
                hum = tok2humble(src)
                r = run_humble(hum)
                self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}\n{hum}")
                self.assertEqual(r.stdout, expected, name)

    def test_helpers_only_when_used(self):
        hum = tok2humble("fn main() !io { print(\"hi\\n\") }\n")
        self.assertNotIn("humble_bit_", hum)
        self.assertNotIn("humble_wrap_", hum)

    def test_round_trip_restores_operators(self):
        hum = tok2humble(
            "fn main() !io {\n"
            "x:=12&10; y:=9223372036854775807+1; z:=~x; w:=1<<65\n"
            "print(x); print(\" \"); print(y); print(\" \")\n"
            "print(z); print(\" \"); print(w); print(\"\\n\")\n}\n")
        tok = humble2tok(hum)
        self.assertIn("(12 & 10)", tok)
        self.assertIn("(~x)", tok)
        self.assertIn("(1 << 65)", tok)
        self.assertNotIn("fn humble_bit_and", tok)
        self.assertNotIn("fn humble_wrap_add", tok)
        r = run_humble(tok2humble(tok))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "8 -9223372036854775808 -9 2\n")


if __name__ == "__main__":
    unittest.main()
