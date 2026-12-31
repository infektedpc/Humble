#!/usr/bin/env python3
"""Tok <-> Humble cross transpilers.

humble2tok(source) -> Tok source text
tok2humble(source) -> Humble source text

Design notes (see docs/transpilers.md for the full mapping):
- Humble side reuses humble.py's own parser, so syntax accepted here
  is exactly syntax the Humble compiler accepts.
- Tok grammar verified against Erinsahootie/tok-lang SPEC.md at
  aff0a70f (v0.8.0): 0-based indexing, `promise` precondition,
  `ensures` postcondition over `ret`, `!io` effect, structs/enums/
  exhaustive match, `!T` error values, arena memory, no borrow
  checker (value semantics + shared slices).
- Unsupported constructs raise TranspileError naming the construct;
  never silent wrong output.
- humble2tok emits marker comments (`// humble-needs: ...`,
  `// humble-ownership: lend x`, `// humble-changeable: x`,
  `// humble-boxed: x`) so tok2humble can restore what Tok cannot
  say. Helpers are named humble_* and recognised on the way back.
"""
import os
import re
import sys
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import humble as H  # noqa: E402


class TranspileError(Exception):
    pass


def esc(s):
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))


def cap(s):
    return s[:1].upper() + s[1:]


# ---------------------------------------------------------------------------
# Kinds (Humble strings) <-> Tok types
# ---------------------------------------------------------------------------

def san_kind(kind):
    return re.sub(r"[^A-Za-z0-9]", "_", kind.replace(" ", "_"))


def maybe_enum(kind):   # kind = "maybe text"
    return "Maybe_" + cap(san_kind(kind[len("maybe "):]))


def outcome_enum(kind):  # kind = "outcome text"
    return "Outcome_" + cap(san_kind(kind[len("outcome "):]))


def tok_type(kind):
    if kind == "number":
        return "i64"
    if kind == "text":
        return "[]u8"
    if kind == "truth":
        return "bool"
    if kind is None or kind == "void":
        return None
    if H.is_list_type(kind):
        return "[]" + tok_type(H.elem_type(kind))
    if H.is_record_type(kind):
        return kind[len("record "):]
    if kind.startswith("choice "):
        return kind[len("choice "):]
    if H.is_maybe_type(kind):
        return maybe_enum(kind)
    if H.is_outcome_type(kind):
        return outcome_enum(kind)
    raise TranspileError(f"I do not know how to say the kind {kind!r} in Tok.")


# ---------------------------------------------------------------------------
# Render a Humble expression AST back to Humble words (for markers)
# ---------------------------------------------------------------------------

def hum_expr(e):
    t = e[0]
    if t == "number":
        return str(e[2])
    if t == "text":
        return '"' + esc(e[2]) + '"'
    if t == "truth":
        return "yes" if e[2] else "no"
    if t == "name":
        return "the result" if e[2] == "result" else e[2]
    if t == "binary":
        return f"({hum_expr(e[3])} {e[2]} {hum_expr(e[4])})"
    if t == "compare":
        words = {"==": "is", "!=": "is not", ">": "is more than",
                 "<": "is less than", ">=": "is at least", "<=": "is at most"}
        return f"{hum_expr(e[3])} {words[e[2]]} {hum_expr(e[4])}"
    if t in ("and", "or"):
        return f"({hum_expr(e[2])} {t} {hum_expr(e[3])})"
    if t == "not":
        return f"not {hum_expr(e[2])}"
    if t == "negate":
        return f"(0 - {hum_expr(e[2])})"
    if t == "call":
        return f"{e[2]}({', '.join(hum_expr(a) for a in e[3])})"
    if t in ("lend", "give"):
        return f"{t} {e[2]}"
    if t == "field":
        return f"{hum_expr(e[3])}'s {e[2]}" if e[3][0] == "name" \
            else f"the {e[2]} of {hum_expr(e[3])}"
    if t == "length":
        return f"length of {hum_expr(e[2])}"
    if t == "how_many":
        return f"how many in {hum_expr(e[2])}"
    if t == "item":
        return f"item {hum_expr(e[2])} in {hum_expr(e[3])}"
    if t == "first_last":
        return f"the {e[2]} of {hum_expr(e[3])}"
    if t == "letter":
        idx = hum_expr(e[2]) if e[2] else f"length of {hum_expr(e[3])}"
        return f"letter {idx} of {hum_expr(e[3])}"
    if t == "slice":
        return f"letters {hum_expr(e[2])} to {hum_expr(e[3])} of {hum_expr(e[4])}"
    if t == "starts_with":
        return f"{hum_expr(e[2])} starts with {hum_expr(e[3])}"
    if t == "contains":
        return f"{hum_expr(e[2])} contains {hum_expr(e[3])}"
    if t == "is_empty":
        return f"{hum_expr(e[2])} is {'not ' if e[3] else ''}empty"
    if t == "is_some":
        return f"{hum_expr(e[2])} is {'some' if e[3] else 'nothing'}"
    if t == "is_worked":
        return f"{hum_expr(e[2])} {'worked' if e[3] else 'failed'}"
    if t == "choice_value":
        return f"{e[2]}.{e[3]}"
    if t == "list_literal":
        if not e[2]:
            return f"an empty list of {e[3][len('list of '):]}" if e[3] else "an empty list of number"
        return "a list of " + ", ".join(hum_expr(i) for i in e[2])
    if t == "record_make":
        return f"a {e[2]} with " + " and ".join(
            f"{f} {hum_expr(v)}" for f, v in e[3])
    if t == "some":
        return f"some {hum_expr(e[2])}"
    if t == "nothing_value":
        return "nothing"
    if t == "worked":
        return f"worked {hum_expr(e[2])}"
    if t == "failed":
        return f"failed {hum_expr(e[2])}"
    if t == "text_of":
        return f"text of {hum_expr(e[2])}"
    if t == "split":
        return f"split {hum_expr(e[2])} by {hum_expr(e[3])}"
    if t == "join":
        return f"join {hum_expr(e[2])} with {hum_expr(e[3])}"
    if t == "case":
        return f"{'upper' if e[2] else 'lower'} case of {hum_expr(e[3])}"
    if t == "trim":
        return f"trim {hum_expr(e[2])}"
    if t == "replace":
        return f"replace {hum_expr(e[2])} with {hum_expr(e[3])} in {hum_expr(e[4])}"
    if t == "arguments":
        return "the arguments"
    if t == "read_file":
        return f"read the file {hum_expr(e[2])}"
    if t == "write_file":
        return f"write {hum_expr(e[2])} to the file {hum_expr(e[3])}"
    raise TranspileError(f"I cannot write the {t!r} form back in Humble words.")


# ---------------------------------------------------------------------------
# Humble -> Tok
# ---------------------------------------------------------------------------

TEXT_HELPERS = {
    "humble_cat": '''fn humble_cat(a:[]u8, b:[]u8) -> []u8 {
  out := alloc(u8, len(a) + len(b))
  i := 0
  for i < len(a) { out[i] = a[i]; i += 1 }
  j := 0
  for j < len(b) { out[len(a) + j] = b[j]; j += 1 }
  ret out
}''',
    "humble_upper": '''fn humble_upper(s:[]u8) -> []u8 {
  out := alloc(u8, len(s))
  i := 0
  for i < len(s) {
    c := s[i]
    if c >= 'a' && c <= 'z' { c = c - 32 }
    out[i] = c
    i += 1
  }
  ret out
}''',
    "humble_lower": '''fn humble_lower(s:[]u8) -> []u8 {
  out := alloc(u8, len(s))
  i := 0
  for i < len(s) {
    c := s[i]
    if c >= 'A' && c <= 'Z' { c = c + 32 }
    out[i] = c
    i += 1
  }
  ret out
}''',
    "humble_trim": '''fn humble_trim(s:[]u8) -> []u8 {
  lo := 0
  for lo < len(s) && (s[lo] == ' ' || s[lo] == '\\t' || s[lo] == '\\n' || s[lo] == '\\r') { lo += 1 }
  hi := len(s)
  for hi > lo && (s[hi - 1] == ' ' || s[hi - 1] == '\\t' || s[hi - 1] == '\\n' || s[hi - 1] == '\\r') { hi -= 1 }
  ret sub(s, lo, hi)
}''',
    "humble_starts": '''fn humble_starts(s:[]u8, p:[]u8) -> bool {
  if len(p) > len(s) { ret false }
  i := 0
  for i < len(p) {
    if s[i] != p[i] { ret false }
    i += 1
  }
  ret true
}''',
    "humble_contains_text": '''fn humble_contains_text(s:[]u8, p:[]u8) -> bool {
  if len(p) == 0 { ret true }
  i := 0
  for i + len(p) <= len(s) {
    ok := true
    j := 0
    for j < len(p) {
      if s[i + j] != p[j] { ok = false }
      j += 1
    }
    if ok { ret true }
    i += 1
  }
  ret false
}''',
    "humble_letter": '''fn humble_letter(s:[]u8, i:i64) -> []u8 {
  out := alloc(u8, 1)
  out[0] = s[i - 1]
  ret out
}''',
    "humble_split": '''fn humble_split(s:[]u8, sep:[]u8) -> [][]u8 {
  if len(sep) == 0 {
    out := alloc([]u8, 1)
    out[0] = s
    ret out
  }
  count := 1
  i := 0
  for i + len(sep) <= len(s) {
    if humble_starts(sub(s, i, len(s)), sep) { count += 1; i += len(sep) } else { i += 1 }
  }
  out := alloc([]u8, count)
  start := 0
  n := 0
  i = 0
  for i + len(sep) <= len(s) {
    if humble_starts(sub(s, i, len(s)), sep) {
      out[n] = sub(s, start, i)
      n += 1
      i += len(sep)
      start = i
    } else { i += 1 }
  }
  out[n] = sub(s, start, len(s))
  ret out
}''',
    "humble_join": '''fn humble_join(xs:[][]u8, sep:[]u8) -> []u8 {
  out := ""
  i := 0
  for i < len(xs) {
    if i > 0 { out = humble_cat(out, sep) }
    out = humble_cat(out, xs[i])
    i += 1
  }
  ret out
}''',
    "humble_replace": '''fn humble_replace(old:[]u8, new:[]u8, s:[]u8) -> []u8 {
  if len(old) == 0 { ret s }
  out := ""
  i := 0
  for i < len(s) {
    if i + len(old) <= len(s) && humble_starts(sub(s, i, len(s)), old) {
      out = humble_cat(out, new)
      i += len(old)
    } else {
      out = humble_cat(out, sub(s, i, i + 1))
      i += 1
    }
  }
  ret out
}''',
    "humble_text_number": '''fn humble_text_number(n:i64) -> []u8 {
  if n == 0 { ret "0" }
  neg := n < 0
  digits := alloc(u8, 20)
  pos := 20
  m := n
  for m != 0 {
    d := m % 10
    if d < 0 { d = 0 - d }
    pos -= 1
    digits[pos] = u8(48 + d)
    m = m / 10
  }
  if neg { pos -= 1; digits[pos] = '-' }
  ret sub(digits, pos, 20)
}''',
    "humble_text_truth": '''fn humble_text_truth(b:bool) -> []u8 {
  if b { ret "yes" }
  ret "no"
}''',
    "humble_say_truth": '''fn humble_say_truth(b:bool) !io {
  print(humble_text_truth(b))
  print("\\n")
}''',
    "humble_args": '''fn humble_args() -> [][]u8 !io {
  n := nargs()
  if n <= 1 { ret alloc([]u8, 0) }
  out := alloc([]u8, n - 1)
  i := 1
  for i < n {
    out[i - 1] = arg(i)
    i += 1
  }
  ret out
}''',
}
TEXT_HELPER_DEPS = {
    "humble_split": ["humble_starts"], "humble_join": ["humble_cat"],
    "humble_replace": ["humble_cat", "humble_starts"],
    "humble_say_truth": ["humble_text_truth"],
}

# tok2humble emits these humble_* helper tasks for Tok bitwise and
# wrapping i64 arithmetic (Humble arithmetic is checked and stops on
# overflow; Tok i64 wraps). humble2tok recognises calls to them and
# restores the Tok operator, dropping the helper definition, so the
# round trip Tok -> Humble -> Tok gives the operators back. The
# humble_ prefix is therefore reserved for generated helpers.
BIT_WRAP_TOK_OPS = {
    "humble_bit_and": "({0} & {1})",
    "humble_bit_or": "({0} | {1})",
    "humble_bit_xor": "({0} ^ {1})",
    "humble_bit_not": "(~{0})",
    "humble_bit_shl": "({0} << {1})",
    "humble_bit_shr": "({0} >> {1})",
    "humble_wrap_add": "({0} + {1})",
    "humble_wrap_sub": "({0} - {1})",
    "humble_wrap_mul": "({0} * {1})",
    "humble_wrap_neg": "(0 - {0})",
    "humble_wrap_i32": "i32({0})",
}


def wrap_i64(value):
    """A Tok integer literal/value as signed i64 (two's complement)."""
    return ((value + 2 ** 63) % 2 ** 64) - 2 ** 63


def humble_num_literal(value):
    """Humble source for a signed i64 value (literals are unsigned
    there, and 9223372036854775808 itself is too big to write)."""
    value = wrap_i64(value)
    if value >= 0:
        return str(value)
    if value == -(2 ** 63):
        return "(0 - 9223372036854775807 - 1)"
    return f"(0 - {-value})"


class HumbleToTok:
    def __init__(self, source, base_dir=None, source_path=None):
        segments = H.load_segments(source, base_dir, source_path)
        parser = H.Parser(segments)
        self.functions, self.order = parser.parse_program()
        self.records = parser.records      # name -> [(field, kind)]
        self.choices = parser.choices      # name -> [cases]
        self.param_kind = {}   # (fn, name) -> kind
        self.return_kind = {}  # fn -> kind or "void"
        self.var_kind = {}     # (fn, name) -> kind
        self.helpers = {}      # name -> tok code
        self.enums = {}        # enum name -> decl
        self.boxed = set()     # (fn, name) represented as []T
        self.io_fns = set()
        self.counter = 0
        for name in self.order:
            fn = self.functions[name]
            for pname, ptype in fn["params"]:
                if ptype:
                    self.param_kind[(name, pname)] = ptype
            self.return_kind[name] = "void" if name == "main" else None

    # -- inference ------------------------------------------------------
    def kind_of(self, fn, e, env):
        t = e[0]
        if t == "number":
            return "number"
        if t == "text":
            return "text"
        if t == "truth":
            return "truth"
        if t == "name":
            return env.get(e[2]) or self.param_kind.get((fn, e[2]))
        if t in ("lend", "give"):
            return env.get(e[2]) or self.param_kind.get((fn, e[2]))
        if t == "binary":
            lk = self.kind_of(fn, e[3], env)
            rk = self.kind_of(fn, e[4], env)
            if e[2] == "+" and (lk == "text" or rk == "text"):
                return "text"
            return "number"
        if t in ("compare", "and", "or", "not", "starts_with", "contains",
                 "is_empty", "is_some", "is_worked"):
            return "truth"
        if t == "negate":
            return "number"
        if t in ("length", "how_many"):
            return "number"
        if t == "call":
            if e[2] in BIT_WRAP_TOK_OPS or e[2] == "humble_byte_value":
                return "number"
            return self.return_kind.get(e[2])
        if t == "field":
            ok = self.kind_of(fn, e[3], env)
            if ok and H.is_record_type(ok):
                for f, k in self.records.get(ok[len("record "):], []):
                    if f == e[2]:
                        return k
            # unique field owner?
            owners = [r for r, fields in self.records.items()
                      if any(f == e[2] for f, _ in fields)]
            if len(owners) == 1:
                if e[3][0] == "name":
                    self.param_kind.setdefault((fn, e[3][2]),
                                               f"record {owners[0]}")
                for f, k in self.records[owners[0]]:
                    if f == e[2]:
                        return k
            return None
        if t == "list_literal":
            if e[3]:
                return f"list of {e[3]}"
            if e[2]:
                ek = self.kind_of(fn, e[2][0], env)
                return f"list of {ek}" if ek else None
            return None
        if t == "record_make":
            return f"record {e[2]}"
        if t == "choice_value":
            return f"choice {e[2]}"
        if t == "item":
            lk = self.kind_of(fn, e[3], env)
            return H.elem_type(lk) if lk and H.is_list_type(lk) else None
        if t == "first_last":
            lk = self.kind_of(fn, e[3], env)
            return H.elem_type(lk) if lk and H.is_list_type(lk) else None
        if t in ("letter", "slice", "case", "trim", "replace", "join",
                 "text_of"):
            return "text"
        if t == "split":
            return "list of text"
        if t == "arguments":
            return "list of text"
        if t == "read_file":
            return "outcome text"
        if t == "write_file":
            return "outcome truth"
        if t == "some":
            ik = self.kind_of(fn, e[2], env)
            return f"maybe {ik}" if ik else None
        if t == "worked":
            ik = self.kind_of(fn, e[2], env)
            return f"outcome {ik}" if ik else None
        if t in ("nothing_value", "failed"):
            return None
        return None

    def constrain(self, fn, e, env):
        """Record kind constraints from usage; recurse."""
        if not isinstance(e, tuple):
            return
        t = e[0]
        if t == "binary" and e[2] != "+":
            for side in (e[3], e[4]):
                if side[0] == "name":
                    self.param_kind.setdefault((fn, side[2]), "number")
        if t == "binary" and e[2] == "+":
            lk, rk = self.kind_of(fn, e[3], env), self.kind_of(fn, e[4], env)
            if lk == "text" and e[4][0] == "name":
                self.param_kind.setdefault((fn, e[4][2]), "text")
            if rk == "text" and e[3][0] == "name":
                self.param_kind.setdefault((fn, e[3][2]), "text")
        if t == "compare":
            lk, rk = self.kind_of(fn, e[3], env), self.kind_of(fn, e[4], env)
            for side, other in ((e[3], rk), (e[4], lk)):
                if side[0] == "name" and other:
                    self.param_kind.setdefault((fn, side[2]), other)
        if t in ("starts_with", "contains", "is_empty", "length", "trim",
                 "case", "letter", "slice", "split"):
            pass
        if t == "call":
            callee = self.functions.get(e[2])
            if callee:
                for (pname, _), arg in zip(callee["params"], e[3]):
                    ak = self.kind_of(fn, arg, env)
                    if ak:
                        self.param_kind.setdefault((e[2], pname), ak)
                    # changeable param: caller plain name gets boxed
                    if pname in callee["mutable_params"] and arg[0] == "name":
                        self.boxed.add((fn, arg[2]))
        for child in e[2:]:
            if isinstance(child, tuple):
                self.constrain(fn, child, env)
            elif isinstance(child, list):
                for c in child:
                    if isinstance(c, tuple):
                        self.constrain(fn, c, env)
                    elif isinstance(c, (list, tuple)):
                        for cc in c:
                            if isinstance(cc, tuple):
                                self.constrain(fn, cc, env)

    def infer(self):
        for _ in range(12):
            changed = False
            for name in self.order:
                fn = self.functions[name]
                env = {}
                for pname, _ in fn["params"]:
                    k = self.param_kind.get((name, pname))
                    if k:
                        env[pname] = k
                self.infer_block(name, fn["body"], env)
                for c in fn["contracts"]:
                    self.constrain(name, c["expr"], env)
            # defaults
            for name in self.order:
                for pname, _ in self.functions[name]["params"]:
                    if (name, pname) not in self.param_kind:
                        self.param_kind[(name, pname)] = "number"
                        changed = True
                if self.return_kind.get(name) is None:
                    self.return_kind[name] = "void"
                    changed = True
            if not changed:
                break

    def infer_block(self, fn, stmts, env):
        for st in stmts:
            k = st["kind"]
            if k == "let":
                self.constrain(fn, st["expr"], env)
                kind = st["note"] or self.kind_of(fn, st["expr"], env)
                if kind:
                    env[st["name"]] = kind
                    self.var_kind[(fn, st["name"])] = kind
            elif k in ("set", "say", "do_call"):
                self.constrain(fn, st["expr"], env)
            elif k == "set_field":
                self.constrain(fn, st["expr"], env)
            elif k == "give_back":
                if st["expr"] is not None:
                    self.constrain(fn, st["expr"], env)
                    rk = self.kind_of(fn, st["expr"], env)
                    cur = self.return_kind.get(fn)
                    if rk and cur in (None, "void"):
                        self.return_kind[fn] = rk
                    elif st["expr"][0] in ("nothing_value", "failed") and cur:
                        pass
                    elif st["expr"][0] == "some" and cur is None:
                        pass
            elif k == "if":
                self.constrain(fn, st["cond"], env)
                self.infer_block(fn, st["then"], dict(env))
                self.infer_block(fn, st["otherwise"], dict(env))
            elif k == "repeat_while":
                self.constrain(fn, st["cond"], env)
                self.infer_block(fn, st["body"], dict(env))
            elif k == "repeat_with":
                self.constrain(fn, st["start"], env)
                self.constrain(fn, st["end"], env)
                env2 = dict(env); env2[st["name"]] = "number"
                self.infer_block(fn, st["body"], env2)
            elif k == "repeat_times":
                self.constrain(fn, st["count"], env)
                env2 = dict(env)
                if st["name"]:
                    env2[st["name"]] = "number"
                self.infer_block(fn, st["body"], env2)
            elif k == "for_each":
                self.constrain(fn, st["expr"], env)
                lk = self.kind_of(fn, st["expr"], env)
                env2 = dict(env)
                if lk and H.is_list_type(lk):
                    env2[st["name"]] = H.elem_type(lk)
                self.infer_block(fn, st["body"], env2)
            elif k == "add":
                self.constrain(fn, st["expr"], env)
                ek = self.kind_of(fn, st["expr"], env)
                if ek and (fn, st["name"]) not in self.var_kind:
                    self.var_kind[(fn, st["name"])] = f"list of {ek}"
                    env[st["name"]] = f"list of {ek}"
            elif k == "when":
                self.constrain(fn, st["expr"], env)
                sk = self.kind_of(fn, st["expr"], env)
                for case in st["cases"]:
                    env2 = dict(env)
                    if case["binding"] and sk:
                        if case["case"] == "some" and H.is_maybe_type(sk):
                            env2[case["binding"]] = H.inner_type(sk)
                        elif case["case"] == "worked" and H.is_outcome_type(sk):
                            env2[case["binding"]] = H.inner_type(sk)
                        elif case["case"] == "failed":
                            env2[case["binding"]] = "text"
                    self.infer_block(fn, case["body"], env2)

    # -- helpers ---------------------------------------------------------
    def need_helper(self, name):
        if name in TEXT_HELPERS:
            for dep in TEXT_HELPER_DEPS.get(name, []):
                self.need_helper(dep)
            self.helpers[name] = TEXT_HELPERS[name]
            return name
        raise TranspileError(f"unknown helper {name}")

    def need_enum(self, kind):
        if H.is_maybe_type(kind):
            name = maybe_enum(kind)
            inner = tok_type(H.inner_type(kind))
            self.enums[name] = f"enum {name} {{ Some({inner}), Nothing }}"
            return name
        if H.is_outcome_type(kind):
            name = outcome_enum(kind)
            inner = tok_type(H.inner_type(kind))
            self.enums[name] = f"enum {name} {{ Worked({inner}), Failed([]u8) }}"
            return name
        raise TranspileError(f"no enum for kind {kind!r}")

    def list_helper(self, what, elem_kind):
        et = tok_type(elem_kind)
        name = f"humble_{what}_{san_kind(elem_kind)}"
        if name in self.helpers:
            return name
        if what == "push":
            code = f'''fn {name}(xs:[]{et}, v:{et}) -> []{et} {{
  out := alloc({et}, len(xs) + 1)
  i := 0
  for i < len(xs) {{ out[i] = xs[i]; i += 1 }}
  out[len(xs)] = v
  ret out
}}'''
        elif what == "contains":
            if H.is_record_type(elem_kind) or elem_kind.startswith("choice "):
                raise TranspileError(
                    f"'contains' on a list of {elem_kind} has no Tok "
                    "equivalent yet (aggregates have no equality in Tok).")
            code = f'''fn {name}(xs:[]{et}, v:{et}) -> bool {{
  for x in xs {{ if x == v {{ ret true }} }}
  ret false
}}'''
        else:
            raise TranspileError(what)
        self.helpers[name] = code
        return name

    def file_helpers(self):
        if "humble_read" not in self.helpers:
            self.need_enum("outcome text")
            self.helpers["humble_read"] = '''fn humble_read(path:[]u8) -> Outcome_Text !io {
  ret match tryreadfile(path) {
    Ok(d) => Outcome_Text.Worked(d),
    Err(e) => Outcome_Text.Failed("No such file or directory")
  }
}'''
        if "humble_write" not in self.helpers:
            self.need_enum("outcome truth")
            self.helpers["humble_write"] = '''fn humble_write(path:[]u8, data:[]u8) -> Outcome_Truth !io {
  ret match trywritefile(path, data) {
    Ok(b) => Outcome_Truth.Worked(b),
    Err(e) => Outcome_Truth.Failed("could not write the file")
  }
}'''

    # -- expression emission ---------------------------------------------
    def expr(self, fn, e, env, expect=None):
        t = e[0]
        if t == "number":
            return str(e[2])
        if t == "text":
            return '"' + esc(e[2]) + '"'
        if t == "truth":
            return "true" if e[2] else "false"
        if t == "name":
            if (fn, e[2]) in self.boxed or \
                    e[2] in self.functions[fn]["mutable_params"]:
                return f"{e[2]}[0]"
            return e[2]
        if t in ("lend", "give"):
            return self.expr(fn, ("name", e[1], e[2]), env)
        if t == "binary":
            lk = self.kind_of(fn, e[3], env)
            rk = self.kind_of(fn, e[4], env)
            if e[2] == "+" and (lk == "text" or rk == "text"):
                self.need_helper("humble_cat")
                return (f"humble_cat({self.expr(fn, e[3], env)}, "
                        f"{self.expr(fn, e[4], env)})")
            return (f"({self.expr(fn, e[3], env)} {e[2]} "
                    f"{self.expr(fn, e[4], env)})")
        if t == "compare":
            lk = self.kind_of(fn, e[3], env)
            if lk and lk.startswith("choice "):
                helper = self.choice_eq_helper(lk)
                eq = f"{helper}({self.expr(fn, e[3], env)}, {self.expr(fn, e[4], env)})"
                return eq if e[2] == "==" else f"(!{eq})" if e[2] == "!=" else \
                    (_ for _ in ()).throw(TranspileError(
                        "ordering comparison on a choice has no Tok equivalent."))
            if lk == "list of text" and e[2] in ("==", "!="):
                raise TranspileError(
                    "comparing two lists of text has no Tok equivalent yet "
                    "(Tok rejects equality on nested slices).")
            return (f"({self.expr(fn, e[3], env)} {e[2]} "
                    f"{self.expr(fn, e[4], env)})")
        if t in ("and", "or"):
            op = "&&" if t == "and" else "||"
            return f"({self.expr(fn, e[2], env)} {op} {self.expr(fn, e[3], env)})"
        if t == "not":
            return f"(!{self.expr(fn, e[2], env)})"
        if t == "negate":
            return f"(0 - {self.expr(fn, e[2], env)})"
        if t == "call":
            if e[2] in BIT_WRAP_TOK_OPS:
                # generated bitwise/wrapping helper: Tok has the
                # operator itself, and it wraps there natively
                template = BIT_WRAP_TOK_OPS[e[2]]
                arity = 2 if "{1}" in template else 1
                if len(e[3]) != arity:
                    raise TranspileError(
                        f"{e[2]} needs {arity} value(s) but got "
                        f"{len(e[3])}.")
                return template.format(
                    *[self.expr(fn, a, env) for a in e[3]])
            callee = self.functions.get(e[2])
            if callee is None:
                raise TranspileError(f"call to unknown task {e[2]!r}.")
            args = []
            for (pname, _), arg in zip(callee["params"], e[3]):
                pk = self.param_kind.get((e[2], pname))
                if pname in callee["mutable_params"]:
                    # boxed slice passes as-is
                    if arg[0] == "name":
                        args.append(arg[2])
                    else:
                        raise TranspileError(
                            f"changeable parameter {pname!r} of {e[2]!r} "
                            "needs a plain name to box for Tok.")
                else:
                    args.append(self.expr(fn, arg, env, pk))
            return f"{tok_fn_name(e[2])}({', '.join(args)})"
        if t == "field":
            return f"{self.expr(fn, e[3], env)}.{e[2]}"
        if t == "length":
            return f"len({self.expr(fn, e[2], env)})"
        if t == "how_many":
            return f"len({self.expr(fn, e[2], env)})"
        if t == "item":
            return (f"{self.expr(fn, e[3], env)}"
                    f"[({self.expr(fn, e[2], env)}) - 1]")
        if t == "first_last":
            lst = self.expr(fn, e[3], env)
            return f"{lst}[0]" if e[2] == "first" else f"{lst}[len({lst}) - 1]"
        if t == "letter":
            self.need_helper("humble_letter")
            s = self.expr(fn, e[3], env)
            idx = self.expr(fn, e[2], env) if e[2] else f"len({s})"
            return f"humble_letter({s}, {idx})"
        if t == "slice":
            s = self.expr(fn, e[4], env)
            return (f"sub({s}, ({self.expr(fn, e[2], env)}) - 1, "
                    f"{self.expr(fn, e[3], env)})")
        if t == "starts_with":
            self.need_helper("humble_starts")
            return f"humble_starts({self.expr(fn, e[2], env)}, {self.expr(fn, e[3], env)})"
        if t == "contains":
            lk = self.kind_of(fn, e[2], env)
            if lk is None and self.kind_of(fn, e[3], env) == "text":
                lk = "text"
            if lk == "text":
                self.need_helper("humble_contains_text")
                return (f"humble_contains_text({self.expr(fn, e[2], env)}, "
                        f"{self.expr(fn, e[3], env)})")
            if lk and H.is_list_type(lk):
                helper = self.list_helper("contains", H.elem_type(lk))
                return f"{helper}({self.expr(fn, e[2], env)}, {self.expr(fn, e[3], env)})"
            raise TranspileError("'contains' on that kind has no Tok mapping yet.")
        if t == "is_empty":
            op = "!=" if e[3] else "=="
            return f"(len({self.expr(fn, e[2], env)}) {op} 0)"
        if t == "is_some":
            sk = self.kind_of(fn, e[2], env)
            if not sk or not H.is_maybe_type(sk):
                raise TranspileError("'is some/nothing' needs a maybe value.")
            en = self.need_enum(sk)
            want = "true" if e[3] else "false"
            other = "false" if e[3] else "true"
            return (f"match {self.expr(fn, e[2], env)} "
                    f"{{ Some(_) => {want}, Nothing => {other} }}")
        if t == "is_worked":
            sk = self.kind_of(fn, e[2], env)
            if not sk or not H.is_outcome_type(sk):
                raise TranspileError("'worked/failed' test needs an outcome value.")
            self.need_enum(sk)
            want = "true" if e[3] else "false"
            other = "false" if e[3] else "true"
            return (f"match {self.expr(fn, e[2], env)} "
                    f"{{ Worked(_) => {want}, Failed(_) => {other} }}")
        if t == "choice_value":
            return f"{e[2]}.{cap(e[3])}"
        if t == "list_literal":
            if not e[2]:
                kind = expect or (f"list of {e[3]}" if e[3] else None)
                if not kind or not H.is_list_type(kind):
                    raise TranspileError(
                        "an empty list with no known element kind cannot "
                        "be typed for Tok; add a kind note.")
                return f"alloc({tok_type(H.elem_type(kind))}, 0)"
            ek = H.elem_type(expect) if expect and H.is_list_type(expect) else None
            items = ", ".join(self.expr(fn, i, env, ek) for i in e[2])
            return f"[{items}]"
        if t == "record_make":
            fields = dict(e[3])
            parts = []
            for fname, fkind in self.records[e[2]]:
                if fname not in fields:
                    raise TranspileError(f"record {e[2]} missing field {fname}.")
                parts.append(f"{fname}:{self.expr(fn, fields[fname], env, fkind)}")
            return f"{e[2]}{{{', '.join(parts)}}}"
        if t == "some":
            kind = expect
            if not kind or not H.is_maybe_type(kind):
                ik = self.kind_of(fn, e[2], env)
                kind = f"maybe {ik}" if ik else None
            if not kind:
                raise TranspileError("'some' with unknown kind cannot be typed for Tok.")
            en = self.need_enum(kind)
            return f"{en}.Some({self.expr(fn, e[2], env, H.inner_type(kind))})"
        if t == "nothing_value":
            if not expect or not H.is_maybe_type(expect):
                raise TranspileError(
                    "'nothing' with unknown kind cannot be typed for Tok; "
                    "add a kind note.")
            en = self.need_enum(expect)
            return f"{en}.Nothing"
        if t == "worked":
            kind = expect
            if not kind or not H.is_outcome_type(kind):
                ik = self.kind_of(fn, e[2], env)
                kind = f"outcome {ik}" if ik else None
            if not kind:
                raise TranspileError("'worked' with unknown kind cannot be typed for Tok.")
            en = self.need_enum(kind)
            return f"{en}.Worked({self.expr(fn, e[2], env, H.inner_type(kind))})"
        if t == "failed":
            if not expect or not H.is_outcome_type(expect):
                raise TranspileError(
                    "'failed' with unknown outcome kind cannot be typed "
                    "for Tok; the task needs a worked branch or kind note.")
            en = self.need_enum(expect)
            return f"{en}.Failed({self.expr(fn, e[2], env, 'text')})"
        if t == "text_of":
            ik = self.kind_of(fn, e[2], env)
            if ik == "text":
                return self.expr(fn, e[2], env)
            if ik == "truth":
                self.need_helper("humble_text_truth")
                return f"humble_text_truth({self.expr(fn, e[2], env)})"
            self.need_helper("humble_text_number")
            return f"humble_text_number({self.expr(fn, e[2], env)})"
        if t == "split":
            self.need_helper("humble_split")
            return f"humble_split({self.expr(fn, e[2], env)}, {self.expr(fn, e[3], env)})"
        if t == "join":
            self.need_helper("humble_join")
            return f"humble_join({self.expr(fn, e[2], env)}, {self.expr(fn, e[3], env)})"
        if t == "case":
            helper = "humble_upper" if e[2] else "humble_lower"
            self.need_helper(helper)
            return f"{helper}({self.expr(fn, e[3], env)})"
        if t == "trim":
            self.need_helper("humble_trim")
            return f"humble_trim({self.expr(fn, e[2], env)})"
        if t == "replace":
            self.need_helper("humble_replace")
            return (f"humble_replace({self.expr(fn, e[2], env)}, "
                    f"{self.expr(fn, e[3], env)}, {self.expr(fn, e[4], env)})")
        if t == "arguments":
            self.need_helper("humble_args")
            return "humble_args()"
        if t == "read_file":
            self.file_helpers()
            return f"humble_read({self.expr(fn, e[2], env)})"
        if t == "write_file":
            self.file_helpers()
            return (f"humble_write({self.expr(fn, e[3], env)}, "
                    f"{self.expr(fn, e[2], env)})")
        raise TranspileError(f"the Humble {t!r} form has no Tok mapping yet.")

    def choice_eq_helper(self, kind):
        cname = kind[len("choice "):]
        name = f"humble_eq_{cname}"
        if name not in self.helpers:
            arms = []
            for case in self.choices[cname]:
                inner = ", ".join(
                    f"{cap(c)} => {'true' if c == case else 'false'}"
                    for c in self.choices[cname])
                arms.append(f"    {cap(case)} => match b {{ {inner} }}")
            self.helpers[name] = (
                f"fn {name}(a:{cname}, b:{cname}) -> bool {{\n"
                f"  ret match a {{\n" + ",\n".join(arms) + "\n  }\n}")
        return name

    # -- contracts ---------------------------------------------------------
    def contract_shape_ok(self, fn):
        def kind_ok(k):
            if k in ("number", "list of number"):
                return True
            if k and H.is_record_type(k):
                return all(fk in ("number", "list of number")
                           for _, fk in self.records[k[len("record "):]])
            return False
        if not all(kind_ok(self.param_kind.get((fn, p)))
                   for p, _ in self.functions[fn]["params"]):
            return False
        rk = self.return_kind.get(fn)
        if rk not in ("number", "void") and not kind_ok(rk):
            return False
        for c in self.functions[fn]["contracts"]:
            if not self.contract_expr_ok(c["expr"]):
                return False
        return True

    def contract_expr_ok(self, e):
        t = e[0]
        if t in ("number", "name", "field"):
            return True
        if t in ("binary", "compare"):
            return self.contract_expr_ok(e[3]) and self.contract_expr_ok(e[4])
        if t in ("and", "or"):
            return self.contract_expr_ok(e[2]) and self.contract_expr_ok(e[3])
        if t in ("not", "negate", "length", "how_many"):
            return self.contract_expr_ok(e[2])
        return False

    # -- statements ---------------------------------------------------------
    def ownership_marker(self, e):
        found = []
        def walk(x):
            if isinstance(x, tuple):
                if x[0] in ("lend", "give"):
                    found.append(f"{x[0]} {x[2]}")
                for c in x[2:]:
                    walk(c)
            elif isinstance(x, list):
                for c in x:
                    walk(c)
        walk(e)
        return found

    def block(self, fn, stmts, env, indent):
        out = []
        pad = "  " * indent
        for st in stmts:
            out.extend(self.stmt(fn, st, env, indent))
        return out

    def stmt(self, fn, st, env, indent):
        pad = "  " * indent
        k = st["kind"]
        lines = []
        # ownership markers for any lend/give in this statement
        for key in ("expr", "cond"):
            if key in st and isinstance(st[key], tuple):
                marks = self.ownership_marker(st[key])
                if marks:
                    lines.append(f"{pad}// humble-ownership: {', '.join(marks)}")
        if k == "let":
            kind = st["note"] or self.kind_of(fn, st["expr"], env)
            env[st["name"]] = kind
            val = self.expr(fn, st["expr"], env, kind)
            if (fn, st["name"]) in self.boxed:
                lines.append(f"{pad}// humble-boxed: {st['name']}")
                lines.append(f"{pad}{st['name']} := [{val}]")
            else:
                lines.append(f"{pad}{st['name']} := {val}")
            return lines
        if k == "set":
            target = f"{st['name']}[0]" if (fn, st["name"]) in self.boxed or \
                st["name"] in self.functions[fn]["mutable_params"] else st["name"]
            kind = env.get(st["name"])
            lines.append(f"{pad}{target} = {self.expr(fn, st['expr'], env, kind)}")
            return lines
        if k == "set_field":
            owner = f"{st['name']}[0]" if (fn, st["name"]) in self.boxed or \
                st["name"] in self.functions[fn]["mutable_params"] else st["name"]
            lines.append(f"{pad}{owner}.{st['field']} = {self.expr(fn, st['expr'], env)}")
            return lines
        if k == "say":
            kind = self.kind_of(fn, st["expr"], env)
            val = self.expr(fn, st["expr"], env)
            if kind == "truth":
                self.need_helper("humble_say_truth")
                lines.append(f"{pad}humble_say_truth({val})")
            elif kind and kind.startswith("choice "):
                helper = self.say_choice_helper(kind)
                lines.append(f"{pad}{helper}({val})")
            elif kind in ("text", "number"):
                lines.append(f"{pad}print({val})")
                lines.append(f'{pad}print("\\n")')
            else:
                raise TranspileError(
                    f"'say' of a {kind or 'unknown'} value has no Tok "
                    "mapping (Tok print takes number/text/truth).")
            return lines
        if k == "give_back":
            rk = self.return_kind.get(fn)
            if st["expr"] is None:
                lines.append(f"{pad}ret")
            elif self.promises_runtime.get(fn):
                self.counter += 1
                tmp = f"humble_ret{self.counter}"
                lines.append(f"{pad}{tmp} := {self.expr(fn, st['expr'], env, rk)}")
                for p in self.promises_runtime[fn]:
                    cond = self.contract_expr(fn, p, env, result=tmp)
                    lines.append(f"{pad}if !({cond}) {{ print(\"contract broken: promises {esc(hum_expr(p))}\\n\"); exit(1) }}")
                lines.append(f"{pad}ret {tmp}")
            else:
                lines.append(f"{pad}ret {self.expr(fn, st['expr'], env, rk)}")
            return lines
        if k == "do_call":
            lines.append(f"{pad}{self.expr(fn, st['expr'], env)}")
            return lines
        if k == "if":
            lines.append(f"{pad}if {self.expr(fn, st['cond'], env)} {{")
            lines.extend(self.block(fn, st["then"], dict(env), indent + 1))
            if st["otherwise"]:
                lines.append(f"{pad}}} else {{")
                lines.extend(self.block(fn, st["otherwise"], dict(env), indent + 1))
            lines.append(f"{pad}}}")
            return lines
        if k == "repeat_while":
            lines.append(f"{pad}for {self.expr(fn, st['cond'], env)} {{")
            lines.extend(self.block(fn, st["body"], dict(env), indent + 1))
            lines.append(f"{pad}}}")
            return lines
        if k == "repeat_with":
            env2 = dict(env); env2[st["name"]] = "number"
            lines.append(f"{pad}for {st['name']} in {self.expr(fn, st['start'], env)}..({self.expr(fn, st['end'], env)}) + 1 {{")
            lines.extend(self.block(fn, st["body"], env2, indent + 1))
            lines.append(f"{pad}}}")
            return lines
        if k == "repeat_times":
            var = st["name"] or "humble_i"
            env2 = dict(env); env2[var] = "number"
            lines.append(f"{pad}for {var} in 0..{self.expr(fn, st['count'], env)} {{")
            lines.extend(self.block(fn, st["body"], env2, indent + 1))
            lines.append(f"{pad}}}")
            return lines
        if k == "for_each":
            lk = self.kind_of(fn, st["expr"], env)
            env2 = dict(env)
            if lk and H.is_list_type(lk):
                env2[st["name"]] = H.elem_type(lk)
            lines.append(f"{pad}for {st['name']} in {self.expr(fn, st['expr'], env)} {{")
            lines.extend(self.block(fn, st["body"], env2, indent + 1))
            lines.append(f"{pad}}}")
            return lines
        if k == "add":
            lk = env.get(st["name"]) or self.var_kind.get((fn, st["name"]))
            if not lk or not H.is_list_type(lk):
                raise TranspileError(f"'add to {st['name']}' needs a known list kind.")
            helper = self.list_helper("push", H.elem_type(lk))
            target = f"{st['name']}[0]" if (fn, st["name"]) in self.boxed or \
                st["name"] in self.functions[fn]["mutable_params"] else st["name"]
            lines.append(f"{pad}{target} = {helper}({target}, {self.expr(fn, st['expr'], env, H.elem_type(lk))})")
            return lines
        if k == "when":
            sk = self.kind_of(fn, st["expr"], env)
            lines.append(f"{pad}match {self.expr(fn, st['expr'], env, sk)} {{")
            for case in st["cases"]:
                env2 = dict(env)
                if case["case"] in ("some", "worked"):
                    variant = cap(case["case"])
                    bind = case["binding"] or "_"
                    if sk:
                        env2[bind] = H.inner_type(sk)
                    head = f"{variant}({bind})"
                elif case["case"] == "nothing":
                    head = "Nothing"
                elif case["case"] == "failed":
                    bind = case["binding"] or "_"
                    env2[bind] = "text"
                    head = f"Failed({bind})"
                else:
                    head = cap(case["case"])
                lines.append(f"{pad}  {head} => {{")
                lines.extend(self.block(fn, case["body"], env2, indent + 2))
                lines.append(f"{pad}  }}")
            lines.append(f"{pad}}}")
            return lines
        raise TranspileError(f"the Humble {k!r} statement has no Tok mapping yet.")

    def say_choice_helper(self, kind):
        cname = kind[len("choice "):]
        name = f"humble_say_{cname}"
        if name not in self.helpers:
            arms = ",\n".join(
                f'    {cap(c)} => print("{c}\\n")' for c in self.choices[cname])
            self.helpers[name] = (
                f"fn {name}(v:{cname}) !io {{\n  match v {{\n{arms}\n  }}\n}}")
        return name

    def contract_expr(self, fn, e, env, result=None):
        env = dict(env)
        env["result"] = self.return_kind.get(fn)
        # like expr, but `the result` names the return value
        if e[0] == "name" and e[2] == "result":
            return result or "ret"
        # rebuild with result substituted
        def sub(x):
            if isinstance(x, tuple):
                if x[0] == "name" and x[2] == "result":
                    return ("name", x[1], result or "ret")
                return tuple(sub(c) if isinstance(c, (tuple, list)) else c
                             for c in x)
            if isinstance(x, list):
                return [sub(c) for c in x]
            return x
        return self.expr(fn, sub(e), env)

    def compute_io(self):
        # fn is !io if it says, reads/writes files, uses arguments,
        # has runtime contract checks, or calls an !io fn.
        changed = True
        while changed:
            changed = False
            for name in self.order:
                if name in self.io_fns:
                    continue
                fn = self.functions[name]
                if self.fn_needs_io(name, fn["body"]):
                    self.io_fns.add(name)
                    changed = True

    def fn_needs_io(self, fn, stmts):
        for st in stmts:
            if st["kind"] == "say":
                return True
            for key in ("expr", "cond", "start", "end", "count"):
                e = st.get(key)
                if isinstance(e, tuple) and self.expr_needs_io(e):
                    return True
            for key in ("then", "otherwise", "body"):
                if key in st and self.fn_needs_io(fn, st[key]):
                    return True
            if st["kind"] == "when":
                for case in st["cases"]:
                    if self.fn_needs_io(fn, case["body"]):
                        return True
        if self.needs_runtime.get(fn) or self.promises_runtime.get(fn):
            return True
        return False

    def expr_needs_io(self, e):
        if not isinstance(e, tuple):
            return False
        if e[0] in ("read_file", "write_file", "arguments"):
            return True
        if e[0] == "call" and e[2] in self.io_fns:
            return True
        return any(self.expr_needs_io(c) for c in e[2:]
                   if isinstance(c, tuple)) or \
            any(self.expr_needs_io(c) for c in e[2:] if isinstance(c, list)
                for c in c if isinstance(c, tuple))

    def run(self):
        self.infer()
        # contract placement
        self.needs_runtime = {}
        self.promises_runtime = {}
        self.promise_clause = {}
        self.ensures_clause = {}
        for name in self.order:
            fn = self.functions[name]
            needs = [c["expr"] for c in fn["contracts"] if c["kind"] == "needs"]
            promises = [c["expr"] for c in fn["contracts"]
                        if c["kind"] == "promises"]
            if not needs and not promises:
                continue
            env = {p: self.param_kind.get((name, p)) for p, _ in fn["params"]}
            if self.contract_shape_ok(name) and name != "main":
                if needs:
                    self.promise_clause[name] = " && ".join(
                        f"({self.contract_expr(name, e, env)})" for e in needs)
                if promises:
                    self.ensures_clause[name] = " && ".join(
                        f"({self.contract_expr(name, e, env, result='ret')})"
                        for e in promises)
                elif needs:
                    # Tok requires ensures alongside promise
                    self.ensures_clause[name] = "ret == ret"
            else:
                if needs:
                    self.needs_runtime[name] = needs
                if promises:
                    self.promises_runtime[name] = promises
        self.compute_io()
        # a promise fn must be pure in Tok; if it does io, demote to runtime
        for name in list(self.promise_clause) + list(self.ensures_clause):
            if name in self.io_fns:
                fn = self.functions[name]
                self.needs_runtime[name] = [c["expr"] for c in fn["contracts"]
                                            if c["kind"] == "needs"]
                self.promises_runtime[name] = [c["expr"] for c in fn["contracts"]
                                               if c["kind"] == "promises"]
                self.promise_clause.pop(name, None)
                self.ensures_clause.pop(name, None)
        self.compute_io()

        out = ["// Transpiled from Humble by humble2tok.",
               "// Humble counts list items and letters from 1; Tok from 0.",
               ""]
        for rname, fields in self.records.items():
            decl = ", ".join(f"{f}:{tok_type(k)}" for f, k in fields)
            out.append(f"struct {rname} {{ {decl} }}")
        for cname, cases in self.choices.items():
            decl = ", ".join(cap(c) for c in cases)
            out.append(f"enum {cname} {{ {decl} }}")
        if self.records or self.choices:
            out.append("")
        body_out = []
        for name in self.order:
            if name in BIT_WRAP_TOK_OPS:
                continue  # calls became Tok operators; no fn needed
            body_out.extend(self.emit_fn(name))
            body_out.append("")
        # enums/helpers discovered during emission go before functions
        header = []
        for ename in sorted(self.enums):
            header.append(self.enums[ename])
        if header:
            header.append("")
        helpers = []
        for hname in sorted(self.helpers):
            helpers.append(self.helpers[hname])
            helpers.append("")
        return "\n".join(out + header + helpers + body_out).rstrip() + "\n"

    def emit_fn(self, name):
        fn = self.functions[name]
        env = {}
        params = []
        for pname, _ in fn["params"]:
            kind = self.param_kind.get((name, pname), "number")
            env[pname] = kind
            if pname in fn["mutable_params"]:
                params.append(f"{pname}:[]{tok_type(kind)}")
            else:
                params.append(f"{pname}:{tok_type(kind)}")
        rk = self.return_kind.get(name, "void")
        sig = f"fn {tok_fn_name(name)}({', '.join(params)})"
        if rk != "void":
            sig += f" -> {tok_type(rk)}"
        if name in self.io_fns or name == "main":
            sig += " !io"
        lines = []
        for c in fn["contracts"]:
            lines.append(f"// humble-{c['kind']}: {hum_expr(c['expr'])}")
        for pname in fn["mutable_params"]:
            lines.append(f"// humble-changeable: {pname}")
        lines.append(sig)
        if name in self.promise_clause:
            lines.append(f"  promise {self.promise_clause[name]}")
        if name in self.ensures_clause:
            lines.append(f"  ensures {self.ensures_clause[name]}")
        lines.append("{")
        for e in self.needs_runtime.get(name, []):
            cond = self.contract_expr(name, e, env)
            lines.append(f"  if !({cond}) {{ print(\"contract broken: needs {esc(hum_expr(e))}\\n\"); exit(1) }}")
        lines.extend(self.block(name, fn["body"], env, 1))
        if rk != "void":
            lines.append(f"  ret {self.tok_default(rk)} // unreachable if every path returns")
        lines.append("}")
        return lines

    def tok_default(self, kind):
        if kind == "number":
            return "0"
        if kind == "text":
            return '""'
        if kind == "truth":
            return "false"
        if H.is_list_type(kind):
            return f"alloc({tok_type(H.elem_type(kind))}, 0)"
        if H.is_maybe_type(kind):
            return f"{self.need_enum(kind)}.Nothing"
        if H.is_outcome_type(kind):
            return f'{self.need_enum(kind)}.Failed("")'
        if H.is_record_type(kind):
            rname = kind[len("record "):]
            fields = ", ".join(f"{f}:{self.tok_default(k)}"
                               for f, k in self.records[rname])
            return f"{rname}{{{fields}}}"
        if kind.startswith("choice "):
            cname = kind[len("choice "):]
            return f"{cname}.{cap(self.choices[cname][0])}"
        return "0"


TOK_ASM_KEYWORDS = {"double", "single", "byte", "word", "dword", "qword",
                    "ptr", "offset", "segment", "proc", "endp", "assume"}


def tok_fn_name(name):
    return name + "_value" if name in TOK_ASM_KEYWORDS else name


def humble2tok(source, base_dir=None, source_path=None):
    return HumbleToTok(source, base_dir, source_path).run()


# ---------------------------------------------------------------------------
# Tok -> Humble
# ---------------------------------------------------------------------------

TOK_KEYWORDS = {"fn", "ret", "if", "else", "for", "in", "break", "continue",
                "true", "false", "extern", "export", "struct", "enum",
                "match", "promise", "ensures", "invariant", "decreases",
                "use"}
HUMBLE_RESERVED = H.RESERVED


def tok_tokenise(src):
    toks = []
    i, line = 0, 1
    markers = []  # (line, text) humble-* comments
    while i < len(src):
        c = src[i]
        if c == "\n":
            line += 1; i += 1; continue
        if c in " \t\r":
            i += 1; continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            text = src[i + 2:j if j >= 0 else len(src)].strip()
            if text.startswith("humble-"):
                markers.append((line, text))
            i = j if j >= 0 else len(src)
            continue
        if c == '"':
            j = i + 1
            while j < len(src) and src[j] != '"':
                if src[j] == "\\":
                    j += 1
                j += 1
            raw = src[i + 1:j]
            val = raw.encode().decode("unicode_escape")
            toks.append(("str", val, line)); i = j + 1; continue
        if c == "'":
            j = src.find("'", i + 1)
            raw = src[i + 1:j]
            val = raw.encode().decode("unicode_escape")
            toks.append(("char", val, line)); i = j + 1; continue
        if c.isdigit() or (c == "." and i + 1 < len(src)
                           and src[i + 1].isdigit()):
            # 1.5 / 1. / .5 / 1e5 / 1.5e-3 are floats; the (?!\.)
            # keeps 1..10 a range of whole numbers, not 1. then .10
            m = re.match(r"0x[0-9a-fA-F_]+|(?:\d[\d_]*)?\.\d[\d_]*"
                         r"(?:[eE][+-]?\d[\d_]*)?"
                         r"|\d[\d_]*(?:\.(?!\.))?(?:[eE][+-]?\d[\d_]*)?",
                         src[i:])
            text = m.group(0)
            if not text.lower().startswith("0x") and (
                    "." in text or "e" in text.lower()):
                toks.append(("float", text, line))
            else:
                toks.append(("num", int(text.replace("_", ""), 0), line))
            i += len(text); continue
        if c.isalpha() or c == "_":
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", src[i:])
            toks.append(("name", m.group(0), line)); i += len(m.group(0)); continue
        # three-character symbols first, or <<= would split as << then =
        if src[i:i + 3] in ("<<=", ">>="):
            toks.append(("sym", src[i:i + 3], line)); i += 3; continue
        two = src[i:i + 2]
        if two in ("==", "!=", "<=", ">=", "&&", "||", ":=", "+=", "-=",
                   "*=", "/=", "%=", "->", "=>", "..", "<<", ">>",
                   "&=", "|=", "^="):
            toks.append(("sym", two, line)); i += 2; continue
        toks.append(("sym", c, line)); i += 1
    toks.append(("eof", None, line))
    return toks, markers


class TokParser:
    def __init__(self, src):
        self.toks, self.markers = tok_tokenise(src)
        self.pos = 0

    def peek(self, ahead=0):
        i = min(self.pos + ahead, len(self.toks) - 1)
        return self.toks[i]

    def take(self):
        t = self.toks[self.pos]; self.pos += 1; return t

    def at(self, val):
        kind, value, _ = self.peek()
        return kind in ("sym", "name") and value == val

    def expect(self, val):
        t = self.take()
        if t[1] != val:
            raise TranspileError(
                f"Tok line {t[2]}: expected {val!r}, found {t[1]!r}.")
        return t

    def name(self):
        t = self.take()
        if t[0] != "name":
            raise TranspileError(f"Tok line {t[2]}: expected a name, found {t[1]!r}.")
        return t[1]

    def parse_program(self):
        decls = []
        while self.peek()[0] != "eof":
            if self.at(";"):
                self.take(); continue
            decls.append(self.parse_decl())
        return decls

    def parse_decl(self):
        line = self.peek()[2]
        if self.at("use"):
            self.take()
            t = self.take()
            if t[0] != "str":
                raise TranspileError("Tok 'use' needs a file name in quotes.")
            return ("use", line, t[1])
        if self.at("struct"):
            self.take(); name = self.name(); self.expect("{")
            fields, invariant = [], None
            while not self.at("}"):
                if self.at("invariant"):
                    self.take(); invariant = self.parse_expr()
                else:
                    fname = self.name(); self.expect(":")
                    fields.append((fname, self.parse_type()))
                if self.at(","):
                    self.take()
            self.expect("}")
            return ("struct", line, name, fields, invariant)
        if self.at("enum"):
            self.take(); name = self.name(); self.expect("{")
            variants = []
            while not self.at("}"):
                vname = self.name()
                payload = None
                if self.at("("):
                    self.take(); payload = self.parse_type(); self.expect(")")
                variants.append((vname, payload))
                if self.at(","):
                    self.take()
            self.expect("}")
            return ("enum", line, name, variants)
        if self.at("extern") or self.at("export"):
            kw = self.take()[1]
            raise TranspileError(
                f"Tok '{kw} fn' (C interop) has no Humble equivalent yet.")
        if self.at("fn"):
            self.take(); name = self.name(); self.expect("(")
            params = []
            while not self.at(")"):
                pname = self.name(); self.expect(":")
                params.append((pname, self.parse_type()))
                if self.at(","):
                    self.take()
            self.expect(")")
            ret = None
            if self.at("->"):
                self.take(); ret = self.parse_type()
            io = False
            if self.at("!"):
                self.take()
                eff = self.name()
                if eff != "io":
                    raise TranspileError(f"Tok effect !{eff} has no Humble equivalent.")
                io = True
            promise = ensures = decreases = None
            while self.peek()[0] == "name" and self.peek()[1] in ("promise", "ensures", "decreases"):
                kw = self.take()[1]
                e = self.parse_expr()
                if kw == "promise":
                    promise = e
                elif kw == "ensures":
                    ensures = e
                else:
                    decreases = e
            body = self.parse_block()
            return ("fn", line, name, params, ret, io, promise, ensures,
                    decreases, body)
        # global
        name = self.name()
        self.expect(":=")
        return ("global", line, name, self.parse_expr())

    def parse_type(self):
        if self.at("["):
            self.take(); self.expect("]")
            return ("slice", self.parse_type())
        if self.at("!"):
            self.take()
            return ("err", self.parse_type())
        if self.at("fn"):
            # fn(i64, []u8) -> i64 [!io] : a closure / fn-value type
            self.take(); self.expect("(")
            params = []
            while not self.at(")"):
                params.append(self.parse_type())
                if self.at(","):
                    self.take()
            self.expect(")")
            ret = None
            if self.at("->"):
                self.take(); ret = self.parse_type()
            io = False
            if self.at("!"):
                self.take()
                eff = self.name()
                if eff != "io":
                    raise TranspileError(
                        f"Tok effect !{eff} has no Humble equivalent.")
                io = True
            return ("fntype", params, ret, io)
        if self.at("ptr"):
            raise TranspileError("Tok 'ptr' raw pointers have no Humble equivalent.")
        return ("named", self.name())

    def parse_loop_invariant(self):
        if self.at("invariant"):
            self.take()
            return self.parse_expr()
        return None

    def parse_block(self):
        self.expect("{")
        stmts = []
        while not self.at("}"):
            if self.at(";"):
                self.take(); continue
            stmts.append(self.parse_stmt())
        self.expect("}")
        return stmts

    def parse_stmt(self):
        line = self.peek()[2]
        if self.at("if"):
            self.take(); cond = self.parse_expr()
            then = self.parse_block()
            otherwise = []
            if self.at("else"):
                self.take()
                if self.at("if"):
                    otherwise = [self.parse_stmt()]
                else:
                    otherwise = self.parse_block()
            return ("if", line, cond, then, otherwise)
        if self.at("for"):
            self.take()
            # for x in ... | for cond { }
            save = self.pos
            if self.peek()[0] == "name" and self.peek(1)[1] == "in":
                var = self.take()[1]; self.take()
                # range lo..hi or slice expr; parse expr then check ..
                first = self.parse_expr()
                if self.at(".."):
                    self.take(); hi = self.parse_expr()
                    invariant = self.parse_loop_invariant()
                    body = self.parse_block()
                    return ("for_range", line, var, first, hi, body, invariant)
                invariant = self.parse_loop_invariant()
                body = self.parse_block()
                return ("for_each", line, var, first, body, invariant)
            cond = self.parse_expr()
            invariant = self.parse_loop_invariant()
            body = self.parse_block()
            return ("for_cond", line, cond, body, invariant)
        if self.at("ret"):
            self.take()
            if self.at("}") or self.at(";"):
                return ("ret", line, None)
            return ("ret", line, self.parse_expr())
        if self.at("break") or self.at("continue"):
            kw = self.take()[1]
            return (kw, line)
        if self.at("match"):
            e = self.parse_expr()
            return ("expr_stmt", line, e)
        # declaration / assignment / expression statement
        save = self.pos
        e = self.parse_expr()
        if self.at(":="):
            self.take()
            if e[0] != "name":
                raise TranspileError("Tok ':=' needs a plain name on the left.")
            return ("decl", line, e[2], self.parse_expr())
        if self.peek()[0] == "sym" and self.peek()[1] in ("=", "+=", "-=", "*=", "/=", "%=",
                              "&=", "|=", "^=", "<<=", ">>="):
            op = self.take()[1]
            return ("assign", line, e, op, self.parse_expr())
        return ("expr_stmt", line, e)

    # expressions, Tok precedence
    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.at("||"):
            self.take(); left = ("bin", left[1], "||", left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_cmp()
        while self.at("&&"):
            self.take(); left = ("bin", left[1], "&&", left, self.parse_cmp())
        return left

    def parse_cmp(self):
        left = self.parse_bitor()
        while self.peek()[0] == "sym" and self.peek()[1] in ("==", "!=", "<", "<=", ">", ">="):
            op = self.take()[1]
            left = ("bin", left[1], op, left, self.parse_bitor())
        return left

    def _binlevel(self, ops, sub):
        left = sub()
        while self.peek()[0] == "sym" and self.peek()[1] in ops:
            op = self.take()[1]
            left = ("bin", left[1], op, left, sub())
        return left

    def parse_bitor(self):
        return self._binlevel(("|",), self.parse_bitxor)

    def parse_bitxor(self):
        return self._binlevel(("^",), self.parse_bitand)

    def parse_bitand(self):
        return self._binlevel(("&",), self.parse_shift)

    def parse_shift(self):
        return self._binlevel(("<<", ">>"), self.parse_add)

    def parse_add(self):
        return self._binlevel(("+", "-"), self.parse_mul)

    def parse_mul(self):
        return self._binlevel(("*", "/", "%"), self.parse_unary)

    def parse_unary(self):
        line = self.peek()[2]
        if self.peek()[0] == "sym" and self.peek()[1] in ("-", "!", "~"):
            op = self.take()[1]
            return ("unary", line, op, self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self):
        e = self.parse_atom()
        while True:
            line = self.peek()[2]
            if self.at("["):
                self.take(); idx = self.parse_expr(); self.expect("]")
                e = ("index", line, e, idx)
            elif self.at("."):
                self.take(); field = self.name()
                if self.at("("):
                    self.take()
                    args = self.parse_args(e[2] if e[0]=='name' else None)
                    e = ("variant", line, e, field, args)
                else:
                    e = ("field", line, e, field)
            elif self.at("("):
                self.take()
                args = self.parse_args(e[2] if e[0]=='name' else None)
                e = ("call", line, e, args)
            elif self.at("?"):
                self.take()
                e = ("propagate", line, e)
            else:
                return e

    def parse_args(self, callee=None):
        args = []
        while not self.at(")"):
            # alloc(T, n): type as first arg only; later args are values
            # even when they are plain names (alloc(u8, len(s)) etc).
            if callee == "alloc" and not args and \
                    (self.peek()[0] == "name" or self.at("[")):
                save = self.pos
                try:
                    t = self.parse_type()
                    args.append(("type_arg", self.peek()[2], t))
                except TranspileError:
                    self.pos = save
                    args.append(self.parse_expr())
            else:
                args.append(self.parse_expr())
            if self.at(","):
                self.take()
        self.expect(")")
        return args

    def parse_atom(self):
        kind, val, line = self.take()
        if kind == "num":
            return ("num", line, val)
        if kind == "float":
            return ("float", line, val)
        if kind == "str":
            return ("str", line, val)
        if kind == "char":
            return ("char", line, val)
        if val == "(":
            e = self.parse_expr(); self.expect(")")
            return e
        if val == "[":
            items = []
            while not self.at("]"):
                items.append(self.parse_expr())
                if self.at(","):
                    self.take()
            self.expect("]")
            return ("array", line, items)
        if val == "match":
            subject = self.parse_expr()
            self.expect("{")
            arms = []
            while not self.at("}"):
                pat = self.parse_pattern()
                self.expect("=>")
                if self.at("{"):
                    body = self.parse_block()
                    arms.append((pat, ("block", body)))
                else:
                    arms.append((pat, ("expr", self.parse_expr())))
                if self.at(","):
                    self.take()
            self.expect("}")
            return ("match", line, subject, arms)
        if val == "fn":
            # closure literal: fn(x) { } / fn(x:i64) -> i64 { } / fn(n:i64) !io { }
            self.expect("(")
            params = []
            while not self.at(")"):
                pname = self.name()
                ptype = None
                if self.at(":"):
                    self.take(); ptype = self.parse_type()
                params.append((pname, ptype))
                if self.at(","):
                    self.take()
            self.expect(")")
            ret = None
            if self.at("->"):
                self.take(); ret = self.parse_type()
            io = False
            if self.at("!"):
                self.take()
                eff = self.name()
                if eff != "io":
                    raise TranspileError(
                        f"Tok effect !{eff} has no Humble equivalent.")
                io = True
            body = self.parse_block()
            return ("closure", line, params, ret, io, body, None)
        if kind == "name":
            if val == "true":
                return ("bool", line, True)
            if val == "false":
                return ("bool", line, False)
            if self.at("{") and val[:1].isupper():
                # struct literal Name{field:expr, ...}
                self.take()
                fields = []
                while not self.at("}"):
                    fname = self.name(); self.expect(":")
                    fields.append((fname, self.parse_expr()))
                    if self.at(","):
                        self.take()
                self.expect("}")
                return ("struct_lit", line, val, fields)
            return ("name", line, val)
        raise TranspileError(f"Tok line {line}: I do not understand {val!r} here.")

    def parse_pattern(self):
        kind, val, line = self.take()
        if val == "_":
            return ("wild", line)
        if kind != "name":
            raise TranspileError(f"Tok line {line}: bad match pattern {val!r}.")
        # Enum.Variant(binding) or Variant(binding) or Variant
        if self.at("."):
            self.take(); variant = self.name()
            binding = None
            if self.at("("):
                self.take(); binding = self.name(); self.expect(")")
            return ("variant_pat", line, val, variant, binding)
        binding = None
        if self.at("("):
            self.take(); binding = self.name(); self.expect(")")
        return ("variant_pat", line, None, val, binding)


# Generated Humble helpers for Tok bitwise operators and wrapping
# i64 arithmetic. Humble + - * are checked (overflow stops the
# program), so every helper works on unsigned 32-bit halves (or
# 16-bit limbs for multiply) and only ever does arithmetic that
# provably fits in signed i64. Split: lo/hi are the two's-complement
# halves as unsigned values 0..4294967295; join puts them back.
# Shifts mask the count with & 63 (count % 64 adjusted positive)
# and >> is arithmetic (the sign bit is replicated). ~x is -1 - x,
# exact even for the smallest i64. Only helpers actually used are
# emitted (see TokToHumble.bit_helper).
BIT_HELPER_TASKS = {
    "humble_bit_lo": """to humble_bit_lo a value:
    changeable low be value % 4294967296
    if low is less than 0:
        set low to low + 4294967296
    done
    give back low
done""",
    "humble_bit_hi": """to humble_bit_hi a value:
    changeable high be (value - humble_bit_lo(value)) / 4294967296
    if high is less than 0:
        set high to high + 4294967296
    done
    give back high
done""",
    "humble_bit_join": """to humble_bit_join a high and a low:
    if high is less than 2147483648:
        give back high * 4294967296 + low
    done
    give back (high - 4294967296) * 4294967296 + low
done""",
    # mode 0 = and, 1 = or, 2 = xor, on unsigned 32-bit halves
    "humble_bit_op32": """to humble_bit_op32 a left and a right and a mode:
    changeable total be 0
    changeable place be 1
    changeable left_bits be left
    changeable right_bits be right
    repeat 32 times:
        let left_bit be left_bits % 2
        let right_bit be right_bits % 2
        changeable keep be no
        if mode is 0:
            if left_bit is 1 and right_bit is 1:
                set keep to yes
            done
        otherwise if mode is 1:
            if left_bit is 1 or right_bit is 1:
                set keep to yes
            done
        otherwise:
            if left_bit is not right_bit:
                set keep to yes
            done
        done
        if keep:
            set total to total + place
        done
        set left_bits to left_bits / 2
        set right_bits to right_bits / 2
        set place to place * 2
    done
    give back total
done""",
    "humble_bit_and": """to humble_bit_and a left and a right:
    give back humble_bit_join(humble_bit_op32(humble_bit_hi(left), humble_bit_hi(right), 0), humble_bit_op32(humble_bit_lo(left), humble_bit_lo(right), 0))
done""",
    "humble_bit_or": """to humble_bit_or a left and a right:
    give back humble_bit_join(humble_bit_op32(humble_bit_hi(left), humble_bit_hi(right), 1), humble_bit_op32(humble_bit_lo(left), humble_bit_lo(right), 1))
done""",
    "humble_bit_xor": """to humble_bit_xor a left and a right:
    give back humble_bit_join(humble_bit_op32(humble_bit_hi(left), humble_bit_hi(right), 2), humble_bit_op32(humble_bit_lo(left), humble_bit_lo(right), 2))
done""",
    "humble_bit_not": """to humble_bit_not a value:
    give back 0 - 1 - value
done""",
    "humble_bit_shl": """to humble_bit_shl a value and a count:
    changeable steps be count % 64
    if steps is less than 0:
        set steps to steps + 64
    done
    changeable low be humble_bit_lo(value)
    changeable high be humble_bit_hi(value)
    repeat steps times:
        changeable carry be low / 2147483648
        set low to (low * 2) % 4294967296
        set high to (high * 2 + carry) % 4294967296
    done
    give back humble_bit_join(high, low)
done""",
    "humble_bit_shr": """to humble_bit_shr a value and a count:
    changeable steps be count % 64
    if steps is less than 0:
        set steps to steps + 64
    done
    changeable low be humble_bit_lo(value)
    changeable high be humble_bit_hi(value)
    repeat steps times:
        changeable sign be high / 2147483648
        changeable carry be high % 2
        set low to low / 2 + carry * 2147483648
        set high to high / 2 + sign * 2147483648
    done
    give back humble_bit_join(high, low)
done""",
    "humble_wrap_add": """to humble_wrap_add a left and a right:
    changeable low be humble_bit_lo(left) + humble_bit_lo(right)
    changeable carry be low / 4294967296
    changeable high be humble_bit_hi(left) + humble_bit_hi(right) + carry
    give back humble_bit_join(high % 4294967296, low % 4294967296)
done""",
    "humble_wrap_sub": """to humble_wrap_sub a left and a right:
    changeable low be humble_bit_lo(left) - humble_bit_lo(right)
    changeable borrow be 0
    if low is less than 0:
        set low to low + 4294967296
        set borrow to 1
    done
    changeable high be humble_bit_hi(left) - humble_bit_hi(right) - borrow
    if high is less than 0:
        set high to high + 4294967296
    done
    give back humble_bit_join(high, low)
done""",
    # 16-bit limbs: every partial product fits easily, carries are
    # folded in limb by limb, anything past limb 3 wraps away
    "humble_wrap_mul": """to humble_wrap_mul a left and a right:
    let left_low be humble_bit_lo(left)
    let left_high be humble_bit_hi(left)
    let right_low be humble_bit_lo(right)
    let right_high be humble_bit_hi(right)
    let a0 be left_low % 65536
    let a1 be left_low / 65536
    let a2 be left_high % 65536
    let a3 be left_high / 65536
    let b0 be right_low % 65536
    let b1 be right_low / 65536
    let b2 be right_high % 65536
    let b3 be right_high / 65536
    changeable total be a0 * b0
    let r0 be total % 65536
    set total to a0 * b1 + a1 * b0 + total / 65536
    let r1 be total % 65536
    set total to a0 * b2 + a1 * b1 + a2 * b0 + total / 65536
    let r2 be total % 65536
    set total to a0 * b3 + a1 * b2 + a2 * b1 + a3 * b0 + total / 65536
    let r3 be total % 65536
    if r3 is less than 32768:
        give back ((r3 * 65536 + r2) * 65536 + r1) * 65536 + r0
    done
    give back (((r3 - 65536) * 65536 + r2) * 65536 + r1) * 65536 + r0
done""",
    "humble_wrap_neg": """to humble_wrap_neg a value:
    if value is less than 0 - 9223372036854775807:
        give back value
    done
    give back 0 - value
done""",
    "humble_wrap_i32": """to humble_wrap_i32 a value:
    changeable low be humble_bit_lo(value)
    if low is at least 2147483648:
        set low to low - 4294967296
    done
    give back low
done""",
    # Tok i64(c) where c is a byte: in Humble a byte of text is a
    # one-letter text, and there is no byte-value primitive, so the
    # letter is looked up. Exact for tab/newline/return and every
    # printable ASCII letter; other bytes (control or non-ASCII)
    # have no Humble spelling to compare against and give back 0.
    "humble_byte_value": """to humble_byte_value a value as text:
    if value is "\\t":
        give back 9
    done
    if value is "\\n":
        give back 10
    done
    if value is "\\r":
        give back 13
    done
    let table be "%s"
    repeat with i from 1 to length of table:
        if letter i of table is value:
            give back i + 31
        done
    done
    give back 0
done""" % esc("".join(chr(c) for c in range(32, 127))),
}
BIT_HELPER_DEPS = {
    "humble_bit_lo": [],
    "humble_bit_hi": ["humble_bit_lo"],
    "humble_bit_join": [],
    "humble_bit_op32": [],
    "humble_bit_and": ["humble_bit_join", "humble_bit_op32",
                       "humble_bit_hi", "humble_bit_lo"],
    "humble_bit_or": ["humble_bit_join", "humble_bit_op32",
                      "humble_bit_hi", "humble_bit_lo"],
    "humble_bit_xor": ["humble_bit_join", "humble_bit_op32",
                       "humble_bit_hi", "humble_bit_lo"],
    "humble_bit_not": [],
    "humble_bit_shl": ["humble_bit_lo", "humble_bit_hi",
                       "humble_bit_join"],
    "humble_bit_shr": ["humble_bit_lo", "humble_bit_hi",
                       "humble_bit_join"],
    "humble_wrap_add": ["humble_bit_lo", "humble_bit_hi",
                        "humble_bit_join"],
    "humble_wrap_sub": ["humble_bit_lo", "humble_bit_hi",
                        "humble_bit_join"],
    "humble_wrap_mul": ["humble_bit_lo", "humble_bit_hi"],
    "humble_wrap_neg": [],
    "humble_wrap_i32": ["humble_bit_lo"],
    "humble_byte_value": [],
}

HELPER_TO_HUMBLE = {
    "humble_cat": "cat", "humble_upper": "upper", "humble_lower": "lower",
    "humble_trim": "trim", "humble_starts": "starts",
    "humble_contains_text": "contains_text", "humble_letter": "letter",
    "humble_split": "split", "humble_join": "join",
    "humble_replace": "replace", "humble_text_number": "text_of",
    "humble_text_truth": "text_of", "humble_say_truth": "say_truth",
    "humble_args": "arguments", "humble_read": "read",
    "humble_write": "write",
}


# Tok f64 values become a generated Humble record {num, den}: an exact
# rational reduced by gcd, den > 0.  den = 0 is infinity with the sign
# in num (+1 / -1); num = 0 with den = 0 is NaN.  Zero is always 0/1,
# so -0.0 prints as 0.0.  __RECORD__ is the generated record's name.
FLOAT_HELPER_DEPS = {
    "gcd": [], "make": ["gcd"], "is_nan": [],
    "neg": ["make", "is_nan"], "abs": ["make", "is_nan"],
    "from_int": ["make"],
    "add": ["make", "is_nan", "gcd"], "sub": ["add", "neg"],
    "mul": ["make", "is_nan", "gcd"], "div": ["make", "is_nan", "gcd"],
    "mod": ["make", "is_nan", "div", "trunc", "mul", "sub"],
    "compare_frac": [], "compare": ["is_nan", "compare_frac"],
    "eq": ["compare"], "lt": ["compare"], "le": ["compare"],
    "gt": ["compare"], "ge": ["compare"],
    "fmin": ["is_nan", "compare"], "fmax": ["is_nan", "compare"],
    "to_int": ["is_nan"],
    "trunc": ["make", "is_nan"], "floor": ["make", "is_nan"],
    "ceil": ["make", "is_nan"], "round": ["make", "is_nan"],
    "sqrt": ["make", "is_nan", "compare", "mul", "div"],
    "text": ["is_nan"],
}

FLOAT_HELPERS = {
    "gcd": """to humble_float_gcd a left and a right:
    changeable x be left
    changeable y be right
    repeat while y is not 0:
        let rest be x % y
        set x to y
        set y to rest
    done
    if x is less than 0:
        give back 0 - x
    done
    give back x
done""",
    "make": """to humble_float_make a n and a d:
    if d is 0:
        if n is 0:
            give back a __RECORD__ with num 0 and den 0
        done
        if n is less than 0:
            give back a __RECORD__ with num (0 - 1) and den 0
        done
        give back a __RECORD__ with num 1 and den 0
    done
    if n is 0:
        give back a __RECORD__ with num 0 and den 1
    done
    let divisor be humble_float_gcd(n, d)
    changeable num_value be n / divisor
    changeable den_value be d / divisor
    if den_value is less than 0:
        set num_value to 0 - num_value
        set den_value to 0 - den_value
    done
    give back a __RECORD__ with num num_value and den den_value
done""",
    "is_nan": """to humble_float_is_nan a value as __RECORD__:
    give back value's den is 0 and value's num is 0
done""",
    "neg": """to humble_float_neg a value as __RECORD__:
    if humble_float_is_nan(value):
        give back value
    done
    give back humble_float_make(0 - value's num, value's den)
done""",
    "abs": """to humble_float_abs a value as __RECORD__:
    if humble_float_is_nan(value):
        give back value
    done
    if value's num is less than 0:
        give back humble_float_make(0 - value's num, value's den)
    done
    give back value
done""",
    "from_int": """to humble_float_from_int a value:
    give back humble_float_make(value, 1)
done""",
    "add": """to humble_float_add a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left) or humble_float_is_nan(right):
        give back humble_float_make(0, 0)
    done
    if left's den is 0 and right's den is 0:
        if left's num is right's num:
            give back left
        done
        give back humble_float_make(0, 0)
    done
    if left's den is 0:
        give back left
    done
    if right's den is 0:
        give back right
    done
    let shared be humble_float_gcd(left's den, right's den)
    let left_den be left's den / shared
    let right_den be right's den / shared
    give back humble_float_make(left's num * right_den + right's num * left_den, left_den * right's den)
done""",
    "sub": """to humble_float_sub a left as __RECORD__ and a right as __RECORD__:
    give back humble_float_add(left, humble_float_neg(right))
done""",
    "mul": """to humble_float_mul a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left) or humble_float_is_nan(right):
        give back humble_float_make(0, 0)
    done
    if left's den is 0 or right's den is 0:
        if left's num is 0 or right's num is 0:
            give back humble_float_make(0, 0)
        done
        if left's num is less than 0 and right's num is less than 0:
            give back humble_float_make(1, 0)
        done
        if left's num is more than 0 and right's num is more than 0:
            give back humble_float_make(1, 0)
        done
        give back humble_float_make(0 - 1, 0)
    done
    if left's num is 0 or right's num is 0:
        give back humble_float_make(0, 1)
    done
    let first_shared be humble_float_gcd(left's num, right's den)
    let second_shared be humble_float_gcd(right's num, left's den)
    give back humble_float_make((left's num / first_shared) * (right's num / second_shared), (left's den / second_shared) * (right's den / first_shared))
done""",
    "div": """to humble_float_div a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left) or humble_float_is_nan(right):
        give back humble_float_make(0, 0)
    done
    if left's den is 0 and right's den is 0:
        give back humble_float_make(0, 0)
    done
    if left's den is 0:
        if right's num is less than 0:
            give back humble_float_make(0 - left's num, 0)
        done
        give back left
    done
    if right's den is 0:
        give back humble_float_make(0, 1)
    done
    if right's num is 0:
        if left's num is 0:
            give back humble_float_make(0, 0)
        done
        if left's num is less than 0:
            give back humble_float_make(0 - 1, 0)
        done
        give back humble_float_make(1, 0)
    done
    if left's num is 0:
        give back humble_float_make(0, 1)
    done
    let first_shared be humble_float_gcd(left's num, right's num)
    let second_shared be humble_float_gcd(right's den, left's den)
    give back humble_float_make((left's num / first_shared) * (right's den / second_shared), (left's den / second_shared) * (right's num / first_shared))
done""",
    "mod": """to humble_float_mod a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left) or humble_float_is_nan(right):
        give back humble_float_make(0, 0)
    done
    if left's den is 0 or right's num is 0:
        give back humble_float_make(0, 0)
    done
    if right's den is 0:
        give back left
    done
    give back humble_float_sub(left, humble_float_mul(humble_float_trunc(humble_float_div(left, right)), right))
done""",
    "compare_frac": """to humble_float_compare_frac a left_num and a left_den and a right_num and a right_den:
    changeable ln be left_num
    changeable ld be left_den
    changeable rn be right_num
    changeable rd be right_den
    changeable flip be no
    repeat while yes:
        let left_whole be ln / ld
        let left_rest be ln % ld
        let right_whole be rn / rd
        let right_rest be rn % rd
        if left_whole is not right_whole:
            changeable answer be 1
            if left_whole is less than right_whole:
                set answer to 0 - 1
            done
            if flip:
                give back 0 - answer
            done
            give back answer
        done
        if left_rest is 0 and right_rest is 0:
            give back 0
        done
        if left_rest is 0:
            if flip:
                give back 1
            done
            give back 0 - 1
        done
        if right_rest is 0:
            if flip:
                give back 0 - 1
            done
            give back 1
        done
        set ln to ld
        set ld to left_rest
        set rn to rd
        set rd to right_rest
        set flip to not flip
    done
    give back 0
done""",
    "compare": """to humble_float_compare a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left) or humble_float_is_nan(right):
        give back 2
    done
    if left's den is 0 and right's den is 0:
        if left's num is right's num:
            give back 0
        done
        give back left's num
    done
    if left's den is 0:
        give back left's num
    done
    if right's den is 0:
        give back 0 - right's num
    done
    if left's num is 0 and right's num is 0:
        give back 0
    done
    if left's num is less than 0 and right's num is at least 0:
        give back 0 - 1
    done
    if left's num is at least 0 and right's num is less than 0:
        give back 1
    done
    if left's num is more than 0:
        give back humble_float_compare_frac(left's num, left's den, right's num, right's den)
    done
    give back humble_float_compare_frac(0 - right's num, right's den, 0 - left's num, left's den)
done""",
    "eq": """to humble_float_eq a left as __RECORD__ and a right as __RECORD__:
    give back humble_float_compare(left, right) is 0
done""",
    "lt": """to humble_float_lt a left as __RECORD__ and a right as __RECORD__:
    give back humble_float_compare(left, right) is 0 - 1
done""",
    "le": """to humble_float_le a left as __RECORD__ and a right as __RECORD__:
    let order be humble_float_compare(left, right)
    give back order is 0 - 1 or order is 0
done""",
    "gt": """to humble_float_gt a left as __RECORD__ and a right as __RECORD__:
    give back humble_float_compare(left, right) is 1
done""",
    "ge": """to humble_float_ge a left as __RECORD__ and a right as __RECORD__:
    let order be humble_float_compare(left, right)
    give back order is 0 or order is 1
done""",
    "fmin": """to humble_float_fmin a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left):
        give back right
    done
    if humble_float_is_nan(right):
        give back left
    done
    if humble_float_compare(left, right) is at most 0:
        give back left
    done
    give back right
done""",
    "fmax": """to humble_float_fmax a left as __RECORD__ and a right as __RECORD__:
    if humble_float_is_nan(left):
        give back right
    done
    if humble_float_is_nan(right):
        give back left
    done
    if humble_float_compare(left, right) is at least 0:
        give back left
    done
    give back right
done""",
    "to_int": """to humble_float_to_int a value as __RECORD__:
    if humble_float_is_nan(value):
        give back 0
    done
    if value's den is 0:
        if value's num is less than 0:
            give back 0 - 9223372036854775807 - 1
        done
        give back 9223372036854775807
    done
    give back value's num / value's den
done""",
    "trunc": """to humble_float_trunc a value as __RECORD__:
    if humble_float_is_nan(value) or value's den is 0:
        give back value
    done
    give back humble_float_make(value's num / value's den, 1)
done""",
    "floor": """to humble_float_floor a value as __RECORD__:
    if humble_float_is_nan(value) or value's den is 0:
        give back value
    done
    changeable whole be value's num / value's den
    if value's num % value's den is not 0 and value's num is less than 0:
        set whole to whole - 1
    done
    give back humble_float_make(whole, 1)
done""",
    "ceil": """to humble_float_ceil a value as __RECORD__:
    if humble_float_is_nan(value) or value's den is 0:
        give back value
    done
    changeable whole be value's num / value's den
    if value's num % value's den is not 0 and value's num is more than 0:
        set whole to whole + 1
    done
    give back humble_float_make(whole, 1)
done""",
    "round": """to humble_float_round a value as __RECORD__:
    if humble_float_is_nan(value) or value's den is 0:
        give back value
    done
    changeable whole be value's num / value's den
    changeable rest be value's num % value's den
    if rest is less than 0:
        set rest to 0 - rest
    done
    changeable away be no
    if rest is more than value's den - rest:
        set away to yes
    otherwise if rest is not 0 and rest is value's den - rest:
        if whole % 2 is not 0:
            set away to yes
        done
    done
    if away:
        if value's num is less than 0:
            set whole to whole - 1
        otherwise:
            set whole to whole + 1
        done
    done
    give back humble_float_make(whole, 1)
done""",
    "sqrt": """to humble_float_sqrt a value as __RECORD__:
    if humble_float_is_nan(value):
        give back value
    done
    if value's num is less than 0:
        give back humble_float_make(0, 0)
    done
    if value's den is 0:
        give back value
    done
    if value's num is 0:
        give back humble_float_make(0, 1)
    done
    changeable scaled_value be value
    changeable scale be 0
    repeat while humble_float_compare(scaled_value, humble_float_make(100, 1)) is at least 0:
        set scaled_value to humble_float_div(scaled_value, humble_float_make(100, 1))
        set scale to scale + 1
    done
    repeat while humble_float_compare(scaled_value, humble_float_make(1, 1)) is less than 0:
        set scaled_value to humble_float_mul(scaled_value, humble_float_make(100, 1))
        set scale to scale - 1
    done
    changeable scaled be scaled_value's num / scaled_value's den
    changeable rest be scaled_value's num % scaled_value's den
    repeat 16 times:
        set rest to rest * 10
        let digit be rest / scaled_value's den
        set rest to rest % scaled_value's den
        set scaled to scaled * 10 + digit
    done
    changeable root be 1000000000000
    changeable finished be no
    repeat while not finished:
        let guess be (scaled / root) * 1000000 + ((scaled % root) * 1000000) / root
        let next_root be (root + guess) / 2
        if next_root is at least root:
            set finished to yes
        otherwise:
            set root to next_root
        done
    done
    changeable answer be humble_float_make(root, 100000000000)
    if scale is more than 0:
        repeat scale times:
            set answer to humble_float_mul(answer, humble_float_make(10, 1))
        done
    done
    if scale is less than 0:
        let steps be 0 - scale
        repeat steps times:
            set answer to humble_float_div(answer, humble_float_make(10, 1))
        done
    done
    give back answer
done""",
    "text": """to humble_float_text a value as __RECORD__:
    if humble_float_is_nan(value):
        give back "nan"
    done
    if value's den is 0:
        if value's num is less than 0:
            give back "-inf"
        done
        give back "inf"
    done
    changeable sign be ""
    changeable magnitude be value's num
    if magnitude is less than 0:
        set sign to "-"
        set magnitude to 0 - magnitude
    done
    changeable whole be magnitude / value's den
    changeable rest be magnitude % value's den
    changeable frac_num be 0
    changeable last_digit be 0
    repeat 6 times:
        set rest to rest * 10
        set last_digit to rest / value's den
        set rest to rest % value's den
        set frac_num to frac_num * 10 + last_digit
    done
    changeable round_up be no
    if rest is more than value's den - rest:
        set round_up to yes
    otherwise if rest is not 0 and rest is value's den - rest:
        if last_digit % 2 is 1:
            set round_up to yes
        done
    done
    if round_up:
        set frac_num to frac_num + 1
        if frac_num is 1000000:
            set frac_num to 0
            set whole to whole + 1
        done
    done
    changeable frac be text of frac_num
    repeat while length of frac is less than 6:
        set frac to "0" + frac
    done
    changeable trimming be yes
    repeat while trimming:
        if length of frac is at most 1:
            set trimming to no
        otherwise:
            let place be length of frac
            if letter place of frac is "0":
                let keep be place - 1
                set frac to letters 1 to keep of frac
            otherwise:
                set trimming to no
            done
        done
    done
    give back sign + text of whole + "." + frac
done""",
}


class TokToHumble:
    def __init__(self, source):
        parser = TokParser(source)
        self.decls = parser.parse_program()
        self.markers = parser.markers
        self.structs = {}   # name -> [(field, toktype)]
        self.enums = {}     # name -> [(variant, payloadtype)]
        self.fns = {}
        self.globals = []
        self.uses = []
        self.changeable_params = {}  # fn -> set(names) from markers
        self.boxed = set()           # var names boxed (markers)
        self.ownership = {}          # line -> [(mode, name)]
        self.contract_markers = []   # (line, kind, humble words)
        for line, text in self.markers:
            m = re.match(r"humble-(needs|promises):\s*(.+)$", text)
            if m:
                self.contract_markers.append((line, m.group(1), m.group(2)))
            m = re.match(r"humble-changeable:\s*(\w+)$", text)
            if m:
                self.pending_changeable = getattr(self, "pending_changeable", [])
                self.pending_changeable.append((line, m.group(1)))
            m = re.match(r"humble-boxed:\s*(\w+)$", text)
            if m:
                self.boxed.add(m.group(1))
            m = re.match(r"humble-ownership:\s*(.+)$", text)
            if m:
                pairs = []
                for part in m.group(1).split(","):
                    mm = re.match(r"\s*(lend|give)\s+(\w+)", part)
                    if mm:
                        pairs.append((mm.group(1), mm.group(2)))
                self.ownership[line] = pairs
        for d in self.decls:
            if d[0] == "struct":
                self.structs[d[2]] = d[3]
            elif d[0] == "enum":
                self.enums[d[2]] = d[3]
            elif d[0] == "fn":
                self.fns[d[2]] = d
            elif d[0] == "global":
                self.globals.append(d)
            elif d[0] == "use":
                self.uses.append(d[2])
        # assign changeable markers to the fn that follows them
        for line, pname in getattr(self, "pending_changeable", []):
            for d in self.decls:
                if d[0] == "fn" and d[1] > line:
                    self.changeable_params.setdefault(d[2], set()).add(pname)
                    break
        self.generated_tasks = {}  # name -> humble code
        self.counter = 0
        self.current_fn = None
        self.var_types = {}  # (fn, name) -> humble kind
        # Tok f64 -> generated record {num, den} (exact rational).
        # Pick a record name the program itself does not use.
        taken = set(self.structs) | set(self.enums) | set(self.fns)
        self.float_record = "TokFloat"
        suffix = 2
        while self.float_record in taken:
            self.float_record = f"TokFloat{suffix}"
            suffix += 1
        self.float_kind = f"record {self.float_record}"
        self.float_used = False

        # -- closures / globals / shadowing analysis state --
        self.shapes = {}          # (param kinds, ret kind) -> shape dict
        self.shape_by_id = {}
        self.closures = {}        # cid -> closure info dict
        self.wrappers = {}        # fn name -> wrapper closure info
        self.bindings = {}        # (scope, name) -> binding info dict
        self.boxed_bindings = set()
        self.box_names = {}       # (scope, name) -> humble box variable
        self.capture_box_names = {}  # (cid, name) -> humble box variable
        self.scope_binding_names = {}
        self.all_names = set()
        self.fn_sigs = {}         # name -> ([param kinds], ret kind)
        self.global_kinds = {}
        self.scope_calls = {}     # scope -> set(fn names called)
        self.scope_wrappers = {}  # scope -> set(fn names used as values)
        self.scope_global_refs = {}
        self.scope_closures = {}  # scope -> set(cids created)
        self.call_args = []       # writeback analysis call sites
        self.call_arg_roots = []  # roots of writeback-place arguments
        self.writeback_params = {}  # fn name -> set(param indices)
        self.current_writebacks = []
        self.fn_needs_globals = {}
        self.globals_boxed = False
        self.globals_record = "HumbleGlobals"
        self.globals_var = "humble_globals"
        self.helper_names = {}
        self.current_scope = None
        self.current_captures = {}
        self.local_name_map = {}
        self.contract_name_map = {}
        self.in_contract = False
        self.current_loop = None
        self.pending_name = "humble_pending"
        self.analysis_ret_kinds = []
        self.analysis_ret_expect = []
        self._rename_program()
        # rebuild fn/global tables from the renamed decls
        self.fns = {d[2]: d for d in self.decls if d[0] == "fn"}
        self.globals = [d for d in self.decls if d[0] == "global"]
        self._analyse_program()

    def is_float_kind(self, kind):
        return kind == self.float_kind

    def kind_needs_note(self, kind):
        """Kinds a Humble let/changeable should spell out, so later
        assignments (and float conversion) have a firm kind."""
        if not kind:
            return False
        if self.is_float_kind(kind):
            return True
        if H.is_maybe_type(kind) or H.is_outcome_type(kind):
            return True
        if H.is_list_type(kind):
            return self.kind_needs_note(H.elem_type(kind))
        return False

    def float_helper(self, short):
        """Register a generated float helper task (and its deps)."""
        self.float_used = True
        name = f"humble_float_{short}"
        if name not in self.generated_tasks:
            for dep in FLOAT_HELPER_DEPS[short]:
                self.float_helper(dep)
            self.generated_tasks[name] = FLOAT_HELPERS[short].replace(
                "__RECORD__", self.float_record)
        return name

    def float_literal(self, text):
        """Exact decimal literal -> reduced rational make(num, den)."""
        value = Fraction(text.replace("_", ""))
        if value.numerator > H.INT_MAX or value.denominator > H.INT_MAX:
            raise TranspileError(
                f"Tok float literal {text} is outside the range the "
                "rational float translation can hold exactly "
                "(numerator and denominator must fit a whole number).")
        helper = self.float_helper("make")
        return f"{helper}({value.numerator}, {value.denominator})"

    def compound_float(self, op, current, target_kind, e, env):
        """Humble expression for `target op= e` on a float, or None
        when neither side is a float."""
        rhs_kind = self.type_of(e, env)
        if not (self.is_float_kind(target_kind)
                or self.is_float_kind(rhs_kind)):
            return None
        if target_kind is not None and not self.is_float_kind(target_kind):
            raise TranspileError(
                "a Tok float (f64) value is assigned into a "
                f"{target_kind} place; convert it with i64(...) first.")
        arith = {"+": "add", "-": "sub", "*": "mul",
                 "/": "div", "%": "mod"}
        if op not in arith:
            raise TranspileError(
                f"Tok '{op}=' on a float (f64) has no Humble mapping.")
        helper = self.float_helper(arith[op])
        left = self.as_float(current, target_kind)
        right = self.as_float(self.expr(e, env), rhs_kind)
        return f"{helper}({left}, {right})"

    def as_float(self, rendered, kind):
        """Humble expression for a value used as a Tok float."""
        if self.is_float_kind(kind):
            return rendered
        if kind in ("number", "byte", None):
            return f"{self.float_helper('from_int')}({rendered})"
        raise TranspileError(
            f"a Tok {kind} value cannot be used as a float (f64).")

    # -- types -------------------------------------------------------------
    def humble_kind(self, t):
        if t is None:
            return None
        if t[0] == "slice":
            if t[1] == ("named", "u8"):
                return "text"
            return f"list of {self.humble_kind(t[1])}"
        if t[0] == "err":
            return f"outcome {self.humble_kind(t[1])}"
        if t[0] == "fntype":
            params = tuple(self.humble_kind(p) for p in t[1])
            ret = self.humble_kind(t[2]) if t[2] is not None else None
            return self.closure_kind(params, ret)
        name = t[1]
        if name in ("i64", "i32"):
            return "number"
        if name == "u8":
            # a single byte is a number 0..255 in Humble; []u8 is text
            return "byte"
        if name == "bool":
            return "truth"
        if name in ("f32", "f64"):
            self.float_used = True
            return self.float_kind
        if name in self.structs:
            return f"record {name}"
        if name in self.enums:
            if name.startswith("Maybe_"):
                inner = self.enums[name][0][1]
                return f"maybe {self.humble_kind(inner)}"
            if name.startswith("Outcome_"):
                inner = self.enums[name][0][1]
                return f"outcome {self.humble_kind(inner)}"
            if any(p is not None for _, p in self.enums[name]):
                return f"record {name}"  # payload enum encoded as record
            return f"choice {name}"
        raise TranspileError(f"Tok type {name!r} has no Humble equivalent yet.")

    # -- closure shapes / boxes -------------------------------------------
    def closure_kind(self, param_kinds, ret_kind):
        key = (tuple(param_kinds), ret_kind)
        shape = self.shapes.get(key)
        if shape is None:
            sid = len(self.shapes) + 1
            record = f"HumbleClosure{sid}"
            while record in self.structs or record in self.enums:
                record += "Value"
            dispatch = f"humble_call_closure_{sid}"
            while dispatch in self.fns:
                dispatch += "_value"
            shape = {"id": sid, "params": tuple(param_kinds),
                     "ret": ret_kind, "record": record,
                     "dispatch": dispatch, "closures": [], "fields": []}
            self.shapes[key] = shape
            self.shape_by_id[sid] = shape
        return f"closure {shape['id']}"

    def shape_of_kind(self, kind):
        if kind and kind.startswith("closure "):
            return self.shape_by_id.get(int(kind.split()[1]))
        return None

    def box_kind(self, kind):
        return f"box {kind}"

    def box_record_name(self, kind):
        # kind is the boxed value kind
        record = "HumbleBox" + cap(san_kind(kind))
        while record in self.structs or record in self.enums:
            record += "Value"
        return record

    def kind_words(self, kind):
        # humble kind string -> words for notes/fields
        if kind is None:
            return "number"
        if kind == "byte":
            return "number"
        if kind.startswith("closure "):
            return self.shape_of_kind(kind)["record"]
        if kind.startswith("box "):
            return self.box_record_name(kind[len("box "):])
        if kind.startswith("record ") or kind.startswith("choice "):
            return kind.split(" ", 1)[1]
        if H.is_list_type(kind):
            return f"list of {self.kind_words(H.elem_type(kind))}"
        if H.is_maybe_type(kind):
            return f"maybe {self.kind_words(H.inner_type(kind))}"
        if H.is_outcome_type(kind):
            return f"outcome {self.kind_words(H.inner_type(kind))}"
        return kind

    def default_value(self, kind):
        if self.is_float_kind(kind):
            return f"{self.float_helper('make')}(0, 1)"
        if kind in ("number", "byte", None):
            return "0"
        if kind.startswith("closure "):
            shape = self.shape_of_kind(kind)
            fields = ["id 0"] + [f"{fname} nothing"
                                  for fname, _k, _c, _cap in shape["fields"]]
            return f"(a {shape['record']} with " + " and ".join(fields) + ")"
        if kind.startswith("box "):
            inner = kind[len("box "):]
            return (f"(a {self.box_record_name(inner)} with value "
                    f"{self.default_value(inner)})")
        if kind == "text":
            return '""'
        if kind == "truth":
            return "no"
        if H.is_list_type(kind):
            return f"an empty list of {self.kind_words(H.elem_type(kind))}"
        if H.is_maybe_type(kind):
            return "nothing"
        if H.is_outcome_type(kind):
            return 'failed ""'
        if H.is_record_type(kind):
            rname = kind[len("record "):]
            if rname in self.structs:
                fields = " and ".join(
                    f"{self.rename(f)} {self.default_value(self.humble_kind(t))}"
                    for f, t in self.structs[rname])
                return f"(a {rname} with {fields})"
            # payload enum record
            return self.enum_default(rname)
        if kind.startswith("choice "):
            cname = kind[len("choice "):]
            return self.enums[cname][0][0].lower() if False else \
                self.case_name(cname, self.enums[cname][0][0])
        return "0"

    def rename(self, name):
        filler = {"a", "an", "the", "by", "with", "from", "for", "to",
                  "in", "on", "at"}
        if name in HUMBLE_RESERVED or name in filler:
            return name + "_value"
        return name

    def case_name(self, enum_name, variant):
        # Tok Red -> humble red; reserved words get a _case suffix
        name = variant[:1].lower() + variant[1:]
        if name in HUMBLE_RESERVED:
            name += "_case"
        return name

    def enum_default(self, ename):
        variants = self.enums[ename]
        fields = [f"kind {self.case_name(ename, variants[0][0])}"]
        for vname, payload in variants:
            if payload is not None:
                fields.append(
                    f"{self.case_name(ename, vname)}_value "
                    f"{self.default_value(self.humble_kind(payload))}")
        return f"(a {ename} with " + " and ".join(fields) + ")"

    # -- alpha-renaming (shadowing) ----------------------------------------
    # Every binding inside one fn/closure tree gets a name unique in that
    # tree, so a local that shadows a global / parameter / outer local is
    # renamed (x -> x_2) and every reference follows its binding.  Names
    # that are not local bindings (globals, fns, builtins, variants) are
    # left alone, which is how later passes tell them apart.
    BUILTIN_NAMES = {
        "print", "eprint", "len", "alloc", "sub", "ok", "err", "i64",
        "i32", "u8", "f64", "f32", "sqrt", "fabs", "floor", "ceil",
        "round", "trunc", "fmin", "fmax", "sin", "cos", "tan", "exp",
        "log", "pow", "readfile", "tryreadfile", "writefile",
        "trywritefile", "nargs", "arg", "exit", "addr", "arena_mark",
        "arena_reset", "each", "sum",
    }

    def _reserved_names(self):
        names = set(self.BUILTIN_NAMES)
        names.update(self.fns)
        names.update(self.structs)
        names.update(self.enums)
        names.update(g[2] for g in self.globals)
        for variants in self.enums.values():
            names.update(v for v, _p in variants)
        names.update(("result", "ret", "seen"))
        return names

    def _rn_scope(self, scope_id, used=None, stack=None):
        reserved = self._reserved_names()
        return {"id": scope_id,
                "used": set(reserved) if used is None else set(used),
                "humble": {self.rename(n) for n in reserved}
                if used is None else None,
                "stack": [] if stack is None else list(stack)}

    def _rn_alloc(self, scope, original):
        if scope["humble"] is None:
            scope["humble"] = {self.rename(n) for n in scope["used"]}
        candidate = original
        if candidate in scope["used"] or \
                self.rename(candidate) in scope["humble"]:
            n = 2
            while f"{original}_{n}" in scope["used"] or \
                    self.rename(f"{original}_{n}") in scope["humble"]:
                n += 1
            candidate = f"{original}_{n}"
        scope["used"].add(candidate)
        scope["humble"].add(self.rename(candidate))
        self.scope_binding_names.setdefault(scope["id"], set()).add(candidate)
        self.all_names.add(candidate)
        return candidate

    def _rn_lookup(self, scope, name):
        for frame in reversed(scope["stack"]):
            if name in frame:
                return frame[name]
        return name

    def _rename_program(self):
        self._next_cid = 0
        self.all_names = self._reserved_names()
        out = []
        global_names = [g[2] for g in self.globals]
        for d in self.decls:
            if d[0] == "struct" and d[4] is not None:
                scope = self._rn_scope(f"struct:{d[2]}")
                scope["stack"] = [{f: f for f, _t in d[3]}]
                scope["used"].update(f for f, _t in d[3])
                out.append(("struct", d[1], d[2], d[3],
                            self._rn_expr(d[4], scope)))
            elif d[0] == "global":
                scope = self._rn_scope("main")
                scope["stack"] = [{g: g for g in global_names}]
                out.append(("global", d[1], d[2],
                            self._rn_expr(d[3], scope)))
            elif d[0] == "fn":
                scope = self._rn_scope(d[2])
                frame = {}
                params = []
                for pname, ptype in d[3]:
                    unique = self._rn_alloc(scope, pname)
                    frame[pname] = unique
                    params.append((unique, ptype))
                if d[2] in self.changeable_params:
                    self.changeable_params[d[2]] = {
                        frame.get(p, p)
                        for p in self.changeable_params[d[2]]}
                scope["stack"] = [frame]
                promise = self._rn_expr(d[6], scope) if d[6] else None
                ensures = self._rn_expr(d[7], scope, {"ret"}) if d[7] else None
                decreases = self._rn_expr(d[8], scope) if d[8] else None
                body = self._rn_block(d[9], scope)
                out.append(("fn", d[1], d[2], params, d[4], d[5],
                            promise, ensures, decreases, body))
            else:
                out.append(d)
        self.decls = out

    def _rn_block(self, stmts, scope):
        scope["stack"].append({})
        out = [self._rn_stmt(st, scope) for st in stmts]
        scope["stack"].pop()
        return out

    def _rn_stmt(self, st, scope):
        t = st[0]
        if t == "decl":
            name, init = st[2], st[3]
            if init[0] == "closure":
                # a closure bound by this declaration may refer to itself
                unique = self._rn_alloc(scope, name)
                scope["stack"].append({name: unique})
                init = self._rn_expr(init, scope)
                scope["stack"].pop()
            else:
                init = self._rn_expr(init, scope)
                unique = self._rn_alloc(scope, name)
            scope["stack"][-1][name] = unique
            return ("decl", st[1], unique, init)
        if t == "assign":
            return ("assign", st[1], self._rn_expr(st[2], scope), st[3],
                    self._rn_expr(st[4], scope))
        if t == "if":
            return ("if", st[1], self._rn_expr(st[2], scope),
                    self._rn_block(st[3], scope),
                    self._rn_block(st[4], scope) if st[4] and
                    not (len(st[4]) == 1 and st[4][0][0] == "if")
                    else [self._rn_stmt(st[4][0], scope)] if st[4] else [])
        if t in ("for_range", "for_each"):
            if t == "for_range":
                lo = self._rn_expr(st[3], scope)
                hi = self._rn_expr(st[4], scope)
                head = (lo, hi)
            else:
                head = (self._rn_expr(st[3], scope),)
            unique = self._rn_alloc(scope, st[2])
            scope["stack"].append({st[2]: unique})
            invariant = self._rn_expr(st[-1], scope, {"seen"}) \
                if st[-1] is not None else None
            body = self._rn_block(st[-2], scope)
            scope["stack"].pop()
            return (t, st[1], unique) + head + (body, invariant)
        if t == "for_cond":
            cond = self._rn_expr(st[2], scope)
            invariant = self._rn_expr(st[4], scope, {"seen"}) \
                if st[4] is not None else None
            return ("for_cond", st[1], cond,
                    self._rn_block(st[3], scope), invariant)
        if t == "ret":
            return ("ret", st[1],
                    self._rn_expr(st[2], scope) if st[2] is not None else None)
        if t == "expr_stmt":
            return ("expr_stmt", st[1], self._rn_expr(st[2], scope))
        return st  # break / continue

    def _rn_expr(self, e, scope, special=frozenset()):
        t = e[0]
        if t == "name":
            if e[2] in special:
                return e
            return ("name", e[1], self._rn_lookup(scope, e[2]))
        if t == "closure":
            self._next_cid += 1
            cid = self._next_cid
            child = self._rn_scope(f"closure{cid}", used=scope["used"],
                                   stack=scope["stack"])
            child["humble"] = set(scope["humble"]) \
                if scope["humble"] is not None else None
            frame = {}
            params = []
            for pname, ptype in e[2]:
                unique = self._rn_alloc(child, pname)
                frame[pname] = unique
                params.append((unique, ptype))
            child["stack"].append(frame)
            body = self._rn_block(e[5], child)
            return ("closure", e[1], params, e[3], e[4], body, cid)
        if t == "match":
            subject = self._rn_expr(e[2], scope, special)
            arms = []
            for pat, arm in e[3]:
                if pat[0] == "variant_pat" and pat[4] and pat[4] != "_":
                    unique = self._rn_alloc(scope, pat[4])
                    pat = ("variant_pat", pat[1], pat[2], pat[3], unique)
                    scope["stack"].append({pat[4]: unique})
                    # lookup key must be the original binding name
                    scope["stack"][-1] = {e[3][len(arms)][0][4]: unique}
                else:
                    scope["stack"].append({})
                if arm[0] == "block":
                    arm = ("block", self._rn_block(arm[1], scope))
                else:
                    arm = ("expr", self._rn_expr(arm[1], scope, special))
                scope["stack"].pop()
                arms.append((pat, arm))
            return ("match", e[1], subject, arms)
        if t == "struct_lit":
            return ("struct_lit", e[1], e[2],
                    [(f, self._rn_expr(v, scope, special)) for f, v in e[3]])
        if t == "variant":
            if not (e[2][0] == "name" and e[2][2] in self.enums):
                return ("call", e[1],
                        ("field", e[1],
                         self._rn_expr(e[2], scope, special), e[3]),
                        [self._rn_expr(a, scope, special) for a in e[4]])
            return ("variant", e[1], self._rn_expr(e[2], scope, special),
                    e[3], [self._rn_expr(a, scope, special) for a in e[4]])
        if t == "field":
            return ("field", e[1], self._rn_expr(e[2], scope, special), e[3])
        if t == "call":
            return ("call", e[1], self._rn_expr(e[2], scope, special),
                    [a if a[0] == "type_arg"
                     else self._rn_expr(a, scope, special) for a in e[3]])
        if t == "array":
            return ("array", e[1],
                    [self._rn_expr(a, scope, special) for a in e[2]])
        if t == "bin":
            return ("bin", e[1], e[2], self._rn_expr(e[3], scope, special),
                    self._rn_expr(e[4], scope, special))
        if t == "unary":
            return ("unary", e[1], e[2], self._rn_expr(e[3], scope, special))
        if t == "index":
            return ("index", e[1], self._rn_expr(e[2], scope, special),
                    self._rn_expr(e[3], scope, special))
        if t == "propagate":
            return ("propagate", e[1], self._rn_expr(e[2], scope, special))
        return e

    # -- analysis: captures, globals, boxed bindings -----------------------
    def fresh(self, prefix):
        while True:
            self.counter += 1
            candidate = f"{prefix}{self.counter}"
            if candidate not in self.all_names:
                self.all_names.add(candidate)
                return candidate

    def fresh_in_scope(self, scope, base):
        taken = set(self.scope_binding_names.get(scope, ()))
        taken.update(getattr(self, "scope_generated_names", {})
                     .get(scope, ()))
        taken_humble = {self.rename(n) for n in taken}
        candidate = base
        n = 2
        while candidate in taken or self.rename(candidate) in taken_humble:
            candidate = f"{base}_{n}"
            n += 1
        if not hasattr(self, "scope_generated_names"):
            self.scope_generated_names = {}
        self.scope_generated_names.setdefault(scope, set()).add(candidate)
        return candidate

    def helper_name(self, base):
        if base not in self.helper_names:
            candidate = base
            while candidate in self.fns:
                candidate += "_generated"
            self.helper_names[base] = candidate
        return self.helper_names[base]

    def _binding(self, scope, name, kind, source=None, is_param=False,
                 changeable=False, is_global=False, is_capture=False,
                 cid=None):
        key = (scope, name)
        info = self.bindings.get(key)
        if info is None:
            info = {"scope": scope, "name": name, "kind": kind,
                    "source": source, "is_param": is_param,
                    "changeable_marker": changeable,
                    "is_global": is_global, "is_capture": is_capture,
                    "cid": cid, "assigned_in": set(), "mutated_in": set(),
                    "captured_by": set(), "self_decl": False}
            self.bindings[key] = info
        elif kind is not None:
            info["kind"] = kind
        return key

    def _root_name(self, target):
        while target[0] in ("field", "index"):
            target = target[2]
        return target[2] if target[0] == "name" else None

    def _record_mutation(self, scope, stack, target, plain):
        root = self._root_name(target)
        if root is not None and root in stack:
            info = self.bindings.get(stack[root])
            if info is not None:
                info["assigned_in" if plain else "mutated_in"].add(scope)

    def _free_block(self, stmts, bound, out):
        bound = set(bound)
        for st in stmts:
            self._free_stmt(st, bound, out)
            if st[0] == "decl":
                bound.add(st[2])
        return out

    def _free_stmt(self, st, bound, out):
        t = st[0]
        if t == "decl":
            self._free_expr(st[3], bound, out)
        elif t == "assign":
            self._free_expr(st[2], bound, out)
            self._free_expr(st[4], bound, out)
        elif t == "if":
            self._free_expr(st[2], bound, out)
            self._free_block(st[3], bound, out)
            self._free_block(st[4], bound, out)
        elif t in ("for_range", "for_each"):
            for e in st[3:-2]:
                self._free_expr(e, bound, out)
            inner = bound | {st[2]}
            if st[-1] is not None:
                self._free_expr(st[-1], inner | {"seen"}, out)
            self._free_block(st[-2], inner, out)
        elif t == "for_cond":
            self._free_expr(st[2], bound, out)
            if st[4] is not None:
                self._free_expr(st[4], bound | {"seen"}, out)
            self._free_block(st[3], bound, out)
        elif t == "ret":
            if st[2] is not None:
                self._free_expr(st[2], bound, out)
        elif t == "expr_stmt":
            self._free_expr(st[2], bound, out)

    def _free_expr(self, e, bound, out):
        t = e[0]
        if t == "name":
            if e[2] not in bound and e[2] not in out:
                out.append(e[2])
        elif t == "closure":
            inner_bound = {p for p, _t in e[2]}
            for name in self._free_block(e[5], inner_bound, []):
                if name not in bound and name not in out:
                    out.append(name)
        elif t == "match":
            self._free_expr(e[2], bound, out)
            for pat, arm in e[3]:
                inner = set(bound)
                if pat[0] == "variant_pat" and pat[4] and pat[4] != "_":
                    inner.add(pat[4])
                if arm[0] == "block":
                    self._free_block(arm[1], inner, out)
                else:
                    self._free_expr(arm[1], inner, out)
        elif t == "struct_lit":
            for _f, v in e[3]:
                self._free_expr(v, bound, out)
        elif t == "variant":
            self._free_expr(e[2], bound, out)
            for a in e[4]:
                self._free_expr(a, bound, out)
        elif t == "field":
            self._free_expr(e[2], bound, out)
        elif t == "call":
            self._free_expr(e[2], bound, out)
            for a in e[3]:
                if a[0] != "type_arg":
                    self._free_expr(a, bound, out)
        elif t == "array":
            for a in e[2]:
                self._free_expr(a, bound, out)
        elif t == "bin":
            self._free_expr(e[3], bound, out)
            self._free_expr(e[4], bound, out)
        elif t in ("unary", "propagate"):
            self._free_expr(e[3] if t == "unary" else e[2], bound, out)
        elif t == "index":
            self._free_expr(e[2], bound, out)
            self._free_expr(e[3], bound, out)

    def _usage_kind(self, name, body):
        """Infer a kind from how a name is used, or None / 'unknown'."""
        found = []

        def scan(node):
            if isinstance(node, tuple):
                if node and node[0] == "call" and len(node) > 3:
                    callee = node[2]
                    if callee[0] == "name" and callee[2] == name:
                        found.append("unknown")
                    if callee[0] == "name" and callee[2] == "len" and \
                            node[3] and node[3][0][0] == "name" and \
                            node[3][0][2] == name:
                        found.append("unknown")
                if node and node[0] == "index" and \
                        node[2][0] == "name" and node[2][2] == name:
                    found.append("unknown")
                if node and node[0] == "field" and \
                        node[2][0] == "name" and node[2][2] == name:
                    owners = [s for s, fields in self.structs.items()
                              if any(f == node[3] for f, _t in fields)]
                    found.append(f"record {owners[0]}"
                                 if len(owners) == 1 else "unknown")
                if node and node[0] == "bin" and len(node) > 4:
                    for side, other in ((node[3], node[4]),
                                        (node[4], node[3])):
                        if side[0] == "name" and side[2] == name:
                            if other[0] == "str":
                                found.append("text")
                            elif other[0] == "char":
                                found.append("byte")
                            elif other[0] == "bool":
                                found.append("truth")
                            elif other[0] == "num":
                                found.append("number")
                if node and node[0] == "if" and \
                        node[2][0] == "name" and node[2][2] == name:
                    found.append("truth")
                for c in node[1:]:
                    scan(c)
            elif isinstance(node, list):
                for c in node:
                    scan(c)

        scan(body)
        for kind in found:
            if kind != "unknown":
                return kind
        return "unknown" if found else None

    def _analyse_program(self):
        for d in self.decls:
            if d[0] == "fn":
                self.fn_sigs[d[2]] = (
                    [self.humble_kind(t) for _p, t in d[3]],
                    self.humble_kind(d[4]) if d[4] is not None else None)
        global_stack = {}
        for g in self.globals:
            global_stack[g[2]] = self._binding(
                "main", g[2], None, is_global=True)
        env = {}
        for g in self.globals:
            kind = self._walk_expr(g[3], env, global_stack, "main", None)
            self.global_kinds[g[2]] = kind
            env[g[2]] = kind
            self.bindings[("main", g[2])]["kind"] = kind
        for d in self.decls:
            if d[0] == "struct" and d[4] is not None:
                fenv = {f: self.humble_kind(t) for f, t in d[3]}
                fstack = {f: self._binding(f"struct:{d[2]}", f, fenv[f])
                          for f, _t in d[3]}
                self._walk_expr(d[4], fenv, fstack, f"struct:{d[2]}",
                                "truth")
            elif d[0] == "fn":
                param_kinds, ret_kind = self.fn_sigs[d[2]]
                fenv = dict(env)
                fstack = dict(global_stack)
                for (pname, _t), kind in zip(d[3], param_kinds):
                    fenv[pname] = kind
                    fstack[pname] = self._binding(
                        d[2], pname, kind, is_param=True,
                        changeable=pname in
                        self.changeable_params.get(d[2], set()))
                if d[6] is not None:
                    self._walk_expr(d[6], fenv, fstack, d[2], "truth")
                if d[7] is not None:
                    eenv = dict(fenv); eenv["ret"] = ret_kind
                    estack = dict(fstack)
                    estack["ret"] = self._binding(d[2], "ret", ret_kind)
                    self._walk_expr(d[7], eenv, estack, d[2], "truth")
                self.analysis_ret_expect.append(ret_kind)
                self.analysis_ret_kinds.append([])
                self._walk_block(d[9], fenv, fstack, d[2])
                self.analysis_ret_expect.pop()
                self.analysis_ret_kinds.pop()
        self._finish_analysis()

    def _walk_block(self, stmts, env, stack, scope):
        for st in stmts:
            self._walk_stmt(st, env, stack, scope)

    def _walk_stmt(self, st, env, stack, scope):
        t = st[0]
        if t == "decl":
            name, init = st[2], st[3]
            if init[0] == "closure":
                key = self._binding(scope, name, None)
                self.bindings[key]["self_decl"] = True
                stack[name] = key
                env[name] = None
                kind = self._walk_expr(init, env, stack, scope, None)
                self.bindings[key]["kind"] = kind
                env[name] = kind
            else:
                kind = self._walk_expr(init, env, stack, scope, None)
                stack[name] = self._binding(scope, name, kind)
                env[name] = kind
        elif t == "assign":
            target, value = st[2], st[4]
            self._record_mutation(scope, stack, target,
                                  target[0] == "name")
            target_kind = self._walk_expr(target, env, stack, scope, None)
            self._walk_expr(value, env, stack, scope, target_kind)
        elif t == "if":
            self._walk_expr(st[2], env, stack, scope, "truth")
            self._walk_block(st[3], dict(env), dict(stack), scope)
            self._walk_block(st[4], dict(env), dict(stack), scope)
        elif t in ("for_range", "for_each"):
            if t == "for_range":
                self._walk_expr(st[3], env, stack, scope, "number")
                self._walk_expr(st[4], env, stack, scope, "number")
                var_kind = "number"
            else:
                coll_kind = self._walk_expr(st[3], env, stack, scope, None)
                if coll_kind == "text":
                    var_kind = "byte"
                elif coll_kind and H.is_list_type(coll_kind):
                    var_kind = H.elem_type(coll_kind)
                else:
                    var_kind = None
            benv, bstack = dict(env), dict(stack)
            benv[st[2]] = var_kind
            bstack[st[2]] = self._binding(scope, st[2], var_kind)
            if st[-1] is not None:
                ienv = dict(benv); ienv["seen"] = "number"
                istack = dict(bstack)
                istack["seen"] = self._binding(scope, "seen", "number")
                self._walk_expr(st[-1], ienv, istack, scope, "truth")
            self._walk_block(st[-2], benv, bstack, scope)
        elif t == "for_cond":
            self._walk_expr(st[2], env, stack, scope, "truth")
            if st[4] is not None:
                ienv = dict(env); ienv["seen"] = "number"
                istack = dict(stack)
                istack["seen"] = self._binding(scope, "seen", "number")
                self._walk_expr(st[4], ienv, istack, scope, "truth")
            self._walk_block(st[3], dict(env), dict(stack), scope)
        elif t == "ret":
            if st[2] is not None:
                expect = self.analysis_ret_expect[-1] \
                    if self.analysis_ret_expect else None
                kind = self._walk_expr(st[2], env, stack, scope, expect)
                if self.analysis_ret_kinds:
                    self.analysis_ret_kinds[-1].append(kind)
        elif t == "expr_stmt":
            self._walk_expr(st[2], env, stack, scope, None)

    def _variant_kind(self, variant):
        for ename, variants in self.enums.items():
            if any(v == variant for v, _p in variants):
                return self.humble_kind(("named", ename))
        return None

    def _walk_expr(self, e, env, stack, scope, expect):
        t = e[0]
        # a whole number used where a Tok float is expected converts
        # (emission does the converting; the walk just reports the
        # float kind).  A float where a whole number is expected is
        # named at emission, where the context is certain.
        convert_to_float = self.is_float_kind(expect) and \
            self.type_of(e, env) in ("number", "byte")
        kind = self._walk_expr_inner(e, env, stack, scope, expect)
        return self.float_kind if convert_to_float else kind

    def _walk_expr_inner(self, e, env, stack, scope, expect):
        t = e[0]
        if t == "num":
            return "number"
        if t == "float":
            self.float_used = True
            return self.float_kind
        if t == "str":
            return "text"
        if t == "char":
            return "byte"
        if t == "bool":
            return "truth"
        if t == "name":
            name = e[2]
            if name in stack and not self.bindings.get(
                    stack[name], {}).get("is_global"):
                return env.get(name)
            if name in self.global_kinds or \
                    any(g[2] == name for g in self.globals):
                self.scope_global_refs.setdefault(scope, set()).add(name)
                return self.global_kinds.get(name)
            if name in self.fns:
                self.scope_wrappers.setdefault(scope, set()).add(name)
                return self._wrapper_kind(name)
            kind = self._variant_kind(name)
            if kind:
                return kind
            if name in self.BUILTIN_NAMES or name.startswith("humble_"):
                return None
            raise TranspileError(
                f"Tok name {name!r} is not defined here.")
        if t == "closure":
            return self._walk_closure(e, env, stack, scope, expect)
        if t == "unary":
            inner_kind = self._walk_expr(
                e[3], env, stack, scope,
                "truth" if e[2] == "!" else None)
            if e[2] == "!":
                return "truth"
            return inner_kind if self.is_float_kind(inner_kind) \
                else "number"
        if t == "bin":
            op = e[2]
            if op in ("&", "|", "^", "<<", ">>"):
                # bitwise lane: still walk operands so other errors and
                # captures are seen; emission raises the named error
                self._walk_expr(e[3], env, stack, scope, "number")
                self._walk_expr(e[4], env, stack, scope, "number")
                return "number"
            if op in ("&&", "||"):
                self._walk_expr(e[3], env, stack, scope, "truth")
                self._walk_expr(e[4], env, stack, scope, "truth")
                return "truth"
            if op in ("==", "!=", "<", "<=", ">", ">="):
                lk = self._walk_expr(e[3], env, stack, scope, None)
                self._walk_expr(e[4], env, stack, scope,
                                None if lk in ("number", "byte") else lk)
                return "truth"
            lk = self._walk_expr(e[3], env, stack, scope, None)
            rk = self._walk_expr(e[4], env, stack, scope,
                                 "text" if lk == "text" and op == "+"
                                 else lk if self.is_float_kind(lk)
                                 else None)
            if self.is_float_kind(lk) or self.is_float_kind(rk):
                return self.float_kind
            if op == "+" and (lk == "text" or rk == "text"):
                return "text"
            return "number"
        if t == "index":
            bk = self._walk_expr(e[2], env, stack, scope, None)
            self._walk_expr(e[3], env, stack, scope, "number")
            if bk == "text":
                return "byte"
            if bk and H.is_list_type(bk):
                return H.elem_type(bk)
            return None
        if t == "field":
            if e[2][0] == "name" and e[2][2] in self.enums and \
                    e[2][2] not in stack:
                return self.humble_kind(("named", e[2][2]))
            bk = self._walk_expr(e[2], env, stack, scope, None)
            if bk and H.is_record_type(bk):
                rname = bk[len("record "):]
                for f, ft in self.structs.get(rname, []):
                    if f == e[3]:
                        return self.humble_kind(ft)
            return None
        if t == "array":
            elem = H.elem_type(expect) if expect and \
                H.is_list_type(expect) else None
            if elem is None:
                for item in e[2]:
                    ik = self.type_of(item, env)
                    if self.is_float_kind(ik):
                        elem = ik
                        break
                    if ik and elem is None:
                        elem = ik
            for item in e[2]:
                ik = self._walk_expr(item, env, stack, scope, elem)
                if elem is None:
                    elem = ik
            if elem == "byte":
                return "text"
            return f"list of {elem}" if elem else expect
        if t == "struct_lit":
            ftypes = dict(self.structs.get(e[2], []))
            for f, v in e[3]:
                self._walk_expr(
                    v, env, stack, scope,
                    self.humble_kind(ftypes[f]) if f in ftypes else None)
            return f"record {e[2]}"
        if t == "variant":
            ename = e[2][2] if e[2][0] == "name" else None
            payload = dict(self.enums.get(ename, [])).get(e[3]) \
                if ename else None
            for a in e[4]:
                self._walk_expr(a, env, stack, scope,
                                self.humble_kind(payload)
                                if payload is not None else None)
            return self.humble_kind(("named", ename)) if ename in \
                self.enums else None
        if t == "match":
            subj_kind = self._walk_expr(e[2], env, stack, scope, None)
            result = None
            for pat, arm in e[3]:
                benv, bstack = dict(env), dict(stack)
                if pat[0] == "variant_pat" and pat[4] and pat[4] != "_":
                    bkind = self._match_binding_kind(subj_kind, pat)
                    benv[pat[4]] = bkind
                    bstack[pat[4]] = self._binding(scope, pat[4], bkind)
                if arm[0] == "block":
                    self._walk_block(arm[1], benv, bstack, scope)
                else:
                    ak = self._walk_expr(arm[1], benv, bstack, scope,
                                         expect)
                    if result is None:
                        result = ak
            return result if result is not None else expect
        if t == "propagate":
            inner_expect = f"outcome {expect}" if expect else None
            ik = self._walk_expr(e[2], env, stack, scope, inner_expect)
            if ik and H.is_outcome_type(ik):
                return H.inner_type(ik)
            return expect
        if t == "call":
            return self._walk_call(e, env, stack, scope, expect)
        return None

    def _match_binding_kind(self, subj_kind, pat):
        variant = pat[3]
        if subj_kind and H.is_maybe_type(subj_kind):
            return H.inner_type(subj_kind) if variant == "Some" else None
        if subj_kind and H.is_outcome_type(subj_kind):
            if variant in ("Ok", "Worked"):
                return H.inner_type(subj_kind)
            return "number" if variant == "Err" else "text"
        if subj_kind and H.is_record_type(subj_kind):
            rname = subj_kind[len("record "):]
            payload = dict(self.enums.get(rname, [])).get(variant)
            if payload is not None:
                return self.humble_kind(payload)
        if pat[2] and pat[2] in self.enums:
            payload = dict(self.enums[pat[2]]).get(variant)
            if payload is not None:
                return self.humble_kind(payload)
        return None

    def _wrapper_kind(self, name):
        if name not in self.wrappers:
            param_kinds, ret_kind = self.fn_sigs[name]
            kind = self.closure_kind(tuple(param_kinds), ret_kind)
            shape = self.shape_of_kind(kind)
            info = {"cid": f"fn:{name}", "fn": name, "params": [],
                    "param_kinds": list(param_kinds), "ret": ret_kind,
                    "body": None, "captures": [], "shape": shape,
                    "kind": kind, "needs_globals": False,
                    "scope": f"fn:{name}"}
            self.wrappers[name] = info
            shape["closures"].append(info)
        return self.wrappers[name]["kind"]

    def _walk_call(self, e, env, stack, scope, expect):
        callee, args = e[2], e[3]
        if callee[0] == "name" and callee[2] not in stack:
            name = callee[2]
            if name in self.fns and not name.startswith("humble_"):
                self.scope_calls.setdefault(scope, set()).add(name)
                param_kinds, ret_kind = self.fn_sigs[name]
                for i, a in enumerate(args):
                    if a[0] == "name" and a[2] in stack:
                        self.call_args.append(
                            (scope, "fn", name, i, stack[a[2]]))
                    root = self._root_name(a)
                    if root in stack:
                        self.call_arg_roots.append(
                            (scope, "fn", name, i, stack[root]))
                    self._walk_expr(
                        a, env, stack, scope,
                        param_kinds[i] if i < len(param_kinds) else None)
                return ret_kind
            if name == "len":
                self._walk_expr(args[0], env, stack, scope, None)
                return "number"
            if name == "alloc":
                if len(args) > 1:
                    self._walk_expr(args[1], env, stack, scope, "number")
                if args and args[0][0] == "type_arg":
                    return self.humble_kind(("slice", args[0][2]))
                return None
            if name == "sub":
                bk = self._walk_expr(args[0], env, stack, scope, None)
                for a in args[1:]:
                    self._walk_expr(a, env, stack, scope, "number")
                return bk
            if name in ("print", "eprint"):
                for a in args:
                    self._walk_expr(a, env, stack, scope, None)
                return None
            if name in ("i64", "i32"):
                self._walk_expr(args[0], env, stack, scope, None)
                return "number"
            if name == "u8":
                self._walk_expr(args[0], env, stack, scope, None)
                return "byte"
            if name == "ok":
                inner = H.inner_type(expect) if expect and \
                    H.is_outcome_type(expect) else None
                ak = self._walk_expr(args[0], env, stack, scope, inner)
                return f"outcome {ak}" if ak else expect
            if name == "err":
                self._walk_expr(args[0], env, stack, scope, "number")
                return expect
            if name in ("each", "sum"):
                coll = self._walk_expr(args[0], env, stack, scope, None)
                if name == "sum" and coll and H.is_list_type(coll) and \
                        self.is_float_kind(H.elem_type(coll)):
                    return self.float_kind
                return "number"
            if name in self.BUILTIN_NAMES or name.startswith("humble_"):
                for a in args:
                    if a[0] != "type_arg":
                        self._walk_expr(a, env, stack, scope, None)
                return self.type_of(e, env)
        callee_kind = self._walk_expr(callee, env, stack, scope, None)
        shape = self.shape_of_kind(callee_kind)
        if shape is not None:
            for i, a in enumerate(args):
                if a[0] == "name" and a[2] in stack:
                    self.call_args.append(
                        (scope, "shape", shape["id"], i, stack[a[2]]))
                root = self._root_name(a)
                if root in stack:
                    self.call_arg_roots.append(
                        (scope, "shape", shape["id"], i, stack[root]))
                self._walk_expr(
                    a, env, stack, scope,
                    shape["params"][i] if i < len(shape["params"]) else None)
            return shape["ret"]
        for a in args:
            if a[0] != "type_arg":
                self._walk_expr(a, env, stack, scope, None)
        return None

    def _walk_closure(self, e, env, stack, scope, expect):
        _tag, _line, params, ret_type, _io, body, cid = e
        expect_shape = self.shape_of_kind(expect)
        param_kinds = []
        for i, (pname, ptype) in enumerate(params):
            if ptype is not None:
                kind = self.humble_kind(ptype)
            elif expect_shape is not None and \
                    i < len(expect_shape["params"]):
                kind = expect_shape["params"][i]
            else:
                kind = self._usage_kind(pname, body)
                if kind == "unknown":
                    raise TranspileError(
                        f"Tok closure parameter {pname!r} has no type "
                        "note and its kind cannot be told from how it is "
                        "used; add a type like fn(x:i64).")
                kind = kind or "number"
            param_kinds.append(kind)
        ret_kind = self.humble_kind(ret_type) if ret_type is not None \
            else expect_shape["ret"] if expect_shape is not None else None
        closure_scope = f"closure{cid}"
        self.scope_closures.setdefault(scope, set()).add(cid)
        free = self._free_block(body, {p for p, _t in params}, [])
        captures = []
        for name in free:
            if name in stack and not self.bindings.get(
                    stack[name], {}).get("is_global"):
                kind = env.get(name)
                if kind is None:
                    # self-capture: kind is this closure's own shape,
                    # filled in below
                    source = self.bindings.get(stack[name], {})
                    if not source.get("self_decl"):
                        kind = self._usage_kind(name, body)
                        if kind in (None, "unknown"):
                            raise TranspileError(
                                f"the kind of captured Tok variable "
                                f"{name!r} cannot be told here.")
                source_info = self.bindings.get(stack[name], {})
                captures.append(
                    {"name": name, "kind": kind, "source": stack[name],
                     "boxed": False,
                     "self_capture": bool(source_info.get("self_decl"))
                     and kind is None})
                self.bindings[stack[name]]["captured_by"].add(cid)
                self.scope_binding_names.setdefault(
                    closure_scope, set()).add(name)
            elif any(g[2] == name for g in self.globals):
                self.scope_global_refs.setdefault(
                    closure_scope, set()).add(name)
            elif name in self.fns:
                self.scope_wrappers.setdefault(
                    closure_scope, set()).add(name)
                self._wrapper_kind(name)
            elif name in self.BUILTIN_NAMES or name in self.structs or \
                    name in self.enums or self._variant_kind(name) or \
                    name.startswith("humble_"):
                continue
            else:
                raise TranspileError(
                    f"Tok closure captures {name!r}, which is not "
                    "defined where the closure is made.")
        info = {"cid": cid, "fn": None,
                "params": [p for p, _t in params],
                "param_kinds": param_kinds, "ret": ret_kind,
                "body": body, "captures": captures, "shape": None,
                "kind": None, "needs_globals": False,
                "scope": closure_scope, "creating_scope": scope}
        self.closures[cid] = info
        benv, bstack = {}, {}
        for cap in captures:
            benv[cap["name"]] = cap["kind"]
            bstack[cap["name"]] = self._binding(
                closure_scope, cap["name"], cap["kind"],
                source=cap["source"], is_capture=True, cid=cid)
        for (pname, _t), kind in zip(params, param_kinds):
            benv[pname] = kind
            bstack[pname] = self._binding(
                closure_scope, pname, kind, is_param=True)
        self.analysis_ret_expect.append(ret_kind)
        self.analysis_ret_kinds.append([])
        self._walk_block(body, benv, bstack, closure_scope)
        self.analysis_ret_expect.pop()
        collected = self.analysis_ret_kinds.pop()
        if ret_kind is None:
            for kind in collected:
                if kind is not None:
                    ret_kind = kind
                    break
        info["ret"] = ret_kind
        kind = self.closure_kind(tuple(param_kinds), ret_kind)
        info["kind"] = kind
        info["shape"] = self.shape_of_kind(kind)
        info["shape"]["closures"].append(info)
        for cap in captures:
            if cap["kind"] is None:
                cap["kind"] = kind
                self.bindings[(closure_scope, cap["name"])]["kind"] = kind
        return kind

    def _finish_analysis(self):
        # who needs the globals box, transitively?
        scopes = set(self.scope_calls) | set(self.scope_wrappers) | \
            set(self.scope_global_refs) | set(self.scope_closures)
        scopes.update(self.fns)
        scopes.update(info["scope"] for info in self.closures.values())
        needs = {s: bool(self.scope_global_refs.get(s)) and s != "main"
                 for s in scopes}
        changed = True
        while changed:
            changed = False
            for s in scopes:
                if needs.get(s):
                    continue
                hit = any(needs.get(c)
                          for c in self.scope_calls.get(s, ())) or \
                    any(needs.get(c)
                        for c in self.scope_wrappers.get(s, ())) or \
                    any(needs.get(self.closures[c]["scope"])
                        for c in self.scope_closures.get(s, ())
                        if c in self.closures)
                if hit:
                    needs[s] = True
                    changed = True
        self.fn_needs_globals = {name: bool(needs.get(name))
                                 for name in self.fns}
        for info in self.closures.values():
            info["needs_globals"] = bool(needs.get(info["scope"]))
        for name, info in self.wrappers.items():
            info["needs_globals"] = self.fn_needs_globals.get(name, False)
        self.globals_boxed = any(self.fn_needs_globals.values()) or \
            any(info["needs_globals"] for info in self.closures.values())
        if self.globals_boxed:
            record = "HumbleGlobals"
            while record in self.structs or record in self.enums:
                record += "Value"
            self.globals_record = record
            var = "humble_globals"
            n = 2
            while var in self.all_names:
                var = f"humble_globals_{n}"
                n += 1
            self.globals_var = var
            self.all_names.add(var)
        # boxed bindings (captured and mutated through the capture)
        # and writeback parameters (a list/text parameter whose
        # elements are changed: the caller's variable must see the
        # rebuilt list, so it is passed as a Humble changeable
        # parameter and written back).  The two interact -- a capture
        # passed to a writeback parameter must be boxed, and a boxed
        # list/text parameter is a writeback parameter -- so iterate.
        capture_infos = [(info, cap)
                         for info in self.closures.values()
                         for cap in info["captures"]]
        self.writeback_params = {name: set() for name in self.fns}
        for shape in self.shapes.values():
            shape["writeback"] = set()

        def callee_writeback(kind, callee, index):
            if kind == "fn":
                return index in self.writeback_params.get(callee, ())
            shape = self.shape_by_id.get(callee)
            return shape is not None and index in shape["writeback"]

        def is_slice_kind(kind):
            return kind == "text" or \
                (kind is not None and H.is_list_type(kind))

        changed = True
        while changed:
            before = (set(self.boxed_bindings),
                      tuple(cap["boxed"] for _i, cap in capture_infos),
                      {k: set(v) for k, v in
                       self.writeback_params.items()},
                      {sid: set(sh["writeback"])
                       for sid, sh in self.shape_by_id.items()})
            for info, cap in capture_infos:
                cap_binding = self.bindings[(info["scope"], cap["name"])]
                source = self.bindings.get(cap["source"], {})
                if cap.get("self_capture"):
                    cap["boxed"] = True
                if info["scope"] in cap_binding["assigned_in"]:
                    cap["boxed"] = True
                if info["scope"] in cap_binding["mutated_in"] and \
                        not (cap["kind"] and
                             H.is_record_type(cap["kind"])):
                    cap["boxed"] = True
                if is_slice_kind(cap["kind"]) and \
                        cap["source"][0] in source.get("mutated_in", ()):
                    cap["boxed"] = True
                for scope, kind, callee, index, binding in self.call_args:
                    if binding == (info["scope"], cap["name"]) and \
                            callee_writeback(kind, callee, index):
                        cap["boxed"] = True
            for info, cap in capture_infos:
                source = self.bindings.get(cap["source"], {})
                if cap["boxed"]:
                    self.boxed_bindings.add(cap["source"])
                if cap["source"] in self.boxed_bindings:
                    cap["boxed"] = True
                if cap["boxed"] and source.get("is_capture"):
                    outer = self.closures.get(source.get("cid"))
                    if outer is not None:
                        for ocap in outer["captures"]:
                            if ocap["name"] == cap["name"]:
                                ocap["boxed"] = True
            for name, decl in self.fns.items():
                if name == "main":
                    continue
                for i, (pname, _t) in enumerate(decl[3]):
                    if pname in self.changeable_params.get(name, set()):
                        continue
                    binding = self.bindings.get((name, pname), {})
                    if is_slice_kind(binding.get("kind")) and \
                            (name in binding.get("mutated_in", ())
                             or (name, pname) in self.boxed_bindings):
                        self.writeback_params[name].add(i)
            for shape in self.shapes.values():
                for info in shape["closures"]:
                    if info["fn"] is not None:
                        shape["writeback"].update(
                            self.writeback_params.get(info["fn"], ()))
                        continue
                    for i, pname in enumerate(info["params"]):
                        binding = self.bindings.get(
                            (info["scope"], pname), {})
                        if is_slice_kind(binding.get("kind")) and \
                                (info["scope"] in
                                 binding.get("mutated_in", ())
                                 or (info["scope"], pname)
                                 in self.boxed_bindings):
                            shape["writeback"].add(i)
            for scope, kind, callee, index, binding in self.call_args:
                if not callee_writeback(kind, callee, index):
                    continue
                info = self.bindings.get(binding, {})
                if not info.get("is_param") or \
                        not is_slice_kind(info.get("kind")):
                    continue
                if scope in self.fns and scope != "main":
                    params = [p for p, _t in self.fns[scope][3]]
                    if binding[1] in params:
                        self.writeback_params[scope].add(
                            params.index(binding[1]))
                elif scope.startswith("closure"):
                    cid = int(scope[len("closure"):])
                    closure = self.closures.get(cid)
                    if closure is not None and \
                            binding[1] in closure["params"]:
                        closure["shape"]["writeback"].add(
                            closure["params"].index(binding[1]))
            after = (set(self.boxed_bindings),
                     tuple(cap["boxed"] for _i, cap in capture_infos),
                     {k: set(v) for k, v in
                      self.writeback_params.items()},
                     {sid: set(sh["writeback"])
                      for sid, sh in self.shape_by_id.items()})
            changed = before != after
        # a variable passed to a writeback parameter is changed by the
        # call, so its declaration must be changeable
        for scope, kind, callee, index, binding in \
                self.call_args + self.call_arg_roots:
            if callee_writeback(kind, callee, index):
                info = self.bindings.get(binding)
                if info is not None:
                    info["mutated_in"].add(scope)
        for key in self.boxed_bindings:
            info = self.bindings.get(key, {})
            if info.get("changeable_marker"):
                raise TranspileError(
                    f"Tok closure captures changeable parameter "
                    f"{key[1]!r} and changes it; that combination has "
                    "no Humble mapping yet.")
            self.box_names[key] = self.fresh_in_scope(
                key[0], self.rename(key[1]) + "_box")
        for info, cap in capture_infos:
            if cap["boxed"]:
                self.capture_box_names[(info["cid"], cap["name"])] = \
                    self.fresh_in_scope(
                        info["scope"], self.rename(cap["name"]) + "_box")
        self.box_kinds = {self.bindings[k]["kind"]
                          for k in self.boxed_bindings
                          if self.bindings.get(k, {}).get("kind")}
        for fname, indices in self.writeback_params.items():
            for i in indices:
                self.box_kinds.add(self.fn_sigs[fname][0][i])
        for shape in self.shapes.values():
            for i in shape.get("writeback", ()):
                self.box_kinds.add(shape["params"][i])
        # shape capture fields (union over closures of the shape;
        # unused fields hold nothing)
        for shape in self.shapes.values():
            fields = []
            for idx, info in enumerate(shape["closures"]):
                info["dispatch_id"] = idx + 1
                for cap in info["captures"]:
                    storage = self.box_kind(cap["kind"]) \
                        if cap["boxed"] else cap["kind"]
                    fields.append((f"cap_{san_kind(str(info['cid']))}_{cap['name']}",
                                   storage, info["cid"], cap["name"]))
                if info["needs_globals"]:
                    fields.append((f"cap_{san_kind(str(info['cid']))}_globals",
                                   f"record {self.globals_record}",
                                   info["cid"], None))
            shape["fields"] = fields
            taken = set()
            for info in shape["closures"]:
                taken.update(self.scope_binding_names.get(
                    info["scope"], ()))
                taken.update(c["name"] for c in info["captures"])
            shape["closure_param"] = "closure_value"
            n = 2
            while shape["closure_param"] in taken:
                shape["closure_param"] = f"closure_value_{n}"
                n += 1
            shape["arg_names"] = []
            for i in range(len(shape["params"])):
                arg = f"humble_arg{i + 1}"
                n = 2
                while arg in taken:
                    arg = f"humble_arg{i + 1}_{n}"
                    n += 1
                shape["arg_names"].append(arg)

    # -- variable places / value copying ------------------------------------
    def globals_ref(self):
        if self.in_contract:
            return getattr(self, "contract_globals_var", self.globals_var)
        return self.globals_var

    def is_global(self, name):
        return any(g[2] == name for g in self.globals)

    def var_expr(self, name, env):
        if name == "result":
            return "the result"
        if self.in_contract and name in self.contract_name_map:
            return self.contract_name_map[name]
        if name in self.current_captures:
            cap = self.current_captures[name]
            if cap["boxed"]:
                box = self.capture_box_names[(self.current_cid, name)]
                return f"{box}'s value"
            return self.rename(name)
        if (self.current_scope, name) in self.boxed_bindings:
            return f"{self.box_names[(self.current_scope, name)]}'s value"
        if self.globals_boxed and self.is_global(name):
            return f"{self.globals_ref()}'s {self.rename(name)}"
        if name in self.local_name_map:
            return self.local_name_map[name]
        return self.rename(name)

    def plain_place_name(self, name):
        """Humble name to `set` directly, or None if it is a field place."""
        if name in self.current_captures:
            if self.current_captures[name]["boxed"]:
                return None
            return self.rename(name)
        if (self.current_scope, name) in self.boxed_bindings:
            return None
        if self.globals_boxed and self.is_global(name):
            return None
        return self.local_name_map.get(name, self.rename(name))

    def maybe_copy(self, rendered, e, kind):
        # Tok structs/enums copy by value; Humble records are shared.
        # Copy when an existing place flows into a new binding/field/
        # element/return.  Fresh constructions and call results are
        # already new values.  Slices and closures stay shared.
        if e[0] == "field" and e[2][0] == "name" and \
                e[2][2] in self.enums:
            return rendered  # a variant construction, already fresh
        if kind and (H.is_record_type(kind) or H.is_maybe_type(kind)
                     or H.is_outcome_type(kind)) and \
                e[0] in ("name", "field", "index"):
            if H.is_record_type(kind) and \
                    kind[len("record "):] == self.globals_record:
                return rendered
            copied = f"{self.copy_helper(kind)}({rendered})"
            if H.is_record_type(kind) and self.struct_invariant(
                    kind[len("record "):]) is not None:
                checker = self.invariant_checker(kind[len("record "):])
                return f"{checker}({copied})"
            return copied
        return rendered

    def copy_helper(self, kind):
        name = self.helper_name(f"humble_copy_{san_kind(kind)}")
        if name in self.generated_tasks:
            return name
        self.generated_tasks[name] = ""  # placeholder for recursion
        if self.is_float_kind(kind):
            self.generated_tasks[name] = f"""to {name} a value as {self.float_record}:
    give back (a {self.float_record} with num value's num and den value's den)
done"""
        elif H.is_record_type(kind):
            rname = kind[len("record "):]
            if rname in self.structs:
                fields = []
                for fname, ftype in self.structs[rname]:
                    fkind = self.humble_kind(ftype)
                    value = f"value's {self.rename(fname)}"
                    if H.is_record_type(fkind) or \
                            H.is_maybe_type(fkind) or \
                            H.is_outcome_type(fkind):
                        value = f"{self.copy_helper(fkind)}({value})"
                    fields.append(f"{self.rename(fname)} {value}")
                body = (f"    give back (a {rname} with "
                        + " and ".join(fields) + ")")
            else:  # payload enum record
                fields = ["kind value's kind"]
                for vname, payload in self.enums[rname]:
                    if payload is None:
                        continue
                    fkind = self.humble_kind(payload)
                    fname = f"{self.case_name(rname, vname)}_value"
                    value = f"value's {fname}"
                    if H.is_record_type(fkind) or \
                            H.is_maybe_type(fkind) or \
                            H.is_outcome_type(fkind):
                        value = f"{self.copy_helper(fkind)}({value})"
                    fields.append(f"{fname} {value}")
                body = (f"    give back (a {rname} with "
                        + " and ".join(fields) + ")")
            self.generated_tasks[name] = f"""to {name} a value as {rname}:
{body}
done"""
        elif H.is_maybe_type(kind):
            inner = H.inner_type(kind)
            copied = f"{self.copy_helper(inner)}(humble_item)" if \
                H.is_record_type(inner) or H.is_maybe_type(inner) or \
                H.is_outcome_type(inner) else "humble_item"
            self.generated_tasks[name] = f"""to {name} a value as {self.kind_words(kind)}:
    changeable result_value as {self.kind_words(kind)} be nothing
    when value is:
        some humble_item:
            set result_value to some ({copied})
        nothing:
            set result_value to nothing
    done
    give back result_value
done"""
        elif H.is_outcome_type(kind):
            inner = H.inner_type(kind)
            copied = f"{self.copy_helper(inner)}(humble_item)" if \
                H.is_record_type(inner) or H.is_maybe_type(inner) or \
                H.is_outcome_type(inner) else "humble_item"
            self.generated_tasks[name] = f"""to {name} a value as {self.kind_words(kind)}:
    changeable result_value as {self.kind_words(kind)} be failed ("")
    when value is:
        worked humble_item:
            set result_value to worked ({copied})
        failed problem:
            set result_value to failed problem
    done
    give back result_value
done"""
        return name

    def byte_table(self):
        # printable ASCII, codes 32..126 (letter 1 is code 32)
        return esc("".join(chr(i) for i in range(32, 127)))

    def byte_of_helper(self):
        name = self.helper_name("humble_byte_of")
        if name not in self.generated_tasks:
            self.generated_tasks[name] = f"""to {name} a ch as text:
    needs length of ch is at most 1
    if ch is empty:
        give back 0
    done
    if ch is "\\n":
        give back 10
    done
    if ch is "\\t":
        give back 9
    done
    if ch is "\\r":
        give back 13
    done
    repeat with i from 1 to 95:
        if letter i of "{self.byte_table()}" is ch:
            give back i + 31
        done
    done
    give back {name}(ch + "x")
done"""
        return name

    def char_of_helper(self):
        name = self.helper_name("humble_char_of")
        if name not in self.generated_tasks:
            byte_of = self.byte_of_helper()
            self.generated_tasks[name] = f"""to {name} a code:
    if code is 0:
        give back ""
    done
    if code is 10:
        give back "\\n"
    done
    if code is 9:
        give back "\\t"
    done
    if code is 13:
        give back "\\r"
    done
    if code is at least 32 and code is at most 126:
        changeable place be code - 31
        give back letter place of "{self.byte_table()}"
    done
    let stop be {byte_of}("xx")
    give back ""
done"""
        return name

    def set_letter_helper(self):
        name = self.helper_name("humble_set_letter")
        if name not in self.generated_tasks:
            self.generated_tasks[name] = f"""to {name} a word as text and a place and a letter_value as text:
    needs length of letter_value is at most 1
    changeable before_end be place - 1
    changeable after_start be place + 1
    changeable word_length be length of word
    give back letters 1 to before_end of word + letter_value + letters after_start to word_length of word
done"""
        return name

    def text_order_helper(self):
        name = self.helper_name("humble_text_order")
        if name not in self.generated_tasks:
            byte_of = self.byte_of_helper()
            self.generated_tasks[name] = f"""to {name} a left as text and a right as text:
    changeable i be 1
    repeat while i is at most length of left and i is at most length of right:
        let left_code be {byte_of}(letter i of left)
        let right_code be {byte_of}(letter i of right)
        if left_code is less than right_code:
            give back 0 - 1
        done
        if left_code is more than right_code:
            give back 1
        done
        set i to i + 1
    done
    if length of left is less than length of right:
        give back 0 - 1
    done
    if length of left is more than length of right:
        give back 1
    done
    give back 0
done"""
        return name

    def sum_helper(self, elem_kind):
        name = self.helper_name(f"humble_sum_{san_kind(elem_kind)}")
        if name not in self.generated_tasks:
            if self.is_float_kind(elem_kind):
                add = self.float_helper("add")
                zero = f"{self.float_helper('make')}(0, 1)"
                self.generated_tasks[name] = f"""to {name} a items as list of {self.kind_words(elem_kind)}:
    changeable total as {self.float_record} be {zero}
    for each humble_element in items:
        set total to {add}(total, humble_element)
    done
    give back total
done"""
            else:
                self.generated_tasks[name] = f"""to {name} a items as list of {self.kind_words(elem_kind)}:
    changeable total be 0
    for each humble_element in items:
        set total to total + humble_element
    done
    give back total
done"""
        return name

    def each_helper(self, op, elem_kind):
        word = {"==": "eq", "!=": "ne", "<": "lt", "<=": "le",
                ">": "gt", ">=": "ge"}[op]
        name = self.helper_name(
            f"humble_each_{word}_{san_kind(elem_kind)}")
        if name not in self.generated_tasks:
            if self.is_float_kind(elem_kind):
                neg = {"==": "ne", "!=": "eq", "<": "ge",
                       "<=": "gt", ">": "le", ">=": "lt"}[op]
                # float eq is a helper; ne is not-eq
                if neg == "ne":
                    bad = (f"not ({self.float_helper('eq')}"
                           f"(humble_element, bound))")
                else:
                    bad = (f"{self.float_helper(neg)}"
                           f"(humble_element, bound)")
                bound_note = f" as {self.float_record}"
            else:
                bad = {"==": "humble_element is not bound",
                       "!=": "humble_element is bound",
                       "<": "humble_element is at least bound",
                       "<=": "humble_element is more than bound",
                       ">": "humble_element is at most bound",
                       ">=": "humble_element is less than bound"}[op]
                bound_note = ""
            self.generated_tasks[name] = f"""to {name} a items as list of {self.kind_words(elem_kind)} and a bound{bound_note}:
    for each humble_element in items:
        if {bad}:
            give back no
        done
    done
    give back yes
done"""
        return name

    def eq_helper(self, kind):
        if self.is_float_kind(kind):
            return self.float_helper("eq")
        if H.is_list_type(kind):
            return self.list_eq_helper(H.elem_type(kind))
        name = self.helper_name(f"humble_eq_value_{san_kind(kind)}")
        if name in self.generated_tasks:
            return name
        self.generated_tasks[name] = ""
        if H.is_record_type(kind):
            rname = kind[len("record "):]
            parts = []
            if rname in self.structs:
                field_kinds = [(self.rename(f), self.humble_kind(t))
                               for f, t in self.structs[rname]]
            else:
                field_kinds = [("kind", None)]
                for vname, payload in self.enums[rname]:
                    if payload is not None:
                        field_kinds.append(
                            (f"{self.case_name(rname, vname)}_value",
                             self.humble_kind(payload)))
            for fname, fkind in field_kinds:
                if fkind and fkind.startswith("closure "):
                    raise TranspileError(
                        "Tok equality on a struct with a closure field "
                        "has no Humble mapping yet.")
                if fkind and (H.is_list_type(fkind)
                              or H.is_record_type(fkind)
                              or H.is_maybe_type(fkind)
                              or H.is_outcome_type(fkind)):
                    parts.append(
                        f"{self.eq_helper(fkind)}(left's {fname}, "
                        f"right's {fname})")
                else:
                    parts.append(f"left's {fname} is right's {fname}")
            self.generated_tasks[name] = f"""to {name} a left as {rname} and a right as {rname}:
    give back ({' and '.join(parts) if parts else 'yes'})
done"""
        elif H.is_maybe_type(kind) or H.is_outcome_type(kind):
            inner = H.inner_type(kind)
            if H.is_list_type(inner) or H.is_record_type(inner) or \
                    H.is_maybe_type(inner) or H.is_outcome_type(inner):
                same = f"{self.eq_helper(inner)}(left_item, right_item)"
            else:
                same = "left_item is right_item"
            if H.is_maybe_type(kind):
                self.generated_tasks[name] = f"""to {name} a left as {self.kind_words(kind)} and a right as {self.kind_words(kind)}:
    changeable result_value be no
    when left is:
        some left_item:
            when right is:
                some right_item:
                    set result_value to {same}
                nothing:
                    set result_value to no
            done
        nothing:
            when right is:
                some right_item:
                    set result_value to no
                nothing:
                    set result_value to yes
            done
    done
    give back result_value
done"""
            else:
                self.generated_tasks[name] = f"""to {name} a left as {self.kind_words(kind)} and a right as {self.kind_words(kind)}:
    changeable result_value be no
    when left is:
        worked left_item:
            when right is:
                worked right_item:
                    set result_value to {same}
                failed right_problem:
                    set result_value to no
            done
        failed left_problem:
            when right is:
                worked right_item:
                    set result_value to no
                failed right_problem:
                    set result_value to left_problem is right_problem
            done
    done
    give back result_value
done"""
        return name

    def closure_construction(self, info, env):
        shape = info["shape"]
        fields = [f"id {info['dispatch_id']}"]
        own = {}
        for cap in info["captures"]:
            own[cap["name"]] = cap
        for fname, _storage, cid, cap_name in shape["fields"]:
            if cid != info["cid"]:
                fields.append(f"{fname} nothing")
            elif cap_name is None:
                fields.append(f"{fname} some ({self.globals_ref()})")
            else:
                cap = own[cap_name]
                if cap["boxed"]:
                    if cap_name in self.current_captures and \
                            self.current_captures[cap_name]["boxed"]:
                        value = self.capture_box_names[
                            (self.current_cid, cap_name)]
                    elif (self.current_scope, cap_name) in \
                            self.boxed_bindings:
                        value = self.box_names[
                            (self.current_scope, cap_name)]
                    else:
                        raise TranspileError(
                            f"captured Tok variable {cap_name!r} is "
                            "changed inside a closure but its box is not "
                            "available where the closure is made.")
                else:
                    value = self.maybe_copy(
                        self.var_expr(cap_name, env),
                        ("name", 0, cap_name), cap["kind"])
                fields.append(f"{fname} some ({value})")
        return f"(a {shape['record']} with " + " and ".join(fields) + ")"

    # -- expression emission -------------------------------------------------
    def bit_helper(self, name):
        """Register a generated bitwise/wrapping helper task (and
        the helpers it calls) for emission; return its name."""
        if name not in self.generated_tasks:
            self.generated_tasks[name] = BIT_HELPER_TASKS[name]
            for dep in BIT_HELPER_DEPS[name]:
                self.bit_helper(dep)
        return name

    def expr(self, e, env, expect=None):
        t = e[0]
        # a whole number used where a Tok float is expected converts;
        # a float used where a whole number is expected is a Tok type
        # error unless written i64(...) -- name it, never truncate
        if expect is not None:
            actual = self.type_of(e, env)
            if self.is_float_kind(expect) and \
                    actual in ("number", "byte"):
                return self.as_float(self.expr(e, env), actual)
            if expect == "number" and self.is_float_kind(actual):
                raise TranspileError(
                    "a Tok float (f64) value is used where a whole "
                    "number is needed; convert it with i64(...) first.")
        if expect == "number" and t == "char" and len(e[2]) == 1:
            return str(ord(e[2]))  # Tok char is a byte value
        if expect == "number" and t not in ("str", "char") and \
                self.type_of(e, env) == "text":
            # a byte of text is a one-letter text in Humble; where
            # Tok wants the number, look the byte value up
            return (f"{self.bit_helper('humble_byte_value')}"
                    f"({self.expr(e, env)})")
        if t == "num":
            # Tok literals are i64 and wrap; 9223372036854775808 is
            # the smallest i64, 0xffffffffffffffff is -1, and so on
            return humble_num_literal(e[2])
        if t == "float":
            return self.float_literal(e[2])
        if t == "str":
            if expect in ("byte", "number") and len(e[2]) == 1:
                return str(ord(e[2]))
            return '"' + esc(e[2]) + '"'
        if t == "char":
            if expect == "text":
                return '"' + esc(e[2]) + '"'
            if len(e[2].encode("utf-8")) != 1:
                raise TranspileError(
                    "Tok char literal is not a single byte; Humble "
                    "bytes are ASCII here.")
            return str(ord(e[2]))
        if t == "bool":
            return "yes" if e[2] else "no"
        if t == "name":
            name = e[2]
            if name == "result":
                return "the result"
            if name in self.fns and name not in env:
                # a top-level fn used as a value: defunctionalised
                return self.closure_construction(self.wrappers[name], env)
            if name not in env:
                for ename, variants in self.enums.items():
                    if any(v == name for v, _p in variants):
                        return self.expr(
                            ("variant", e[1], ("name", e[1], ename),
                             name, []), env, expect)
            return self.var_expr(name, env)
        if t == "closure":
            return self.closure_construction(self.closures[e[6]], env)
        if t == "unary":
            op = e[2]
            if op == "-" and self.is_float_kind(self.type_of(e[3], env)):
                helper = self.float_helper("neg")
                return f"{helper}({self.expr(e[3], env)})"
            if op == "-":
                # Tok negation wraps (negating the smallest i64
                # gives itself); Humble checked negation stops
                return (f"{self.bit_helper('humble_wrap_neg')}"
                        f"({self.expr(e[3], env, 'number')})")
            if op == "~":
                return (f"{self.bit_helper('humble_bit_not')}"
                        f"({self.expr(e[3], env, 'number')})")
            if op == "!":
                return f"not ({self.expr(e[3], env, 'truth')})"
            raise TranspileError(
                f"Tok unary '{op}' has no Humble equivalent yet.")
        if t == "bin":
            op = e[2]
            lk, rk = self.type_of(e[3], env), self.type_of(e[4], env)
            if self.is_float_kind(lk) or self.is_float_kind(rk):
                # float arithmetic/comparison goes through the
                # rational helpers, never the wrapping i64 helpers
                # and never record equality (NaN != NaN)
                left = self.as_float(self.expr(e[3], env), lk)
                right = self.as_float(self.expr(e[4], env), rk)
                arith = {"+": "add", "-": "sub", "*": "mul",
                         "/": "div", "%": "mod"}
                compare = {"==": "eq", "<": "lt", "<=": "le",
                           ">": "gt", ">=": "ge"}
                if op in arith:
                    helper = self.float_helper(arith[op])
                    return f"{helper}({left}, {right})"
                if op in compare:
                    helper = self.float_helper(compare[op])
                    return f"{helper}({left}, {right})"
                if op == "!=":
                    helper = self.float_helper("eq")
                    return f"not ({helper}({left}, {right}))"
                raise TranspileError(
                    f"Tok '{op}' on a float (f64) has no Humble mapping.")
            if op in ("&", "|", "^", "<<", ">>"):
                helper = self.bit_helper({
                    "&": "humble_bit_and", "|": "humble_bit_or",
                    "^": "humble_bit_xor", "<<": "humble_bit_shl",
                    ">>": "humble_bit_shr"}[op])
                return (f"{helper}({self.expr(e[3], env, 'number')}, "
                        f"{self.expr(e[4], env, 'number')})")
            # each(xs) OP bound  /  bound OP each(xs)  (promise shape)
            for side, other, flipped in ((e[3], e[4], False),
                                         (e[4], e[3], True)):
                if side[0] == "call" and side[2][0] == "name" and \
                        side[2][2] == "each" and \
                        op in ("==", "!=", "<", "<=", ">", ">="):
                    coll_kind = self.type_of(side[3][0], env)
                    elem = H.elem_type(coll_kind) if coll_kind and \
                        H.is_list_type(coll_kind) else "number"
                    real_op = {"<": ">", "<=": ">=", ">": "<",
                               ">=": "<="}.get(op, op) if flipped else op
                    helper = self.each_helper(real_op, elem)
                    return (f"{helper}({self.expr(side[3][0], env)}, "
                            f"{self.expr(other, env, elem)})")
            if op in ("&&", "||"):
                left = self.expr(e[3], env, "truth")
                right = self.expr(e[4], env, "truth")
                return f"({left} {'and' if op == '&&' else 'or'} {right})"
            if op in ("==", "!="):
                kind = lk if lk and lk != "byte" else rk
                if (lk and lk.startswith("closure ")) or \
                        (rk and rk.startswith("closure ")):
                    raise TranspileError(
                        "Tok closure equality has no Humble mapping yet.")
                if kind and (H.is_list_type(kind)
                             or H.is_record_type(kind)
                             or H.is_maybe_type(kind)
                             or H.is_outcome_type(kind)):
                    if e[4][0] == "array" and not e[4][2] and \
                            H.is_list_type(kind):
                        cmp_op = "is" if op == "==" else "is not"
                        return (f"how many in {self.expr(e[3], env)} "
                                f"{cmp_op} 0")
                    if e[3][0] == "array" and not e[3][2] and \
                            H.is_list_type(kind):
                        cmp_op = "is" if op == "==" else "is not"
                        return (f"how many in {self.expr(e[4], env)} "
                                f"{cmp_op} 0")
                    helper = self.eq_helper(kind)
                    eq = (f"{helper}({self.expr(e[3], env, kind)}, "
                          f"{self.expr(e[4], env, kind)})")
                    return eq if op == "==" else f"not ({eq})"
            if op in ("<", "<=", ">", ">=") and lk == "text" and \
                    rk == "text":
                helper = self.text_order_helper()
                words = {"<": "is less than", "<=": "is at most",
                         ">": "is more than", ">=": "is at least"}
                return (f"{helper}({self.expr(e[3], env, 'text')}, "
                        f"{self.expr(e[4], env, 'text')}) "
                        f"{words[op]} 0")
            if op in ("==", "!=", "<", "<=", ">", ">="):
                left = self._compare_operand(e[3], lk, rk, env)
                right = self._compare_operand(e[4], rk, lk, env)
                words = {"==": "is", "!=": "is not", "<": "is less than",
                         "<=": "is at most", ">": "is more than",
                         ">=": "is at least"}
                return f"{left} {words[op]} {right}"
            # arithmetic; text + text joins
            if op == "+" and (lk == "text" or rk == "text"):
                return (f"({self.expr(e[3], env, 'text')} + "
                        f"{self.expr(e[4], env, 'text')})")
            if op in ("+", "-", "*"):
                # Tok i64 arithmetic wraps; Humble + - * stop on
                # overflow, so numeric + - * go through a wrapping
                # helper (see docs/transpilers.md)
                helper = self.bit_helper({
                    "+": "humble_wrap_add", "-": "humble_wrap_sub",
                    "*": "humble_wrap_mul"}[op])
                return (f"{helper}({self.expr(e[3], env, 'number')}, "
                        f"{self.expr(e[4], env, 'number')})")
            # / and % stay Humble checked division: dividing by zero
            # stops in both, and smallest-i64 / -1 stops in Humble
            return (f"({self.expr(e[3], env, 'number')} {op} "
                    f"{self.expr(e[4], env, 'number')})")
        if t == "index":
            base, idx = e[2], e[3]
            # boxed variable x[0] -> x (humble2tok marker form)
            if base[0] == "name" and base[2] in self.boxed and \
                    idx[0] == "num" and idx[2] == 0:
                return self.var_expr(base[2], env)
            bk = self.type_of(base, env)
            place = self.place_expr(idx, env)
            if bk == "text":
                letter = f"letter {place} of {self.expr(base, env, 'text')}"
                if expect == "text":
                    return letter
                return f"{self.byte_of_helper()}({letter})"
            return f"item {place} in {self.expr(base, env)}"
        if t == "field":
            base = e[2]
            if base[0] == "name" and base[2] in self.enums and \
                    base[2] not in env:
                return self.expr(("variant", e[1], base, e[3], []), env,
                                 expect)
            if base[0] == "name" and base[2] == "result":
                return f"the {self.rename(e[3])} of the result"
            if base[0] == "index" and base[2][0] == "name" and \
                    base[2][2] in self.boxed:
                return f"{self.rename(base[2][2])}'s {self.rename(e[3])}"
            if base[0] == "name":
                rendered = self.var_expr(base[2], env)
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", rendered):
                    return f"{rendered}'s {self.rename(e[3])}"
                return f"the {self.rename(e[3])} of {rendered}"
            return f"the {self.rename(e[3])} of {self.expr(base, env)}"
        if t == "array":
            if not e[2]:
                if expect == "text":
                    return '""'
                if expect and H.is_list_type(expect):
                    return (f"(an empty list of "
                            f"{self.kind_words(H.elem_type(expect))})")
                raise TranspileError(
                    "an empty Tok array literal [] with no context cannot "
                    "be typed for Humble.")
            ek = H.elem_type(expect) if expect and \
                H.is_list_type(expect) else None
            if ek is None:
                for item in e[2]:
                    ik = self.type_of(item, env)
                    if self.is_float_kind(ik):
                        ek = ik
                        break
                    if ik and ek is None:
                        ek = ik
            if ek == "byte" or expect == "text":
                # []u8 is text: build it letter by letter
                parts = []
                for item in e[2]:
                    ik = self.type_of(item, env)
                    if ik == "text" or item[0] in ("char", "str"):
                        parts.append(self.expr(item, env, "text"))
                    else:
                        parts.append(
                            f"{self.char_of_helper()}"
                            f"({self.expr(item, env, 'number')})")
                return "(" + " + ".join(parts) + ")"
            parts = []
            for item in e[2]:
                rendered = self.expr(item, env, ek)
                rendered = self.maybe_copy(rendered, item, ek)
                parts.append(rendered)
            return "(a list of " + ", ".join(parts) + ")"
        if t == "struct_lit":
            ftypes = dict(self.structs.get(e[2], []))
            parts = []
            for f, v in e[3]:
                fkind = self.humble_kind(ftypes[f]) \
                    if f in ftypes else None
                rendered = self.expr(v, env, fkind)
                rendered = self.maybe_copy(rendered, v, fkind)
                parts.append(f"{self.rename(f)} {rendered}")
            built = f"(a {e[2]} with " + " and ".join(parts) + ")"
            if self.struct_invariant(e[2]) is not None:
                return f"{self.invariant_checker(e[2])}({built})"
            return built
        if t == "variant":
            base, variant, args = e[2], e[3], e[4]
            if base[0] != "name":
                raise TranspileError("Tok variant construction I cannot map.")
            ename = base[2]
            if ename.startswith("Maybe_"):
                if variant != "Some":
                    return "nothing"
                inner = self.humble_kind(self.enums[ename][0][1])
                rendered = self.maybe_copy(
                    self.expr(args[0], env, inner), args[0], inner)
                return f"some ({rendered})"
            if ename.startswith("Outcome_"):
                if variant != "Worked":
                    return f"failed ({self.expr(args[0], env, 'text')})"
                inner = self.humble_kind(self.enums[ename][0][1])
                rendered = self.maybe_copy(
                    self.expr(args[0], env, inner), args[0], inner)
                return f"worked ({rendered})"
            if ename in self.enums and any(
                    p is not None for _, p in self.enums[ename]):
                fields = [f"kind {self.case_name(ename, variant)}"]
                for vname, payload in self.enums[ename]:
                    if payload is None:
                        continue
                    pkind = self.humble_kind(payload)
                    if vname == variant and args:
                        rendered = self.maybe_copy(
                            self.expr(args[0], env, pkind), args[0], pkind)
                        fields.append(
                            f"{self.case_name(ename, vname)}_value "
                            f"{rendered}")
                    else:
                        fields.append(
                            f"{self.case_name(ename, vname)}_value "
                            f"{self.default_value(pkind)}")
                return f"(a {ename} with " + " and ".join(fields) + ")"
            return f"{ename}.{self.case_name(ename, variant)}"
        if t == "call":
            return self.call(e, env, expect)
        if t == "match":
            raise TranspileError(
                "a Tok match expression nested inside another expression "
                "has no direct Humble form; bind it to a name first.")
        if t == "propagate":
            raise TranspileError(
                "Tok '?' error propagation here needs a statement of its "
                "own to map to Humble 'when'.")
        raise TranspileError(f"the Tok {t!r} form has no Humble mapping yet.")

    def _compare_operand(self, e, kind, other_kind, env):
        # a byte compared with text compares byte codes
        if kind == "text" and other_kind in ("byte", "number"):
            if e[0] in ("char", "str") and len(e[2]) == 1:
                return str(ord(e[2]))
            return f"{self.byte_of_helper()}({self.expr(e, env, 'text')})"
        if kind == "byte" and other_kind == "text":
            return self.expr(e, env, "byte")
        return self.expr(e, env, other_kind or kind)

    def struct_invariant(self, name):
        for d in self.decls:
            if d[0] == "struct" and d[2] == name:
                return d[4]
        return None

    def invariant_checker(self, struct_name):
        name = self.helper_name(f"humble_check_{struct_name}")
        if name in self.generated_tasks:
            return name
        invariant = self.struct_invariant(struct_name)
        fields = {f for f, _t in self.structs[struct_name]}

        def rewrite(node):
            if isinstance(node, tuple):
                if node and node[0] == "name" and node[2] in fields:
                    return ("field", node[1], ("name", node[1], "value"),
                            node[2])
                return tuple(rewrite(c) for c in node)
            if isinstance(node, list):
                return [rewrite(c) for c in node]
            return node

        env = {"value": f"record {struct_name}"}
        saved = (self.current_scope, self.current_captures,
                 self.local_name_map, self.in_contract)
        self.current_scope = f"struct:{struct_name}"
        self.current_captures = {}
        self.local_name_map = {}
        self.in_contract = False
        try:
            needs = " and ".join(
                self.expr(conj, env, "truth")
                for conj in self.split_and(rewrite(invariant)))
        finally:
            (self.current_scope, self.current_captures,
             self.local_name_map, self.in_contract) = saved
        self.generated_tasks[name] = f"""to {name} a value as {struct_name}:
    needs {needs}
    give back value
done"""
        return name

    def place_expr(self, idx, env):
        """Tok 0-based index -> Humble 1-based place, as a unary form
        (Humble 'item PLACE in xs' only accepts a simple place)."""
        if idx[0] == "num":
            return str(idx[2] + 1)
        if idx[0] == "bin" and idx[2] == "-" and idx[4][0] == "num":
            if idx[4][2] == 1:
                return self.expr(idx[3], env)
            return self.place_expr(
                ("bin", idx[1], "-", idx[3], ("num", idx[1], idx[4][2] - 1)), env)
        if idx[0] == "bin" and idx[2] == "+" and idx[4][0] == "num":
            inner = self.expr(idx[3], env)
            return f"humble_place({inner})" if idx[4][2] == 0 else \
                self.place_expr(("bin", idx[1], "+", idx[3],
                                 ("num", idx[1], idx[4][2] + 1)), env) \
                if False else self._place_helper(idx, env)
        if idx[0] in ("name", "call"):
            return self._place_helper(idx, env)
        return self._place_helper(idx, env)

    def _place_helper(self, idx, env):
        if "humble_place" not in self.generated_tasks:
            self.generated_tasks["humble_place"] = """to humble_place a index:
    give back index + 1
done"""
        return f"humble_place({self.expr(idx, env)})"

    def type_of(self, e, env):
        t = e[0]
        if t == "name":
            if e[2] in env:
                return env.get(e[2])
            if self.is_global(e[2]):
                return self.global_kinds.get(e[2])
            if e[2] in self.fns:
                param_kinds, ret_kind = self.fn_sigs[e[2]]
                return self.closure_kind(tuple(param_kinds), ret_kind)
            return self._variant_kind(e[2])
        if t == "str":
            return "text"
        if t == "char":
            return "byte"
        if t == "num":
            return "number"
        if t == "float":
            self.float_used = True
            return self.float_kind
        if t == "bool":
            return "truth"
        if t == "closure":
            info = self.closures.get(e[6])
            if info is not None:
                return info["kind"]
            # not yet analysed: only an annotated signature is known
            if all(p[1] is not None for p in e[2]) and e[3] is not None:
                return self.closure_kind(
                    tuple(self.humble_kind(p[1]) for p in e[2]),
                    self.humble_kind(e[3]))
            return None
        if t == "array":
            found = None
            for item in e[2]:
                ik = self.type_of(item, env)
                if self.is_float_kind(ik):
                    return f"list of {ik}"
                if ik and found is None:
                    found = ik
            if found == "byte":
                return "text"
            return f"list of {found}" if found else None
        if t == "index":
            if e[2][0] == "name" and e[2][2] in self.boxed and \
                    e[3][0] == "num" and e[3][2] == 0:
                return env.get(e[2][2])
            bk = self.type_of(e[2], env)
            if bk == "text":
                return "byte"
            if bk and H.is_list_type(bk):
                return H.elem_type(bk)
            return None
        if t == "field":
            if e[2][0] == "name" and e[2][2] in self.enums and \
                    e[2][2] not in env:
                return self.humble_kind(("named", e[2][2]))
            bk = self.type_of(e[2], env)
            if bk and H.is_record_type(bk):
                rname = bk[len("record "):]
                for f, ft in self.structs.get(rname, []):
                    if f == e[3]:
                        return self.humble_kind(ft)
            return None
        if t == "call":
            callee, args = e[2], e[3]
            if callee[0] != "name" or callee[2] in env and \
                    self.shape_of_kind(env.get(callee[2])) is not None:
                shape = self.shape_of_kind(self.type_of(callee, env))
                return shape["ret"] if shape else None
            cname = callee[2]
            if cname in self.fn_sigs and \
                    not cname.startswith("humble_"):
                return self.fn_sigs[cname][1]
            if cname == "len":
                return "number"
            if cname in ("f64", "f32", "sqrt", "fabs", "floor", "ceil",
                         "round", "trunc", "fmin", "fmax"):
                self.float_used = True
                return self.float_kind
            if cname in ("i64", "i32") or \
                    cname in BIT_HELPER_TASKS:
                return "number"
            if cname == "alloc" and args and args[0][0] == "type_arg":
                return self.humble_kind(("slice", args[0][2]))
            if cname == "sub":
                return self.type_of(args[0], env)
            if cname in ("readfile", "tryreadfile"):
                return "outcome text"
            if cname in ("writefile", "trywritefile"):
                return "outcome truth"
            if cname == "arg":
                return "text"
            if cname in ("i64", "i32"):
                return "number"
            if cname == "sum":
                coll = self.type_of(args[0], env) if args else None
                elem = H.elem_type(coll) if coll and \
                    H.is_list_type(coll) else None
                return elem if self.is_float_kind(elem) else "number"
            if cname == "u8":
                return "byte"
            if cname == "ok":
                ak = self.type_of(args[0], env)
                return f"outcome {ak}" if ak else None
            if cname in ("humble_cat", "humble_upper", "humble_lower",
                         "humble_trim", "humble_letter", "humble_join",
                         "humble_replace", "humble_text_number",
                         "humble_text_truth"):
                return "text"
            if cname in ("humble_split", "humble_args"):
                return "list of text"
            if cname == "humble_read":
                return "outcome text"
            if cname == "humble_write":
                return "outcome truth"
            if cname.startswith("humble_push_"):
                return self.type_of(args[0], env)
            return None
        if t == "bin":
            if e[2] in ("==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                return "truth"
            lk, rk = self.type_of(e[3], env), self.type_of(e[4], env)
            if self.is_float_kind(lk) or self.is_float_kind(rk):
                return self.float_kind
            if e[2] == "+" and (lk == "text" or rk == "text"):
                return "text"
            return "number"
        if t == "unary":
            if e[2] == "!":
                return "truth"
            inner = self.type_of(e[3], env)
            return inner if self.is_float_kind(inner) else "number"
        if t == "struct_lit":
            return f"record {e[2]}"
        if t == "variant" and e[2][0] == "name" and \
                e[2][2] in self.enums:
            return self.humble_kind(("named", e[2][2]))
        if t == "propagate":
            ik = self.type_of(e[2], env)
            if ik and H.is_outcome_type(ik):
                return H.inner_type(ik)
            return None
        if t == "match":
            found = None
            for _pat, arm in e[3]:
                if arm[0] == "expr":
                    ak = self.type_of(arm[1], env)
                    if self.is_float_kind(ak):
                        return ak
                    if ak and found is None:
                        found = ak
            return found
        return None

    def call(self, e, env, expect=None):
        callee, args = e[2], e[3]
        # calling a closure value: dispatch on its shape record
        callee_kind = self.type_of(callee, env)
        shape = self.shape_of_kind(callee_kind)
        is_local_closure = shape is not None and (
            callee[0] != "name" or callee[2] in env)
        if is_local_closure:
            if len(shape["params"]) > 5:
                raise TranspileError(
                    "Tok closure with more than 5 parameters has no "
                    "Humble mapping yet (a Humble task takes at most 6 "
                    "values, one of which is the closure itself).")
            shape["dispatch_needed"] = True
            rendered = [self.expr(callee, env, callee_kind)]
            for i, arg in enumerate(args):
                if i in shape.get("writeback", ()):
                    plain = arg[2] if arg[0] == "name" and \
                        arg[2] in getattr(self, "writeback_box_temps",
                                          set()) else None
                    if plain is None:
                        raise TranspileError(
                            "passing a computed or field list to a "
                            "closure that changes its elements has no "
                            "Humble mapping here; bind it to a "
                            "changeable name first.")
                    rendered.append(plain)
                else:
                    rendered.append(self.expr(
                        arg, env,
                        shape["params"][i] if i < len(shape["params"])
                        else None))
            return f"{shape['dispatch']}({', '.join(rendered)})"
        if callee[0] != "name":
            raise TranspileError(
                "calling a Tok value whose closure shape cannot be "
                "told here has no Humble mapping yet.")
        name = callee[2]
        if name in BIT_HELPER_TASKS:
            # a bitwise/wrapping helper that came back through
            # humble2tok (its definition is skipped as humble_*):
            # regenerate it and keep the call
            self.bit_helper(name)
            return (f"{name}("
                    f"{', '.join(self.expr(x, env) for x in args)})")
        if name in env and name not in self.fns:
            raise TranspileError(
                f"calling Tok variable {name!r}, whose closure shape "
                "cannot be told here, has no Humble mapping yet.")
        # recognised humble2tok helpers
        if name in HELPER_TO_HUMBLE:
            what = HELPER_TO_HUMBLE[name]
            a = [self.expr(x, env) for x in args]
            if what == "cat":
                return f"({a[0]} + {a[1]})"
            if what == "upper":
                return f"upper case of {a[0]}"
            if what == "lower":
                return f"lower case of {a[0]}"
            if what == "trim":
                return f"trim {a[0]}"
            if what == "starts":
                return f"{a[0]} starts with {a[1]}"
            if what == "contains_text":
                return f"{a[0]} contains {a[1]}"
            if what == "letter":
                return f"letter {a[1]} of {a[0]}"
            if what == "split":
                return f"split {a[0]} by {a[1]}"
            if what == "join":
                return f"join {a[0]} with {a[1]}"
            if what == "replace":
                return f"replace {a[0]} with {a[1]} in {a[2]}"
            if what == "text_of":
                return f"text of {a[0]}"
            if what == "arguments":
                return "the arguments"
            if what == "read":
                return f"read the file {a[0]}"
            if what == "write":
                return f"write {a[1]} to the file {a[0]}"
        if name.startswith("humble_eq_"):
            return f"{self.expr(args[0], env)} is {self.expr(args[1], env)}"
        if name.startswith("humble_contains_"):
            return f"{self.expr(args[0], env)} contains {self.expr(args[1], env)}"
        if name.startswith("humble_push_") or name.startswith("humble_say_"):
            raise TranspileError(
                f"helper {name} should have been handled as a statement.")
        if name == "len":
            inner = args[0]
            ik = self.type_of(inner, env)
            if ik == "text":
                return f"length of {self.expr(inner, env, 'text')}"
            if ik and H.is_list_type(ik):
                return f"how many in {self.expr(inner, env)}"
            raise TranspileError(
                "Tok len() on that kind has no Humble mapping yet.")
        if name == "each":
            raise TranspileError(
                "Tok each(...) only maps inside a comparison in a "
                "promise or invariant, like each(xs) >= 0.")
        if name == "sum":
            coll_kind = self.type_of(args[0], env)
            elem = H.elem_type(coll_kind) if coll_kind and \
                H.is_list_type(coll_kind) else "number"
            if elem not in ("number", "byte") and \
                    not self.is_float_kind(elem):
                raise TranspileError(
                    "Tok sum(...) over that kind has no Humble mapping "
                    "yet (numbers and floats only).")
            helper = self.sum_helper(elem)
            return f"{helper}({self.expr(args[0], env)})"
        if name == "sub":
            base, lo, hi = args
            bk = self.type_of(base, env)
            if bk == "text":
                return (f"letters {self.place_expr(lo, env)} to "
                        f"{self.expr(hi, env, 'number')} of "
                        f"{self.expr(base, env, 'text')}")
            helper = self.slice_helper(bk)
            return (f"{helper}({self.expr(base, env)}, "
                    f"{self.expr(lo, env, 'number')}, "
                    f"{self.expr(hi, env, 'number')})")
        if name == "alloc":
            if args and args[0][0] == "type_arg":
                if args[0][2] == ("named", "u8"):
                    helper = self.blank_text_helper()
                    return f"{helper}({self.expr(args[1], env, 'number')})"
                elem = self.humble_kind(("slice", args[0][2]))
                ek = H.elem_type(elem) if elem and \
                    H.is_list_type(elem) else elem
                helper = self.alloc_helper(ek)
                return f"{helper}({self.expr(args[1], env, 'number')})"
            raise TranspileError("Tok alloc with a computed type has no Humble mapping.")
        if name in ("readfile", "tryreadfile"):
            return f"read the file {self.expr(args[0], env, 'text')}"
        if name in ("writefile", "trywritefile"):
            return (f"write {self.expr(args[1], env, 'text')} to the "
                    f"file {self.expr(args[0], env, 'text')}")
        if name == "nargs":
            return "(how many in the arguments) + 1"
        if name == "arg":
            idx = args[0]
            if idx[0] == "num" and idx[2] == 0:
                raise TranspileError(
                    "Tok arg(0) is the program name; Humble arguments "
                    "start after it, so there is no equivalent.")
            return f"item {self.expr(idx, env, 'number')} in the arguments"
        if name == "exit":
            raise TranspileError("Tok exit(code) has no Humble equivalent yet.")
        if name in ("i64", "i32", "u8"):
            # numeric conversions truncate/wrap in Tok (i32 keeps
            # the low 32 bits sign-extended, u8 the low 8 bits);
            # a float converts by truncating toward zero first.
            # A byte of text is a one-letter text / byte value in
            # Humble, so the byte-value lookup comes first.
            ak = self.type_of(args[0], env)
            if self.is_float_kind(ak):
                rendered = (f"{self.float_helper('to_int')}"
                            f"({self.expr(args[0], env)})")
            elif ak == "text":
                rendered = (f"{self.byte_of_helper()}"
                            f"({self.expr(args[0], env, 'text')})")
            else:
                rendered = self.expr(args[0], env, "number")
            if name == "i64":
                return rendered
            if name == "i32":
                return f"{self.bit_helper('humble_wrap_i32')}({rendered})"
            return f"((({rendered}) % 256) + 256) % 256"
        if name in ("f64", "f32"):
            kind = self.type_of(args[0], env)
            return self.as_float(self.expr(args[0], env), kind)
        if name in ("sqrt", "fabs", "floor", "ceil", "round", "trunc"):
            short = "abs" if name == "fabs" else name
            helper = self.float_helper(short)
            kind = self.type_of(args[0], env)
            return f"{helper}({self.as_float(self.expr(args[0], env), kind)})"
        if name in ("fmin", "fmax"):
            helper = self.float_helper(name)
            left = self.as_float(self.expr(args[0], env),
                                 self.type_of(args[0], env))
            right = self.as_float(self.expr(args[1], env),
                                  self.type_of(args[1], env))
            return f"{helper}({left}, {right})"
        if name in ("sin", "cos", "tan", "exp", "log", "pow"):
            raise TranspileError(
                f"Tok float builtin {name} has no Humble equivalent yet "
                "(the rational float translation covers arithmetic, "
                "sqrt, floor/ceil/round/trunc, fabs and fmin/fmax).")
        if name == "ok":
            inner = H.inner_type(expect) if expect and \
                H.is_outcome_type(expect) else self.type_of(args[0], env)
            rendered = self.maybe_copy(
                self.expr(args[0], env, inner), args[0], inner)
            return f"worked ({rendered})"
        if name == "err":
            code = args[0]
            if code[0] == "num":
                return f'failed ("error {wrap_i64(code[2])}")'
            return (f'failed ("error " + text of '
                    f'{self.expr(code, env, "number")})')
        if name == "addr":
            raise TranspileError("Tok addr() has no Humble equivalent.")
        if name in ("arena_mark", "arena_reset"):
            raise TranspileError(f"Tok {name} (arena control) has no Humble equivalent.")
        if name == "print" or name == "eprint":
            raise TranspileError("print handled as a statement.")
        if name not in self.fns:
            raise TranspileError(f"call to unknown Tok function {name!r}.")
        # ownership markers on this line?
        rendered = []
        fn = self.fns[name]
        param_kinds, _ret = self.fn_sigs[name]
        own = {}
        used = getattr(self, "ownership_used", set())
        self.ownership_used = used
        candidates = [ln for ln in self.ownership
                      if ln < e[1] and ln not in used]
        if candidates:
            ln = max(candidates)
            if e[1] - ln <= 2:
                used.add(ln)
                for mode, var in self.ownership[ln]:
                    own[var] = mode
        for i, ((pname, _ptype), arg) in enumerate(zip(fn[3], args)):
            if arg[0] == "name" and arg[2] in own and \
                    pname not in self.changeable_params.get(name, set()):
                rendered.append(f"{own[arg[2]]} {self.var_expr(arg[2], env)}")
            elif i in self.writeback_params.get(name, ()):
                plain = arg[2] if arg[0] == "name" and \
                    arg[2] in getattr(self, "writeback_box_temps",
                                      set()) else None
                if plain is None:
                    raise TranspileError(
                        f"passing a value to parameter {pname!r} of "
                        f"{name}, which changes its elements, has no "
                        "Humble mapping here; bind it to a changeable "
                        "name first.")
                rendered.append(plain)
            elif pname in self.changeable_params.get(name, set()):
                plain = self.plain_place_name(arg[2]) \
                    if arg[0] == "name" else None
                if plain is None:
                    raise TranspileError(
                        f"passing a computed or captured value to "
                        f"parameter {pname!r} of {name}, which changes "
                        "it, has no Humble mapping here; bind it to a "
                        "changeable name first.")
                rendered.append(plain)
            else:
                rendered.append(self.expr(arg, env, param_kinds[i]))
        if self.fn_needs_globals.get(name):
            rendered.append(self.globals_ref())
        return f"{self.rename(name)}({', '.join(rendered)})"

    # generated humble helper tasks
    def alloc_helper(self, elem_kind):
        name = f"humble_alloc_{san_kind(elem_kind)}"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = f"""to {name} a count:
    changeable items as list of {self.kind_words(elem_kind)} be an empty list of {self.kind_words(elem_kind)}
    repeat count times:
        add {self.default_value(elem_kind)} to items
    done
    give back items
done"""
        return name

    def blank_text_helper(self):
        name = "humble_blank_text"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = """to humble_blank_text a count:
    changeable text be ""
    repeat count times:
        set text to text + " "
    done
    give back text
done"""
        return name

    def slice_helper(self, list_kind):
        if not list_kind or not H.is_list_type(list_kind):
            raise TranspileError("Tok sub() on that kind has no Humble mapping yet.")
        ek = H.elem_type(list_kind)
        name = f"humble_slice_{san_kind(ek)}"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = f"""to {name} a items as list of {self.kind_words(ek)} and a lo and a hi:
    changeable out as list of {self.kind_words(ek)} be an empty list of {self.kind_words(ek)}
    repeat with i from lo + 1 to hi:
        add item i in items to out
    done
    give back out
done"""
        return name

    def error_code_helper(self):
        name = "humble_error_code"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = """to humble_error_code a problem as text:
    changeable code be 0
    changeable seen be no
    repeat with i from 1 to length of problem:
        let ch be letter i of problem
        if ch is "0" or ch is "1" or ch is "2" or ch is "3" or ch is "4" or ch is "5" or ch is "6" or ch is "7" or ch is "8" or ch is "9":
            set seen to yes
            changeable digit be 0
            if ch is "1":
                set digit to 1
            otherwise if ch is "2":
                set digit to 2
            otherwise if ch is "3":
                set digit to 3
            otherwise if ch is "4":
                set digit to 4
            otherwise if ch is "5":
                set digit to 5
            otherwise if ch is "6":
                set digit to 6
            otherwise if ch is "7":
                set digit to 7
            otherwise if ch is "8":
                set digit to 8
            otherwise if ch is "9":
                set digit to 9
            done
            set code to code * 10 + digit
        done
    done
    if seen:
        give back code
    done
    give back 1
done"""
        return name

    def bool_text_helper(self):
        name = "humble_text_bool"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = """to humble_text_bool a value as truth:
    if value:
        give back "true"
    done
    give back "false"
done"""
        return name

    def list_eq_helper(self, elem_kind):
        name = f"humble_list_eq_{san_kind(elem_kind)}"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = ""  # placeholder for recursion
            if H.is_list_type(elem_kind) or H.is_record_type(elem_kind) \
                    or H.is_maybe_type(elem_kind) \
                    or H.is_outcome_type(elem_kind):
                same = (f"{self.eq_helper(elem_kind)}"
                        f"(item i in left, item i in right)")
                check = f"if not ({same}):"
            else:
                check = "if item i in left is not item i in right:"
            self.generated_tasks[name] = f"""to {name} a left as list of {self.kind_words(elem_kind)} and a right as list of {self.kind_words(elem_kind)}:
    if how many in left is not how many in right:
        give back no
    done
    repeat with i from 1 to how many in left:
        {check}
            give back no
        done
    done
    give back yes
done"""
        return name

    def set_item_helper(self, elem_kind):
        name = f"humble_set_item_{san_kind(elem_kind)}"
        if name not in self.generated_tasks:
            self.generated_tasks[name] = f"""to {name} a items as list of {self.kind_words(elem_kind)} and a place and a value:
    changeable out as list of {self.kind_words(elem_kind)} be an empty list of {self.kind_words(elem_kind)}
    repeat with i from 1 to how many in items:
        if i is place:
            add value to out
        otherwise:
            add item i in items to out
        done
    done
    give back out
done"""
        return name

    # -- statements ----------------------------------------------------------
    def flush_lines(self, indent):
        if not getattr(self, "pending_needed", False):
            return []
        pad = "    " * indent
        name = self.pending_name
        return [f"{pad}if {name} is not empty:",
                f"{pad}    say {name}",
                f"{pad}    set {name} to \"\"",
                f"{pad}done"]

    def scan_pending(self, stmts):
        """Does this body print a partial line anywhere (not inside a
        closure, which buffers its own)?"""
        i = 0
        while i < len(stmts):
            st = stmts[i]
            if self.is_print(st):
                call = st[2]
                if call[2][2].startswith("humble_say_"):
                    i += 1
                    continue
                arg = call[3][0]
                if arg[0] == "str" and arg[2].endswith("\n"):
                    i += 1
                    continue
                if i + 1 < len(stmts) and self.is_print(stmts[i + 1]):
                    nxt_call = stmts[i + 1][2]
                    if not nxt_call[2][2].startswith("humble_say_"):
                        nxt = nxt_call[3][0]
                        if nxt[0] == "str" and nxt[2] == "\n":
                            i += 2
                            continue
                return True
            if st[0] == "if":
                if self.scan_pending(st[3]) or self.scan_pending(st[4]):
                    return True
            elif st[0] in ("for_range", "for_each"):
                if self.scan_pending(st[-2]):
                    return True
            elif st[0] == "for_cond":
                if self.scan_pending(st[3]):
                    return True
            elif st[0] == "expr_stmt" and st[2][0] == "match":
                for _pat, arm in st[2][3]:
                    if arm[0] == "block" and self.scan_pending(arm[1]):
                        return True
            i += 1
        return False

    def _may_exit_loop(self, st):
        """Statement contains break/continue for the innermost loop."""
        t = st[0]
        if t in ("break", "continue"):
            return True
        if t == "if":
            return any(self._may_exit_loop(s) for s in st[3] + st[4])
        if t == "expr_stmt" and st[2][0] == "match":
            return any(arm[0] == "block" and
                       any(self._may_exit_loop(s) for s in arm[1])
                       for _pat, arm in st[2][3])
        if t in ("decl", "assign", "ret"):
            # a match in the value may break from a block arm
            def scan(node):
                if isinstance(node, tuple):
                    if node and node[0] == "closure":
                        return False
                    if node and node[0] == "match":
                        return any(
                            arm[0] == "block" and
                            any(self._may_exit_loop(s) for s in arm[1])
                            for _pat, arm in node[3]) or \
                            scan(node[2])
                    return any(scan(c) for c in node[1:])
                if isinstance(node, list):
                    return any(scan(c) for c in node)
                return False
            return scan(st)
        return False

    def _contains_loop_exit(self, stmts, kinds):
        for st in stmts:
            if st[0] in kinds:
                return True
            if st[0] == "if":
                if self._contains_loop_exit(st[3], kinds) or \
                        self._contains_loop_exit(st[4], kinds):
                    return True
            elif st[0] == "expr_stmt" and st[2][0] == "match":
                for _pat, arm in st[2][3]:
                    if arm[0] == "block" and \
                            self._contains_loop_exit(arm[1], kinds):
                        return True
            elif st[0] in ("decl", "assign", "ret"):
                # match block arms in a value
                def scan(node):
                    if isinstance(node, tuple):
                        if node and node[0] == "closure":
                            return False
                        if node and node[0] == "match":
                            return any(
                                arm[0] == "block" and
                                self._contains_loop_exit(arm[1], kinds)
                                for _pat, arm in node[3])
                        return any(scan(c) for c in node[1:])
                    if isinstance(node, list):
                        return any(scan(c) for c in node)
                    return False
                if scan(st):
                    return True
        return False

    def block(self, stmts, env, indent):
        out = []
        i = 0
        while i < len(stmts):
            st = stmts[i]
            if self.is_print(st):
                lines, i = self.print_group(stmts, i, env, indent)
                out.extend(lines)
                continue
            out.extend(self.stmt(st, env, indent))
            i += 1
            if self.current_loop is not None and i < len(stmts) and \
                    self._may_exit_loop(st):
                # guard the rest of this iteration behind the flags
                break_flag, continue_flag = self.current_loop
                guards = []
                if break_flag:
                    guards.append(f"not {break_flag}")
                if continue_flag:
                    guards.append(f"not {continue_flag}")
                pad = "    " * indent
                out.append(f"{pad}if {' and '.join(guards)}:")
                out.extend(self.block(stmts[i:], dict(env), indent + 1))
                out.append(f"{pad}done")
                break
        return out

    def is_print(self, st):
        return st[0] == "expr_stmt" and st[2][0] == "call" and \
            st[2][2][0] == "name" and \
            (st[2][2][2] in ("print", "eprint")
             or st[2][2][2].startswith("humble_say_"))

    def print_arg_text(self, arg, env):
        """Humble text expression for one print() argument."""
        kind = self.type_of(arg, env)
        if kind == "text":
            return self.expr(arg, env, "text")
        if self.is_float_kind(kind):
            helper = self.float_helper("text")
            return f"{helper}({self.expr(arg, env)})"
        if kind == "truth":
            helper = self.bool_text_helper()
            return f"{helper}({self.expr(arg, env, 'truth')})"
        if kind in ("number", "byte") or kind is None:
            return f"text of ({self.expr(arg, env, 'number')})"
        if kind and kind.startswith("choice "):
            # say prints the case name; buffer it via a helper task
            helper = self.say_choice_helper(kind)
            return f"{helper}({self.expr(arg, env, kind)})"
        what = "closure" if kind and kind.startswith("closure ") \
            else self.kind_words(kind) if kind else "value"
        raise TranspileError(
            f"Tok print of a {what} "
            "has no Humble mapping yet; print its pieces instead.")

    def say_choice_helper(self, kind):
        cname = kind[len("choice "):]
        name = self.helper_name(f"humble_text_choice_{san_kind(cname)}")
        if name not in self.generated_tasks:
            lines = [f"to {name} a value as {cname}:",
                     "    when value is:"]
            for vname, _p in self.enums[cname]:
                case = self.case_name(cname, vname)
                lines.append(f"        {case}:")
                lines.append(f'            give back "{case}"')
            lines.append("    done")
            lines.append("done")
            self.generated_tasks[name] = "\n".join(lines)
        return name

    def print_group(self, stmts, i, env, indent):
        pad = "    " * indent
        lines = []
        while i < len(stmts) and self.is_print(stmts[i]):
            st = stmts[i]
            call = st[2]
            name = call[2][2]
            if name.startswith("humble_say_"):
                pre, arg = self.extract(call[3][0], env, indent)
                lines.extend(pre)
                lines.append(f"{pad}say {self.expr(arg, env)}")
                i += 1
                continue
            arg = call[3][0]
            pre, arg = self.extract(arg, env, indent)
            lines.extend(pre)
            # pair: print(x) print("\n") -> say x
            if not getattr(self, "pending_needed", False) and \
                    i + 1 < len(stmts) and self.is_print(stmts[i + 1]):
                nxt_call = stmts[i + 1][2]
                if not nxt_call[2][2].startswith("humble_say_"):
                    nxt = nxt_call[3][0]
                    if nxt[0] == "str" and nxt[2] == "\n" and \
                            not (arg[0] == "str" and arg[2].endswith("\n")):
                        kind = self.type_of(arg, env)
                        if kind == "truth":
                            helper = self.bool_text_helper()
                            lines.append(
                                f"{pad}say {helper}"
                                f"({self.expr(arg, env, 'truth')})")
                        elif self.is_float_kind(kind):
                            helper = self.float_helper("text")
                            lines.append(
                                f"{pad}say {helper}({self.expr(arg, env)})")
                        elif kind in ("text", "number", "byte") or \
                                kind is None or \
                                (kind and kind.startswith("choice ")):
                            lines.append(f"{pad}say {self.expr(arg, env)}")
                        else:
                            lines.append(
                                f"{pad}say {self.print_arg_text(arg, env)}")
                        i += 2
                        continue
            if arg[0] == "str" and arg[2].endswith("\n"):
                prefix = arg[2][:-1]
                if getattr(self, "pending_needed", False):
                    if prefix:
                        lines.append(
                            f"{pad}set {self.pending_name} to "
                            f"{self.pending_name} + \"{esc(prefix)}\"")
                    lines.append(f"{pad}say {self.pending_name}")
                    lines.append(f"{pad}set {self.pending_name} to \"\"")
                else:
                    lines.append(f"{pad}say \"{esc(prefix)}\"")
                i += 1
                continue
            text = self.print_arg_text(arg, env)
            lines.append(
                f"{pad}set {self.pending_name} to "
                f"{self.pending_name} + {text}")
            i += 1
        return lines, i

    def _tmp_decl(self, tmp, kind, indent):
        pad = "    " * indent
        default = self.default_value(kind) if kind else "0"
        note = ""
        if kind and (self.kind_needs_note(kind)
                     or H.is_maybe_type(kind) or H.is_outcome_type(kind)
                     or H.is_list_type(kind) or H.is_record_type(kind)
                     or kind.startswith("closure ")
                     or kind.startswith("choice ")):
            note = f" as {self.kind_words(kind)}"
        return f"{pad}changeable {tmp}{note} be {default}"

    def extract(self, e, env, indent):
        """Pull match/propagate subexpressions into temp names.
        Returns (pre_lines, new_expr).  Never descends into a closure
        body: that match belongs to the closure, not to this statement."""
        pad = "    " * indent
        if not isinstance(e, tuple) or not e:
            return [], e
        if e[0] in ("closure", "type_arg"):
            return [], e
        if e[0] == "match":
            subj_kind = self.type_of(e[2], env)
            arm_kind = None
            for pat, arm in e[3]:
                if arm[0] == "expr":
                    benv = dict(env)
                    if pat[0] == "variant_pat" and pat[4] and \
                            pat[4] != "_":
                        benv[pat[4]] = self._match_binding_kind(
                            subj_kind, pat)
                    ak = self.type_of(arm[1], benv)
                    if self.is_float_kind(ak):
                        arm_kind = ak
                        break
                    if ak and arm_kind is None:
                        arm_kind = ak
            tmp = self.fresh("humble_value")
            env[tmp] = arm_kind
            lines = [self._tmp_decl(tmp, arm_kind, indent)]
            lines.extend(self.when_lines(
                e, env, indent,
                lambda v: [f"{pad}        set {tmp} to {v}"],
                expect=arm_kind))
            return lines, ("name", e[1], tmp)
        if e[0] == "propagate":
            pre, inner = self.extract(e[2], env, indent)
            ik = self.type_of(inner, env)
            inner_kind = H.inner_type(ik) if ik and \
                H.is_outcome_type(ik) else None
            tmp = self.fresh("humble_value")
            env[tmp] = inner_kind
            ok_name = self.fresh("humble_ok")
            problem_name = self.fresh("humble_problem")
            lines = pre + [self._tmp_decl(tmp, inner_kind, indent),
                           f"{pad}when {self.expr(inner, env)} is:",
                           f"{pad}    worked {ok_name}:",
                           f"{pad}        set {tmp} to {ok_name}",
                           f"{pad}    failed {problem_name}:",
                           f"{pad}        give back failed ({problem_name})",
                           f"{pad}done"]
            return lines, ("name", e[1], tmp)
        if e[0] == "call" and self._call_writeback_indices(e, env):
            return self._extract_writeback_call(e, env, indent)
        return self._extract_children(e, env, indent)

    def _extract_children(self, e, env, indent):
        lines = []
        parts = []
        for c in e:
            if isinstance(c, tuple) and c and isinstance(c[0], str):
                pre, nc = self.extract(c, env, indent)
                lines.extend(pre)
                parts.append(nc)
            elif isinstance(c, list):
                new_list = []
                for item in c:
                    if isinstance(item, tuple):
                        pre, nc = self.extract(item, env, indent)
                        lines.extend(pre)
                        new_list.append(nc)
                    else:
                        new_list.append(item)
                parts.append(new_list)
            else:
                parts.append(c)
        return lines, tuple(parts)

    def _call_writeback_indices(self, e, env):
        if e[0] != "call":
            return set()
        callee = e[2]
        if callee[0] == "name" and callee[2] in self.fns and \
                callee[2] not in env:
            return set(self.writeback_params.get(callee[2], ()))
        shape = self.shape_of_kind(self.type_of(callee, env))
        if shape is not None and (callee[0] != "name"
                                  or callee[2] in env):
            return set(shape.get("writeback", ()))
        return set()

    def _extract_writeback_call(self, e, env, indent):
        # A call that changes a list/text argument: bind any argument
        # that is not already a plain changeable name to a temp, call,
        # then write the temp back to its place.
        pad = "    " * indent
        indices = self._call_writeback_indices(e, env)
        lines, call = self._extract_children(e, env, indent)
        args = list(call[3])
        writebacks = []
        for i in sorted(indices):
            if i >= len(args):
                continue
            arg = args[i]
            kind = self.type_of(arg, env)
            tmp = self.fresh("humble_arg_box")
            env[tmp] = kind
            if not hasattr(self, "writeback_box_temps"):
                self.writeback_box_temps = set()
            self.writeback_box_temps.add(tmp)
            record = self.box_record_name(kind)
            lines.append(
                f"{pad}changeable {tmp} be (a {record} with value "
                f"{self.expr(arg, env, kind)})")
            args[i] = ("name", arg[1], tmp)
            if arg[0] in ("name", "field", "index"):
                writebacks.extend(self._assign_place(
                    arg, f"{tmp}'s value", kind, env, indent))
        call = ("call", call[1], call[2], args)
        result_kind = self.type_of(call, env)
        rendered = self.call(call, env)
        if result_kind is None:
            lines.append(f"{pad}{rendered}")
            lines.extend(writebacks)
            return lines, ("num", e[1], 0)
        tmp = self.fresh("humble_value")
        env[tmp] = result_kind
        note = ""
        if H.is_maybe_type(result_kind) or \
                H.is_outcome_type(result_kind) or \
                H.is_list_type(result_kind) or \
                H.is_record_type(result_kind) or \
                result_kind.startswith("closure "):
            note = f" as {self.kind_words(result_kind)}"
        lines.append(f"{pad}changeable {tmp}{note} be {rendered}")
        lines.extend(writebacks)
        return lines, ("name", e[1], tmp)

    def _binding_prologue(self, binding, kind, value_expr, arm, env2,
                          indent):
        """Lines binding a match/loop variable in the arm/body, honouring
        Tok copy semantics and boxed (captured-and-changed) bindings.
        value_expr is the Humble expression holding the incoming value;
        env2[binding] must already hold kind."""
        pad = "    " * indent
        if (self.current_scope, binding) in self.boxed_bindings:
            box = self.box_names[(self.current_scope, binding)]
            record = self.box_record_name(kind)
            value = self.maybe_copy(value_expr, ("name", 0, binding), kind)
            return [f"{pad}changeable {box} be "
                    f"(a {record} with value {value})"]
        mutated = set()
        if arm is not None:
            if arm[0] == "block":
                self.collect_mutated(arm[1], mutated)
            else:
                self.collect_mutated(arm[1], mutated)
        needs_copy = kind and (H.is_record_type(kind)
                               or H.is_maybe_type(kind)
                               or H.is_outcome_type(kind))
        if needs_copy:
            value = self.maybe_copy(value_expr, ("name", 0, binding), kind)
            return [f"{pad}changeable {self.rename(binding)} be {value}"]
        if binding in mutated or self.is_mutated(binding):
            return [f"{pad}changeable {self.rename(binding)} be "
                    f"{value_expr}"]
        return [f"{pad}let {self.rename(binding)} be {value_expr}"]

    def when_lines(self, match_e, env, indent, arm_value, expect=None):
        """match_e: tok match node; arm_value(humble_str)->lines for expr
        arms (already indented for the case body).  Block arms are
        emitted as statements."""
        pad = "    " * indent
        subject, arms = match_e[2], list(match_e[3])
        pre, subject = self.extract(subject, env, indent)
        subj_kind = self.type_of(subject, env)
        # expand a catch-all arm into the missing cases, when the full
        # case list is known
        if any(pat[0] == "wild" for pat, _arm in arms):
            arms = self._expand_wild(subject, subj_kind, arms)
        enum_name = None
        if subj_kind and H.is_record_type(subj_kind):
            rname = subj_kind[len("record "):]
            if rname in self.enums and any(
                    p is not None for _, p in self.enums[rname]):
                enum_name = rname
        lines = list(pre)
        if enum_name:
            subj = self.expr(subject, env)
            if subject[0] not in ("name", "field", "index"):
                tmp = self.fresh("humble_value")
                env[tmp] = subj_kind
                lines.append(f"{pad}let {tmp} be {subj}")
                subj = tmp
            lines.append(f"{pad}when {subj}'s kind is:")
            for pat, arm in arms:
                variant, binding = pat[3], pat[4]
                lines.append(
                    f"{pad}    {self.case_name(enum_name, variant)}:")
                env2 = dict(env)
                body = []
                if binding and binding != "_":
                    payload = dict(self.enums[enum_name]).get(variant)
                    bkind = self.humble_kind(payload) \
                        if payload is not None else None
                    env2[binding] = bkind
                    if payload is not None:
                        body.extend(self._binding_prologue(
                            binding, bkind,
                            f"{subj}'s "
                            f"{self.case_name(enum_name, variant)}_value",
                            arm, env2, indent + 2))
                body.extend(self._arm_body(arm, env2, indent, arm_value, expect))
                lines.extend(body)
            lines.append(f"{pad}done")
            return lines
        subj = self.expr(subject, env)
        lines.append(f"{pad}when {subj} is:")
        for pat, arm in arms:
            variant, binding = pat[3], pat[4]
            env2 = dict(env)
            bkind = self._match_binding_kind(subj_kind, pat) \
                if binding and binding != "_" else None
            if binding and binding != "_":
                env2[binding] = bkind
            # does the binding need its own local (copy / changeable /
            # box), rather than the when-head binding itself?
            mutated = set()
            if arm[0] == "block":
                self.collect_mutated(arm[1], mutated)
            needs_local = bool(binding and binding != "_") and (
                (self.current_scope, binding) in self.boxed_bindings
                or binding in mutated or self.is_mutated(binding)
                or (bkind and (H.is_record_type(bkind)
                               or H.is_maybe_type(bkind)
                               or H.is_outcome_type(bkind)))
                or variant == "Err")
            head_name = self.fresh("humble_bound") if needs_local else \
                self.rename(binding) if binding and binding != "_" \
                else self.fresh("humble_item")
            if variant in ("Some",):
                head = f"some {head_name}"
            elif variant == "Nothing":
                head = "nothing"
            elif variant in ("Worked", "Ok"):
                head = f"worked {head_name}"
            elif variant in ("Failed", "Err"):
                head = f"failed {head_name}"
            else:
                head = self.case_name(pat[2] or "", variant)
            lines.append(f"{pad}    {head}:")
            body = []
            if needs_local:
                if variant == "Err":
                    helper = self.error_code_helper()
                    value = f"{helper}({head_name})"
                else:
                    value = head_name
                body.extend(self._binding_prologue(
                    binding, bkind, value, arm, env2, indent + 2))
            body.extend(self._arm_body(arm, env2, indent, arm_value, expect))
            lines.extend(body)
        lines.append(f"{pad}done")
        return lines

    def _arm_body(self, arm, env2, indent, arm_value, expect=None):
        pad = "    " * indent
        if arm[0] == "block":
            body = self.block(arm[1], env2, indent + 2)
            if not body:
                body = [f"{pad}        let {self.fresh('humble_unused')} be 0"]
            return body
        pre, expr = self.extract(arm[1], env2, indent + 2)
        return pre + arm_value(self.expr(expr, env2, expect))

    def _expand_wild(self, subject, subj_kind, arms):
        covered = set()
        for pat, _arm in arms:
            if pat[0] == "variant_pat":
                covered.add({"Ok": "Worked", "Err": "Failed"}.get(
                    pat[3], pat[3]))
        if subj_kind and H.is_maybe_type(subj_kind):
            cases = ["Some", "Nothing"]
        elif subj_kind and H.is_outcome_type(subj_kind):
            cases = ["Worked", "Failed"]
        elif subj_kind and H.is_record_type(subj_kind) and \
                subj_kind[len("record "):] in self.enums:
            cases = [v for v, _p in
                     self.enums[subj_kind[len("record "):]]]
        elif subj_kind and subj_kind.startswith("choice "):
            cases = [v for v, _p in
                     self.enums[subj_kind[len("choice "):]]]
        else:
            raise TranspileError(
                "Tok '_' match arm: the full case list cannot be told "
                "here, so Humble 'when' cannot name every case.")
        out = []
        for pat, arm in arms:
            if pat[0] == "wild":
                for case in cases:
                    if case not in covered:
                        out.append((("variant_pat", pat[1], None, case,
                                     None), arm))
            else:
                out.append((pat, arm))
        return out

    def _writeback_lines(self, indent):
        pad = "    " * indent
        lines = []
        for target, source, flag in self.current_writebacks:
            if flag:
                lines.append(f"{pad}if {flag}:")
                lines.append(f"{pad}    set {target} to {source}")
                lines.append(f"{pad}done")
            else:
                lines.append(f"{pad}set {target} to {source}")
        return lines

    def _block_or_noop(self, stmts, env, indent):
        lines = self.block(stmts, env, indent)
        if not lines:
            pad = "    " * indent
            lines = [f"{pad}let {self.fresh('humble_unused')} be 0"]
        return lines

    def _convert_value(self, rendered, value_node, value_kind,
                       target_kind, env):
        if target_kind == "byte" and value_kind == "text" and \
                value_node[0] not in ("char", "str", "index"):
            return f"{self.byte_of_helper()}({rendered})"
        if target_kind == "text" and value_kind == "byte" and \
                value_node[0] not in ("char", "array", "index"):
            return f"{self.char_of_helper()}({rendered})"
        return rendered


    def compound_value(self, op, current, rhs, kind=None):
        """Humble expression for Tok `target op= rhs`, given the
        target's current value and the rendered rhs. The rhs is a
        whole expression (c += n & 1 adds the masked value), and
        numeric ops wrap like Tok i64 arithmetic."""
        helpers = {"+=": "humble_wrap_add", "-=": "humble_wrap_sub",
                   "*=": "humble_wrap_mul", "&=": "humble_bit_and",
                   "|=": "humble_bit_or", "^=": "humble_bit_xor",
                   "<<=": "humble_bit_shl", ">>=": "humble_bit_shr"}
        if op == "+=" and kind == "text":
            return f"({current} + ({rhs}))"
        if op in helpers:
            return f"{self.bit_helper(helpers[op])}({current}, {rhs})"
        if op in ("/=", "%="):
            return f"({current} {op[0]} ({rhs}))"
        raise TranspileError(f"Tok assignment '{op}' has no Humble mapping yet.")

    def stmt(self, st, env, indent):
        pad = "    " * indent
        t = st[0]
        if t in ("break", "continue"):
            if self.current_loop is None:
                raise TranspileError(
                    f"Tok '{t}' outside a loop has no Humble mapping.")
            flag = self.current_loop[0] if t == "break" \
                else self.current_loop[1]
            if flag is None:
                raise TranspileError(
                    f"Tok '{t}' outside a loop has no Humble mapping.")
            return [f"{pad}set {flag} to yes"]
        if t == "decl":
            name, e = st[2], st[3]
            if name in self.boxed and e[0] == "array" and len(e[2]) == 1:
                inner = e[2][0]
                kind = self.type_of(inner, env)
                env[name] = kind
                rendered = self.maybe_copy(
                    self.expr(inner, env, kind), inner, kind)
                note = f" as {self.kind_words(kind)}" \
                    if self.kind_needs_note(kind) else ""
                return [f"{pad}changeable {self.rename(name)}{note} "
                        f"be {rendered}"]
            kind = self.type_of(e, env)
            env[name] = kind
            note = f" as {self.kind_words(kind)}" \
                if self.kind_needs_note(kind) else ""
            pre, e = self.extract(e, env, indent)
            if kind is None and e[0] == "name":
                kind = env.get(e[2])
                env[name] = kind
            if e[0] == "array" and not e[2] and kind is None:
                raise TranspileError(
                    "empty Tok array literal cannot be typed; give it "
                    "a context like a parameter or field kind.")
            rendered = self.expr(e, env, kind)
            rendered = self.maybe_copy(rendered, e, kind)
            if (self.current_scope, name) in self.boxed_bindings:
                box = self.box_names[(self.current_scope, name)]
                record = self.box_record_name(kind)
                self_capture = e[0] == "closure" and any(
                    cap["name"] == name and cap.get("self_capture")
                    for cap in self.closures[e[6]]["captures"])
                if self_capture:
                    return pre + [
                        f"{pad}changeable {box} be (a {record} with "
                        f"value {self.default_value(kind)})",
                        f"{pad}set {box}'s value to {rendered}"]
                return pre + [
                    f"{pad}changeable {box} be (a {record} with "
                    f"value {rendered})"]
            note = ""
            if kind and (self.kind_needs_note(kind)
                         or H.is_maybe_type(kind)
                         or H.is_outcome_type(kind)):
                note = f" as {self.kind_words(kind)}"
            mutable = "changeable" if self.is_mutated(name) else "let"
            return pre + [f"{pad}{mutable} {self.rename(name)}{note} "
                          f"be {rendered}"]
        if t == "assign":
            return self._assign_stmt(st, env, indent)
        if t == "if":
            pre, cond = self.extract(st[2], env, indent)
            lines = pre + [f"{pad}if {self.expr(cond, env, 'truth')}:"]
            lines.extend(self._block_or_noop(st[3], dict(env), indent + 1))
            if st[4]:
                if len(st[4]) == 1 and st[4][0][0] == "if":
                    nested = self.stmt(st[4][0], env, indent)
                    nested[0] = nested[0].replace(
                        f"{pad}if ", f"{pad}otherwise if ", 1)
                    if nested and nested[-1].strip() == "done":
                        nested = nested[:-1]
                    lines.extend(nested)
                else:
                    lines.append(f"{pad}otherwise:")
                    lines.extend(self._block_or_noop(
                        st[4], dict(env), indent + 1))
            lines.append(f"{pad}done")
            return lines
        if t in ("for_range", "for_each", "for_cond"):
            return self._loop_stmt(st, env, indent)
        if t == "ret":
            flush = self.flush_lines(indent)
            if st[2] is None:
                return flush + self._writeback_lines(indent) + \
                    [f"{pad}give back"]
            pre, e2 = self.extract(st[2], env, indent)
            rk = getattr(self, "current_return_kind", None)
            kind = rk if rk is not None else self.type_of(e2, env)
            rendered = self.expr(e2, env, kind)
            rendered = self.maybe_copy(rendered, e2, kind)
            rendered = self._convert_value(
                rendered, e2, self.type_of(e2, env), kind, env)
            return pre + flush + self._writeback_lines(indent) + \
                [f"{pad}give back {rendered}"]
        if t == "expr_stmt":
            e = st[2]
            if e[0] == "match":
                return self.when_lines(
                    e, env, indent,
                    lambda v: [f"{pad}        let "
                               f"{self.fresh('humble_unused')} be {v}"])
            if e[0] == "propagate":
                pre, _ = self.extract(e, env, indent)
                return pre
            if e[0] == "call" and self._call_writeback_indices(e, env):
                pre, _dummy = self.extract(e, env, indent)
                return pre
            pre, e2 = self.extract(e, env, indent)
            if e2[0] == "call" and e2[2][0] == "name" and \
                    e2[2][2].startswith("humble_say_"):
                return pre + [f"{pad}say {self.expr(e2[3][0], env)}"]
            return pre + [f"{pad}{self.expr(e2, env)}"]
        raise TranspileError(
            f"the Tok {t!r} statement has no Humble mapping yet.")

    def _hoist_place_parts(self, target, env, indent):
        """Bind call-bearing index expressions in a place to temps, so
        the place can be read and written without repeating the call."""
        lines = []
        pad = "    " * indent

        def has_call(node):
            if isinstance(node, tuple):
                if node and node[0] == "closure":
                    return False
                if node and node[0] == "call":
                    return True
                return any(has_call(c) for c in node[1:])
            if isinstance(node, list):
                return any(has_call(c) for c in node)
            return False

        def walk(node):
            if node[0] == "index":
                base = walk(node[2])
                idx = node[3]
                if has_call(idx):
                    tmp = self.fresh("humble_index")
                    env[tmp] = "number"
                    lines.append(
                        f"{pad}let {tmp} be {self.expr(idx, env, 'number')}")
                    idx = ("name", node[1], tmp)
                return ("index", node[1], base, idx)
            if node[0] == "field":
                return ("field", node[1], walk(node[2]), node[3])
            return node

        return lines, walk(target)

    def _assign_stmt(self, st, env, indent):
        pad = "    " * indent
        target, op, e = st[2], st[3], st[4]
        disconnect = []
        if op == "=" and target[0] == "name":
            box = self.box_names.get((self.current_scope, target[2]))
            for _target, source, flag in self.current_writebacks:
                if flag and source in (self.rename(target[2]),
                                       self.local_name_map.get(
                                           target[2]),
                                       f"{box}'s value" if box else None):
                    disconnect = self._writeback_lines(indent) + \
                        [f"{pad}set {flag} to no"]
                    break
        # humble_push_ assignment -> add / rebuilt list
        if op == "=" and e[0] == "call" and e[2][0] == "name" and \
                e[2][2].startswith("humble_push_"):
            pre, target = self.extract(target, env, indent)
            hoist, target = self._hoist_place_parts(target, env, indent)
            target_kind = self.type_of(target, env)
            elem = H.elem_type(target_kind) if target_kind and \
                H.is_list_type(target_kind) else None
            value = self.maybe_copy(
                self.expr(e[3][1], env, elem), e[3][1], elem)
            plain = self.plain_place_name(target[2]) \
                if target[0] == "name" else None
            if plain is None and target[0] == "index" and \
                    target[2][0] == "name" and \
                    target[2][2] in self.boxed and \
                    target[3][0] == "num" and target[3][2] == 0:
                # boxed changeable parameter: grow the caller's list
                # in place, since setting the parameter would not
                # reach the caller
                plain = self.plain_place_name(target[2][2])
            if plain is not None:
                return pre + hoist + [f"{pad}add {value} to {plain}"]
            helper = self.push_helper(elem)
            rebuilt = f"{helper}({self.expr(target, env)}, {value})"
            return pre + hoist + self._assign_place(
                target, rebuilt, target_kind, env, indent)
        pre, target = self.extract(target, env, indent)
        hoist, target = self._hoist_place_parts(target, env, indent)
        pre_value, e = self.extract(e, env, indent)
        pre = disconnect + pre
        target_kind = self.type_of(target, env)
        if op != "=":
            # compound assignment: numeric ops wrap / go bitwise
            # through the generated helpers, text += joins; the
            # whole rhs is the second value (c += n & 1)
            if target_kind == "text" and op == "+=":
                rendered = (f"({self.expr(target, env, 'text')} + "
                            f"{self.expr(e, env, 'text')})")
            else:
                read_kind = "number" if target_kind in ("byte", "text") \
                    else target_kind
                current = self.expr(target, env, read_kind)
                # float compound assignment goes through the
                # rational helpers, never the wrapping i64 helpers
                rendered = self.compound_float(
                    op[:-1], current, target_kind, e, env)
                if rendered is None:
                    rendered = self.compound_value(
                        op, current,
                        self.expr(e, env, "number"), target_kind)
                    if target_kind == "byte":
                        # a Tok u8 wraps within its 8 bits
                        rendered = f"((({rendered}) % 256) + 256) % 256"
            return pre + hoist + pre_value + self._assign_place(
                target, rendered, target_kind, env, indent,
                compound=True)
        value_kind = self.type_of(e, env)
        if target[0] == "index" and \
                self.type_of(target[2], env) == "text":
            # writing a byte into text
            if value_kind == "text" or e[0] in ("char", "str"):
                rendered = self.expr(e, env, "text")
            else:
                rendered = (f"{self.char_of_helper()}"
                            f"({self.expr(e, env, 'number')})")
            return pre + hoist + pre_value + self._assign_place(
                target, rendered, "byte", env, indent)
        rendered = self.expr(e, env, target_kind)
        rendered = self.maybe_copy(rendered, e, target_kind)
        rendered = self._convert_value(
            rendered, e, value_kind, target_kind, env)
        return pre + hoist + pre_value + self._assign_place(
            target, rendered, target_kind, env, indent)

    def push_helper(self, elem_kind):
        name = self.helper_name(
            f"humble_push_list_{san_kind(elem_kind or 'number')}")
        if name not in self.generated_tasks:
            ek = elem_kind or "number"
            self.generated_tasks[name] = f"""to {name} a items as list of {self.kind_words(ek)} and a value as {self.kind_words(ek)}:
    changeable out as list of {self.kind_words(ek)} be an empty list of {self.kind_words(ek)}
    for each humble_element in items:
        add humble_element to out
    done
    add value to out
    give back out
done"""
        return name

    def _assign_place(self, target, rendered, target_kind, env, indent,
                      compound=False):
        pad = "    " * indent
        if target[0] == "name":
            plain = self.plain_place_name(target[2])
            if plain is not None:
                return [f"{pad}set {plain} to {rendered}"]
            return [f"{pad}set {self.var_expr(target[2], env)} "
                    f"to {rendered}"]
        if target[0] == "field":
            base, field = target[2], target[3]
            if base[0] == "index" and base[2][0] == "name" and \
                    base[2][2] in self.boxed and \
                    base[3][0] == "num" and base[3][2] == 0:
                owner = self.plain_place_name(base[2][2]) or \
                    self.rename(base[2][2])
                return [f"{pad}set {owner}'s {self.rename(field)} "
                        f"to {rendered}"]
            plain = self.plain_place_name(base[2]) \
                if base[0] == "name" else None
            if plain is not None:
                return [f"{pad}set {plain}'s {self.rename(field)} "
                        f"to {rendered}"]
            tmp = self.fresh("humble_record")
            base_kind = self.type_of(base, env)
            env[tmp] = base_kind
            return [f"{pad}changeable {tmp} be {self.expr(base, env)}",
                    f"{pad}set {tmp}'s {self.rename(field)} to {rendered}"]
        if target[0] == "index":
            base, idx = target[2], target[3]
            if base[0] == "name" and base[2] in self.boxed and \
                    idx[0] == "num" and idx[2] == 0:
                return self._assign_place(
                    base, rendered, target_kind, env, indent, compound)
            bk = self.type_of(base, env)
            place = self.place_expr(idx, env)
            if bk == "text":
                letter = rendered if not compound else \
                    f"{self.char_of_helper()}({rendered})"
                helper = self.set_letter_helper()
                rebuilt = (f"{helper}({self.expr(base, env, 'text')}, "
                           f"{place}, {letter})")
                return self._assign_place(
                    base, rebuilt, "text", env, indent)
            if not bk or not H.is_list_type(bk):
                raise TranspileError(
                    "Tok index assignment on that kind has no Humble "
                    "mapping yet (its kind cannot be told here).")
            helper = self.set_item_helper(H.elem_type(bk))
            rebuilt = (f"{helper}({self.expr(base, env)}, {place}, "
                       f"{rendered})")
            return self._assign_place(base, rebuilt, bk, env, indent)
        raise TranspileError(
            "Tok assignment target has no Humble mapping yet.")

    def _invariant_check_place(self, place, env, indent):
        kind = self.type_of(place, env)
        if kind and H.is_record_type(kind) and \
                self.struct_invariant(kind[len("record "):]) is not None:
            pad = "    " * indent
            checker = self.invariant_checker(kind[len("record "):])
            check = self.fresh("humble_check")
            return [f"{pad}let {check} be "
                    f"{checker}({self.expr(place, env)})"]
        return []

    # -- loops ---------------------------------------------------------------
    def _loop_invariant_lines(self, invariant, env, indent, seen_var):
        if invariant is None:
            return []
        pad = "    " * indent
        free = []
        self._free_expr(invariant, {"seen"}, free)
        args = []
        params = []
        arg_env = {}
        mapping = {}
        for name in free:
            if name in self.BUILTIN_NAMES or name in self.fns or \
                    name in self.structs or name in self.enums or \
                    self._variant_kind(name):
                continue
            kind = env.get(name)
            if kind is None and self.is_global(name):
                kind = self.global_kinds.get(name)
            if kind is None:
                raise TranspileError(
                    f"the kind of {name!r} in a Tok loop invariant "
                    "cannot be told here.")
            arg_name = f"humble_inv_arg{len(params) + 1}"
            mapping[name] = arg_name
            params.append((arg_name, kind))
            arg_env[arg_name] = kind
            args.append(self.expr(("name", 0, name), env, kind))
        if seen_var is not None:
            arg_name = f"humble_inv_arg{len(params) + 1}"
            mapping["seen"] = arg_name
            params.append((arg_name, "number"))
            arg_env[arg_name] = "number"
            args.append(seen_var)
        # does the invariant call a fn that needs the globals box?
        needs_globals = []

        def scan(node):
            if isinstance(node, tuple):
                if node and node[0] == "call" and \
                        node[2][0] == "name" and \
                        self.fn_needs_globals.get(node[2][2]):
                    needs_globals.append(node[2][2])
                for c in node[1:]:
                    scan(c)
            elif isinstance(node, list):
                for c in node:
                    scan(c)
        scan(invariant)

        def rewrite(node):
            if isinstance(node, tuple):
                if node and node[0] == "name" and node[2] in mapping:
                    return ("name", node[1], mapping[node[2]])
                if node and node[0] == "closure":
                    return node
                return tuple(rewrite(c) for c in node)
            if isinstance(node, list):
                return [rewrite(c) for c in node]
            return node

        checker = self.fresh("humble_invariant_")
        header_params = []
        for arg_name, kind in params:
            if kind in ("number", "byte"):
                header_params.append(f"a {arg_name}")
            else:
                header_params.append(
                    f"a {arg_name} as {self.kind_words(kind)}")
        globals_param = None
        if needs_globals:
            globals_param = "humble_globals_in"
            header_params.append(
                f"a {globals_param} as {self.globals_record}")
            args.append(self.globals_ref())
        saved = (self.current_scope, self.current_captures,
                 self.local_name_map, self.in_contract,
                 getattr(self, "contract_globals_var", None))
        self.current_scope = checker
        self.current_captures = {}
        self.local_name_map = {}
        self.in_contract = True
        self.contract_globals_var = globals_param or self.globals_var
        try:
            needs = " and ".join(
                self.expr(conj, arg_env, "truth")
                for conj in self.split_and(rewrite(invariant)))
        finally:
            (self.current_scope, self.current_captures,
             self.local_name_map, self.in_contract,
             self.contract_globals_var) = saved
        header = f"to {checker}"
        if header_params:
            header += " " + " and ".join(header_params)
        self.generated_tasks[checker] = f"""{header}:
    needs {needs}
    give back yes
done"""
        check = self.fresh("humble_check")
        return [f"{pad}let {check} be {checker}({', '.join(args)})"]

    def _loop_stmt(self, st, env, indent):
        pad = "    " * indent
        t = st[0]
        body = st[-2] if t in ("for_range", "for_each") else st[3]
        invariant = st[-1] if t in ("for_range", "for_each") else st[4]
        has_break = self._contains_loop_exit(body, {"break"})
        has_continue = self._contains_loop_exit(body, {"continue"})
        break_flag = self.fresh("humble_break") if has_break else None
        continue_flag = self.fresh("humble_continue") \
            if has_continue else None
        invariant_names = []
        if invariant is not None:
            self._free_expr(invariant, set(), invariant_names)
        uses_seen = "seen" in invariant_names
        if uses_seen and t == "for_cond":
            raise TranspileError(
                "Tok loop invariant 'seen' on a condition loop has no "
                "Humble mapping yet (seen is the sum of elements seen "
                "so far in a slice/range loop).")
        seen_var = self.fresh("humble_seen") if uses_seen else None
        var = st[2] if t in ("for_range", "for_each") else None
        lines = []
        if break_flag:
            lines.append(f"{pad}changeable {break_flag} be no")
        if seen_var:
            lines.append(f"{pad}changeable {seen_var} be 0")

        def body_lines(env2, element_expr, body_indent):
            out = []
            bpad = "    " * body_indent
            if continue_flag:
                out.append(f"{bpad}changeable {continue_flag} be no")
            out.extend(self._loop_invariant_lines(
                invariant, env2, body_indent, seen_var))
            if seen_var:
                if element_expr is None:
                    raise TranspileError(
                        "Tok loop invariant 'seen' needs number "
                        "elements to sum.")
                out.append(f"{bpad}set {seen_var} to {seen_var} + "
                           f"{element_expr}")
            saved_loop = self.current_loop
            self.current_loop = (break_flag, continue_flag) \
                if (break_flag or continue_flag) else None
            try:
                out.extend(self._block_or_noop(body, env2, body_indent))
            finally:
                self.current_loop = saved_loop
            return out

        def final_invariant(env2):
            if invariant is None or has_break:
                return []
            if var is not None and var in invariant_names:
                return []
            return self._loop_invariant_lines(
                invariant, env2, indent, seen_var)

        if t == "for_range":
            lo, hi = st[3], st[4]
            pre_lo, lo = self.extract(lo, env, indent)
            pre_hi, hi = self.extract(hi, env, indent)
            lines.extend(pre_lo + pre_hi)
            env2 = dict(env)
            env2[var] = "number"
            mutated = set()
            self.collect_mutated(body, mutated)
            if not has_break and var not in mutated and \
                    not self.is_mutated(var) and \
                    (self.current_scope, var) not in self.boxed_bindings:
                lines.append(
                    f"{pad}repeat with {self.rename(var)} from "
                    f"{self.expr(lo, env, 'number')} to "
                    f"({self.expr(hi, env, 'number')}) - 1:")
                lines.extend(body_lines(
                    env2, self.rename(var), indent + 1))
                lines.append(f"{pad}done")
            else:
                counter = self.fresh("humble_i")
                hi_var = self.fresh("humble_hi")
                env[counter] = "number"
                env[hi_var] = "number"
                lines.append(
                    f"{pad}changeable {counter} be "
                    f"{self.expr(lo, env, 'number')}")
                lines.append(
                    f"{pad}let {hi_var} be {self.expr(hi, env, 'number')}")
                cond = f"{counter} is less than {hi_var}"
                if break_flag:
                    cond = f"not {break_flag} and {cond}"
                lines.append(f"{pad}repeat while {cond}:")
                inner = []
                inner.extend(self._binding_prologue(
                    var, "number", counter, ("block", body), env2,
                    indent + 1))
                inner.extend(body_lines(env2, counter, indent + 1))
                inner.append(f"{pad}    set {counter} to {counter} + 1")
                lines.extend(inner)
                lines.append(f"{pad}done")
            lines.extend(final_invariant(env))
            return lines
        if t == "for_each":
            coll = st[3]
            pre, coll = self.extract(coll, env, indent)
            lines.extend(pre)
            coll_kind = self.type_of(coll, env)
            if coll_kind == "text":
                elem_kind = "byte"
            elif coll_kind and H.is_list_type(coll_kind):
                elem_kind = H.elem_type(coll_kind)
            else:
                raise TranspileError(
                    "Tok for-each over that kind has no Humble mapping "
                    "yet (its kind cannot be told here).")
            env2 = dict(env)
            env2[var] = elem_kind
            mutated = set()
            self.collect_mutated(body, mutated)
            direct = coll_kind != "text" and not has_break and \
                var not in mutated and not self.is_mutated(var) and \
                (self.current_scope, var) not in self.boxed_bindings and \
                not (elem_kind and (H.is_record_type(elem_kind)
                                    or H.is_maybe_type(elem_kind)
                                    or H.is_outcome_type(elem_kind)))
            if direct:
                lines.append(
                    f"{pad}for each {self.rename(var)} in "
                    f"{self.expr(coll, env)}:")
                element = self.rename(var) \
                    if elem_kind in ("number", "byte") else None
                lines.extend(body_lines(env2, element, indent + 1))
                lines.append(f"{pad}done")
            else:
                coll_var = self.fresh("humble_items")
                count_var = self.fresh("humble_count")
                index_var = self.fresh("humble_i")
                env[coll_var] = coll_kind
                env[count_var] = "number"
                env[index_var] = "number"
                note = f" as {self.kind_words(coll_kind)}" \
                    if H.is_list_type(coll_kind) else ""
                lines.append(
                    f"{pad}let {coll_var}{note} be "
                    f"{self.expr(coll, env, coll_kind)}")
                if coll_kind == "text":
                    lines.append(
                        f"{pad}let {count_var} be length of {coll_var}")
                    element = (f"{self.byte_of_helper()}"
                               f"(letter {index_var} of {coll_var})")
                else:
                    lines.append(
                        f"{pad}let {count_var} be how many in {coll_var}")
                    element = f"item {index_var} in {coll_var}"
                lines.append(f"{pad}changeable {index_var} be 1")
                cond = f"{index_var} is at most {count_var}"
                if break_flag:
                    cond = f"not {break_flag} and {cond}"
                lines.append(f"{pad}repeat while {cond}:")
                inner = []
                inner.extend(self._binding_prologue(
                    var, elem_kind, element, ("block", body), env2,
                    indent + 1))
                seen_element = element if elem_kind in \
                    ("number", "byte") else None
                inner.extend(body_lines(env2, seen_element, indent + 1))
                inner.append(
                    f"{pad}    set {index_var} to {index_var} + 1")
                lines.extend(inner)
                lines.append(f"{pad}done")
            lines.extend(final_invariant(env))
            return lines
        # for_cond
        pre, cond = self.extract(st[2], env, indent)
        if pre:
            raise TranspileError(
                "a Tok match/propagate inside a loop condition has "
                "no Humble form (it would need re-checking each turn).")
        cond_text = self.expr(cond, env, "truth")
        if break_flag:
            cond_text = f"not {break_flag} and ({cond_text})"
        lines.append(f"{pad}repeat while {cond_text}:")
        lines.extend(body_lines(dict(env), None, indent + 1))
        lines.append(f"{pad}done")
        lines.extend(final_invariant(env))
        return lines

    def is_mutated(self, name):
        if name in getattr(self, "mutated", set()):
            return True
        info = self.bindings.get((self.current_scope, name))
        if info and (info["assigned_in"] or info["mutated_in"]):
            return True
        return False

    def collect_mutated(self, node, acc):
        if isinstance(node, tuple):
            if node and node[0] == "assign" and len(node) > 2:
                root = self._root_name(node[2])
                if root is not None:
                    acc.add(root)
            for c in node[1:]:
                self.collect_mutated(c, acc)
        elif isinstance(node, list):
            for c in node:
                self.collect_mutated(c, acc)

    # -- whole program ---------------------------------------------------------
    def run(self):
        out = ["# Transpiled from Tok by tok2humble.",
               "# Tok counts from 0; Humble counts from 1 (adjusted).", ""]
        for path in self.uses:
            hum_path = path[:-4] + ".hum" if path.endswith(".tok") else path
            out.append(f'use "{hum_path}"')
        if self.uses:
            out.append("")
        float_insert_at = len(out)
        # records from structs
        for name, fields in self.structs.items():
            out.append(f"record {name}:")
            for fname, ftype in fields:
                kind = self.humble_kind(ftype)
                out.append(f"    {self.rename(fname)} is "
                           f"{self.kind_words(kind)}")
            out.append("done")
            out.append("")
        for name, variants in self.enums.items():
            if name.startswith("Maybe_") or name.startswith("Outcome_"):
                continue
            if any(p is not None for _, p in variants):
                out.append(f"choice {name}Kind:")
                for vname, _ in variants:
                    out.append(f"    {self.case_name(name, vname)}")
                out.append("done")
                out.append("")
                out.append(f"record {name}:")
                out.append(f"    kind is {name}Kind")
                for vname, payload in variants:
                    if payload is not None:
                        kind = self.humble_kind(payload)
                        out.append(
                            f"    {self.case_name(name, vname)}_value "
                            f"is {self.kind_words(kind)}")
                out.append("done")
                out.append("")
            else:
                out.append(f"choice {name}:")
                for vname, _ in variants:
                    out.append(f"    {self.case_name(name, vname)}")
                out.append("done")
                out.append("")
        # closure shape records (defunctionalised fn values)
        for shape in sorted(self.shapes.values(), key=lambda s: s["id"]):
            out.append(f"record {shape['record']}:")
            out.append("    id is number")
            for fname, storage, _cid, _cap in shape["fields"]:
                out.append(f"    {fname} is maybe "
                           f"{self.kind_words(storage)}")
            out.append("done")
            out.append("")
        for kind in sorted(self.box_kinds):
            out.append(f"record {self.box_record_name(kind)}:")
            out.append(f"    value is {self.kind_words(kind)}")
            out.append("done")
            out.append("")
        if self.globals_boxed:
            out.append(f"record {self.globals_record}:")
            for g in self.globals:
                kind = self.global_kinds.get(g[2])
                out.append(f"    {self.rename(g[2])} is "
                           f"{self.kind_words(kind)}")
            out.append("done")
            out.append("")
        for d in self.decls:
            if d[0] == "struct" and d[4] is not None:
                out.append(f"# Tok invariant on {d[2]} is checked when "
                           "one is made, passed, or given back.")
                out.append("")
        body_out = []
        for d in self.decls:
            if d[0] == "fn":
                if d[2].startswith("humble_"):
                    continue
                body_out.extend(self.emit_fn(d))
                body_out.append("")
        # dispatch tasks for shapes that are actually called; generating
        # one may need another (a closure calling a closure)
        while True:
            pending = [s for s in self.shapes.values()
                       if s.get("dispatch_needed")
                       and s["dispatch"] not in self.generated_tasks]
            if not pending:
                break
            for shape in pending:
                self._emit_dispatch(shape)
        helpers = []
        for name in sorted(self.generated_tasks):
            if self.generated_tasks[name]:
                helpers.append(self.generated_tasks[name])
                helpers.append("")
        if self.float_used:
            # Tok f64 as an exact rational record; see docs/transpilers.md
            out[float_insert_at:float_insert_at] = [
                "# Tok float (f64) values are exact rationals: num/den",
                "# reduced, den = 0 is infinity (sign in num),",
                "# num = 0 with den = 0 is NaN, zero is always 0/1.",
                f"record {self.float_record}:",
                "    num is a number",
                "    den is a number",
                "done",
                "",
            ]
        return "\n".join(out + helpers + body_out).rstrip() + "\n"

    def _emit_dispatch(self, shape):
        if len(shape["params"]) > 5:
            raise TranspileError(
                "Tok closure with more than 5 parameters has no "
                "Humble mapping yet (a Humble task takes at most 6 "
                "values, one of which is the closure itself).")
        saved = (self.current_scope, self.current_cid,
                 self.current_captures, self.local_name_map,
                 self.current_return_kind, self.mutated,
                 getattr(self, "pending_needed", False),
                 self.pending_name, self.current_loop, self.in_contract)
        header_params = [f"a {shape['closure_param']} as "
                         f"{shape['record']}"]
        for i, (arg_name, kind) in enumerate(
                zip(shape["arg_names"], shape["params"])):
            if i in shape.get("writeback", ()):
                header_params.append(
                    f"a changeable {arg_name} as "
                    f"{self.kind_words(self.box_kind(kind))}")
            elif kind in ("number", "byte"):
                header_params.append(f"a {arg_name}")
            else:
                header_params.append(
                    f"a {arg_name} as {self.kind_words(kind)}")
        lines = [f"to {shape['dispatch']} " + " and ".join(header_params)
                 + ":"]
        self.pending_needed = any(
            info["body"] is not None and self.scan_pending(info["body"])
            for info in shape["closures"])
        self.pending_name = self.fresh("humble_pending_")
        if self.pending_needed:
            lines.append(f"    changeable {self.pending_name} be \"\"")
        self.current_return_kind = shape["ret"]
        self.current_loop = None
        self.in_contract = False
        if not shape["closures"]:
            lines.append("    let humble_unused be 0")
        for idx, info in enumerate(shape["closures"]):
            keyword = "if" if idx == 0 else "otherwise if"
            lines.append(f"    {keyword} {shape['closure_param']}'s id "
                         f"is {info['dispatch_id']}:")
            lines.extend(self._dispatch_branch(shape, info, 2))
        if shape["closures"]:
            lines.append("    done")
        lines.extend(self.flush_lines(1))
        if shape["ret"] is not None:
            lines.append(
                f"    give back {self.default_value(shape['ret'])}")
        lines.append("done")
        self.generated_tasks[shape["dispatch"]] = "\n".join(lines)
        (self.current_scope, self.current_cid, self.current_captures,
         self.local_name_map, self.current_return_kind, self.mutated,
         self.pending_needed, self.pending_name, self.current_loop,
         self.in_contract) = saved

    def _dispatch_branch(self, shape, info, indent):
        pad = "    " * indent
        lines = []
        env = {}
        self.current_scope = info["scope"]
        self.current_cid = info["cid"]
        self.current_captures = {c["name"]: c for c in info["captures"]}
        self.local_name_map = {}
        self.current_writebacks = []
        field_of = {}
        for fname, _storage, cid, cap_name in shape["fields"]:
            if cid == info["cid"]:
                field_of[cap_name] = fname
        # captures out of their maybe fields
        for cap in info["captures"]:
            name, kind = cap["name"], cap["kind"]
            env[name] = kind
            fname = field_of[name]
            captured = self.fresh("humble_captured")
            if cap["boxed"]:
                box = self.capture_box_names[(info["cid"], name)]
                record = self.box_record_name(kind)
                lines.append(
                    f"{pad}changeable {box} be (a {record} with value "
                    f"{self.default_value(kind)})")
                target = box
            else:
                note = ""
                if kind and (H.is_maybe_type(kind)
                             or H.is_outcome_type(kind)
                             or H.is_list_type(kind)
                             or H.is_record_type(kind)
                             or kind.startswith("closure ")
                             or kind.startswith("choice ")):
                    note = f" as {self.kind_words(kind)}"
                lines.append(
                    f"{pad}changeable {self.rename(name)}{note} be "
                    f"{self.default_value(kind)}")
                target = self.rename(name)
            lines.append(
                f"{pad}when {shape['closure_param']}'s {fname} is:")
            lines.append(f"{pad}    some {captured}:")
            lines.append(f"{pad}        set {target} to {captured}")
            lines.append(f"{pad}    nothing:")
            lines.append(
                f"{pad}        let {self.fresh('humble_unused')} be 0")
            lines.append(f"{pad}done")
        if info["needs_globals"]:
            fname = field_of[None]
            captured = self.fresh("humble_captured")
            defaults = " and ".join(
                f"{self.rename(g[2])} "
                f"{self.default_value(self.global_kinds.get(g[2]))}"
                for g in self.globals)
            lines.append(
                f"{pad}changeable {self.globals_var} be "
                f"(a {self.globals_record} with {defaults})")
            lines.append(
                f"{pad}when {shape['closure_param']}'s {fname} is:")
            lines.append(f"{pad}    some {captured}:")
            lines.append(
                f"{pad}        set {self.globals_var} to {captured}")
            lines.append(f"{pad}    nothing:")
            lines.append(
                f"{pad}        let {self.fresh('humble_unused')} be 0")
            lines.append(f"{pad}done")
        if info["fn"] is not None:
            # top-level fn used as a value
            for g in self.globals:
                env[g[2]] = self.global_kinds.get(g[2])
            args = []
            for arg_name, kind in zip(shape["arg_names"],
                                      shape["params"]):
                env[arg_name] = kind
                args.append(("name", 0, arg_name))
            if not hasattr(self, "writeback_box_temps"):
                self.writeback_box_temps = set()
            for i, arg_name in enumerate(shape["arg_names"]):
                if i in shape.get("writeback", ()):
                    self.writeback_box_temps.add(arg_name)
            call = ("call", 0, ("name", 0, info["fn"]), args)
            rendered = self.call(call, env, shape["ret"])
            lines.extend(self.flush_lines(indent))
            if shape["ret"] is not None:
                lines.append(f"{pad}give back {rendered}")
            else:
                lines.append(f"{pad}{rendered}")
            return lines
        # parameters: copy records, box captured-and-changed, alias the
        # rest when the body changes them
        self.mutated = set()
        self.collect_mutated(info["body"], self.mutated)
        for param_index, (pname, kind, arg_name) in enumerate(zip(
                info["params"], info["param_kinds"],
                shape["arg_names"])):
            env[pname] = kind
            writeback = param_index in shape.get("writeback", ())
            plain_assigned = info["scope"] in self.bindings.get(
                (info["scope"], pname), {}).get("assigned_in", ())
            if (info["scope"], pname) in self.boxed_bindings:
                box = self.box_names[(info["scope"], pname)]
                record = self.box_record_name(kind)
                incoming = f"{arg_name}'s value" if writeback else arg_name
                value = self.maybe_copy(incoming, ("name", 0, pname), kind)
                lines.append(
                    f"{pad}changeable {box} be (a {record} with value "
                    f"{value})")
                if writeback:
                    flag = None
                    if plain_assigned:
                        flag = self.fresh("humble_connected_")
                        lines.append(f"{pad}changeable {flag} be yes")
                    self.current_writebacks.append(
                        (f"{arg_name}'s value", f"{box}'s value", flag))
            elif kind and (H.is_record_type(kind)
                           or H.is_maybe_type(kind)
                           or H.is_outcome_type(kind)):
                value = self.maybe_copy(arg_name, ("name", 0, pname), kind)
                lines.append(
                    f"{pad}changeable {self.rename(pname)} be {value}")
            elif pname in self.mutated or self.is_mutated(pname) \
                    or writeback:
                incoming = f"{arg_name}'s value" if writeback else arg_name
                lines.append(
                    f"{pad}changeable {self.rename(pname)} be {incoming}")
                if writeback:
                    flag = None
                    if plain_assigned:
                        flag = self.fresh("humble_connected_")
                        lines.append(f"{pad}changeable {flag} be yes")
                    self.current_writebacks.append(
                        (f"{arg_name}'s value", self.rename(pname), flag))
            else:
                lines.append(
                    f"{pad}let {self.rename(pname)} be {arg_name}")
        for g in self.globals:
            env.setdefault(g[2], self.global_kinds.get(g[2]))
        lines.extend(self._block_or_noop(info["body"], env, indent))
        lines.extend(self._writeback_lines(indent))
        if shape["ret"] is not None:
            lines.extend(self.flush_lines(indent))
            lines.append(
                f"{pad}give back {self.default_value(shape['ret'])}")
        return lines

    def emit_fn(self, d):
        _, line, name, params, ret, io, promise, ensures, decreases, \
            body = d
        self.current_fn = name
        self.current_scope = name
        self.current_cid = None
        self.current_captures = {}
        self.local_name_map = {}
        self.contract_name_map = {}
        self.in_contract = False
        self.current_loop = None
        self.current_writebacks = []
        param_kinds, ret_kind = self.fn_sigs[name]
        self.current_return_kind = ret_kind
        body = self.strip_contract_checks(body, name, line)
        self.mutated = set()
        self.collect_mutated(body, self.mutated)
        self.pending_needed = self.scan_pending(body)
        self.pending_name = self.fresh_in_scope(name, "humble_pending")
        env = {g[2]: self.global_kinds.get(g[2]) for g in self.globals}
        lines = []
        prologue = []
        if name == "main":
            lines.append("main:")
            if self.globals_boxed:
                defaults = " and ".join(
                    f"{self.rename(g[2])} "
                    f"{self.default_value(self.global_kinds.get(g[2]))}"
                    for g in self.globals)
                prologue.append(
                    f"    changeable {self.globals_var} be "
                    f"(a {self.globals_record} with {defaults})")
                for g in self.globals:
                    kind = self.global_kinds.get(g[2])
                    pre, init = self.extract(g[3], env, 1)
                    prologue.extend(pre)
                    rendered = self.maybe_copy(
                        self.expr(init, env, kind), init, kind)
                    prologue.append(
                        f"    set {self.globals_var}'s "
                        f"{self.rename(g[2])} to {rendered}")
            else:
                for g in self.globals:
                    kind = self.global_kinds.get(g[2])
                    pre, init = self.extract(g[3], env, 1)
                    prologue.extend(pre)
                    rendered = self.maybe_copy(
                        self.expr(init, env, kind), init, kind)
                    mutable = "changeable" if g[2] in self.mutated \
                        or self.is_mutated(g[2]) else "let"
                    note = ""
                    if kind and (self.kind_needs_note(kind)
                                 or H.is_maybe_type(kind)
                                 or H.is_outcome_type(kind)):
                        note = f" as {self.kind_words(kind)}"
                    prologue.append(
                        f"    {mutable} {self.rename(g[2])}{note} "
                        f"be {rendered}")
        else:
            header_params = []
            for param_index, ((pname, _ptype), kind) in enumerate(
                    zip(params, param_kinds)):
                header_name = self.rename(pname)
                self.contract_name_map[pname] = header_name
                if pname in self.changeable_params.get(name, set()):
                    if kind and H.is_list_type(kind):
                        kind = H.elem_type(kind)
                    env[pname] = kind
                    header_params.append(
                        f"a changeable {header_name} as "
                        f"{self.kind_words(kind)}")
                    continue
                env[pname] = kind
                writeback = param_index in \
                    self.writeback_params.get(name, ())
                if writeback:
                    header_params.append(
                        f"a changeable {header_name} as "
                        f"{self.kind_words(self.box_kind(kind))}")
                elif kind in ("number", "byte"):
                    header_params.append(f"a {header_name}")
                else:
                    header_params.append(
                        f"a {header_name} as {self.kind_words(kind)}")
                plain_assigned = name in self.bindings.get(
                    (name, pname), {}).get("assigned_in", ())
                if (name, pname) in self.boxed_bindings:
                    box = self.box_names[(name, pname)]
                    record = self.box_record_name(kind)
                    incoming = f"{header_name}'s value" if writeback \
                        else header_name
                    value = self.maybe_copy(
                        incoming, ("name", 0, pname), kind)
                    prologue.append(
                        f"    changeable {box} be (a {record} with "
                        f"value {value})")
                    if writeback:
                        flag = None
                        if plain_assigned:
                            flag = self.fresh_in_scope(
                                name, "humble_connected")
                            prologue.append(
                                f"    changeable {flag} be yes")
                        self.current_writebacks.append(
                            (f"{header_name}'s value",
                             f"{box}'s value", flag))
                elif kind and (H.is_record_type(kind)
                               or H.is_maybe_type(kind)
                               or H.is_outcome_type(kind)):
                    local = self.fresh_in_scope(
                        name, header_name + "_copy")
                    self.local_name_map[pname] = local
                    value = self.maybe_copy(
                        header_name, ("name", 0, pname), kind)
                    prologue.append(
                        f"    changeable {local} be {value}")
                elif pname in self.mutated or self.is_mutated(pname) \
                        or writeback:
                    local = self.fresh_in_scope(
                        name, header_name + "_copy")
                    self.local_name_map[pname] = local
                    incoming = f"{header_name}'s value" if writeback \
                        else header_name
                    prologue.append(
                        f"    changeable {local} be {incoming}")
                    if writeback:
                        flag = None
                        if plain_assigned:
                            flag = self.fresh_in_scope(
                                name, "humble_connected")
                            prologue.append(
                                f"    changeable {flag} be yes")
                        self.current_writebacks.append(
                            (f"{header_name}'s value", local, flag))
            globals_header = None
            if self.fn_needs_globals.get(name):
                if len(header_params) >= 6:
                    raise TranspileError(
                        f"Tok fn {name} has 6 parameters and also uses "
                        "globals; a Humble task takes at most 6 values, "
                        "so there is no room for the globals box.")
                globals_header = self.fresh_in_scope(
                    name, "humble_globals_in")
                header_params.append(
                    f"a {globals_header} as {self.globals_record}")
                prologue.append(
                    f"    changeable {self.globals_var} be "
                    f"{globals_header}")
            self.contract_globals_var = globals_header or self.globals_var
            if header_params:
                lines.append(f"to {self.rename(name)} "
                             + " and ".join(header_params) + ":")
            else:
                lines.append(f"to {self.rename(name)}:")
            marker_needs, marker_promises = self._contract_markers(line)
            if marker_needs or marker_promises:
                for w in marker_needs:
                    lines.append(f"    needs {w}")
                for w in marker_promises:
                    lines.append(f"    promises {w}")
            else:
                self.in_contract = True
                try:
                    if promise is not None:
                        for conj in self.split_and(promise):
                            lines.append(
                                f"    needs "
                                f"{self.expr(conj, env, 'truth')}")
                    if ensures is not None:
                        for conj in self.split_and(ensures):
                            if conj[0] == "bin" and conj[2] == "==" and \
                                    conj[3][0] == "name" and \
                                    conj[3][2] == "ret" and \
                                    conj[4][0] == "name" and \
                                    conj[4][2] == "ret":
                                continue
                            lines.append(
                                f"    promises "
                                f"{self.contract_expr(conj, env)}")
                finally:
                    self.in_contract = False
            if decreases is not None:
                lines.append(
                    "    # Tok decreases (termination measure) has no "
                    "Humble equivalent yet; not carried over.")
        lines.extend(prologue)
        if self.pending_needed:
            lines.append(f"    changeable {self.pending_name} be \"\"")
        lines.extend(self._block_or_noop(body, env, 1))
        lines.extend(self.flush_lines(1))
        lines.extend(self._writeback_lines(1))
        if ret_kind is not None and name != "main" and \
                (not body or body[-1][0] not in ("ret", "if")):
            lines.append(
                f"    give back {self.default_value(ret_kind)}")
        lines.append("done")
        return lines

    def _contract_markers(self, line):
        prev_end = 0
        for other in self.decls:
            if other[0] == "fn" and other[1] < line:
                prev_end = max(prev_end, other[1])
        needs = [w for ln, k, w in self.contract_markers
                 if k == "needs" and prev_end < ln < line]
        promises = [w for ln, k, w in self.contract_markers
                    if k == "promises" and prev_end < ln < line]
        return needs, promises

    def strip_contract_checks(self, body, name, fn_line):
        has_marker = any(ln < fn_line for ln, _, _ in self.contract_markers)
        if not has_marker:
            return body
        out = []
        for st in body:
            if st[0] == "if" and len(st[3]) >= 1:
                found = False

                def scan(node):
                    nonlocal found
                    if isinstance(node, tuple):
                        if node and node[0] == "str" and \
                                str(node[2]).startswith("contract broken"):
                            found = True
                        for c in node[1:]:
                            scan(c)
                    elif isinstance(node, list):
                        for c in node:
                            scan(c)
                scan(st[3])
                if found:
                    continue
            out.append(st)
        return out

    def split_and(self, e):
        if e[0] == "bin" and e[2] == "&&":
            return self.split_and(e[3]) + self.split_and(e[4])
        return [e]

    def contract_expr(self, e, env):
        # ret -> the result (not inside a closure literal), with
        # the return kind known (float ensures must not convert
        # the result from a whole number)
        env = dict(env)
        env["result"] = getattr(self, "current_return_kind", None)
        def sub(x):
            if isinstance(x, tuple):
                if x and x[0] == "closure":
                    return x
                if x and x[0] == "name" and len(x) > 2 and x[2] == "ret":
                    return ("name", x[1], "result")
                return tuple(sub(c) if isinstance(c, (tuple, list)) else c
                             for c in x)
            if isinstance(x, list):
                return [sub(c) for c in x]
            return x
        return self.expr(sub(e), env, "truth")


def tok2humble(source):
    return TokToHumble(source).run()
