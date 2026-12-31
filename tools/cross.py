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
        if c.isdigit():
            m = re.match(r"0x[0-9a-fA-F_]+|\d[\d_]*(\.\d+)?([eE][+-]?\d+)?", src[i:])
            text = m.group(0)
            if "." in text or "e" in text.lower().replace("0x", ""):
                toks.append(("float", text, line))
            else:
                toks.append(("num", int(text.replace("_", ""), 0), line))
            i += len(text); continue
        if c.isalpha() or c == "_":
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", src[i:])
            toks.append(("name", m.group(0), line)); i += len(m.group(0)); continue
        two = src[i:i + 2]
        if two in ("==", "!=", "<=", ">=", "&&", "||", ":=", "+=", "-=",
                   "*=", "/=", "%=", "->", "=>", "..", "<<", ">>",
                   "&=", "|=", "^="):
            toks.append(("sym", two, line)); i += 2; continue
        if src[i:i + 3] in ("<<=", ">>="):
            toks.append(("sym", src[i:i + 3], line)); i += 3; continue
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
            raise TranspileError(
                "Tok closure / fn-value types have no Humble equivalent yet.")
        if self.at("ptr"):
            raise TranspileError("Tok 'ptr' raw pointers have no Humble equivalent.")
        return ("named", self.name())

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
                    body = self.parse_block()
                    return ("for_range", line, var, first, hi, body)
                body = self.parse_block()
                return ("for_each", line, var, first, body)
            cond = self.parse_expr()
            body = self.parse_block()
            return ("for_cond", line, cond, body)
        if self.at("ret"):
            self.take()
            if self.at("}") or self.at(";"):
                return ("ret", line, None)
            return ("ret", line, self.parse_expr())
        if self.at("break") or self.at("continue"):
            kw = self.take()[1]
            raise TranspileError(
                f"Tok '{kw}' has no Humble equivalent yet "
                "(Humble repeats run to their condition).")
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
            # alloc(T, n): type as first arg
            if callee == "alloc" and (self.peek()[0] == "name" or self.at("[")):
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
            raise TranspileError(
                "Tok float literals have no Humble equivalent yet "
                "(Humble numbers are whole).")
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
        name = t[1]
        if name in ("i64", "i32", "u8"):
            return "number"
        if name == "bool":
            return "truth"
        if name in ("f32", "f64"):
            raise TranspileError(
                "Tok floats (f64) have no Humble equivalent yet "
                "(Humble numbers are whole).")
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

    def kind_words(self, kind):
        # humble kind string -> words for notes/fields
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
        if kind == "number":
            return "0"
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
                    f"{f} {self.default_value(self.humble_kind(t))}"
                    for f, t in self.structs[rname])
                return f"a {rname} with {fields}"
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
        return f"a {ename} with " + " and ".join(fields)

    # -- expression emission -------------------------------------------------
    def expr(self, e, env, expect=None):
        t = e[0]
        if t == "num":
            return str(e[2])
        if t == "str":
            return '"' + esc(e[2]) + '"'
        if t == "char":
            return '"' + esc(e[2]) + '"'
        if t == "bool":
            return "yes" if e[2] else "no"
        if t == "name":
            if e[2] == "result":
                return "the result"
            return self.rename(e[2])
        if t == "unary":
            op, inner = e[2], self.expr(e[3], env)
            if op == "-":
                return f"(0 - {inner})"
            if op == "!":
                return f"not {inner}"
            raise TranspileError("Tok '~' bitwise-not has no Humble equivalent yet.")
        if t == "bin":
            op = e[2]
            if op in ("&", "|", "^", "<<", ">>"):
                raise TranspileError(
                    f"Tok bitwise '{op}' has no Humble equivalent yet.")
            lk, rk = self.type_of(e[3], env), self.type_of(e[4], env)
            if op in ("==", "!=") and lk and H.is_list_type(lk):
                if e[4][0] == "array" and not e[4][2]:
                    cmp_op = "is" if op == "==" else "is not"
                    return f"how many in {self.expr(e[3], env)} {cmp_op} 0"
                if e[3][0] == "array" and not e[3][2]:
                    cmp_op = "is" if op == "==" else "is not"
                    return f"how many in {self.expr(e[4], env)} {cmp_op} 0"
                helper = self.list_eq_helper(H.elem_type(lk))
                eq = f"{helper}({self.expr(e[3], env)}, {self.expr(e[4], env)})"
                return eq if op == "==" else f"not {eq}"
            left = self.expr(e[3], env, rk)
            right = self.expr(e[4], env, lk)
            if op == "&&":
                return f"({left} and {right})"
            if op == "||":
                return f"({left} or {right})"
            if op in ("==", "!=", "<", "<=", ">", ">="):
                words = {"==": "is", "!=": "is not", "<": "is less than",
                         "<=": "is at most", ">": "is more than",
                         ">=": "is at least"}
                return f"{left} {words[op]} {right}"
            return f"({left} {op} {right})"
        if t == "index":
            base, idx = e[2], e[3]
            # boxed variable x[0] -> x
            if base[0] == "name" and base[2] in self.boxed and \
                    idx[0] == "num" and idx[2] == 0:
                return base[2]
            bk = self.type_of(base, env)
            place = self.place_expr(idx, env)
            if bk == "text":
                return f"letter {place} of {self.expr(base, env)}"
            return f"item {place} in {self.expr(base, env)}"
        if t == "field":
            base = e[2]
            if base[0] == "name" and base[2] in self.enums:
                # variant without payload: Colour.Green / Maybe_Text.Nothing
                return self.expr(("variant", e[1], base, e[3], []), env)
            if base[0] == "index" and base[2][0] == "name" and \
                    base[2][2] in self.boxed:
                return f"{self.rename(base[2][2])}'s {self.rename(e[3])}"
            if base[0] == "name":
                return f"{self.rename(base[2])}'s {self.rename(e[3])}"
            return f"the {self.rename(e[3])} of {self.expr(base, env)}"
        if t == "array":
            if not e[2]:
                if expect == "text":
                    return '""'
                if expect and H.is_list_type(expect):
                    return (f"an empty list of "
                            f"{self.kind_words(H.elem_type(expect))}")
                raise TranspileError(
                    "an empty Tok array literal [] with no context cannot "
                    "be typed for Humble.")
            # boxed declaration [value] handled at decl level
            ek = H.elem_type(expect) if expect and H.is_list_type(expect) else None
            if ek is None:
                for item in e[2]:
                    ik = self.type_of(item, env)
                    if ik:
                        ek = ik
                        break
            parts = []
            for item in e[2]:
                rendered = self.expr(item, env, ek)
                if item[0] == "array":
                    rendered = f"({rendered})"
                parts.append(rendered)
            return "a list of " + ", ".join(parts)
        if t == "struct_lit":
            ftypes = dict(self.structs.get(e[2], []))
            fields = " and ".join(
                f"{self.rename(f)} {self.expr(v, env, self.humble_kind(ftypes[f]) if f in ftypes else None)}"
                for f, v in e[3])
            return f"a {e[2]} with {fields}"
        if t == "variant":
            base, variant, args = e[2], e[3], e[4]
            if base[0] != "name":
                raise TranspileError("Tok variant construction I cannot map.")
            ename = base[2]
            if ename.startswith("Maybe_"):
                return f"some {self.expr(args[0], env)}" if variant == "Some" \
                    else "nothing"
            if ename.startswith("Outcome_"):
                return f"worked {self.expr(args[0], env)}" if variant == "Worked" \
                    else f"failed {self.expr(args[0], env)}"
            if ename in self.enums and any(
                    p is not None for _, p in self.enums[ename]):
                # payload enum -> record encoding
                fields = [f"kind {self.case_name(ename, variant)}"]
                for vname, payload in self.enums[ename]:
                    if payload is None:
                        continue
                    if vname == variant:
                        fields.append(f"{self.case_name(ename, vname)}_value "
                                      f"{self.expr(args[0], env)}")
                    else:
                        fields.append(f"{self.case_name(ename, vname)}_value "
                                      f"{self.default_value(self.humble_kind(payload))}")
                return f"a {ename} with " + " and ".join(fields)
            return f"{ename}.{self.case_name(ename, variant)}"
        if t == "call":
            return self.call(e, env)
        if t == "match":
            raise TranspileError(
                "a Tok match expression nested inside another expression "
                "has no direct Humble form; bind it to a name first.")
        if t == "propagate":
            raise TranspileError(
                "Tok '?' error propagation here needs a statement of its "
                "own to map to Humble 'when'.")
        raise TranspileError(f"the Tok {t!r} form has no Humble mapping yet.")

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
            return env.get(e[2])
        if t == "str" or t == "char":
            return "text"
        if t == "num":
            return "number"
        if t == "bool":
            return "truth"
        if t == "array":
            for item in e[2]:
                ik = self.type_of(item, env)
                if ik:
                    return f"list of {ik}"
            return None
        if t == "index":
            if e[2][0] == "name" and e[2][2] in self.boxed and \
                    e[3][0] == "num" and e[3][2] == 0:
                return env.get(e[2][2])
            bk = self.type_of(e[2], env)
            if bk == "text":
                return "text"
            if bk and H.is_list_type(bk):
                return H.elem_type(bk)
            return None
        if t == "field":
            if e[2][0] == "name" and e[2][2] in self.enums:
                return self.humble_kind(("named", e[2][2]))
            bk = self.type_of(e[2], env)
            if bk and H.is_record_type(bk):
                rname = bk[len("record "):]
                for f, ft in self.structs.get(rname, []):
                    if f == e[3]:
                        return self.humble_kind(ft)
            return None
        if t == "call" and e[2][0] == "name":
            cname = e[2][2]
            fn = self.fns.get(cname)
            if fn and fn[4] is not None:
                return self.humble_kind(fn[4])
            if cname == "len":
                return "number"
            if cname == "alloc" and e[3] and e[3][0][0] == "type_arg":
                return self.humble_kind(("slice", e[3][0][2]))
            if cname == "sub":
                return self.type_of(e[3][0], env)
            if cname in ("readfile", "tryreadfile"):
                return "outcome text"
            if cname in ("writefile", "trywritefile"):
                return "outcome truth"
            if cname == "arg":
                return "text"
            if cname in ("humble_cat", "humble_upper", "humble_lower",
                         "humble_trim", "humble_letter", "humble_join",
                         "humble_replace", "humble_text_number",
                         "humble_text_truth"):
                return "text"
            if cname == "humble_split":
                return "list of text"
            if cname == "humble_args":
                return "list of text"
            if cname == "humble_read":
                return "outcome text"
            if cname == "humble_write":
                return "outcome truth"
            if cname.startswith("humble_push_"):
                return self.type_of(e[3][0], env)
        if t == "bin":
            if e[2] in ("==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                return "truth"
            return "number"
        if t == "struct_lit":
            return f"record {e[2]}"
        if t == "variant" and e[2][0] == "name" and e[2][2] in self.enums:
            return self.humble_kind(("named", e[2][2]))
        if t == "field" and e[2][0] == "name" and e[2][2] in self.enums:
            return self.humble_kind(("named", e[2][2]))
        return None

    def call(self, e, env):
        callee, args = e[2], e[3]
        if callee[0] != "name":
            raise TranspileError(
                "calling a Tok fn value (closure) has no Humble equivalent yet.")
        name = callee[2]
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
                return f"length of {self.expr(inner, env)}"
            return f"how many in {self.expr(inner, env)}"
        if name == "sub":
            base, lo, hi = args
            bk = self.type_of(base, env)
            if bk == "text":
                return (f"letters {self.place_expr(lo, env)} to "
                        f"{self.expr(hi, env)} of {self.expr(base, env)}")
            helper = self.slice_helper(bk)
            return (f"{helper}({self.expr(base, env)}, {self.expr(lo, env)}, "
                    f"{self.expr(hi, env)})")
        if name == "alloc":
            if args and args[0][0] == "type_arg":
                elem = self.humble_kind(("slice", args[0][2]))
                # elem is list-of-X kind; want element kind
                ek = H.elem_type(elem) if elem and H.is_list_type(elem) else elem
                if ek == "text" and args[0][2] == ("named", "u8"):
                    helper = self.blank_text_helper()
                    return f"{helper}({self.expr(args[1], env)})"
                helper = self.alloc_helper(ek)
                return f"{helper}({self.expr(args[1], env)})"
            raise TranspileError("Tok alloc with a computed type has no Humble mapping.")
        if name in ("readfile", "tryreadfile"):
            return f"read the file {self.expr(args[0], env)}"
        if name in ("writefile", "trywritefile"):
            return f"write {self.expr(args[1], env)} to the file {self.expr(args[0], env)}"
        if name == "nargs":
            return "(how many in the arguments) + 1"
        if name == "arg":
            idx = args[0]
            if idx[0] == "num" and idx[2] == 0:
                raise TranspileError(
                    "Tok arg(0) is the program name; Humble arguments "
                    "start after it, so there is no equivalent.")
            return f"item {self.expr(idx, env)} in the arguments"
        if name == "exit":
            raise TranspileError("Tok exit(code) has no Humble equivalent yet.")
        if name in ("i64", "i32"):
            return self.expr(args[0], env)
        if name == "u8":
            return f"({self.expr(args[0], env)}) % 256"
        if name in ("f64", "f32", "sqrt", "fabs", "floor", "ceil", "round",
                    "trunc", "fmin", "fmax", "sin", "cos", "tan", "exp",
                    "log", "pow"):
            raise TranspileError(
                f"Tok float builtin {name} has no Humble equivalent yet.")
        if name == "ok":
            return f"worked {self.expr(args[0], env)}"
        if name == "err":
            code = args[0]
            if code[0] == "num":
                return f'failed "error {code[2]}"'
            return f'failed "error " + text of {self.expr(code, env)}'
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
        own = {}
        used = getattr(self, "ownership_used", set())
        self.ownership_used = used
        candidates = [ln for ln in self.ownership
                      if ln < e[1] and ln not in used]
        if candidates:
            ln = max(candidates)
            # only if no other statement intervenes is hard to know;
            # markers sit directly above their statement
            if e[1] - ln <= 2:
                used.add(ln)
                for mode, var in self.ownership[ln]:
                    own[var] = mode
        for (pname, ptype), arg in zip(fn[3], args):
            if arg[0] == "name" and arg[2] in own and \
                    pname not in self.changeable_params.get(name, set()):
                rendered.append(f"{own[arg[2]]} {arg[2]}")
            else:
                rendered.append(self.expr(arg, env, self.humble_kind(ptype)))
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
            self.generated_tasks[name] = f"""to {name} a left as list of {self.kind_words(elem_kind)} and a right as list of {self.kind_words(elem_kind)}:
    if how many in left is not how many in right:
        give back no
    done
    repeat with i from 1 to how many in left:
        if item i in left is not item i in right:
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
        return [f"{pad}if humble_pending is not empty:",
                f"{pad}    say humble_pending",
                f"{pad}    set humble_pending to \"\"",
                f"{pad}done"]

    def scan_pending(self, stmts):
        i = 0
        while i < len(stmts):
            st = stmts[i]
            if self.is_print(st):
                call = st[2]
                name = call[2][2]
                if name.startswith("humble_say_"):
                    i += 1; continue
                arg = call[3][0]
                if arg[0] == "str" and arg[2].endswith("\n"):
                    i += 1; continue
                if not getattr(self, "pending_needed", False) and \
                    i + 1 < len(stmts) and self.is_print(stmts[i + 1]):
                    nxt = stmts[i + 1][2][3][0]
                    if nxt[0] == "str" and nxt[2] == "\n":
                        i += 2; continue
                return True
            for child in st[2:]:
                if isinstance(child, list):
                    if self.scan_pending(
                            [c for c in child if isinstance(c, tuple)]):
                        return True
                elif isinstance(child, tuple):
                    if self.scan_pending([child]):
                        return True
            i += 1
        return False

    def block(self, stmts, env, indent):
        out = []
        i = 0
        while i < len(stmts):
            st = stmts[i]
            # print pair / print buffering
            if self.is_print(st):
                lines, i = self.print_group(stmts, i, env, indent)
                out.extend(lines)
                continue
            out.extend(self.stmt(st, env, indent))
            i += 1
        return out

    def is_print(self, st):
        return st[0] == "expr_stmt" and st[2][0] == "call" and \
            st[2][2][0] == "name" and st[2][2][2] in ("print", "eprint",
                                                      "humble_say_truth") or \
            (st[0] == "expr_stmt" and st[2][0] == "call" and
             st[2][2][0] == "name" and st[2][2][2].startswith("humble_say_"))

    def print_arg_text(self, st, env):
        """Humble text expression for one print() argument."""
        call = st[2]
        name = call[2][2]
        if name == "humble_say_truth" or name.startswith("humble_say_"):
            return None  # already a full say
        arg = call[3][0]
        kind = self.type_of(arg, env)
        rendered = self.expr(arg, env)
        if kind == "text":
            return rendered, arg
        if kind == "truth":
            helper = self.bool_text_helper()
            return f"{helper}({rendered})", arg
        if arg[0] in ("bin", "unary"):
            rendered = f"({rendered})"
        return f"text of {rendered}", arg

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
                            lines.append(f"{pad}say {helper}({self.expr(arg, env)})")
                        elif kind in ("text", "number") or kind is None:
                            lines.append(f"{pad}say {self.expr(arg, env)}")
                        else:
                            text, _ = self.print_arg_text(
                                ("expr_stmt", st[1], ("call", st[1], call[2], [arg])), env)
                            lines.append(f"{pad}say {text}")
                        i += 2
                        continue
            if arg[0] == "str" and arg[2].endswith("\n"):
                prefix = arg[2][:-1]
                if getattr(self, "pending_needed", False):
                    if prefix:
                        lines.append(
                            f'{pad}set humble_pending to humble_pending + "{esc(prefix)}"')
                    lines.append(f"{pad}say humble_pending")
                    lines.append(f'{pad}set humble_pending to ""')
                else:
                    lines.append(f'{pad}say "{esc(prefix)}"')
                i += 1
                continue
            # buffer it; a later newline print (or flush) says it
            text, _ = self.print_arg_text(
                ("expr_stmt", st[1], ("call", st[1], call[2], [arg])), env)
            lines.append(f"{pad}set humble_pending to humble_pending + {text}")
            i += 1
        return lines, i

    def hoist(self, e, env, indent, make_stmt):
        """Handle match / propagate at statement top level.
        make_stmt(humble_expr_str) -> lines. Returns lines or None."""
        pad = "    " * indent
        if e[0] == "match":
            self.counter += 1
            tmp = f"humble_value{self.counter}"
            arm_kind = None
            for _pat, arm in e[3]:
                if arm[0] == "expr":
                    arm_kind = self.type_of(arm[1], env)
                    if arm_kind:
                        break
            default = self.default_value(arm_kind) if arm_kind else "0"
            note = ""
            if arm_kind and (H.is_maybe_type(arm_kind) or
                             H.is_outcome_type(arm_kind) or
                             H.is_list_type(arm_kind)):
                note = f" as {self.kind_words(arm_kind)}"
            lines = [f"{pad}changeable {tmp}{note} be {default}"]
            lines.extend(self.when_lines(e, env, indent,
                                         lambda v: [f"{pad}    set {tmp} to {v}"]))
            lines.extend(make_stmt(tmp))
            return lines
        if e[0] == "propagate":
            inner = e[2]
            self.counter += 1
            tmp = f"humble_value{self.counter}"
            lines = [f"{pad}changeable {tmp} be 0"]
            subj = self.expr(inner, env)
            lines.append(f"{pad}when {subj} is:")
            lines.append(f"{pad}    worked humble_ok:")
            lines.append(f"{pad}        set {tmp} to humble_ok")
            lines.append(f"{pad}    failed humble_problem:")
            lines.append(f"{pad}        give back failed humble_problem")
            lines.append(f"{pad}done")
            lines.extend(make_stmt(tmp))
            return lines
        # match/propagate nested one level in a call/binop: bind first
        return None

    def extract(self, e, env, indent):
        """Pull match/propagate subexpressions into temp names.
        Returns (pre_lines, new_expr)."""
        pad = "    " * indent
        if not isinstance(e, tuple):
            return [], e
        if e[0] == "match":
            self.counter += 1
            tmp = f"humble_value{self.counter}"
            arm_kind = None
            for _pat, arm in e[3]:
                if arm[0] == "expr":
                    arm_kind = self.type_of(arm[1], env)
                    if arm_kind:
                        break
            default = self.default_value(arm_kind) if arm_kind else "0"
            note = ""
            if arm_kind and (H.is_maybe_type(arm_kind) or
                             H.is_outcome_type(arm_kind) or
                             H.is_list_type(arm_kind)):
                note = f" as {self.kind_words(arm_kind)}"
            lines = [f"{pad}changeable {tmp}{note} be {default}"]
            lines.extend(self.when_lines(
                e, env, indent,
                lambda v: [f"{pad}        set {tmp} to {v}"]))
            return lines, ("name", e[1], tmp)
        if e[0] == "propagate":
            pre, inner = self.extract(e[2], env, indent)
            self.counter += 1
            tmp = f"humble_value{self.counter}"
            ik = self.type_of(inner, env)
            inner_kind = H.inner_type(ik) if ik and H.is_outcome_type(ik) else None
            default = self.default_value(inner_kind) if inner_kind else "0"
            note = ""
            if inner_kind and (H.is_maybe_type(inner_kind) or
                               H.is_outcome_type(inner_kind) or
                               H.is_list_type(inner_kind)):
                note = f" as {self.kind_words(inner_kind)}"
            lines = pre + [f"{pad}changeable {tmp}{note} be {default}",
                           f"{pad}when {self.expr(inner, env)} is:",
                           f"{pad}    worked humble_ok:",
                           f"{pad}        set {tmp} to humble_ok",
                           f"{pad}    failed humble_problem:",
                           f"{pad}        give back failed humble_problem",
                           f"{pad}done"]
            return lines, ("name", e[1], tmp)
        lines = []
        parts = []
        for c in e:
            if isinstance(c, tuple) and c and isinstance(c[0], str):
                pre, nc = self.extract(c, env, indent)
                lines.extend(pre); parts.append(nc)
            elif isinstance(c, list):
                new_list = []
                for item in c:
                    if isinstance(item, tuple):
                        pre, nc = self.extract(item, env, indent)
                        lines.extend(pre); new_list.append(nc)
                    else:
                        new_list.append(item)
                parts.append(new_list)
            else:
                parts.append(c)
        return lines, tuple(parts)

    def when_lines(self, match_e, env, indent, arm_value):
        """match_e: tok match node; arm_value(humble_str)->lines for expr arms.
        Block arms are emitted as statements."""
        pad = "    " * indent
        subject = match_e[2]
        arms = match_e[3]
        # payload-enum match: subject is record-encoded; switch on kind
        subj_kind = self.type_of(subject, env)
        enum_name = None
        if subj_kind and H.is_record_type(subj_kind):
            rname = subj_kind[len("record "):]
            if rname in self.enums and any(
                    p is not None for _, p in self.enums[rname]):
                enum_name = rname
        if enum_name:
            subj = self.expr(subject, env)
            lines = [f"{pad}when {subj}'s kind is:"]
            for pat, arm in arms:
                if pat[0] == "wild":
                    raise TranspileError(
                        "Tok '_' match arm on a payload enum: Humble "
                        "'when' must name every case.")
                variant, binding = pat[3], pat[4]
                lines.append(f"{pad}    {self.case_name(enum_name, variant)}:")
                env2 = dict(env)
                body = []
                if binding and binding != "_":
                    payload = dict(self.enums[enum_name]).get(variant)
                    if payload is not None:
                        env2[binding] = self.humble_kind(payload)
                        body.append(
                            f"{pad}        let {self.rename(binding)} be {subj}'s "
                            f"{self.case_name(enum_name, variant)}_value")
                if arm[0] == "block":
                    body.extend(self.block(arm[1], env2, indent + 2))
                else:
                    body.extend(arm_value(self.expr(arm[1], env2)))
                    # arm_value lines already indented for case body
                lines.extend(body if body else [f"{pad}        say \"\""])
            lines.append(f"{pad}done")
            return lines
        subj = self.expr(subject, env)
        lines = [f"{pad}when {subj} is:"]
        for pat, arm in arms:
            if pat[0] == "wild":
                raise TranspileError(
                    "Tok '_' match arm: Humble 'when' must name every "
                    "case, so a catch-all cannot be mapped without "
                    "knowing the full case list here.")
            variant, binding = pat[3], pat[4]
            env2 = dict(env)
            if variant == "Some":
                head = f"some {self.rename(binding)}" if binding and binding != "_" else "some humble_item"
                if binding and binding != "_":
                    ik = H.inner_type(subj_kind) if subj_kind and \
                        H.is_maybe_type(subj_kind) else None
                    if ik:
                        env2[binding] = ik
            elif variant == "Nothing":
                head = "nothing"
            elif variant == "Worked":
                head = f"worked {self.rename(binding)}" if binding and binding != "_" else "worked humble_item"
                if binding and binding != "_":
                    ik = H.inner_type(subj_kind) if subj_kind and \
                        H.is_outcome_type(subj_kind) else None
                    if ik:
                        env2[binding] = ik
            elif variant == "Failed":
                head = f"failed {self.rename(binding)}" if binding and binding != "_" else "failed humble_problem"
                if binding and binding != "_":
                    env2[binding] = "text"
            elif variant == "Ok":
                head = f"worked {self.rename(binding)}" if binding and binding != "_" else "worked humble_item"
                if binding and binding != "_":
                    ik = H.inner_type(subj_kind) if subj_kind and \
                        H.is_outcome_type(subj_kind) else None
                    if ik:
                        env2[binding] = ik
            elif variant == "Err":
                head = "failed humble_problem"
                if binding and binding != "_":
                    env2[binding] = "number"
            else:
                # choice case; qualify if needed
                head = self.case_name(pat[2] or "", variant)
            lines.append(f"{pad}    {head}:")
            if variant == "Err" and binding and binding != "_":
                helper = self.error_code_helper()
                lines.append(f"{pad}        let {self.rename(binding)} be "
                             f"{helper}(humble_problem)")
            if arm[0] == "block":
                body = self.block(arm[1], env2, indent + 2)
                lines.extend(body if body else [f"{pad}        say \"\""])
            else:
                lines.extend(arm_value(self.expr(arm[1], env2)))
        lines.append(f"{pad}done")
        return lines

    def stmt(self, st, env, indent):
        pad = "    " * indent
        t = st[0]
        if t == "decl":
            name, e = st[2], st[3]
            if name in self.boxed and e[0] == "array" and len(e[2]) == 1:
                inner = e[2][0]
                kind = self.type_of(inner, env)
                env[name] = kind
                return [f"{pad}changeable {name} be {self.expr(inner, env)}"]
            kind = self.type_of(e, env)
            env[name] = kind
            pre, e = self.extract(e, env, indent)
            if pre:
                mutable = "changeable" if self.is_mutated(name) else "let"
                return pre + [f"{pad}{mutable} {self.rename(name)} be {self.expr(e, env)}"]
            note = ""
            if e[0] == "array" and not e[2]:
                raise TranspileError("empty Tok array literal cannot be typed.")
            if kind and (H.is_maybe_type(kind) or H.is_outcome_type(kind)):
                note = f" as {self.kind_words(kind)}"
            mutable = "changeable" if self.is_mutated(name) else "let"
            return [f"{pad}{mutable} {self.rename(name)}{note} be {self.expr(e, env)}"]
        if t == "assign":
            target, op, e = st[2], st[3], st[4]
            if op in ("&=", "|=", "^=", "<<=", ">>="):
                raise TranspileError(
                    f"Tok bitwise '{op}' has no Humble equivalent yet.")
            if target[0] == "name":
                name = target[2]
                if op == "=":
                    pre, e2 = self.extract(e, env, indent)
                    if pre:
                        return pre + [f"{pad}set {self.rename(name)} to {self.expr(e2, env)}"]
                    # humble_push_ assignment -> add
                    if e[0] == "call" and e[2][0] == "name" and \
                            e[2][2].startswith("humble_push_"):
                        return [f"{pad}add {self.expr(e[3][1], env)} to {self.rename(name)}"]
                    return [f"{pad}set {self.rename(name)} to {self.expr(e, env, env.get(name))}"]
                sym = op[0]
                return [f"{pad}set {self.rename(name)} to {self.rename(name)} {sym} {self.expr(e, env)}"]
            if target[0] == "field":
                base = target[2]
                if base[0] == "index" and base[2][0] == "name" and \
                        base[2][2] in self.boxed:
                    owner = base[2][2]
                elif base[0] == "name":
                    owner = base[2]
                else:
                    raise TranspileError(
                        "Tok field assignment through a computed value "
                        "has no Humble equivalent yet.")
                if op == "=":
                    return [f"{pad}set {self.rename(owner)}'s {self.rename(target[3])} to {self.expr(e, env)}"]
                sym = op[0]
                return [f"{pad}set {self.rename(owner)}'s {self.rename(target[3])} to "
                        f"{self.rename(owner)}'s {self.rename(target[3])} {sym} {self.expr(e, env)}"]
            if target[0] == "index":
                base, idx = target[2], target[3]
                if e[0] == "call" and e[2][0] == "name" and \
                        e[2][2].startswith("humble_push_") and \
                        base[0] == "name":
                    return [f"{pad}add {self.expr(e[3][1], env)} to {self.rename(base[2])}"]
                if base[0] == "name" and base[2] in self.boxed:
                    # boxed scalar/record assignment x[0] = v
                    if op == "=":
                        return [f"{pad}set {base[2]} to {self.expr(e, env)}"]
                    sym = op[0]
                    return [f"{pad}set {base[2]} to {base[2]} {sym} {self.expr(e, env)}"]
                bk = self.type_of(base, env)
                if bk == "text":
                    raise TranspileError(
                        "Tok writing a byte into text (s[i] = ...) has no "
                        "Humble equivalent yet; build new text instead.")
                if not bk or not H.is_list_type(bk):
                    raise TranspileError(
                        "Tok index assignment on that kind has no Humble mapping yet.")
                if base[0] != "name":
                    raise TranspileError(
                        "Tok index assignment through a computed list "
                        "has no Humble equivalent yet.")
                helper = self.set_item_helper(H.elem_type(bk))
                place = self.place_expr(idx, env)
                if op == "=":
                    value = self.expr(e, env)
                else:
                    sym = op[0]
                    value = f"item {place} in {base[2]} {sym} {self.expr(e, env)}"
                return [f"{pad}set {base[2]} to {helper}({base[2]}, {place}, {value})"]
            raise TranspileError("Tok assignment target has no Humble mapping yet.")
        if t == "if":
            pre, cond = self.extract(st[2], env, indent)
            lines = pre + [f"{pad}if {self.expr(cond, env)}:"]
            lines.extend(self.block(st[3], dict(env), indent + 1))
            if st[4]:
                if len(st[4]) == 1 and st[4][0][0] == "if":
                    nested = self.stmt(st[4][0], env, indent)
                    # nested[0] is "if ...:" -> "otherwise if ...:"
                    nested[0] = nested[0].replace(f"{pad}if ", f"{pad}otherwise if ", 1)
                    # drop nested closing done, ours closes both
                    if nested and nested[-1].strip() == "done":
                        nested = nested[:-1]
                    lines.extend(nested)
                else:
                    lines.append(f"{pad}otherwise:")
                    lines.extend(self.block(st[4], dict(env), indent + 1))
            lines.append(f"{pad}done")
            return lines
        if t == "for_range":
            var, lo, hi, body = st[2], st[3], st[4], st[5]
            env2 = dict(env); env2[var] = "number"
            lines = [f"{pad}repeat with {self.rename(var)} from {self.expr(lo, env)} "
                     f"to ({self.expr(hi, env)}) - 1:"]
            lines.extend(self.block(body, env2, indent + 1))
            lines.append(f"{pad}done")
            return lines
        if t == "for_each":
            var, coll, body = st[2], st[3], st[4]
            ck = self.type_of(coll, env)
            env2 = dict(env)
            if ck == "text":
                env2[var] = "text"
                self.counter += 1
                iv = f"humble_i{self.counter}"
                lines = [f"{pad}repeat with {iv} from 1 to length of {self.expr(coll, env)}:",
                         f"{pad}    let {var} be letter {iv} of {self.expr(coll, env)}"]
                lines.extend(self.block(body, env2, indent + 1))
                lines.append(f"{pad}done")
                return lines
            if ck and H.is_list_type(ck):
                env2[var] = H.elem_type(ck)
            lines = [f"{pad}for each {self.rename(var)} in {self.expr(coll, env)}:"]
            lines.extend(self.block(body, env2, indent + 1))
            lines.append(f"{pad}done")
            return lines
        if t == "for_cond":
            pre, cond = self.extract(st[2], env, indent)
            if pre:
                raise TranspileError(
                    "a Tok match/propagate inside a loop condition has "
                    "no Humble form (it would need re-checking each turn).")
            lines = [f"{pad}repeat while {self.expr(cond, env)}:"]
            lines.extend(self.block(st[3], dict(env), indent + 1))
            lines.append(f"{pad}done")
            return lines
        if t == "ret":
            if st[2] is None:
                return [f"{pad}give back"]
            pre, e2 = self.extract(st[2], env, indent)
            flush = self.flush_lines(indent)
            rk = getattr(self, "current_return_kind", None)
            return pre + flush + [f"{pad}give back {self.expr(e2, env, rk)}"]
        if t == "expr_stmt":
            e = st[2]
            if e[0] == "match":
                return self.when_lines(
                    e, env, indent,
                    lambda v: [f"{pad}        say {v}"])
            if e[0] == "propagate":
                pre, _ = self.extract(e, env, indent)
                return pre
            pre, e2 = self.extract(e, env, indent)
            if e2[0] == "call" and e2[2][0] == "name" and \
                    e2[2][2].startswith("humble_say_"):
                return pre + [f"{pad}say {self.expr(e2[3][0], env)}"]
            return pre + [f"{pad}{self.expr(e2, env)}"]
        raise TranspileError(f"the Tok {t!r} statement has no Humble mapping yet.")

    def is_mutated(self, name):
        # set in run() per function: names assigned anywhere in current fn
        return name in getattr(self, "mutated", set())

    def collect_mutated(self, node, acc):
        if isinstance(node, tuple):
            if node and node[0] == "assign" and len(node) > 2:
                target = node[2]
                if target[0] == "name":
                    acc.add(target[2])
                elif target[0] in ("field", "index") and \
                        target[2][0] == "name":
                    acc.add(target[2][2])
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
        # records from structs
        for name, fields in self.structs.items():
            out.append(f"record {name}:")
            for fname, ftype in fields:
                kind = self.humble_kind(ftype)
                out.append(f"    {self.rename(fname)} is {self.kind_words(kind)}")
            out.append("done")
            out.append("")
        # choices / payload-enum records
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
                        out.append(f"    {self.case_name(name, vname)}_value "
                                   f"is {self.kind_words(kind)}")
                out.append("done")
                out.append("")
            else:
                out.append(f"choice {name}:")
                for vname, _ in variants:
                    out.append(f"    {self.case_name(name, vname)}")
                out.append("done")
                out.append("")
        # struct invariants: honest comment, no Humble equivalent
        for d in self.decls:
            if d[0] == "struct" and d[4] is not None:
                out.append(f"# Tok invariant on {d[2]} has no Humble "
                           "equivalent yet; it was not carried over.")
                out.append("")
        # globals: only main may use them
        global_names = {g[2] for g in self.globals}
        for fname, fn in self.fns.items():
            if fname == "main":
                continue
            used = set()
            self.collect_names(fn[9], used)
            clash = used & global_names
            if clash:
                raise TranspileError(
                    f"Tok global {sorted(clash)[0]!r} is used inside "
                    f"fn {fname}; Humble has no globals yet.")
        body_out = []
        for d in self.decls:
            if d[0] == "fn":
                if d[2].startswith("humble_"):
                    continue  # helper, recognised at call sites
                body_out.extend(self.emit_fn(d))
                body_out.append("")
        helpers = []
        for name in sorted(self.generated_tasks):
            helpers.append(self.generated_tasks[name])
            helpers.append("")
        return "\n".join(out + helpers + body_out).rstrip() + "\n"

    def collect_names(self, node, acc):
        if isinstance(node, tuple):
            if node and node[0] == "name" and len(node) > 2:
                acc.add(node[2])
            for c in node[1:]:
                self.collect_names(c, acc)
        elif isinstance(node, list):
            for c in node:
                self.collect_names(c, acc)

    def emit_fn(self, d):
        _, line, name, params, ret, io, promise, ensures, decreases, body = d
        self.current_fn = name
        self.current_return_kind = self.humble_kind(ret) if ret else None
        self.mutated = set()
        self.collect_mutated(body, self.mutated)
        env = {}
        lines = []
        if name == "main":
            lines.append("main:")
            for g in self.globals:
                kind = self.type_of(g[3], env)
                env[g[2]] = kind
                mutable = "changeable" if g[2] in self.mutated else "let"
                lines.append(f"    {mutable} {g[2]} be {self.expr(g[3], env)}")
        else:
            header_params = []
            for pname, ptype in params:
                kind = self.humble_kind(ptype)
                # boxed changeable param arrives as []T
                if pname in self.changeable_params.get(name, set()):
                    if kind and H.is_list_type(kind):
                        kind = H.elem_type(kind)
                    env[pname] = kind
                    header_params.append(
                        f"a changeable {self.rename(pname)} as {self.kind_words(kind)}")
                else:
                    env[pname] = kind
                    if kind == "number":
                        header_params.append(f"a {self.rename(pname)}")
                    else:
                        header_params.append(
                            f"a {self.rename(pname)} as {self.kind_words(kind)}")
            if header_params:
                lines.append(f"to {self.rename(name)} " + " and ".join(header_params) + ":")
            else:
                lines.append(f"to {self.rename(name)}:")
            # contracts: markers first (exact humble words), else translate
            marker_needs = [w for ln, k, w in self.contract_markers
                            if k == "needs" and ln < line]
            marker_promises = [w for ln, k, w in self.contract_markers
                               if k == "promises" and ln < line]
            # only markers immediately above this fn (after previous fn)
            prev_end = 0
            for other in self.decls:
                if other[0] == "fn" and other[1] < line:
                    prev_end = max(prev_end, other[1])
            marker_needs = [w for ln, k, w in self.contract_markers
                            if k == "needs" and prev_end < ln < line]
            marker_promises = [w for ln, k, w in self.contract_markers
                               if k == "promises" and prev_end < ln < line]
            if marker_needs or marker_promises:
                for w in marker_needs:
                    lines.append(f"    needs {w}")
                for w in marker_promises:
                    lines.append(f"    promises {w}")
            else:
                if promise is not None:
                    for conj in self.split_and(promise):
                        lines.append(f"    needs {self.expr(conj, env)}")
                if ensures is not None:
                    for conj in self.split_and(ensures):
                        if conj[0] == "bin" and conj[2] == "==" and \
                                conj[3][0] == "name" and conj[3][2] == "ret" and \
                                conj[4][0] == "name" and conj[4][2] == "ret":
                            continue  # tautology filler from humble2tok
                        lines.append(
                            f"    promises {self.contract_expr(conj, env)}")
            if decreases is not None:
                lines.append("    # Tok decreases (termination measure) "
                             "has no Humble equivalent yet; not carried over.")
        # runtime contract checks from humble2tok are skipped when markers exist
        body = self.strip_contract_checks(body, name, line)
        self.pending_needed = self.scan_pending(body)
        body_lines = self.block(body, env, 1)
        if self.pending_needed:
            lines.append('    changeable humble_pending be ""')
        lines.extend(body_lines)
        lines.extend(self.flush_lines(1))
        lines.append("done")
        return lines

    def strip_contract_checks(self, body, name, fn_line):
        # remove `if !(...) { print("contract broken: ..."); exit(1) }`
        # and humble_ret promise-check wrappers are left as plain code
        # only when no marker; with markers they are redundant.
        has_marker = any(ln < fn_line for ln, _, _ in self.contract_markers)
        if not has_marker:
            return body
        out = []
        for st in body:
            if st[0] == "if" and len(st[3]) >= 1:
                inner = st[3]
                texts = []
                self.collect_names(inner, set())
                # look for print of contract broken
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
                scan(inner)
                if found:
                    continue
            out.append(st)
        return out

    def split_and(self, e):
        if e[0] == "bin" and e[2] == "&&":
            return self.split_and(e[3]) + self.split_and(e[4])
        return [e]

    def contract_expr(self, e, env):
        # ret -> the result
        def sub(x):
            if isinstance(x, tuple):
                if x and x[0] == "name" and len(x) > 2 and x[2] == "ret":
                    return ("name", x[1], "result")
                return tuple(sub(c) if isinstance(c, (tuple, list)) else c
                             for c in x)
            if isinstance(x, list):
                return [sub(c) for c in x]
            return x
        return self.expr(sub(e), env)


def tok2humble(source):
    return TokToHumble(source).run()
