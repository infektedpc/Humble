#!/usr/bin/env python3
"""Humble v0.3 bootstrap compiler.

Plain-English source in, commented human-readable x86-64 assembly out.
Python standard library only. No VM, no garbage collector, no interpreter
in the output path: the assembly is assembled and linked with cc.

Design choices that keep the self-hosting path open (see SPEC.md):
  * line-oriented grammar with a tiny keyword set, so a future
    Humble-in-Humble parser stays small;
  * deterministic output (same source -> same assembly, byte for byte);
  * explicit value kinds internally: number, text, truth, list,
    choice, maybe, outcome, record;
  * the compiler only ever writes text (assembly), never binary blobs.
"""

import re
import subprocess
import sys
import tempfile
import os

VERSION = "0.3.0"
INT_MIN = -(2**63)
INT_MAX = 2**63 - 1
PARAM_REGS = ["%rdi", "%rsi", "%rdx", "%rcx", "%r8", "%r9"]
FILLER = {"a", "an", "the", "by", "with", "from", "for", "to", "in", "on"}
RESERVED = {
    "to", "main", "needs", "promises", "let", "changeable", "be", "set",
    "say", "give", "back", "lend", "if", "otherwise", "repeat", "while",
    "times", "as", "done", "is", "not", "and", "or", "empty", "starts",
    "contains", "length", "of", "more", "less", "than", "at", "least",
    "most", "yes", "no", "true", "false", "result",
    "list", "each", "item", "how", "many", "letter", "letters", "split",
    "join", "upper", "lower", "trim", "replace", "choice", "when",
    "some", "nothing", "worked", "failed", "maybe", "outcome", "record",
    "use", "arguments",
}


def is_list_type(t):
    return isinstance(t, str) and t.startswith("list of ")


def elem_type(t):
    return t[len("list of "):] if is_list_type(t) else None


def is_maybe_type(t):
    return isinstance(t, str) and t.startswith("maybe ")


def is_outcome_type(t):
    return isinstance(t, str) and t.startswith("outcome ")


def inner_type(t):
    if is_maybe_type(t):
        return t[len("maybe "):]
    if is_outcome_type(t):
        return t[len("outcome "):]
    return None


def header_kind(t):
    """Kind as written in a task-header note: records/choices by name."""
    return t.replace("record ", "").replace("choice ", "")


def types_match(actual, wanted):
    """True if a value of kind `actual` may be used where `wanted` is needed.

    `nothing` and `failed ...` do not say what kind they would have held,
    so they match any maybe/outcome of the right shape.
    """
    if actual == wanted:
        return True
    if actual == "nothing-value" and is_maybe_type(wanted):
        return True
    if actual == "outcome-value" and is_outcome_type(wanted):
        return True
    return False


def is_record_type(t):
    return isinstance(t, str) and t.startswith("record ")


def parse_type_words(words, j, line, records=None):
    """Parse a plain kind note: number, text, truth, list of text,
    maybe number, outcome text, a choice name like Colour, or a
    record name like Person."""
    if j >= len(words):
        raise HumbleError(line, "After 'as' I need a kind, like: as text, "
                                "as list of text, as maybe number.")
    word = words[j]
    if word in ("number", "text", "truth"):
        return word, j + 1
    if word == "list" and j + 1 < len(words) and words[j + 1] == "of":
        inner, k = parse_type_words(words, j + 2, line, records)
        return f"list of {inner}", k
    if word in ("maybe", "outcome"):
        inner, k = parse_type_words(words, j + 1, line, records)
        return f"{word} {inner}", k
    if word[:1].isupper():
        if records and word in records:
            return f"record {word}", j + 1
        return f"choice {word}", j + 1
    raise HumbleError(line, "After 'as' I need a kind, like: as text, "
                            "as list of text, as maybe number.")


class HumbleError(Exception):
    def __init__(self, line, message, file=None):
        self.line = line
        self.message = message
        self.file = file
        if line and file:
            text = f"Line {line} in {file}: {message}"
        elif line:
            text = f"Line {line}: {message}"
        else:
            text = message
        super().__init__(text)

    def in_file(self, file):
        """Attach the file this error came from, if not already known."""
        if file and not self.file:
            return HumbleError(self.line, self.message, file)
        return self


# --------------------------------------------------------------------------
# Tokeniser (one source line at a time)
# --------------------------------------------------------------------------

TOKEN_RE = re.compile(r'''
    \s*(?:
        (?P<string>"(?:[^"\\]|\\.)*")
      | (?P<number>[0-9]+)
      | (?P<name>[A-Za-z_][A-Za-z0-9_]*(?:'s)?)
      | (?P<symbol>>=|<=|==|!=|[-+*/%(),<>.])
    )''', re.VERBOSE)


def strip_comment(line):
    out, in_str, i = [], False, 0
    while i < len(line):
        c = line[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < len(line):
                out.append(line[i + 1]); i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True; out.append(c)
        elif c == "#":
            break
        else:
            out.append(c)
        i += 1
    return "".join(out).strip()


def tokenise(text, line):
    tokens, pos = [], 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1; continue
        m = TOKEN_RE.match(text, pos)
        if not m:
            raise HumbleError(line, f"I do not understand the character {text[pos]!r} here.")
        pos = m.end()
        kind = m.lastgroup
        tokens.append((kind, m.group(kind)))
    return tokens


def unescape(s, line):
    body = s[1:-1]
    out, i = [], 0
    escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
    while i < len(body):
        if body[i] == "\\":
            i += 1
            if i >= len(body) or body[i] not in escapes:
                raise HumbleError(line, "That backslash escape is not one I know. "
                                        "Use \\n, \\t, \\r, \\\" or \\\\.")
            out.append(escapes[body[i]])
        else:
            out.append(body[i])
        i += 1
    return "".join(out)


# --------------------------------------------------------------------------
# Expression parser.  Expressions are tuples: (kind, line, ...)
# --------------------------------------------------------------------------

class ExprParser:
    def __init__(self, tokens, line, choices=None, records=None):
        self.toks = tokens
        self.pos = 0
        self.line = line
        self.choices = choices or {}  # choice name -> [case names]
        self.records = records or {}  # record name -> [(field, kind)]
        self.stop_at_and = 0  # inside record fields, 'and' separates fields

    def peek(self, ahead=0):
        i = self.pos + ahead
        return self.toks[i] if i < len(self.toks) else (None, None)

    def word(self, ahead=0):
        kind, val = self.peek(ahead)
        return val if kind == "name" else None

    def take(self):
        tok = self.peek(); self.pos += 1; return tok

    def expect_symbol(self, sym):
        kind, val = self.take()
        if val != sym:
            raise HumbleError(self.line, f"I expected {sym!r} here but found {val!r}.")

    def at_end(self):
        return self.pos >= len(self.toks)

    def parse(self):
        expr = self.parse_or()
        if not self.at_end():
            raise HumbleError(self.line,
                              f"I do not understand {self.peek()[1]!r} at the end of this line.")
        return expr

    def parse_or(self):
        left = self.parse_and()
        while self.word() == "or":
            self.take()
            left = ("or", self.line, left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.word() == "and" and not self.stop_at_and:
            self.take()
            left = ("and", self.line, left, self.parse_not())
        return left

    def parse_not(self):
        if self.word() == "not":
            self.take()
            return ("not", self.line, self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_additive()
        w = self.word()
        if w == "is":
            self.take()
            negated = False
            if self.word() == "not":
                self.take(); negated = True
            w2 = self.word()
            if w2 in ("some", "nothing") and not negated:
                self.take()
                return ("is_some", self.line, left, w2 == "some")
            if w2 == "empty":
                self.take()
                return ("is_empty", self.line, left, negated)
            if w2 in ("more", "less") and self.word(1) == "than":
                self.take(); self.take()
                op = ">" if w2 == "more" else "<"
                if negated:
                    op = "<=" if op == ">" else ">="
                return ("compare", self.line, op, left, self.parse_additive())
            if w2 == "at" and self.word(1) in ("least", "most"):
                self.take(); kind = self.take()[1]
                op = ">=" if kind == "least" else "<="
                if negated:
                    op = "<" if op == ">=" else ">"
                return ("compare", self.line, op, left, self.parse_additive())
            op = "!=" if negated else "=="
            return ("compare", self.line, op, left, self.parse_additive())
        if w in ("worked", "failed"):
            self.take()
            return ("is_worked", self.line, left, w == "worked")
        if w == "starts" and self.word(1) == "with":
            self.take(); self.take()
            return ("starts_with", self.line, left, self.parse_additive())
        if w == "contains":
            self.take()
            return ("contains", self.line, left, self.parse_additive())
        kind, val = self.peek()
        if kind == "symbol" and val in (">", "<", ">=", "<=", "==", "!="):
            self.take()
            return ("compare", self.line, val, left, self.parse_additive())
        return left

    def parse_additive(self):
        left = self.parse_term()
        while self.peek()[1] in ("+", "-") and self.peek()[0] == "symbol":
            op = self.take()[1]
            left = ("binary", self.line, op, left, self.parse_term())
        return left

    def parse_term(self):
        left = self.parse_unary()
        while self.peek()[1] in ("*", "/", "%") and self.peek()[0] == "symbol":
            op = self.take()[1]
            left = ("binary", self.line, op, left, self.parse_unary())
        return left

    def parse_unary(self):
        kind, val = self.peek()
        if val == "-" and kind == "symbol":
            self.take()
            return ("negate", self.line, self.parse_unary())
        if self.word() == "length" and self.word(1) == "of":
            self.take(); self.take()
            return ("length", self.line, self.parse_unary())
        prefix = self.parse_prefix()
        if prefix is not None:
            return prefix
        if self.word() in ("give", "lend"):
            mode = self.take()[1]
            k2, name = self.take()
            if k2 != "name" or name in RESERVED:
                raise HumbleError(self.line,
                                  f"After {mode!r} I need the name of a value, like: {mode} name")
            return (mode, self.line, name)
        return self.parse_atom()

    def expect_word(self, word, hint):
        if self.word() != word:
            raise HumbleError(self.line, hint)
        self.take()

    def parse_prefix(self):
        w = self.word()
        # a copy of names  (a fresh, deep copy; v0.4)
        if w in ("a", "an") and self.word(1) == "copy" and self.word(2) == "of":
            self.take(); self.take(); self.take()
            return ("copy", self.line, self.parse_unary())
        # a Person with name "Joel" and age 40
        if w in ("a", "an") and self.word(1) in self.records:
            record = self.word(1)
            self.take(); self.take()
            self.expect_word("with", f"Write: a {record} with "
                                     + " and ".join(
                                         f"{f} ..." for f, _ in self.records[record]))
            fields = []
            while True:
                fname = self.word()
                if fname is None or fname in RESERVED:
                    raise HumbleError(self.line,
                                      f"After 'with' I need a field of {record}, "
                                      f"like: a {record} with "
                                      f"{self.records[record][0][0]} ...")
                self.take()
                # Field values stop at 'and' so fields can be listed;
                # wrap and/or in parentheses if a value needs them.
                self.stop_at_and += 1
                try:
                    value = self.parse_comparison()
                finally:
                    self.stop_at_and -= 1
                fields.append((fname, value))
                if self.word() == "and":
                    self.take()
                    continue
                break
            return ("record_make", self.line, record, fields)
        # the name of joel  (but not: the first of / the last letter of)
        if w == "the" and self.word(1) is not None \
                and self.word(1) not in ("first", "last", "result") \
                and self.word(2) == "of":
            field = self.word(1)
            self.take(); self.take(); self.take()
            return ("field", self.line, field, self.parse_unary())
        # a list of 1, 2, 3  /  an empty list of text
        if w in ("a", "an") and (self.word(1) == "list" or
                                 (self.word(1) == "empty" and self.word(2) == "list")):
            self.take()
            if self.word() == "empty":
                self.take(); self.take()  # empty list
                self.expect_word("of", "Write: an empty list of text")
                # Take only the kind words; what follows (like 'and'
                # starting the next record field) is not ours.
                start = self.pos
                words = []
                while self.word() is not None and len(words) < 8:
                    words.append(self.take()[1])
                kind, used = parse_type_words(words, 0, self.line, self.records)
                self.pos = start + used
                return ("list_literal", self.line, [], kind)
            self.take()  # list
            self.expect_word("of", "Write: a list of \"Joel\", \"Erin\"")
            items = [self.parse_or()]
            while self.peek()[1] == ",":
                self.take()
                items.append(self.parse_or())
            return ("list_literal", self.line, items, None)
        if w == "the" and self.word(1) == "arguments":
            self.take(); self.take()
            return ("arguments", self.line)
        if w == "text" and self.word(1) == "of":
            self.take(); self.take()
            return ("text_of", self.line, self.parse_unary())
        if w == "how" and self.word(1) == "many" and self.word(2) == "in":
            self.take(); self.take(); self.take()
            return ("how_many", self.line, self.parse_unary())
        if w == "the" and self.word(1) in ("first", "last") and self.word(2) == "of":
            which = self.word(1)
            self.take(); self.take(); self.take()
            return ("first_last", self.line, which, self.parse_unary())
        if w == "item":
            self.take()
            index = self.parse_unary()
            self.expect_word("in", "Write: item 2 in names  (counting from 1)")
            return ("item", self.line, index, self.parse_unary())
        if w == "letter":
            self.take()
            index = self.parse_unary()
            self.expect_word("of", "Write: letter 2 of word  (counting from 1)")
            return ("letter", self.line, index, self.parse_unary())
        if w == "the" and self.word(1) in ("first", "last") \
                and self.word(2) == "letter" and self.word(3) == "of":
            which = self.word(1)
            self.take(); self.take(); self.take(); self.take()
            index = ("number", self.line, 1) if which == "first" else None
            return ("letter", self.line, index, self.parse_unary())
        if w == "letters":
            self.take()
            start = self.parse_unary()
            self.expect_word("to", "Write: letters 2 to 4 of word  (counting from 1)")
            end = self.parse_unary()
            self.expect_word("of", "Write: letters 2 to 4 of word  (counting from 1)")
            return ("slice", self.line, start, end, self.parse_unary())
        if w == "split":
            self.take()
            text = self.parse_unary()
            self.expect_word("by", 'Write: split word by ","')
            return ("split", self.line, text, self.parse_unary())
        if w == "join":
            self.take()
            lst = self.parse_unary()
            self.expect_word("with", 'Write: join names with ", "')
            return ("join", self.line, lst, self.parse_unary())
        if w in ("upper", "lower") and self.word(1) == "case" and self.word(2) == "of":
            self.take(); self.take(); self.take()
            return ("case", self.line, w == "upper", self.parse_unary())
        if w == "trim":
            self.take()
            return ("trim", self.line, self.parse_unary())
        if w == "replace":
            self.take()
            old = self.parse_unary()
            self.expect_word("with", 'Write: replace "old" with "new" in word')
            new = self.parse_unary()
            self.expect_word("in", 'Write: replace "old" with "new" in word')
            return ("replace", self.line, old, new, self.parse_unary())
        if w == "some":
            self.take()
            return ("some", self.line, self.parse_additive())
        if w == "nothing":
            self.take()
            return ("nothing_value", self.line)
        if w == "worked":
            self.take()
            return ("worked", self.line, self.parse_additive())
        if w == "failed":
            self.take()
            return ("failed", self.line, self.parse_additive())
        if w == "read" and (self.word(1) == "file" or
                            (self.word(1) == "the" and self.word(2) == "file")):
            self.take()
            if self.word() == "the":
                self.take()
            self.take()  # file
            return ("read_file", self.line, self.parse_unary())
        if w == "write":
            self.take()
            value = self.parse_additive()
            self.expect_word("to", 'Write: write contents to the file "notes.txt"')
            if self.word() == "the":
                self.take()
            self.expect_word("file", 'Write: write contents to the file "notes.txt"')
            return ("write_file", self.line, value, self.parse_unary())
        return None

    def parse_atom(self):
        kind, val = self.take()
        if kind == "number":
            value = int(val)
            if value > INT_MAX:
                raise HumbleError(self.line, "That number is too big. Numbers go from "
                                             "-9223372036854775808 to 9223372036854775807.")
            return ("number", self.line, value)
        if kind == "string":
            return ("text", self.line, unescape(val, self.line))
        if val == "(":
            saved, self.stop_at_and = self.stop_at_and, 0
            try:
                expr = self.parse_or()
            finally:
                self.stop_at_and = saved
            self.expect_symbol(")")
            return expr
        if kind == "name":
            if val.endswith("'s"):
                owner = val[:-2]
                if owner in RESERVED:
                    raise HumbleError(self.line, f"{owner!r} is a Humble word, so it "
                                                 f"cannot be a name here.")
                field = self.word()
                if field is None or field in RESERVED:
                    raise HumbleError(self.line,
                                      f"After {val} I need a field name, "
                                      f"like: {val} name")
                self.take()
                expr = ("field", self.line, field.rstrip("'s") if field.endswith("'s") else field,
                        ("name", self.line, owner))
                # Nested fields read through the owner in one step:
                # joel's home's city
                while field.endswith("'s"):
                    nxt = self.word()
                    if nxt is None or nxt in RESERVED:
                        raise HumbleError(self.line,
                                          f"After {field} I need a field name, "
                                          f"like: {field} city")
                    self.take()
                    expr = ("field", self.line,
                            nxt[:-2] if nxt.endswith("'s") else nxt, expr)
                    field = nxt
                return expr
            if val == "the" and self.word() == "result":
                self.take()
                return ("name", self.line, "result")
            if val in ("yes", "true"):
                return ("truth", self.line, True)
            if val in ("no", "false"):
                return ("truth", self.line, False)
            if self.peek()[1] == "." and self.word(1) is not None:
                case = self.word(1)
                self.take(); self.take()
                if val not in self.choices:
                    raise HumbleError(self.line, f"I do not know any choice called {val!r}. "
                                                 f"Declare it first with: choice {val}:")
                if case not in self.choices[val]:
                    raise HumbleError(self.line, f"{val} has no case called {case!r}. "
                                                 f"Its cases are: {', '.join(self.choices[val])}.")
                return ("choice_value", self.line, val, case)
            if self.peek()[1] == "(":
                self.take()
                saved, self.stop_at_and = self.stop_at_and, 0
                args = []
                if self.peek()[1] != ")":
                    args.append(self.parse_or())
                    while self.peek()[1] == ",":
                        self.take()
                        args.append(self.parse_or())
                self.expect_symbol(")")
                self.stop_at_and = saved
                return ("call", self.line, val, args)
            if val in RESERVED and val != "result":
                raise HumbleError(self.line, f"{val!r} is a Humble word, so it cannot be a name here.")
            owners = [c for c, cases in self.choices.items() if val in cases]
            if len(owners) == 1:
                return ("choice_value", self.line, owners[0], val)
            if len(owners) > 1:
                raise HumbleError(self.line, f"{val!r} is a case of more than one choice "
                                             f"({', '.join(owners)}). Say which one, "
                                             f"like: {owners[0]}.{val}")
            return ("name", self.line, val)
        raise HumbleError(self.line, f"I expected a value here but found {val!r}.")


def parse_expr_text(text, line, choices=None, records=None):
    return ExprParser(tokenise(text, line), line, choices, records).parse()


# --------------------------------------------------------------------------
# Program parser: functions, main, done-blocks.  No braces, no semicolons.
# --------------------------------------------------------------------------

class Parser:
    def __init__(self, segments):
        if isinstance(segments, str):
            segments = [(segments, None, True)]
        self.lines = []
        for source, display, is_root in segments:
            for i, raw in enumerate(source.splitlines(), 1):
                text = strip_comment(raw)
                if text:
                    self.lines.append((i, text, display, is_root))
        self.pos = 0
        self.stop_at_case = 0
        # Pre-scan choice and record declarations so their names are
        # known everywhere, including inside each other.
        self.choices = {}
        self.choice_files = {}
        self.records = {}
        self.record_files = {}
        self.record_lines = {}
        raw_records = {}
        i = 0
        while i < len(self.lines):
            line, text, file, _root = self.lines[i]
            m = re.match(r"choice\s+([A-Za-z_][A-Za-z0-9_]*):$", text)
            if m:
                cases = []
                i += 1
                while i < len(self.lines) and self.lines[i][1] != "done":
                    cases.append(self.lines[i][1])
                    i += 1
                if m.group(1) in self.choices:
                    raise HumbleError(
                        line,
                        f"There is already a choice called {m.group(1)!r} "
                        f"in {self.choice_files[m.group(1)] or 'this file'}, "
                        f"so it cannot be declared again "
                        f"in {file or 'this file'}.", file)
                self.choices[m.group(1)] = cases
                self.choice_files[m.group(1)] = file
            m = re.match(r"record\s+([A-Za-z_][A-Za-z0-9_]*):$",
                         self.lines[i][1]) if i < len(self.lines) else None
            if m:
                fields = []
                i += 1
                while i < len(self.lines) and self.lines[i][1] != "done":
                    fields.append(self.lines[i])
                    i += 1
                if m.group(1) in raw_records:
                    raise HumbleError(
                        line,
                        f"There is already a record called {m.group(1)!r} "
                        f"in {self.record_files[m.group(1)] or 'this file'}, "
                        f"so it cannot be declared again "
                        f"in {file or 'this file'}.", file)
                raw_records[m.group(1)] = (line, fields)
                self.record_files[m.group(1)] = file
            i += 1
        for name in raw_records:
            if name in self.choices:
                raise HumbleError(raw_records[name][0],
                                  f"{name!r} is already a choice, so it cannot "
                                  f"also be a record.")
        # Placeholder keys first, so a field can name any record,
        # including its own or one declared later.
        self.records = {name: [] for name in raw_records}
        for name, (line, raw_fields) in raw_records.items():
            self.record_lines[name] = line
            fields = []
            for fl, ft, ffile, _r in raw_fields:
                try:
                    fields.append(self.parse_field_decl(fl, ft, name))
                except HumbleError as err:
                    raise err.in_file(ffile)
            seen = set()
            for field, _ in fields:
                if field in seen:
                    raise HumbleError(line, f"{name} already has a field "
                                            f"called {field!r}.")
                seen.add(field)
            self.records[name] = fields

    def peek(self):
        return self.lines[self.pos] if self.pos < len(self.lines) \
            else (None, None, None, True)

    def parse_field_decl(self, line, text, record):
        m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s+is\s+(?:an?\s+)?(.+)$", text)
        if not m:
            raise HumbleError(line, f"Each field of {record} reads like: "
                                    f"name is text  or:  age is a number  "
                                    f"(not {text!r})")
        field = m.group(1)
        if field in RESERVED:
            raise HumbleError(line, f"{field!r} is a Humble word, so it cannot "
                                    f"be a field name.")
        words = m.group(2).split()
        kind, used = parse_type_words(words, 0, line, self.records)
        if used != len(words):
            raise HumbleError(line, f"I do not understand that kind. Write: "
                                    f"{field} is text, {field} is a number, "
                                    f"{field} is a list of text, or "
                                    f"{field} is maybe text.")
        return field, kind

    def parse_program(self):
        functions = {}
        order = []
        while self.pos < len(self.lines):
            line, text, file, is_root = self.lines[self.pos]
            try:
                if text.startswith("choice ") and text.endswith(":"):
                    self.parse_choice(line, text)
                    continue
                if text.startswith("record ") and text.endswith(":"):
                    self.parse_record(line, text)
                    continue
                mutable_params = set()
                given_params = set()
                if text == "main:":
                    if not is_root:
                        raise HumbleError(
                            line, f"{file} is used by another file, so it "
                                  f"cannot have a 'main:' part. Put 'main:' "
                                  f"in the program file and tasks, records "
                                  f"and choices in used files.")
                    name, params = "main", []
                    self.pos += 1
                elif text.startswith("to ") and text.endswith(":"):
                    name, params, mutable_params, given_params = self.parse_header(
                        text[3:-1].strip(), line)
                    self.pos += 1
                else:
                    raise HumbleError(line, "At the top level I expect a task like "
                                            "'to greet a person:', a choice like "
                                            "'choice Colour:', a record like "
                                            "'record Person:', or 'main:'.")
                if name in functions:
                    raise HumbleError(
                        line,
                        f"There are already instructions called {name!r} "
                        f"in {functions[name]['file'] or 'this file'}, so "
                        f"they cannot be declared again "
                        f"in {file or 'this file'}.")
                if name in self.records or name in self.choices:
                    raise HumbleError(line, f"{name!r} already names a "
                                            f"{'record' if name in self.records else 'choice'}, "
                                            f"so it cannot also name a task.")
                body, contracts = self.parse_body(top=True)
            except HumbleError as err:
                raise err.in_file(file)
            functions[name] = {"name": name, "params": params, "body": body,
                               "contracts": contracts, "line": line,
                               "mutable_params": mutable_params,
                               "given_params": given_params,
                               "file": file, "return_type": None}
            order.append(name)
        if "main" not in functions:
            raise HumbleError(None, "This program has no 'main:' part, so I do not know where to start.")
        return functions, order

    def parse_choice(self, line, text):
        m = re.match(r"choice\s+([A-Za-z_][A-Za-z0-9_]*):$", text)
        if not m:
            raise HumbleError(line, "Write a choice like:\nchoice Colour:\n"
                                    "    red\n    green\ndone")
        name = m.group(1)
        if not name[:1].isupper():
            raise HumbleError(line, f"Choice names start with a capital letter, "
                                    f"like Colour, not {name!r}.")
        if name in RESERVED:
            raise HumbleError(line, f"{name!r} is a Humble word, so it cannot name a choice.")
        self.pos += 1
        cases = []
        while self.pos < len(self.lines):
            cline, ctext, _file, _root = self.lines[self.pos]
            self.pos += 1
            if ctext == "done":
                break
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", ctext):
                raise HumbleError(cline, "Each case of a choice is one word on its "
                                         f"own line, like: red  (not {ctext!r})")
            if ctext in RESERVED:
                raise HumbleError(cline, f"{ctext!r} is a Humble word, so it cannot "
                                         f"be a case name.")
            if ctext in cases:
                raise HumbleError(cline, f"{name} already has a case called {ctext!r}.")
            cases.append(ctext)
        else:
            raise HumbleError(line, f"The choice {name} never ends. I expected: done")
        if not cases:
            raise HumbleError(line, f"The choice {name} needs at least one case.")
        self.choices[name] = cases

    def parse_record(self, line, text):
        m = re.match(r"record\s+([A-Za-z_][A-Za-z0-9_]*):$", text)
        if not m:
            raise HumbleError(line, "Write a record like:\nrecord Person:\n"
                                    "    name is text\n"
                                    "    age is a number\ndone")
        name = m.group(1)
        if not name[:1].isupper():
            raise HumbleError(line, f"Record names start with a capital letter, "
                                    f"like Person, not {name!r}.")
        if name in RESERVED:
            raise HumbleError(line, f"{name!r} is a Humble word, so it cannot "
                                    f"name a record.")
        self.pos += 1
        count = 0
        while self.pos < len(self.lines):
            cline, ctext, _file, _root = self.lines[self.pos]
            self.pos += 1
            if ctext == "done":
                break
            self.parse_field_decl(cline, ctext, name)  # validate wording
            count += 1
        else:
            raise HumbleError(line, f"The record {name} never ends. "
                                    f"I expected: done")
        if count == 0:
            raise HumbleError(line, f"The record {name} needs at least one field, "
                                    f"like: name is text")
        if count != len(self.records.get(name, [])):
            raise HumbleError(line, f"The record {name} is declared twice or "
                                    f"in a place I do not expect.")

    def is_case_header(self, text):
        if text == "nothing:":
            return True
        if re.match(r"^(some|worked|failed)\s+[A-Za-z_][A-Za-z0-9_]*:$", text):
            return True
        # Any single word with a colon is case-shaped; process_when
        # gives the plain error if it is not a real case.
        return bool(re.match(
            r"^(?:[A-Za-z_][A-Za-z0-9_]*\.)?[A-Za-z_][A-Za-z0-9_]*:$", text))

    def parse_header(self, text, line):
        tokens = tokenise(text, line)
        words = [v for k, v in tokens if k == "name"]
        if not words:
            raise HumbleError(line, "I need a name after 'to', like: to greet a person:")
        name = words[0]
        if name in RESERVED:
            raise HumbleError(line, f"{name!r} is a Humble word, so it cannot name a task.")
        # Remaining words: parameters, with filler words dropped and an
        # optional plain type note, e.g. "a person as text".
        params = []
        mutable_params = set()
        given_params = set()
        rest = words[1:]
        j = 0
        while j < len(rest):
            word = rest[j]
            if word in FILLER or word == "and":
                j += 1; continue
            mutable = False
            given = False
            # 'changeable' (exclusive lend) and 'given' (handed over)
            # may appear in either order before the parameter name.
            while word in ("changeable", "given"):
                if word == "changeable":
                    mutable = True
                else:
                    given = True
                j += 1
                if j >= len(rest):
                    raise HumbleError(line, "After 'changeable' / 'given' I need a "
                                            "parameter name, like: a "
                                            "changeable tokens as list of Token, "
                                            "or: a given child as Node")
                word = rest[j]
            if word in RESERVED:
                raise HumbleError(line, f"{word!r} is a Humble word, so it cannot be a parameter name.")
            if word in self.records or word in self.choices:
                raise HumbleError(line, f"{word!r} already names a record or choice, "
                                        f"so it cannot be a parameter name.")
            ptype = None
            if j + 1 < len(rest) and rest[j + 1] == "as":
                ptype, j = parse_type_words(rest, j + 2, line, self.records)
            else:
                j += 1
            params.append((word, ptype))
            if mutable:
                mutable_params.add(word)
            if given:
                given_params.add(word)
        if len(params) > len(PARAM_REGS):
            raise HumbleError(line, f"That is too many parameters for now (at most {len(PARAM_REGS)}).")
        names = [p[0] for p in params]
        if len(set(names)) != len(names):
            raise HumbleError(line, "Two parameters have the same name. Please rename one.")
        return name, params, mutable_params, given_params

    def parse_body(self, top=False, leave_done=False):
        """Parse statements until 'done' (consumed) or 'otherwise' (left).

        Sets self.body_ended_by_done: a block closed by 'done' is
        finished, so an 'otherwise' after it belongs to an outer 'if',
        never to a nested 'if' that was already closed.
        """
        stmts, contracts = [], []
        while self.pos < len(self.lines):
            line, text, file, _root = self.lines[self.pos]
            if text == "done":
                if not leave_done:
                    self.pos += 1
                self.body_ended_by_done = True
                return stmts, contracts
            if text == "otherwise:" or (text.startswith("otherwise if ") and text.endswith(":")):
                if top:
                    raise HumbleError(line, "'otherwise' only makes sense inside an 'if'.")
                self.body_ended_by_done = False
                return stmts, contracts
            if self.stop_at_case and self.is_case_header(text):
                self.body_ended_by_done = False
                return stmts, contracts
            self.pos += 1
            try:
                stmt = self.parse_statement(line, text)
            except HumbleError as err:
                raise err.in_file(file)
            if stmt["kind"] in ("needs", "promises"):
                if not top:
                    raise HumbleError(line, "Contracts ('needs' / 'promises') belong at the "
                                            "top of a task, not inside a block.")
                contracts.append(stmt)
            else:
                stmts.append(stmt)
        raise HumbleError(self.lines[-1][0] if self.lines else None,
                          "This block never ends. I expected a line that just says: done")

    def parse_statement(self, line, text):
        def expr_of(rest):
            return parse_expr_text(rest.strip(), line, self.choices,
                                   self.records)

        if text.startswith("needs "):
            return {"kind": "needs", "line": line, "expr": expr_of(text[6:]),
                    "words": text[6:].strip()}
        if text.startswith("promises "):
            return {"kind": "promises", "line": line, "expr": expr_of(text[9:]),
                    "words": text[9:].strip()}
        if text.startswith("let changeable ") or text.startswith("changeable "):
            rest = text.split(None, 2)[-1] if text.startswith("let ") else text[len("changeable "):]
            return self.parse_let(line, rest, mutable=True)
        if text.startswith("let "):
            return self.parse_let(line, text[4:], mutable=False)
        if text.startswith("set "):
            m = re.match(r"set\s+([A-Za-z_][A-Za-z0-9_]*)'s\s+"
                         r"([A-Za-z_][A-Za-z0-9_]*)\s+to\s+(.+)$", text)
            if m:
                return {"kind": "set_field", "line": line, "name": m.group(1),
                        "field": m.group(2), "expr": expr_of(m.group(3))}
            m = re.match(r"set\s+the\s+([A-Za-z_][A-Za-z0-9_]*)\s+of\s+"
                         r"([A-Za-z_][A-Za-z0-9_]*)\s+to\s+(.+)$", text)
            if m:
                return {"kind": "set_field", "line": line, "name": m.group(2),
                        "field": m.group(1), "expr": expr_of(m.group(3))}
            m = re.match(r"set\s+([A-Za-z_][A-Za-z0-9_]*)\s+to\s+(.+)$", text)
            if m:
                return {"kind": "set", "line": line, "name": m.group(1),
                        "expr": expr_of(m.group(2))}
            # set the moved of item 2 in env to yes
            # set item 2 in env's moved to yes  (through its owner)
            m = re.match(r"set\s+(.+)\s+to\s+(.+)$", text)
            if m:
                target = expr_of(m.group(1))
                if target[0] == "field":
                    return {"kind": "set_to", "line": line,
                            "target": target, "expr": expr_of(m.group(2))}
            raise HumbleError(line, "To change a value, write: set count to "
                                    "count - 1  (or a field: set joel's age to 41)")
        if text.startswith("say "):
            return {"kind": "say", "line": line, "expr": expr_of(text[4:])}
        if text == "say":
            raise HumbleError(line, "Say what? Write: say \"hello\"")
        if text.startswith("give back "):
            return {"kind": "give_back", "line": line, "expr": expr_of(text[10:])}
        if text == "give back":
            return {"kind": "give_back", "line": line, "expr": None}
        if text.startswith("if ") and text.endswith(":"):
            cond = expr_of(text[3:-1])
            then, _ = self.parse_body()
            otherwise = []
            nline, ntext, nfile, nroot = self.peek()
            if self.body_ended_by_done:
                ntext = None  # closed by done; otherwise is an outer if's
            if ntext == "otherwise:":
                self.pos += 1
                otherwise, _ = self.parse_body()
            elif ntext and ntext.startswith("otherwise if ") and ntext.endswith(":"):
                # Rewrite as a nested if inside the otherwise branch; the
                # nested parse consumes the shared closing 'done'.
                self.lines[self.pos] = (nline, "if " + ntext[len("otherwise if "):],
                                        nfile, nroot)
                item = self._take()
                otherwise = [self.parse_statement(item[0], item[1])]
            return {"kind": "if", "line": line, "cond": cond,
                    "then": then, "otherwise": otherwise}
        if text.startswith("repeat while ") and text.endswith(":"):
            cond = expr_of(text[len("repeat while "):-1])
            body, _ = self.parse_body()
            return {"kind": "repeat_while", "line": line, "cond": cond, "body": body}
        m = re.match(r"repeat\s+with\s+([A-Za-z_][A-Za-z0-9_]*)\s+from\s+(.+)\s+to\s+(.+):$", text)
        if m:
            body, _ = self.parse_body()
            return {"kind": "repeat_with", "line": line, "name": m.group(1),
                    "start": expr_of(m.group(2)), "end": expr_of(m.group(3)),
                    "body": body}
        m = re.match(r"repeat\s+(.+?)\s+times(?:\s+as\s+([A-Za-z_][A-Za-z0-9_]*))?:$", text)
        if m:
            body, _ = self.parse_body()
            return {"kind": "repeat_times", "line": line,
                    "count": expr_of(m.group(1)), "name": m.group(2), "body": body}
        if text.startswith("repeat"):
            raise HumbleError(line, "I know three kinds of repeat: 'repeat while ...:', "
                                    "'repeat 5 times:' and 'repeat with i from 1 to 10:'.")
        if text.startswith("add "):
            m = re.match(r"add\s+(.+)\s+to\s+([A-Za-z_][A-Za-z0-9_]*)$", text)
            if m:
                return {"kind": "add", "line": line, "name": m.group(2),
                        "expr": expr_of(m.group(1))}
            # add line to state's out  /  add x to item 2 in rows
            m = re.match(r"add\s+(.+)\s+to\s+(.+)$", text)
            if m:
                target = expr_of(m.group(2))
                if target[0] in ("field", "item", "first_last"):
                    return {"kind": "add_to", "line": line,
                            "target": target,
                            "expr": expr_of(m.group(1))}
            raise HumbleError(line, 'To grow a list, write: add "Angel" to names'
                                    '  (or through its owner: add line to state\'s out)')
        m = re.match(r"for each\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(.+):$", text)
        if m:
            body, _ = self.parse_body()
            return {"kind": "for_each", "line": line, "name": m.group(1),
                    "expr": expr_of(m.group(2)), "body": body}
        if text.startswith("for each"):
            raise HumbleError(line, "Write: for each name in names:")
        if text.startswith("when ") and text.endswith(":"):
            return self.parse_when(line, text)
        # A bare call as a statement, e.g.  greet("Joel")
        expr = expr_of(text)
        if expr[0] in ("call", "read_file", "write_file"):
            return {"kind": "do_call", "line": line, "expr": expr}
        raise HumbleError(line, "I do not understand this line. I know: let, changeable, "
                                "set, say, give back, if, repeat, for each, when, add, "
                                "needs, promises, done.")

    def parse_when(self, line, text):
        inner = text[5:-1].strip()
        if inner.endswith(" is"):
            inner = inner[:-3].strip()
        subject = parse_expr_text(inner, line, self.choices, self.records)
        cases = []
        while True:
            cline, ctext, _file, _root = self.peek()
            if ctext is None:
                raise HumbleError(line, "This 'when' never ends. I expected: done")
            if ctext == "done":
                self.pos += 1
                break
            if not self.is_case_header(ctext):
                raise HumbleError(cline, "Inside a 'when' I expect a case like "
                                         "'red:', 'some person:' or 'nothing:', "
                                         f"not {ctext!r}.")
            self.pos += 1
            binding = None
            if ctext == "nothing:":
                case = "nothing"
            else:
                m = re.match(r"^(some|worked|failed)\s+([A-Za-z_][A-Za-z0-9_]*):$", ctext)
                if m:
                    case, binding = m.group(1), m.group(2)
                    if binding in RESERVED:
                        raise HumbleError(cline, f"{binding!r} is a Humble word, so it "
                                                 f"cannot be a name.")
                else:
                    m = re.match(r"^(?:([A-Za-z_][A-Za-z0-9_]*)\.)?"
                                 r"([A-Za-z_][A-Za-z0-9_]*):$", ctext)
                    case = m.group(2)
                    if m.group(1) and case not in self.choices.get(m.group(1), []):
                        raise HumbleError(cline, f"{m.group(1)} has no case called {case!r}.")
            self.stop_at_case += 1
            try:
                body, _ = self.parse_body(leave_done=True)
            finally:
                self.stop_at_case -= 1
            cases.append({"case": case, "binding": binding, "body": body,
                          "line": cline})
        if not cases:
            raise HumbleError(line, "A 'when' needs at least one case.")
        return {"kind": "when", "line": line, "expr": subject, "cases": cases}

    def _take(self):
        item = self.lines[self.pos]
        self.pos += 1
        return item

    def parse_let(self, line, rest, mutable):
        m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)(?:\s+as\s+(.+?))?\s+be\s+(.+)$",
                     rest.strip())
        if not m:
            raise HumbleError(line, "To name a value, write: let name be \"Joel\"  "
                                    "(or: changeable count be 0)")
        name = m.group(1)
        if name in RESERVED:
            raise HumbleError(line, f"{name!r} is a Humble word, so it cannot be a name.")
        if name in self.records or name in self.choices:
            raise HumbleError(line, f"{name!r} already names a record or choice, "
                                    f"so it cannot be a value name.")
        note = None
        if m.group(2):
            words = m.group(2).split()
            note, used = parse_type_words(words, 0, line, self.records)
            if used != len(words):
                raise HumbleError(line, "I do not understand that kind note. "
                                        "Write: let name as maybe text be nothing")
        return {"kind": "let", "line": line, "name": name, "mutable": mutable,
                "note": note,
                "expr": parse_expr_text(m.group(3), line, self.choices,
                                        self.records)}


# --------------------------------------------------------------------------
# Modules: 'use "helpers.hum"' at the top of a file brings in its tasks,
# records and choices. Used files have no 'main:'. Each file is included
# once, in the order uses are written, depth first, so the merged
# program (and its assembly) is deterministic.
# --------------------------------------------------------------------------

def load_segments(source, base_dir=None, source_path=None):
    segments = []
    included = set()
    root_real = os.path.realpath(source_path) if source_path else None
    if root_real:
        included.add(root_real)

    def visit(src, dirpath, display, is_root, chain):
        uses = []
        out_lines = []
        seen_code = False
        for i, raw in enumerate(src.splitlines(), 1):
            text = strip_comment(raw)
            if text == "use" or text.startswith("use "):
                if seen_code:
                    raise HumbleError(
                        i, "'use' belongs at the top of the file, before "
                           "any tasks, records or choices, like: "
                           'use "helpers.hum"', display)
                m = re.match(r'use\s+"([^"]+)"$', text)
                if not m:
                    raise HumbleError(i, 'Write: use "helpers.hum"', display)
                uses.append((i, m.group(1)))
                out_lines.append("")  # keep line numbers true
            else:
                if text:
                    seen_code = True
                out_lines.append(raw)
        for line, rel in uses:
            if os.path.isabs(rel):
                raise HumbleError(
                    line, f"Use a file next to this one, not a full path: "
                          f"use {os.path.basename(rel)!r} and keep it "
                          f"beside this file.", display)
            if dirpath is None:
                raise HumbleError(
                    line, f"I cannot use {rel!r} here, because this program "
                          f"was not read from a file, so I do not know "
                          f"where to look for it.", display)
            path = os.path.normpath(os.path.join(dirpath, rel))
            real = os.path.realpath(path)
            disp = os.path.relpath(path, base_dir) if base_dir else rel
            chain_reals = [r for r, _ in chain]
            if real in chain_reals:
                names = [d or "this program" for _, d in chain]
                names.append(disp)
                raise HumbleError(
                    line, "These files use each other in a circle: "
                          + " -> ".join(names)
                          + ". Break the circle so each file is used "
                            "by files above it, not below it.", display)
            if real in included:
                continue  # already brought in; once is enough
            if not os.path.isfile(path):
                raise HumbleError(
                    line, f"I cannot find the file {rel!r} to use. I looked "
                          f"for {disp} next to "
                          f"{display or 'this program'}.", display)
            included.add(real)
            with open(path, encoding="utf-8") as f:
                child = f.read()
            visit(child, os.path.dirname(path), disp, False,
                  chain + [(real, disp)])
        segments.append(("\n".join(out_lines), display, is_root))

    visit(source, base_dir, None, True, [(root_real, None)])
    return segments


# --------------------------------------------------------------------------
# Type inference (lenient) so parameters need no annotations in v0.1.
# Kinds: "number", "text", "truth", "nothing".
# --------------------------------------------------------------------------

class Compiler:
    def __init__(self, source, base_dir=None, source_path=None):
        self.source = source
        parser = Parser(load_segments(source, base_dir, source_path))
        self.functions, self.order = parser.parse_program()
        self.choices = parser.choices
        self.records = parser.records
        self.param_types = {}      # (func, param) -> kind
        for fn in self.functions.values():
            for pname, ptype in fn["params"]:
                if ptype:
                    self.param_types[(fn["name"], pname)] = ptype
        self.text_literals = []    # list of str, index = label number
        self.text_label = {}
        self.contract_messages = []  # list of str
        self.label_counter = 0
        self.out = []
        self.copy_types = []

    # ---- helpers ---------------------------------------------------------
    def new_label(self, hint):
        self.label_counter += 1
        return f".L{hint}_{self.label_counter}"

    def literal_label(self, text):
        if text not in self.text_label:
            self.text_label[text] = len(self.text_literals)
            self.text_literals.append(text)
        return f".Ltext_{self.text_label[text]}"

    def emit(self, line=""):
        self.out.append(line)

    def comment(self, text):
        self.emit(f"    # {text}")

    # ---- lenient type inference ------------------------------------------
    def infer(self):
        for _ in range(8):
            snapshot = (dict(self.param_types),
                        {n: f["return_type"] for n, f in self.functions.items()})
            for name in self.order:
                fn = self.functions[name]
                env = {p: self.param_types.get((name, p)) for p, _ in fn["params"]}
                env["result"] = fn["return_type"]
                for c in fn["contracts"]:
                    self.lenient_type(c["expr"], env, name)
                ret = self.infer_body(fn["body"], env, name)
                if ret and fn["return_type"] is None:
                    fn["return_type"] = ret
            now = (dict(self.param_types),
                   {n: f["return_type"] for n, f in self.functions.items()})
            if now == snapshot:
                break
        for fn in self.functions.values():
            for pname, _ in fn["params"]:
                self.param_types.setdefault((fn["name"], pname), "number")
            if fn["return_type"] is None:
                fn["return_type"] = "nothing"

    def constrain(self, func, param, kind):
        if kind and (func, param) not in self.param_types:
            self.param_types[(func, param)] = kind

    def infer_body(self, stmts, env, func):
        ret = None
        for s in stmts:
            k = s["kind"]
            if k == "let":
                t = self.lenient_type(s["expr"], env, func, expect=s.get("note"))
                env[s["name"]] = s.get("note") or t
            elif k == "add":
                want = elem_type(env.get(s["name"]) or "")
                self.lenient_type(s["expr"], env, func, expect=want)
            elif k == "add_to":
                tt = self.lenient_type(s["target"], env, func)
                want = elem_type(tt or "")
                self.lenient_type(s["expr"], env, func, expect=want)
            elif k == "for_each":
                lt = self.lenient_type(s["expr"], env, func)
                inner = dict(env)
                inner[s["name"]] = elem_type(lt or "")
                ret = self.infer_body(s["body"], inner, func) or ret
            elif k == "when":
                st = self.lenient_type(s["expr"], env, func)
                for case in s["cases"]:
                    inner = dict(env)
                    if case["binding"]:
                        if case["case"] in ("some", "worked"):
                            inner[case["binding"]] = inner_type(st or "")
                        elif case["case"] == "failed":
                            inner[case["binding"]] = "text"
                    ret = self.infer_body(case["body"], inner, func) or ret
            elif k == "set":
                self.lenient_type(s["expr"], env, func, expect=env.get(s["name"]))
            elif k == "set_to":
                tt = self.lenient_type(s["target"], env, func)
                self.lenient_type(s["expr"], env, func, expect=tt)
            elif k == "set_field":
                base = env.get(s["name"]) or ""
                want = None
                if is_record_type(base):
                    want = dict(self.records[base[len("record "):]]).get(s["field"])
                self.lenient_type(s["expr"], env, func, expect=want)
            elif k in ("say", "do_call"):
                self.lenient_type(s["expr"], env, func)
            elif k == "give_back":
                if s["expr"] is not None:
                    ret = self.merge_return(
                        ret, self.lenient_type(s["expr"], env, func))
            elif k == "if":
                self.lenient_type(s["cond"], env, func, expect="truth")
                ret = self.infer_body(s["then"], dict(env), func) or ret
                ret = self.infer_body(s["otherwise"], dict(env), func) or ret
            elif k == "repeat_while":
                self.lenient_type(s["cond"], env, func, expect="truth")
                ret = self.infer_body(s["body"], dict(env), func) or ret
            elif k == "repeat_times":
                self.lenient_type(s["count"], env, func, expect="number")
                inner = dict(env)
                if s["name"]:
                    inner[s["name"]] = "number"
                ret = self.infer_body(s["body"], inner, func) or ret
            elif k == "repeat_with":
                self.lenient_type(s["start"], env, func, expect="number")
                self.lenient_type(s["end"], env, func, expect="number")
                inner = dict(env); inner[s["name"]] = "number"
                ret = self.infer_body(s["body"], inner, func) or ret
        return ret

    def merge_return(self, old, new):
        if old is None:
            return new
        if new is None or old == new:
            return old
        if old == "nothing-value" and is_maybe_type(new or ""):
            return new
        if new == "nothing-value" and is_maybe_type(old or ""):
            return old
        if old == "outcome-value" and is_outcome_type(new or ""):
            return new
        if new == "outcome-value" and is_outcome_type(old or ""):
            return old
        return old

    def lenient_type(self, e, env, func, expect=None):
        kind = e[0]
        if kind == "number":
            return "number"
        if kind == "text":
            return "text"
        if kind == "truth":
            return "truth"
        if kind == "name":
            name = e[2]
            if expect and name in [p for p, _ in self.functions[func]["params"]]:
                self.constrain(func, name, expect)
            return env.get(name) or self.param_types.get((func, name))
        if kind in ("give", "lend"):
            name = e[2]
            if expect and name in [p for p, _ in self.functions[func]["params"]]:
                self.constrain(func, name, expect)
            return env.get(name) or self.param_types.get((func, name))
        if kind == "copy":
            return self.lenient_type(e[2], env, func, expect=expect)
        if kind == "negate":
            self.lenient_type(e[2], env, func, "number"); return "number"
        if kind == "length":
            self.lenient_type(e[2], env, func, "text"); return "number"
        if kind == "is_empty":
            self.lenient_type(e[2], env, func); return "truth"
        if kind == "starts_with":
            self.lenient_type(e[2], env, func, "text")
            self.lenient_type(e[3], env, func, "text"); return "truth"
        if kind == "contains":
            lt = self.lenient_type(e[2], env, func)
            want = elem_type(lt or "") or "text"
            self.lenient_type(e[3], env, func, expect=want); return "truth"
        if kind in ("and", "or"):
            self.lenient_type(e[2], env, func, "truth")
            self.lenient_type(e[3], env, func, "truth"); return "truth"
        if kind == "not":
            self.lenient_type(e[2], env, func, "truth"); return "truth"
        if kind == "compare":
            lt = self.lenient_type(e[3], env, func)
            rt = self.lenient_type(e[4], env, func, expect=lt)
            if lt is None and rt:
                self.lenient_type(e[3], env, func, expect=rt)
            return "truth"
        if kind == "binary":
            op = e[2]
            if op == "+":
                lt = self.lenient_type(e[3], env, func)
                rt = self.lenient_type(e[4], env, func, expect=lt)
                if lt is None and rt:
                    self.lenient_type(e[3], env, func, expect=rt)
                    lt = rt
                return lt or rt or expect
            self.lenient_type(e[3], env, func, "number")
            self.lenient_type(e[4], env, func, "number")
            return "number"
        if kind == "list_literal":
            elem = elem_type(expect or "")
            for item in e[2]:
                it = self.lenient_type(item, env, func, expect=elem)
                elem = elem or it
            if e[3]:
                return f"list of {e[3]}"
            return f"list of {elem}" if elem else expect
        if kind == "arguments":
            return "list of text"
        if kind == "text_of":
            self.lenient_type(e[2], env, func)
            return "text"
        if kind == "how_many":
            self.lenient_type(e[2], env, func)
            return "number"
        if kind == "first_last":
            lt = self.lenient_type(e[3], env, func)
            return elem_type(lt or "")
        if kind == "item":
            self.lenient_type(e[2], env, func, "number")
            lt = self.lenient_type(e[3], env, func)
            return elem_type(lt or "")
        if kind == "letter":
            if e[2] is not None:
                self.lenient_type(e[2], env, func, "number")
            self.lenient_type(e[3], env, func, "text")
            return "text"
        if kind == "slice":
            self.lenient_type(e[2], env, func, "number")
            self.lenient_type(e[3], env, func, "number")
            self.lenient_type(e[4], env, func, "text")
            return "text"
        if kind == "split":
            self.lenient_type(e[2], env, func, "text")
            self.lenient_type(e[3], env, func, "text")
            return "list of text"
        if kind == "join":
            self.lenient_type(e[2], env, func, "list of text")
            self.lenient_type(e[3], env, func, "text")
            return "text"
        if kind in ("case", "trim"):
            self.lenient_type(e[-1], env, func, "text")
            return "text"
        if kind == "replace":
            for part in e[2:5]:
                self.lenient_type(part, env, func, "text")
            return "text"
        if kind == "some":
            inner = inner_type(expect or "")
            it = self.lenient_type(e[2], env, func, expect=inner)
            return f"maybe {it}" if it else expect
        if kind == "nothing_value":
            return expect if is_maybe_type(expect or "") else "nothing-value"
        if kind == "worked":
            inner = inner_type(expect or "")
            it = self.lenient_type(e[2], env, func, expect=inner)
            return f"outcome {it}" if it else expect
        if kind == "failed":
            self.lenient_type(e[2], env, func, "text")
            return expect if is_outcome_type(expect or "") else "outcome-value"
        if kind == "choice_value":
            return f"choice {e[2]}"
        if kind == "record_make":
            kinds = dict(self.records.get(e[2], []))
            for field, value in e[3]:
                self.lenient_type(value, env, func, expect=kinds.get(field))
            return f"record {e[2]}"
        if kind == "field":
            ot = self.lenient_type(e[3], env, func)
            if is_record_type(ot or ""):
                return dict(self.records[ot[len("record "):]]).get(e[2])
            # A parameter whose record is unknown: if exactly one
            # record has this field, that is the record it must be.
            if e[3][0] in ("name", "lend", "give"):
                owners = [r for r, fields in self.records.items()
                          if e[2] in dict(fields)]
                if len(owners) == 1 and e[3][2] in [p for p, _ in
                                                    self.functions[func]["params"]]:
                    self.constrain(func, e[3][2], f"record {owners[0]}")
                    return dict(self.records[owners[0]])[e[2]]
            return None
        if kind == "read_file":
            self.lenient_type(e[2], env, func, "text")
            return "outcome text"
        if kind == "write_file":
            self.lenient_type(e[2], env, func, "text")
            self.lenient_type(e[3], env, func, "text")
            return "outcome truth"
        if kind in ("is_some", "is_worked"):
            self.lenient_type(e[2], env, func)
            return "truth"
        if kind == "call":
            callee = self.functions.get(e[2])
            if callee:
                for arg, (pname, _) in zip(e[3], callee["params"]):
                    at = self.lenient_type(arg, env, func)
                    self.constrain(e[2], pname, at)
                return callee["return_type"]
            for arg in e[3]:
                self.lenient_type(arg, env, func)
            return None
        return None

    # ---- v0.4 ownership report (phase 0) and warnings (phase 2) ----------
    # Phase 2 warns, in plain English, about the patterns phase 4 will
    # refuse. Programs still compile and run exactly as before.
    WARNING_CATEGORIES = frozenset({
        "bare_alias", "field_alias", "stored_lent", "use_after_store",
        "shared_mutation", "return_lent", "call_alias_exclusive"})

    @staticmethod
    def _heap_type(t):
        return bool(t) and (is_list_type(t) or is_record_type(t)
                            or is_maybe_type(t) or is_outcome_type(t))

    def ownership_findings(self):
        """Would-be v0.4 ownership findings, without changing semantics.

        Categories: bare_alias, field_alias, stored_lent, stored_local,
        use_after_store, shared_mutation, return_lent,
        call_alias_exclusive, changeable_param_task, add_statement.
        Text is excluded: v0.4 counts it invisibly (decision D4).
        """
        self.infer()
        findings = []

        def add(cat, line, msg):
            findings.append((cat, line, msg))

        def kind_word(t):
            if is_list_type(t or ""):
                return "list"
            if is_record_type(t or ""):
                return "record"
            return "value"

        def root_name(e):
            if e[0] in ("name", "lend", "give"):
                return e[2]
            if e[0] == "field":
                return root_name(e[3])
            if e[0] in ("item", "first_last"):
                return root_name(e[3])
            return None

        for fname in self.order:
            fn = self.functions[fname]
            if fn.get("mutable_params"):
                add("changeable_param_task", fn["line"],
                    f"task {fname!r} has changeable parameter(s) "
                    f"{', '.join(sorted(fn['mutable_params']))}")
            env = {p: self.param_types.get((fname, p))
                   for p, _ in fn["params"]}
            origins = {p: ("local" if p in fn.get("given_params", ())
                           else "param") for p, _ in fn["params"]}
            stored = {}

            def expr_type(e, env):
                return self.lenient_type(e, dict(env), fname)

            def walk_expr(e, env, stored_context=False):
                if not isinstance(e, tuple) or not e:
                    return
                kind, line = e[0], e[1]
                if kind in ("name", "lend", "give"):
                    name = e[2]
                    if name in stored and kind != "give":
                        add("use_after_store", line,
                            f"{name!r} is used after being stored on "
                            f"line {stored[name]}. Storing will hand it "
                            f"over, so use it before storing it, or store "
                            f"a copy")
                    if stored_context and kind != "give" \
                            and self._heap_type(env.get(name)) \
                            and origins.get(name) in ("param", "alias"):
                        add("stored_lent", line,
                            f"{name!r} is only lent to this task, so it "
                            f"cannot be kept in a list or record. If this "
                            f"task should keep it, the caller must give "
                            f"it, not lend it")
                    return
                if kind == "copy":
                    walk_expr(e[2], env)
                    return
                if kind == "call":
                    callee = self.functions.get(e[2])
                    roots = [root_name(a) for a in e[3]]
                    if callee:
                        for arg, (pname, _), root in zip(
                                e[3], callee["params"], roots):
                            exclusive = pname in callee.get(
                                "mutable_params", ()) or pname in callee.get(
                                "given_params", ()) or arg[0] == "give"
                            if root and exclusive and roots.count(root) > 1:
                                add("call_alias_exclusive", line,
                                    f"{root!r} is lent to {e[2]!r}, which "
                                    f"may change it, so it cannot also be "
                                    f"used as another argument here. Use it "
                                    f"after the call, or lend it to a task "
                                    f"that only looks")
                                break
                    for arg in e[3]:
                        walk_expr(arg, env)
                    return
                if kind == "record_make":
                    for _field, value in e[3]:
                        walk_expr(value, env, stored_context=True)
                        mark_stored(value, line)
                    return
                if kind == "list_literal":
                    for item in e[2]:
                        walk_expr(item, env, stored_context=True)
                        mark_stored(item, line)
                    return
                if kind in ("some", "worked", "failed"):
                    walk_expr(e[2], env, stored_context=True)
                    mark_stored(e[2], line)
                    return
                if kind == "field" and stored_context \
                        and self._heap_type(expr_type(e, env)):
                    root = root_name(e)
                    if origins.get(root) in ("param", "alias"):
                        add("stored_lent", line,
                            f"the {kind_word(expr_type(e, env))} in "
                            f"{root}'s {e[2]} is only lent to this "
                            f"task, so it cannot be kept in a list or "
                            f"record. Store a copy, or have the caller "
                            f"give it")
                if kind in ("item", "first_last") and stored_context \
                        and self._heap_type(expr_type(e, env)):
                    root = root_name(e)
                    if origins.get(root) in ("param", "alias"):
                        add("stored_lent", line,
                            f"an item of {root!r} is only lent to this "
                            f"task, so it cannot be kept in a list or "
                            f"record. Store a copy, or have the caller "
                            f"give it")
                for part in e[2:]:
                    if isinstance(part, tuple):
                        walk_expr(part, env)
                    elif isinstance(part, list):
                        for item in part:
                            if isinstance(item, tuple):
                                walk_expr(item, env)
                            elif isinstance(item, (list, tuple)):
                                for sub in item:
                                    if isinstance(sub, tuple):
                                        walk_expr(sub, env)

            def mark_stored(e, line):
                root = root_name(e)
                if root and e[0] in ("name", "lend") \
                        and self._heap_type(env.get(root)):
                    if origins.get(root) == "local":
                        add("stored_local", line,
                            f"local {root!r} ({env.get(root)}) is stored; "
                            f"v0.4 storing moves it")
                    stored[root] = line

            def walk_body(stmts, env):
                for s in stmts:
                    kind, line = s["kind"], s["line"]
                    if kind == "let":
                        e = s["expr"]
                        t = s.get("note") or expr_type(e, env)
                        if e[0] in ("name", "lend") \
                                and self._heap_type(t):
                            add("bare_alias", line,
                                f"{s['name']!r} would be a second name "
                                f"for the {kind_word(t)} {e[2]!r}, and a "
                                f"{kind_word(t)} has one owner. Lend it "
                                f"for a look, give it to hand it over, or "
                                f"write 'a copy of {e[2]}' for a second "
                                f"{kind_word(t)}")
                            origins[s["name"]] = "alias"
                        elif e[0] == "field" and self._heap_type(t):
                            add("field_alias", line,
                                f"{s['name']!r} would be a second name "
                                f"for the {kind_word(t)} in "
                                f"{root_name(e)}'s {e[2]}, and a "
                                f"{kind_word(t)} has one owner. Read it "
                                f"through {root_name(e)!r}, or write "
                                f"'a copy of {root_name(e)}'s {e[2]}' "
                                f"for a second {kind_word(t)}")
                            origins[s["name"]] = "alias"
                        elif e[0] in ("item", "first_last") \
                                and self._heap_type(t):
                            add("field_alias", line,
                                f"{s['name']!r} would be a second name "
                                f"for a {kind_word(t)} in "
                                f"{root_name(e)!r}, and a {kind_word(t)} "
                                f"has one owner. Remember what you need "
                                f"from it, or write 'a copy of' it for a "
                                f"second {kind_word(t)}")
                            origins[s["name"]] = "alias"
                        else:
                            origins[s["name"]] = "local"
                        walk_expr(e, env)
                        env[s["name"]] = t
                    elif kind == "set":
                        walk_expr(s["expr"], env)
                        if s["expr"][0] in ("name", "lend") \
                                and self._heap_type(env.get(s["name"])):
                            add("bare_alias", line,
                                f"{s['name']!r} would become a second "
                                f"name for the "
                                f"{kind_word(env.get(s['name']))} "
                                f"{s['expr'][2]!r}, and a "
                                f"{kind_word(env.get(s['name']))} has "
                                f"one owner. Remember what you need from "
                                f"it, or write 'a copy of "
                                f"{s['expr'][2]}' for a second "
                                f"{kind_word(env.get(s['name']))}")
                            origins[s["name"]] = "alias"
                        stored.pop(s["name"], None)
                    elif kind == "set_to":
                        walk_expr(s["target"], env)
                        walk_expr(s["expr"], env, stored_context=True)
                        mark_stored(s["expr"], line)
                    elif kind == "set_field":
                        if origins.get(s["name"]) == "alias":
                            add("shared_mutation", line,
                                f"changing {s['name']!r} also changes "
                                f"the original it is a second name for. "
                                f"Change the original through its owner "
                                f"instead")
                        walk_expr(s["expr"], env, stored_context=True)
                        mark_stored(s["expr"], line)
                    elif kind == "add":
                        add("add_statement", line,
                            f"add ... to {s['name']}")
                        if origins.get(s["name"]) == "alias":
                            add("shared_mutation", line,
                                f"adding to {s['name']!r} also changes "
                                f"the original it is a second name for. "
                                f"Add through its owner instead")
                        walk_expr(s["expr"], env, stored_context=True)
                        mark_stored(s["expr"], line)
                    elif kind == "add_to":
                        add("add_statement", line, "add ... to a field/item")
                        walk_expr(s["target"], env)
                        walk_expr(s["expr"], env, stored_context=True)
                        mark_stored(s["expr"], line)
                    elif kind == "give_back":
                        if s["expr"] is not None:
                            e = s["expr"]
                            root = root_name(e)
                            if root and origins.get(root) in (
                                    "param", "alias") \
                                    and self._heap_type(expr_type(e, env)):
                                add("return_lent", line,
                                    f"this task gives back {root!r}, but "
                                    f"{root!r} is only lent to it. Give "
                                    f"back a copy, or have the caller "
                                    f"give it to you")
                            walk_expr(e, env)
                    elif kind in ("say", "do_call"):
                        walk_expr(s["expr"], env)
                    elif kind == "if":
                        walk_expr(s["cond"], env)
                        walk_body(s["then"], dict(env))
                        walk_body(s["otherwise"], dict(env))
                    elif kind == "repeat_while":
                        walk_expr(s["cond"], env)
                        walk_body(s["body"], dict(env))
                    elif kind == "repeat_times":
                        walk_expr(s["count"], env)
                        inner = dict(env)
                        if s["name"]:
                            inner[s["name"]] = "number"
                            origins[s["name"]] = "local"
                        walk_body(s["body"], inner)
                    elif kind == "repeat_with":
                        walk_expr(s["start"], env)
                        walk_expr(s["end"], env)
                        inner = dict(env)
                        inner[s["name"]] = "number"
                        origins[s["name"]] = "local"
                        walk_body(s["body"], inner)
                    elif kind == "for_each":
                        walk_expr(s["expr"], env)
                        inner = dict(env)
                        inner[s["name"]] = elem_type(
                            expr_type(s["expr"], env) or "")
                        origins[s["name"]] = "alias"
                        walk_body(s["body"], inner)
                    elif kind == "when":
                        walk_expr(s["expr"], env)
                        st = expr_type(s["expr"], env)
                        for case in s["cases"]:
                            inner = dict(env)
                            if case["binding"]:
                                inner[case["binding"]] = (
                                    inner_type(st or "")
                                    if case["case"] in ("some", "worked")
                                    else "text")
                                origins[case["binding"]] = "alias"
                            walk_body(case["body"], inner)

            for contract in fn["contracts"]:
                walk_expr(contract["expr"], env)
            walk_body(fn["body"], env)
        return findings

    def ownership_warnings(self):
        """Phase 2: plain warnings for would-be v0.4 errors.

        Compile still succeeds; nothing changes meaning yet.
        """
        warnings = []
        seen = set()
        for cat, line, msg in self.ownership_findings():
            if cat not in self.WARNING_CATEGORIES:
                continue
            text = (f"Line {line}: warning: this will be an error "
                    f"in v0.4: {msg}.")
            if text not in seen:
                seen.add(text)
                warnings.append(text)
        return warnings

    def ownership_report(self):
        findings = self.ownership_findings()
        counts = {}
        for cat, _line, _msg in findings:
            counts[cat] = counts.get(cat, 0) + 1
        lines = ["Ownership report (v0.4 phase 0: measure only, "
                 "nothing is refused)"]
        for cat in sorted(counts):
            lines.append(f"{cat}: {counts[cat]}")
        lines.append(f"total findings: {len(findings)}")
        for cat, line, msg in findings:
            lines.append(f"Line {line}: {cat}: {msg}")
        return "\n".join(lines) + "\n"

    # ---- contract proving (simple, honest) --------------------------------
    def const_eval(self, e, bindings):
        """Evaluate an expression made only of literals/bindings, else None."""
        kind = e[0]
        if kind == "number":
            return e[2]
        if kind == "text":
            return e[2]
        if kind == "truth":
            return e[2]
        if kind == "name":
            return bindings.get(e[2], _UNKNOWN)
        if kind in ("give", "lend"):
            return bindings.get(e[2], _UNKNOWN)
        if kind == "copy":
            return self.const_eval(e[2], bindings)
        if kind == "negate":
            v = self.const_eval(e[2], bindings)
            return -v if isinstance(v, int) and not isinstance(v, bool) else _UNKNOWN
        if kind == "length":
            v = self.const_eval(e[2], bindings)
            return len(v) if isinstance(v, str) else _UNKNOWN
        if kind == "is_empty":
            v = self.const_eval(e[2], bindings)
            if isinstance(v, (str, tuple)):
                return (len(v) == 0) != e[3]
            return _UNKNOWN
        if kind in ("starts_with", "contains"):
            a, b = self.const_eval(e[2], bindings), self.const_eval(e[3], bindings)
            if isinstance(a, str) and isinstance(b, str):
                return a.startswith(b) if kind == "starts_with" else b in a
            if kind == "contains" and isinstance(a, tuple) and b is not _UNKNOWN:
                return b in a
            return _UNKNOWN
        if kind in ("and", "or"):
            a, b = self.const_eval(e[2], bindings), self.const_eval(e[3], bindings)
            if isinstance(a, bool) and isinstance(b, bool):
                return (a and b) if kind == "and" else (a or b)
            return _UNKNOWN
        if kind == "not":
            v = self.const_eval(e[2], bindings)
            return (not v) if isinstance(v, bool) else _UNKNOWN
        if kind == "compare":
            a, b = self.const_eval(e[3], bindings), self.const_eval(e[4], bindings)
            if a is _UNKNOWN or b is _UNKNOWN or type(a) is not type(b):
                return _UNKNOWN
            op = e[2]
            return {"==": a == b, "!=": a != b, ">": a > b, "<": a < b,
                    ">=": a >= b, "<=": a <= b}[op]
        if kind == "binary":
            a, b = self.const_eval(e[3], bindings), self.const_eval(e[4], bindings)
            if a is _UNKNOWN or b is _UNKNOWN:
                return _UNKNOWN
            op = e[2]
            if op == "+" and isinstance(a, str) and isinstance(b, str):
                return a + b
            if isinstance(a, int) and isinstance(b, int):
                if op == "+": return a + b
                if op == "-": return a - b
                if op == "*": return a * b
                if op == "/" and b != 0: return abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
                if op == "%" and b != 0: return a - (abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)) * b
            return _UNKNOWN
        if kind == "list_literal":
            values = [self.const_eval(item, bindings) for item in e[2]]
            if any(v is _UNKNOWN for v in values):
                return _UNKNOWN
            return tuple(values)
        if kind == "how_many":
            v = self.const_eval(e[2], bindings)
            return len(v) if isinstance(v, (str, tuple)) else _UNKNOWN
        if kind == "first_last":
            v = self.const_eval(e[3], bindings)
            if isinstance(v, tuple) and v:
                return v[0] if e[2] == "first" else v[-1]
            return _UNKNOWN
        if kind == "item":
            idx, v = self.const_eval(e[2], bindings), self.const_eval(e[3], bindings)
            if isinstance(idx, int) and isinstance(v, tuple) and 1 <= idx <= len(v):
                return v[idx - 1]
            return _UNKNOWN
        if kind == "letter":
            v = self.const_eval(e[3], bindings)
            if not isinstance(v, str) or not v:
                return _UNKNOWN
            if e[2] is None:
                return v[-1]
            idx = self.const_eval(e[2], bindings)
            return v[idx - 1] if isinstance(idx, int) and 1 <= idx <= len(v) else _UNKNOWN
        if kind == "slice":
            a, b = self.const_eval(e[2], bindings), self.const_eval(e[3], bindings)
            v = self.const_eval(e[4], bindings)
            if isinstance(a, int) and isinstance(b, int) and isinstance(v, str) \
                    and 1 <= a <= b + 1 and b <= len(v):
                return v[a - 1:b]
            return _UNKNOWN
        if kind == "split":
            v, sep = self.const_eval(e[2], bindings), self.const_eval(e[3], bindings)
            if isinstance(v, str) and isinstance(sep, str) and sep:
                return tuple(v.split(sep))
            return _UNKNOWN
        if kind == "join":
            v, sep = self.const_eval(e[2], bindings), self.const_eval(e[3], bindings)
            if isinstance(v, tuple) and isinstance(sep, str) \
                    and all(isinstance(x, str) for x in v):
                return sep.join(v)
            return _UNKNOWN
        if kind == "case":
            v = self.const_eval(e[3], bindings)
            if isinstance(v, str) and v.isascii():
                return v.upper() if e[2] else v.lower()
            return _UNKNOWN
        if kind == "trim":
            v = self.const_eval(e[2], bindings)
            return v.strip(" \t\n\r") if isinstance(v, str) else _UNKNOWN
        if kind == "replace":
            old, new, v = (self.const_eval(e[2], bindings),
                           self.const_eval(e[3], bindings),
                           self.const_eval(e[4], bindings))
            if isinstance(old, str) and old and isinstance(new, str) and isinstance(v, str):
                return v.replace(old, new)
            return _UNKNOWN
        if kind == "choice_value":
            return ("choice", e[2], e[3])
        if kind == "text_of":
            v = self.const_eval(e[2], bindings)
            if isinstance(v, bool):
                return "yes" if v else "no"
            if isinstance(v, int):
                return str(v)
            if isinstance(v, str):
                return v
            return _UNKNOWN
        return _UNKNOWN

    def call_sites(self):
        """Call sites with known literal values of immutable lets.

        Only `let` bindings with literal values are tracked; a
        `changeable` value is never assumed, so contracts depending on
        one keep their run-time check.
        """
        sites = []
        def walk_expr(e, bindings):
            if e[0] == "call":
                sites.append((e, dict(bindings)))
            for part in e[2:]:
                if isinstance(part, tuple):
                    walk_expr(part, bindings)
                elif isinstance(part, list):
                    for item in part:
                        if isinstance(item, tuple):
                            walk_expr(item, bindings)
        def walk_body(stmts, bindings):
            for s in stmts:
                for key in ("expr", "cond", "count", "start", "end"):
                    if s.get(key):
                        walk_expr(s[key], bindings)
                if s["kind"] == "let" and not s["mutable"]:
                    v = self.const_eval(s["expr"], bindings)
                    if v is not _UNKNOWN:
                        bindings[s["name"]] = v
                    else:
                        bindings.pop(s["name"], None)
                elif s["kind"] in ("let", "set"):
                    bindings.pop(s["name"], None)
                for key in ("then", "otherwise", "body"):
                    if s.get(key):
                        walk_body(s[key], bindings)
                if s["kind"] == "add":
                    bindings.pop(s["name"], None)
                if s["kind"] == "when":
                    for case in s["cases"]:
                        walk_body(case["body"], bindings)
        for fn in self.functions.values():
            walk_body(fn["body"], {})
        return sites

    def return_exprs(self, stmts):
        out = []
        for s in stmts:
            if s["kind"] == "give_back" and s["expr"] is not None:
                out.append(s["expr"])
            for key in ("then", "otherwise", "body"):
                if s.get(key):
                    out.extend(self.return_exprs(s[key]))
            if s["kind"] == "when":
                for case in s["cases"]:
                    out.extend(self.return_exprs(case["body"]))
        return out

    def contract_proven(self, fn, contract):
        expr = contract["expr"]
        # 1. Constant / tautology.
        if self.const_eval(expr, {}) is True:
            return True
        if expr[0] == "compare" and expr[3] == expr[4] and expr[2] in ("==", ">=", "<="):
            return True
        if contract["kind"] == "needs":
            # 2. Every call site passes literals that satisfy it.
            sites = [(s, b) for s, b in self.call_sites() if s[2] == fn["name"]]
            if sites:
                for site, known in sites:
                    bindings = {}
                    for arg, (pname, _) in zip(site[3], fn["params"]):
                        v = self.const_eval(arg, known)
                        if v is _UNKNOWN:
                            bindings = None; break
                        bindings[pname] = v
                    if bindings is None or self.const_eval(expr, bindings) is not True:
                        return False
                return True
            return False
        # promises: check every give-back.
        returns = self.return_exprs(fn["body"])
        if not returns:
            return False
        for ret in returns:
            v = self.const_eval(ret, {})
            if v is not _UNKNOWN:
                if self.const_eval(expr, {"result": v}) is True:
                    continue
                return False
            # result starts with "X" when the value built starts with X.
            if (expr[0] == "starts_with" and expr[2] == ("name", expr[2][1], "result")
                    and expr[3][0] == "text"):
                prefix = expr[3][2]
                head = ret
                while head[0] == "binary" and head[2] == "+":
                    head = head[3]
                if head[0] == "text" and head[2].startswith(prefix):
                    continue
                return False
            # result is at least 0 when the value is a length.
            if (expr[0] == "compare" and expr[2] in (">=", ">")
                    and expr[3][0] == "name" and expr[3][2] == "result"
                    and expr[4][0] == "number" and expr[4][2] == 0
                    and ret[0] in ("length", "how_many")):
                continue
            return False
        return True

    # ---- checking ----------------------------------------------------------
    # Symbol: dict(type, mutable, moved, slot, is_param)
    def known_list_len(self, e, env):
        if e[0] == "list_literal":
            return len(e[2])
        if e[0] in ("name", "lend") and env.get(e[2]):
            return env[e[2]].get("known_len")
        v = self.const_eval(e, {})
        return len(v) if isinstance(v, tuple) else None

    def known_text_len(self, e, env):
        if e[0] == "text":
            return len(e[2].encode("utf-8"))
        if e[0] in ("name", "lend") and env.get(e[2]):
            return env[e[2]].get("known_text_len")
        v = self.const_eval(e, {})
        return len(v.encode("utf-8")) if isinstance(v, str) else None

    def check_expr(self, e, env, fn, expect=None):
        kind, line = e[0], e[1]
        if kind == "number":
            return "number"
        if kind == "text":
            return "text"
        if kind == "truth":
            return "truth"
        if kind in ("name", "give", "lend"):
            name = e[2]
            sym = env.get(name)
            if sym is None:
                if name in FILLER:
                    raise HumbleError(line, f"{name!r} is a filler word in task "
                                            f"headers, so it cannot be a parameter "
                                            f"name. Rename it, like: to copy a source "
                                            f"to a target:")
                raise HumbleError(line, f"I do not know any value called {name!r} here. "
                                        f"Did you forget to write: let {name} be ... ?")
            if sym["moved"]:
                raise HumbleError(line, f"{name!r} was already given away, so it cannot be "
                                        f"used again. Lend it instead of giving it if you "
                                        f"still need it afterwards.")
            if kind == "give":
                sym["moved"] = True
            return sym["type"]
        if kind == "copy":
            return self.check_expr(e[2], env, fn, expect=expect)
        if kind == "negate":
            t = self.check_expr(e[2], env, fn)
            if t != "number":
                raise HumbleError(line, f"Only a number can be made negative, not {t}.")
            return "number"
        if kind == "length":
            t = self.check_expr(e[2], env, fn)
            if t != "text":
                raise HumbleError(line, f"'length of' works on text, not {t}.")
            return "number"
        if kind == "is_empty":
            t = self.check_expr(e[2], env, fn)
            if t != "text" and not is_list_type(t):
                raise HumbleError(line, f"'is empty' works on text or a list, not {t}.")
            return "truth"
        if kind == "starts_with":
            lt = self.check_expr(e[2], env, fn)
            rt = self.check_expr(e[3], env, fn)
            if lt != "text" or rt != "text":
                raise HumbleError(line, f"That check works on text, not {lt} and {rt}.")
            return "truth"
        if kind == "contains":
            lt = self.check_expr(e[2], env, fn)
            rt = self.check_expr(e[3], env, fn)
            if lt == "text":
                if rt != "text":
                    raise HumbleError(line, f"Text can only contain text, not {rt}.")
            elif is_list_type(lt):
                elem = elem_type(lt)
                if is_record_type(elem) or is_list_type(elem) \
                        or is_maybe_type(elem) or is_outcome_type(elem):
                    raise HumbleError(line, f"A {lt} cannot be searched with "
                                            f"'contains'. Walk it with 'for each' "
                                            f"and look at the pieces.")
                if not types_match(rt, elem):
                    raise HumbleError(line, f"That is a {lt}, so it cannot contain {rt}.")
            else:
                raise HumbleError(line, f"'contains' works on text or a list, not {lt}.")
            return "truth"
        if kind in ("and", "or"):
            lt = self.check_expr(e[2], env, fn)
            rt = self.check_expr(e[3], env, fn)
            if lt != "truth" or rt != "truth":
                raise HumbleError(line, f"'{kind}' joins two truths (yes/no answers), "
                                        f"not {lt} and {rt}.")
            return "truth"
        if kind == "not":
            t = self.check_expr(e[2], env, fn)
            if t != "truth":
                raise HumbleError(line, f"'not' works on a truth (yes/no answer), not {t}.")
            return "truth"
        if kind == "compare":
            lt = self.check_expr(e[3], env, fn)
            rt = self.check_expr(e[4], env, fn)
            if lt != rt:
                raise HumbleError(line, f"I cannot compare {lt} with {rt}. "
                                        f"They need to be the same kind of value.")
            if lt == "text" and e[2] not in ("==", "!="):
                raise HumbleError(line, "Text can be checked with 'is' or 'is not', "
                                        "but not ordered with more/less.")
            if lt == "nothing":
                raise HumbleError(line, "There is no value there to compare.")
            if is_list_type(lt) or is_maybe_type(lt) or is_outcome_type(lt) \
                    or is_record_type(lt):
                raise HumbleError(line, f"A {lt} cannot be compared with 'is'. "
                                        f"Look at its pieces instead"
                                        + (" with 'when'." if is_maybe_type(lt)
                                           or is_outcome_type(lt)
                                           else " with 'for each'." if is_list_type(lt)
                                           else ", like: the name of it."))
            return "truth"
        if kind == "binary":
            op = e[2]
            lt = self.check_expr(e[3], env, fn)
            rt = self.check_expr(e[4], env, fn)
            if op == "+":
                if lt == "number" and rt == "number":
                    return "number"
                if lt == "text" and rt == "text":
                    return "text"
                if is_list_type(lt) or is_list_type(rt):
                    raise HumbleError(line, "Lists do not join with '+'. "
                                            "Grow one with: add value to names")
                raise HumbleError(line, f"I cannot add {lt} and {rt}. Add two numbers, "
                                        f"or join two pieces of text.")
            if lt != "number" or rt != "number":
                raise HumbleError(line, f"'{op}' works on numbers, not {lt} and {rt}.")
            return "number"
        if kind == "call":
            callee = self.functions.get(e[2])
            if callee is None:
                raise HumbleError(line, f"I do not know any instructions called {e[2]!r}. "
                                        f"Start them with: to {e[2]} ...:")
            if e[2] == "main":
                raise HumbleError(line, "'main' is where the program starts; it cannot be called.")
            if len(e[3]) != len(callee["params"]):
                raise HumbleError(line, f"{e[2]!r} needs {len(callee['params'])} value(s) "
                                        f"but got {len(e[3])}.")
            for arg, (pname, _) in zip(e[3], callee["params"]):
                want = self.param_types[(e[2], pname)]
                if pname in callee.get("given_params", ()) \
                        and arg[0] in ("name", "lend"):
                    raise HumbleError(
                        line, f"{e[2]!r} keeps {pname}, so it must be given, "
                              f"not lent. Write 'give {arg[2]}', pass a fresh "
                              f"value, or pass 'a copy of {arg[2]}'.")
                if pname in callee.get("mutable_params", ()):
                    sym = env.get(arg[2]) if arg[0] == "name" else None
                    if sym is None or not sym["mutable"]:
                        raise HumbleError(
                            line, f"{e[2]!r} may change {pname}, so it needs "
                                  f"a changeable value it is allowed to "
                                  f"change. Declare the value with "
                                  f"'changeable ... be ...' and pass its "
                                  f"plain name.")
                at = self.check_expr(arg, env, fn, expect=want)
                if not types_match(at, want):
                    raise HumbleError(line, f"{e[2]!r} expects {pname} to be {want}, "
                                            f"but this value is {at}.")
            return callee["return_type"]
        if kind == "list_literal":
            if e[3]:
                return f"list of {e[3]}"
            elem = elem_type(expect or "")
            for item in e[2]:
                it = self.check_expr(item, env, fn, expect=elem)
                if elem is None:
                    elem = it
                elif not types_match(it, elem):
                    raise HumbleError(line, f"A list holds one kind of value. "
                                            f"This list started with {elem}, "
                                            f"but one item is {it}.")
            return f"list of {elem}"
        if kind == "arguments":
            return "list of text"
        if kind == "text_of":
            t = self.check_expr(e[2], env, fn)
            if t not in ("number", "truth", "text"):
                raise HumbleError(line, f"'text of' works on a number, a "
                                        f"truth or text, not {t}.")
            return "text"
        if kind == "how_many":
            t = self.check_expr(e[2], env, fn)
            if not is_list_type(t) and t != "text":
                raise HumbleError(line, f"'how many in' works on a list, not {t}.")
            return "number"
        if kind == "first_last":
            t = self.check_expr(e[3], env, fn)
            if not is_list_type(t):
                raise HumbleError(line, f"'the {e[2]} of' works on a list, not {t}.")
            if self.known_list_len(e[3], env) == 0:
                raise HumbleError(line, f"That list is empty, so it has no {e[2]} item.")
            return elem_type(t)
        if kind == "item":
            it = self.check_expr(e[2], env, fn)
            if it != "number":
                raise HumbleError(line, f"Items are counted with a number, not {it}. "
                                        f"Counting starts at 1: item 1 is the first.")
            t = self.check_expr(e[3], env, fn)
            if not is_list_type(t):
                raise HumbleError(line, f"'item ... in' works on a list, not {t}.")
            idx = self.const_eval(e[2], {})
            known = self.known_list_len(e[3], env)
            if isinstance(idx, int) and known is not None and not 1 <= idx <= known:
                raise HumbleError(line, f"There is no item {idx} in that list: it has "
                                        f"{known} item(s), counting from 1.")
            if isinstance(idx, int) and idx < 1:
                raise HumbleError(line, f"Items count from 1, so there is no item {idx}.")
            return elem_type(t)
        if kind == "letter":
            if e[2] is not None:
                it = self.check_expr(e[2], env, fn)
                if it != "number":
                    raise HumbleError(line, f"Letters are counted with a number, not {it}. "
                                            f"Counting starts at 1.")
            t = self.check_expr(e[3], env, fn)
            if t != "text":
                raise HumbleError(line, f"'letter ... of' works on text, not {t}.")
            known = self.known_text_len(e[3], env)
            if known == 0:
                raise HumbleError(line, "That text is empty, so it has no letters.")
            if e[2] is not None:
                idx = self.const_eval(e[2], {})
                if isinstance(idx, int) and idx < 1:
                    raise HumbleError(line, f"Letters count from 1, so there is no letter {idx}.")
                if isinstance(idx, int) and known is not None and idx > known:
                    raise HumbleError(line, f"There is no letter {idx} in that text: "
                                            f"it has {known} letter(s), counting from 1.")
            return "text"
        if kind == "slice":
            for part in (e[2], e[3]):
                if self.check_expr(part, env, fn) != "number":
                    raise HumbleError(line, "Letters are counted with numbers, "
                                            "like: letters 2 to 4 of word")
            if self.check_expr(e[4], env, fn) != "text":
                raise HumbleError(line, "'letters ... of' works on text.")
            a, b = self.const_eval(e[2], {}), self.const_eval(e[3], {})
            known = self.known_text_len(e[4], env)
            if isinstance(a, int) and a < 1:
                raise HumbleError(line, "Letters count from 1.")
            if isinstance(b, int) and known is not None and b > known:
                raise HumbleError(line, f"That text has {known} letter(s), so "
                                        f"letters up to {b} do not exist.")
            if isinstance(a, int) and isinstance(b, int) and a > b + 1:
                raise HumbleError(line, f"Letters {a} to {b} go backwards. "
                                        f"Start at or before the end.")
            return "text"
        if kind == "split":
            if self.check_expr(e[2], env, fn) != "text" or \
                    self.check_expr(e[3], env, fn) != "text":
                raise HumbleError(line, 'Split works on text, like: split word by ","')
            sep = self.const_eval(e[3], {})
            if sep == "":
                raise HumbleError(line, "Splitting by empty text makes no sense. "
                                        "Give the piece to split on, like a comma.")
            return "list of text"
        if kind == "join":
            t = self.check_expr(e[2], env, fn)
            if t != "list of text":
                raise HumbleError(line, f"Join works on a list of text, not {t}.")
            if self.check_expr(e[3], env, fn) != "text":
                raise HumbleError(line, 'Join needs text between the pieces, like: '
                                        'join names with ", "')
            return "text"
        if kind in ("case", "trim"):
            if self.check_expr(e[-1], env, fn) != "text":
                raise HumbleError(line, "That works on text.")
            return "text"
        if kind == "replace":
            for part in e[2:5]:
                if self.check_expr(part, env, fn) != "text":
                    raise HumbleError(line, 'Replace works on text, like: '
                                            'replace "old" with "new" in word')
            if self.const_eval(e[2], {}) == "":
                raise HumbleError(line, "Replacing empty text makes no sense.")
            return "text"
        if kind == "some":
            inner = inner_type(expect or "")
            it = self.check_expr(e[2], env, fn, expect=inner)
            return f"maybe {it}"
        if kind == "nothing_value":
            return expect if is_maybe_type(expect or "") else "nothing-value"
        if kind == "worked":
            inner = inner_type(expect or "")
            it = self.check_expr(e[2], env, fn, expect=inner)
            return f"outcome {it}"
        if kind == "failed":
            if self.check_expr(e[2], env, fn) != "text":
                raise HumbleError(line, 'A failure needs a reason in text, like: '
                                        'failed "the file was not there"')
            return expect if is_outcome_type(expect or "") else "outcome-value"
        if kind == "choice_value":
            return f"choice {e[2]}"
        if kind == "record_make":
            record = e[2]
            fields = self.records[record]
            kinds = dict(fields)
            given = [f for f, _ in e[3]]
            for field in given:
                if given.count(field) > 1:
                    raise HumbleError(line, f"The field {field!r} of {record} "
                                            f"is given twice. Give it once.")
                if field not in kinds:
                    raise HumbleError(line, f"{record} has no field called "
                                            f"{field!r}. Its fields are: "
                                            f"{', '.join(kinds)}.")
            missing = [f for f, _ in fields if f not in given]
            if missing:
                raise HumbleError(line, f"A {record} needs every field, but "
                                        f"{', '.join(repr(m) for m in missing)} "
                                        f"{'is' if len(missing) == 1 else 'are'} "
                                        f"missing. Write: a {record} with "
                                        + " and ".join(f"{f} ..." for f, _ in fields))
            for field, value in e[3]:
                vt = self.check_expr(value, env, fn, expect=kinds[field])
                if not types_match(vt, kinds[field]):
                    raise HumbleError(line, f"The field {field!r} of {record} "
                                            f"holds {kinds[field]}, but this "
                                            f"value is {vt}.")
            return f"record {record}"
        if kind == "field":
            ot = self.check_expr(e[3], env, fn)
            if not is_record_type(ot):
                raise HumbleError(line, f"Only a record has fields, but that "
                                        f"value is {ot}, so it has no field "
                                        f"called {e[2]!r}.")
            record = ot[len("record "):]
            kinds = dict(self.records[record])
            if e[2] not in kinds:
                raise HumbleError(line, f"{record} has no field called {e[2]!r}. "
                                        f"Its fields are: {', '.join(kinds)}.")
            return kinds[e[2]]
        if kind == "read_file":
            if self.check_expr(e[2], env, fn) != "text":
                raise HumbleError(line, 'Read a file by its name in text, like: '
                                        'read the file "notes.txt"')
            return "outcome text"
        if kind == "write_file":
            if self.check_expr(e[2], env, fn) != "text":
                raise HumbleError(line, "Only text can be written to a file for now.")
            if self.check_expr(e[3], env, fn) != "text":
                raise HumbleError(line, 'Write to a file by its name in text, like: '
                                        'write contents to the file "notes.txt"')
            return "outcome truth"
        if kind == "is_some":
            t = self.check_expr(e[2], env, fn)
            if not is_maybe_type(t):
                raise HumbleError(line, f"'is some' works on a maybe value, not {t}.")
            return "truth"
        if kind == "is_worked":
            t = self.check_expr(e[2], env, fn)
            if not is_outcome_type(t):
                raise HumbleError(line, f"'worked' / 'failed' works on an outcome, not {t}.")
            return "truth"
        raise HumbleError(line, "I do not understand this value.")

    def pure_type(self, e, env):
        """Type of an already-checked expression, no side effects."""
        kind = e[0]
        if kind == "number": return "number"
        if kind == "text": return "text"
        if kind == "truth": return "truth"
        if kind in ("name", "give", "lend"): return env[e[2]]["type"]
        if kind == "copy": return self.pure_type(e[2], env)
        if kind in ("negate", "length", "how_many"): return "number"
        if kind in ("is_empty", "starts_with", "contains", "and", "or",
                    "not", "compare", "is_some", "is_worked"): return "truth"
        if kind == "list_literal":
            if kind and e[3]:
                return f"list of {e[3]}"
            return f"list of {self.pure_type(e[2][0], env)}" if e[2] else "list of text"
        if kind == "first_last":
            return elem_type(self.pure_type(e[3], env))
        if kind == "item":
            return elem_type(self.pure_type(e[3], env))
        if kind in ("letter", "slice", "join", "case", "trim", "replace",
                    "text_of"):
            return "text"
        if kind == "arguments":
            return "list of text"
        if kind == "split":
            return "list of text"
        if kind == "some":
            return f"maybe {self.pure_type(e[2], env)}"
        if kind == "worked":
            return f"outcome {self.pure_type(e[2], env)}"
        if kind == "nothing_value":
            return "nothing-value"
        if kind == "failed":
            return "outcome-value"
        if kind == "choice_value":
            return f"choice {e[2]}"
        if kind == "record_make":
            return f"record {e[2]}"
        if kind == "field":
            ot = self.pure_type(e[3], env)
            return dict(self.records[ot[len("record "):]])[e[2]]
        if kind == "read_file":
            return "outcome text"
        if kind == "write_file":
            return "outcome truth"
        if kind == "binary":
            if e[2] == "+":
                return self.pure_type(e[3], env)
            return "number"
        if kind == "call":
            return self.functions[e[2]]["return_type"]
        return "number"

    # ---- code generation ---------------------------------------------------
    def slot_offset(self, slot):
        return -(slot + 1) * 8

    def gen_expr(self, e, env, fn):
        kind = e[0]
        if kind == "number":
            self.emit(f"    movq ${e[2]}, %rax")
        elif kind == "text":
            self.emit(f"    leaq {self.literal_label(e[2])}(%rip), %rax")
        elif kind == "truth":
            self.emit(f"    movq ${1 if e[2] else 0}, %rax")
        elif kind in ("name", "give", "lend"):
            off = self.slot_offset(env[e[2]]["slot"])
            note = {"give": "  # given away (moved)", "lend": "  # lent (borrowed)",
                    "name": ""}[kind]
            self.emit(f"    movq {off}(%rbp), %rax{note}")
        elif kind == "copy":
            t = self.pure_type(e[2], env)
            self.gen_expr(e[2], env, fn)
            if t == "text" or self._heap_type(t):
                self.emit("    movq %rax, %rdi")
                self.emit(f"    call {self.copy_helper(t)}  # a copy of it (deep)")
        elif kind == "negate":
            self.gen_expr(e[2], env, fn)
            self.emit(f"    movabsq ${INT_MIN}, %rcx")
            self.emit("    cmpq %rcx, %rax")
            self.emit("    je humble_fail_overflow")
            self.emit("    negq %rax")
        elif kind == "length":
            self.gen_expr(e[2], env, fn)
            self.emit("    movq (%rax), %rax  # text length lives in its first 8 bytes")
        elif kind == "is_empty":
            self.gen_expr(e[2], env, fn)
            self.emit("    cmpq $0, (%rax)")
            self.emit("    sete %al" if not e[3] else "    setne %al")
            self.emit("    movzbq %al, %rax")
        elif kind in ("starts_with", "contains"):
            self.gen_expr(e[2], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            if kind == "starts_with":
                helper = "humble_starts_with"
            elif is_list_type(self.pure_type(e[2], env)):
                elem = elem_type(self.pure_type(e[2], env))
                helper = ("humble_list_contains_text" if elem == "text"
                          else "humble_list_contains_value")
            else:
                helper = "humble_contains"
            self.emit(f"    call {helper}")
        elif kind in ("and", "or"):
            done = self.new_label("logic_done")
            self.gen_expr(e[2], env, fn)
            self.emit("    testq %rax, %rax")
            if kind == "and":
                self.emit(f"    je {done}  # short circuit: already no")
            else:
                self.emit(f"    jne {done}  # short circuit: already yes")
            self.gen_expr(e[3], env, fn)
            self.emit(f"{done}:")
        elif kind == "not":
            self.gen_expr(e[2], env, fn)
            self.emit("    xorq $1, %rax")
        elif kind == "compare":
            op = e[2]
            if self.pure_type(e[3], env) == "text":
                self.gen_expr(e[3], env, fn)
                self.emit("    pushq %rax")
                self.gen_expr(e[4], env, fn)
                self.emit("    movq %rax, %rsi")
                self.emit("    popq %rdi")
                self.emit("    call humble_text_equal")
                if op == "!=":
                    self.emit("    xorq $1, %rax")
            else:
                self.gen_expr(e[3], env, fn)
                self.emit("    pushq %rax")
                self.gen_expr(e[4], env, fn)
                self.emit("    movq %rax, %rcx")
                self.emit("    popq %rax")
                self.emit("    cmpq %rcx, %rax")
                cc = {"==": "sete", "!=": "setne", ">": "setg",
                      "<": "setl", ">=": "setge", "<=": "setle"}[op]
                self.emit(f"    {cc} %al")
                self.emit("    movzbq %al, %rax")
        elif kind == "binary":
            op = e[2]
            if op == "+" and self.pure_type(e[3], env) == "text":
                self.gen_expr(e[3], env, fn)
                self.emit("    pushq %rax")
                self.gen_expr(e[4], env, fn)
                self.emit("    movq %rax, %rsi")
                self.emit("    popq %rdi")
                self.emit("    call humble_concat  # join two pieces of text")
                return
            self.gen_expr(e[3], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[4], env, fn)
            self.emit("    movq %rax, %rcx")
            self.emit("    popq %rax")
            if op == "+":
                self.emit("    addq %rcx, %rax")
                self.emit("    jo humble_fail_overflow  # checked: no silent wraparound")
            elif op == "-":
                self.emit("    subq %rcx, %rax")
                self.emit("    jo humble_fail_overflow  # checked: no silent wraparound")
            elif op == "*":
                self.emit("    imulq %rcx, %rax")
                self.emit("    jo humble_fail_overflow  # checked: no silent wraparound")
            elif op in ("/", "%"):
                self.emit("    testq %rcx, %rcx")
                self.emit("    je humble_fail_divide_by_zero  # checked before dividing")
                self.emit(f"    movabsq ${INT_MIN}, %rdx")
                self.emit("    cmpq %rdx, %rax")
                ok = self.new_label("div_ok")
                self.emit(f"    jne {ok}")
                self.emit("    cmpq $-1, %rcx")
                self.emit("    je humble_fail_overflow")
                self.emit(f"{ok}:")
                self.emit("    cqto")
                self.emit("    idivq %rcx")
                if op == "%":
                    self.emit("    movq %rdx, %rax  # remainder")
        elif kind == "list_literal":
            self.emit("    call humble_list_new  # a new empty list")
            self.emit("    pushq %rax")
            for item in e[2]:
                self.gen_expr(item, env, fn)
                self.emit("    movq %rax, %rsi")
                self.emit("    movq (%rsp), %rdi")
                self.emit("    call humble_list_add")
            self.emit("    popq %rax  # the finished list")
        elif kind == "arguments":
            self.emit("    call humble_arguments  # words given to the program")
        elif kind == "text_of":
            inner = self.pure_type(e[2], env)
            self.gen_expr(e[2], env, fn)
            if inner == "number":
                self.emit("    movq %rax, %rdi")
                self.emit("    call humble_number_text  # the number, as text")
            elif inner == "truth":
                no_label = self.new_label("text_no")
                done_label = self.new_label("text_done")
                self.emit("    testq %rax, %rax")
                self.emit(f"    je {no_label}")
                self.emit(f"    leaq {self.literal_label('yes')}(%rip), %rax")
                self.emit(f"    jmp {done_label}")
                self.emit(f"{no_label}:")
                self.emit(f"    leaq {self.literal_label('no')}(%rip), %rax")
                self.emit(f"{done_label}:")
            # text of text is itself
        elif kind == "how_many":
            self.gen_expr(e[2], env, fn)
            self.emit("    movq (%rax), %rax  # how many: the count lives first")
        elif kind == "first_last":
            self.gen_expr(e[3], env, fn)
            if e[2] == "first":
                self.emit("    movq $1, %rsi")
            else:
                self.emit("    movq (%rax), %rsi  # last item is number: how many")
            self.emit("    movq %rax, %rdi")
            self.emit("    call humble_list_get  # bounds-checked, counting from 1")
        elif kind == "item":
            self.gen_expr(e[3], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[2], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_list_get  # bounds-checked, counting from 1")
        elif kind == "letter":
            self.gen_expr(e[3], env, fn)
            self.emit("    pushq %rax")
            if e[2] is None:
                self.emit("    movq (%rsp), %rax")
                self.emit("    movq (%rax), %rax  # last letter is number: length")
            else:
                self.gen_expr(e[2], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_letter  # bounds-checked, counting from 1")
        elif kind == "slice":
            self.gen_expr(e[4], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[2], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rdx")
            self.emit("    popq %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_slice  # letters from..to, bounds-checked")
        elif kind == "split":
            self.gen_expr(e[2], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_split")
        elif kind == "join":
            self.gen_expr(e[2], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_join")
        elif kind == "case":
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rdi")
            self.emit(f"    movq ${1 if e[2] else 0}, %rsi")
            self.emit("    call humble_case")
        elif kind == "trim":
            self.gen_expr(e[2], env, fn)
            self.emit("    movq %rax, %rdi")
            self.emit("    call humble_trim")
        elif kind == "replace":
            self.gen_expr(e[4], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[2], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rdx")
            self.emit("    popq %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_replace")
        elif kind in ("some", "worked"):
            self.gen_expr(e[2], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    movq $1, %rdi  # tag: there is a value")
            self.emit("    call humble_box")
        elif kind == "nothing_value":
            self.emit("    movq $0, %rsi")
            self.emit("    movq $0, %rdi  # tag: nothing")
            self.emit("    call humble_box")
        elif kind == "failed":
            self.gen_expr(e[2], env, fn)
            self.emit("    movq %rax, %rsi  # the reason, in text")
            self.emit("    movq $0, %rdi  # tag: it failed")
            self.emit("    call humble_box")
        elif kind == "choice_value":
            tag = self.choices[e[2]].index(e[3])
            self.emit(f"    movq ${tag}, %rax  # {e[2]}.{e[3]}")
        elif kind == "record_make":
            fields = self.records[e[2]]
            offsets = {f: i * 8 for i, (f, _) in enumerate(fields)}
            self.emit(f"    movq ${len(fields)}, %rdi")
            self.emit(f"    call humble_record_new  # a new {e[2]} record")
            self.emit("    pushq %rax")
            for field, value in e[3]:
                self.gen_expr(value, env, fn)
                self.emit("    movq (%rsp), %rcx")
                self.emit(f"    movq %rax, {offsets[field]}(%rcx)"
                          f"  # field {field}")
            self.emit("    popq %rax  # the finished record")
        elif kind == "field":
            ot = self.pure_type(e[3], env)
            record = ot[len("record "):]
            offset = [f for f, _ in self.records[record]].index(e[2]) * 8
            self.gen_expr(e[3], env, fn)
            self.emit(f"    movq {offset}(%rax), %rax  # field {e[2]} of {record}")
        elif kind == "read_file":
            self.gen_expr(e[2], env, fn)
            self.emit("    movq %rax, %rdi")
            self.emit("    call humble_read_file  # outcome: text or problem")
        elif kind == "write_file":
            self.gen_expr(e[2], env, fn)
            self.emit("    pushq %rax")
            self.gen_expr(e[3], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_write_file  # outcome: yes or problem")
        elif kind in ("is_some", "is_worked"):
            self.gen_expr(e[2], env, fn)
            self.emit("    movq (%rax), %rax  # the tag")
            if not e[3]:
                self.emit("    xorq $1, %rax")
        elif kind == "call":
            for arg in e[3]:
                self.gen_expr(arg, env, fn)
                self.emit("    pushq %rax  # argument")
            for reg in reversed(PARAM_REGS[:len(e[3])]):
                self.emit(f"    popq {reg}")
            self.emit(f"    call humble_{e[2]}")
        else:  # pragma: no cover
            raise AssertionError(kind)

    def allocate_slots(self, fn):
        """Assign a stack slot to result, parameters and every local."""
        counter = [0]
        def next_slot():
            slot = counter[0]; counter[0] += 1; return slot
        fn["result_slot"] = next_slot()
        fn["param_slots"] = {p: next_slot() for p, _ in fn["params"]}
        def walk(stmts):
            for s in stmts:
                if s["kind"] == "let":
                    s["slot"] = next_slot()
                elif s["kind"] in ("repeat_times", "repeat_with"):
                    s["slot"] = next_slot()        # counter / loop value
                    s["limit_slot"] = next_slot()
                elif s["kind"] == "for_each":
                    s["slot"] = next_slot()        # index (counts from 0 inside)
                    s["limit_slot"] = next_slot()  # the list itself
                    s["name_slot"] = next_slot()   # the current item
                elif s["kind"] == "when":
                    s["slot"] = next_slot()        # the value being looked at
                    for case in s["cases"]:
                        case["slot"] = next_slot()
                for key in ("then", "otherwise", "body"):
                    if s.get(key):
                        walk(s[key])
                if s["kind"] == "when":
                    for case in s["cases"]:
                        walk(case["body"])
        walk(fn["body"])
        fn["frame_slots"] = counter[0]

    # ---- v0.4 phase 1: freeing provably single-owner values ---------------
    # A local bound to a fresh allocation (joined text, list literal,
    # record, box, split, ...) that never escapes -- never passed to a
    # task, stored, aliased or given back, anywhere in the task -- has
    # exactly one owner, so it can be freed at scope end with no change
    # in meaning and no new errors. Freeing is shallow in phase 1: a
    # list frees its item storage and header, a record/box/text frees
    # itself; nested values may still be shared, so they are not freed
    # yet. Text literals are immortal and never freed. Stage 0 only;
    # stage 1 emission parity is phase 3.
    def escape_names(self, fn):
        escaped = set()

        def walk_expr(e, stored=False):
            if not isinstance(e, tuple) or not e:
                return
            kind = e[0]
            if kind in ("name", "lend", "give"):
                if stored:
                    escaped.add(e[2])
                return
            if kind == "copy":
                walk_expr(e[2])
                return
            if kind == "call":
                for arg in e[3]:
                    walk_expr(arg, stored=True)
                return
            if kind == "record_make":
                for _field, value in e[3]:
                    walk_expr(value, stored=True)
                return
            if kind == "list_literal":
                for item in e[2]:
                    walk_expr(item, stored=True)
                return
            if kind in ("some", "worked", "failed"):
                walk_expr(e[2], stored=True)
                return
            for part in e[2:]:
                if isinstance(part, tuple):
                    walk_expr(part)
                elif isinstance(part, list):
                    for item in part:
                        if isinstance(item, tuple):
                            walk_expr(item)

        def walk_body(stmts):
            for s in stmts:
                kind = s["kind"]
                if kind in ("add_to", "set_to"):
                    walk_expr(s["target"])
                    walk_expr(s["expr"], stored=True)
                elif kind in ("let", "set", "add", "set_field", "give_back"):
                    if s.get("expr") is not None:
                        walk_expr(s["expr"], stored=True)
                elif kind in ("say", "do_call"):
                    walk_expr(s["expr"])
                elif kind == "if":
                    walk_expr(s["cond"])
                    walk_body(s["then"]); walk_body(s["otherwise"])
                elif kind == "repeat_while":
                    walk_expr(s["cond"]); walk_body(s["body"])
                elif kind == "repeat_times":
                    walk_expr(s["count"]); walk_body(s["body"])
                elif kind == "repeat_with":
                    walk_expr(s["start"]); walk_expr(s["end"])
                    walk_body(s["body"])
                elif kind == "for_each":
                    walk_expr(s["expr"]); walk_body(s["body"])
                elif kind == "when":
                    walk_expr(s["expr"])
                    for case in s["cases"]:
                        walk_body(case["body"])

        for contract in fn["contracts"]:
            walk_expr(contract["expr"])
        walk_body(fn["body"])
        return escaped

    def is_fresh_expr(self, e, t, env):
        """True if e allocates a new heap/text value owned by its user."""
        kind = e[0]
        if kind == "binary":
            return e[2] == "+" and t == "text"
        if kind in ("letter", "slice", "join", "case", "trim", "replace"):
            return True
        if kind == "text_of":
            return self.pure_type(e[2], env) == "number"
        if kind == "copy":
            return t == "text" or self._heap_type(t)
        return kind in ("list_literal", "arguments", "split",
                        "record_make", "some", "worked", "failed",
                        "nothing_value", "read_file", "write_file")

    def emit_free(self, entry, why):
        helper = ("humble_free_list" if is_list_type(entry["type"])
                  else "humble_free_value")
        self.emit(f"    movq {self.slot_offset(entry['slot'])}(%rbp), %rdi")
        self.emit(f"    call {helper}  # free {entry['name']} ({why}; "
                  f"{entry['name']} owned it)")

    def free_owned_from(self, mark, why):
        """Free live owned locals from stack position mark, newest first."""
        entries = self.owned_live[mark:]
        del self.owned_live[mark:]
        for entry in reversed(entries):
            self.emit_free(entry, why)

    def process_body(self, stmts, env, fn):
        for s in stmts:
            self.process_stmt(s, env, fn)

    def process_scoped_body(self, stmts, env, fn):
        mark = len(self.owned_live)
        self.process_body(stmts, env, fn)
        self.free_owned_from(mark, "end of its block")

    def process_block(self, stmts, env, fn):
        inner = dict(env)
        # Copy symbol dicts so moves inside a block stay conservative
        # (visible afterwards) while new names stay inside the block.
        inner = {k: v for k, v in env.items()}
        before = set(env)
        self.process_scoped_body(stmts, inner, fn)
        for name in before:
            env[name]["moved"] = inner[name]["moved"]

    def process_stmt(self, s, env, fn):
        kind, line = s["kind"], s["line"]
        if kind == "let":
            if s["name"] in env:
                raise HumbleError(line, f"{s['name']!r} already has a value here. "
                                        f"Pick a new name, or use 'set' if it is changeable.")
            t = self.check_expr(s["expr"], env, fn, expect=s.get("note"))
            if t == "nothing":
                raise HumbleError(line, "That task gives back nothing, so there is "
                                        "no value to name.")
            if s.get("note"):
                if not types_match(t, s["note"]):
                    raise HumbleError(line, f"You said {s['name']!r} would be "
                                            f"{s['note']}, but this value is {t}.")
                t = s["note"]
            elif t in ("nothing-value", "outcome-value"):
                what = "maybe text" if t == "nothing-value" else "outcome text"
                raise HumbleError(line, f"I cannot tell what kind of value that "
                                        f"would hold. Say it, like: let {s['name']} "
                                        f"as {what} be ...")
            self.comment(f"let {s['name']} be ...")
            owned = (self.is_fresh_expr(s["expr"], t, env)
                     and s["name"] not in self.escaped_names
                     and (t == "text" or self._heap_type(t)))
            self.gen_expr(s["expr"], env, fn)
            self.emit(f"    movq %rax, {self.slot_offset(s['slot'])}(%rbp)")
            env[s["name"]] = {"type": t, "mutable": s["mutable"], "moved": False,
                              "slot": s["slot"], "is_param": False,
                              "owned": owned,
                              "known_len": self.known_list_len(s["expr"], env),
                              "known_text_len": self.known_text_len(s["expr"], env)}
            if owned:
                self.owned_live.append(
                    {"name": s["name"], "slot": s["slot"], "type": t})
        elif kind == "set":
            sym = env.get(s["name"])
            if sym is None:
                raise HumbleError(line, f"I do not know any value called {s['name']!r} here.")
            if not sym["mutable"]:
                if sym["is_param"]:
                    raise HumbleError(line, f"{s['name']!r} is a parameter, so it "
                                            f"cannot be set. If this task should "
                                            f"change it, declare it changeable in "
                                            f"the task header, like: to change a "
                                            f"changeable {s['name']} as "
                                            f"{header_kind(sym['type'])}:")
                raise HumbleError(line, f"{s['name']!r} is not changeable, so it "
                                        f"cannot be set. Declare it with "
                                        f"'changeable {s['name']} be ...' "
                                        f"if it needs to change.")
            t = self.check_expr(s["expr"], env, fn, expect=sym["type"])
            if not types_match(t, sym["type"]):
                raise HumbleError(line, f"{s['name']!r} holds {sym['type']}, "
                                        f"so it cannot be set to {t}.")
            self.comment(f"set {s['name']} to ...")
            fresh = self.is_fresh_expr(s["expr"], sym["type"], env)
            self.gen_expr(s["expr"], env, fn)
            if sym.get("owned"):
                # The shelf is emptied before the new value goes on it;
                # the new value is already built, so reading the old
                # one while building it (set x to x + "!") is safe.
                self.emit("    pushq %rax  # the new value")
                self.emit_free({"name": s["name"], "slot": sym["slot"],
                                "type": sym["type"]},
                               "set to a fresh value")
                self.emit("    popq %rax")
            self.emit(f"    movq %rax, {self.slot_offset(sym['slot'])}(%rbp)")
            # Ownership only continues through a set if the name was
            # already owned: a set inside a branch may not run, so a
            # name that held a literal/alias before it cannot be
            # treated as owned afterwards (the branch might not have
            # replaced the literal). That case leaks, safely.
            sym["owned"] = bool(sym.get("owned") and fresh)
            if not sym["owned"]:
                self.owned_live = [e for e in self.owned_live
                                   if e["slot"] != sym["slot"]]
            sym["moved"] = False  # setting a fresh value revives it
            sym["known_len"] = self.known_list_len(s["expr"], env)
            sym["known_text_len"] = self.known_text_len(s["expr"], env)
        elif kind == "set_field":
            sym = env.get(s["name"])
            if sym is None:
                raise HumbleError(line, f"I do not know any value called "
                                        f"{s['name']!r} here.")
            if sym["moved"]:
                raise HumbleError(line, f"{s['name']!r} was already given away, "
                                        f"so its fields cannot be changed.")
            if not is_record_type(sym["type"]):
                raise HumbleError(line, f"Only a record has fields, but "
                                        f"{s['name']!r} is {sym['type']}.")
            record = sym["type"][len("record "):]
            kinds = dict(self.records[record])
            if s["field"] not in kinds:
                raise HumbleError(line, f"{record} has no field called "
                                        f"{s['field']!r}. Its fields are: "
                                        f"{', '.join(kinds)}.")
            if not sym["mutable"]:
                if sym["is_param"]:
                    raise HumbleError(line, f"{s['name']!r} is a parameter, so its "
                                            f"field {s['field']!r} cannot be set. "
                                            f"If this task should change it, "
                                            f"declare it changeable in the task "
                                            f"header, like: to change a "
                                            f"changeable {s['name']} as {record}:")
                raise HumbleError(line, f"{s['name']!r} is not changeable, so its "
                                        f"field {s['field']!r} cannot be set. "
                                        f"Declare it with 'changeable {s['name']} "
                                        f"be {'an' if record[0].lower() in 'aeiou' else 'a'} "
                                        f"{record} with ...' if its fields "
                                        f"need to change.")
            t = self.check_expr(s["expr"], env, fn, expect=kinds[s["field"]])
            if not types_match(t, kinds[s["field"]]):
                raise HumbleError(line, f"The field {s['field']!r} of {record} "
                                        f"holds {kinds[s['field']]}, but this "
                                        f"value is {t}.")
            offset = [f for f, _ in self.records[record]].index(s["field"]) * 8
            self.comment(f"set {s['name']}'s {s['field']} to ...")
            self.gen_expr(s["expr"], env, fn)
            self.emit(f"    movq {self.slot_offset(sym['slot'])}(%rbp), %rcx")
            self.emit(f"    movq %rax, {offset}(%rcx)  # field {s['field']}")
        elif kind == "set_to":
            target = s["target"]  # field node
            owner_t = self.check_expr(target[3], env, fn)
            if not is_record_type(owner_t):
                raise HumbleError(line, f"Only a record has fields, but "
                                        f"that value is {owner_t}.")
            record = owner_t[len("record "):]
            kinds = dict(self.records[record])
            if target[2] not in kinds:
                raise HumbleError(line, f"{record} has no field called "
                                        f"{target[2]!r}. Its fields are: "
                                        f"{', '.join(kinds)}.")
            root = target[3]
            while root[0] in ("field", "item", "first_last"):
                root = root[3]
            if root[0] in ("name", "lend", "give"):
                sym = env.get(root[2])
                if sym is not None:
                    if sym["moved"]:
                        raise HumbleError(line, f"{root[2]!r} was already given "
                                                f"away, so it cannot be used again.")
                    if not sym["mutable"]:
                        raise HumbleError(line, f"{root[2]!r} is not changeable, so "
                                                f"its fields cannot be set through it. "
                                                f"Declare it changeable if its fields "
                                                f"need to change.")
            t = self.check_expr(s["expr"], env, fn, expect=kinds[target[2]])
            if not types_match(t, kinds[target[2]]):
                raise HumbleError(line, f"The field {target[2]!r} of {record} "
                                        f"holds {kinds[target[2]]}, but this "
                                        f"value is {t}.")
            offset = [f for f, _ in self.records[record]].index(target[2]) * 8
            self.comment(f"set the {target[2]} through its owner")
            self.gen_expr(target[3], env, fn)
            self.emit("    pushq %rax  # the record, through its owner")
            self.gen_expr(s["expr"], env, fn)
            self.emit("    popq %rcx")
            self.emit(f"    movq %rax, {offset}(%rcx)  # field {target[2]}")
        elif kind == "say":
            t = self.check_expr(s["expr"], env, fn)
            if t == "nothing":
                raise HumbleError(line, "That task gives back nothing, so there is "
                                        "nothing to say.")
            if is_list_type(t):
                raise HumbleError(line, f"A whole {t} cannot be said at once. "
                                        f"Say its pieces: for each item in ...: say item")
            if is_record_type(t):
                record = t[len("record "):]
                first = self.records[record][0][0]
                raise HumbleError(line, f"A whole {t} cannot be said at once. "
                                        f"Say its fields, like: say the {first} "
                                        f"of it.")
            if is_maybe_type(t) or is_outcome_type(t):
                article = "An" if t[0] in "aeiou" else "A"
                raise HumbleError(line, f"{article} {t} might not hold a value. "
                                        f"Look inside first with 'when', then say "
                                        f"what you find.")
            self.comment("say ...")
            self.gen_expr(s["expr"], env, fn)
            if t.startswith("choice "):
                choice = t[len("choice "):]
                done_label = self.new_label("said_choice")
                for tag, case in enumerate(self.choices[choice]):
                    next_label = self.new_label("next_case")
                    self.emit(f"    cmpq ${tag}, %rax")
                    self.emit(f"    jne {next_label}")
                    self.emit(f"    leaq {self.literal_label(case)}(%rip), %rdi")
                    self.emit("    call humble_say_text")
                    self.emit(f"    jmp {done_label}")
                    self.emit(f"{next_label}:")
                self.emit(f"{done_label}:")
            else:
                helper = {"number": "humble_say_number", "text": "humble_say_text",
                          "truth": "humble_say_truth"}[t]
                temporary = t == "text" and self.is_fresh_expr(
                    s["expr"], t, env)
                if temporary:
                    self.emit("    pushq %rax  # joined text, said once")
                self.emit("    movq %rax, %rdi")
                self.emit(f"    call {helper}")
                if temporary:
                    self.emit("    popq %rdi")
                    self.emit("    call humble_free_value"
                              "  # free the joined text (said once)")
        elif kind == "do_call":
            if s["expr"][0] in ("read_file", "write_file"):
                raise HumbleError(line, "Reading and writing files can fail, so the "
                                        "outcome must be looked at. Name it and use "
                                        "'when', like: let result be read the file "
                                        "\"notes.txt\" then check worked/failed.")
            self.check_expr(s["expr"], env, fn)
            self.gen_expr(s["expr"], env, fn)
        elif kind == "give_back":
            if fn["name"] == "main":
                if s["expr"] is None:
                    self.emit("    movq $0, %rax")
                else:
                    t = self.check_expr(s["expr"], env, fn)
                    if t != "number":
                        raise HumbleError(line, "main can only give back a number "
                                                "(the exit code), or nothing.")
                    self.gen_expr(s["expr"], env, fn)
                self.emit("    pushq %rax  # the exit code")
                self.free_owned_from(0, "give back from main")
                self.emit("    popq %rax")
                self.emit(f"    jmp .L{fn['name']}_done")
                return
            if s["expr"] is None:
                if fn["return_type"] != "nothing":
                    raise HumbleError(line, f"This task promises to give back "
                                            f"{fn['return_type']}, so 'give back' needs a value.")
                self.emit("    movq $0, %rax")
            else:
                t = self.check_expr(s["expr"], env, fn, expect=fn["return_type"])
                if not types_match(t, fn["return_type"]):
                    raise HumbleError(line, f"This task gives back {fn['return_type']} "
                                            f"elsewhere, but this value is {t}.")
                self.comment("give back ...")
                self.gen_expr(s["expr"], env, fn)
            self.emit(f"    movq %rax, {self.slot_offset(fn['result_slot'])}(%rbp)"
                      "  # this is 'the result'")
            promise_env = dict(env)
            promise_env["result"] = {"type": fn["return_type"], "mutable": False,
                                     "moved": False, "slot": fn["result_slot"],
                                     "is_param": False}
            self.gen_contract_checks(fn, promise_env, "promises")
            # Contract checks run before frees, so a promises check
            # never inspects a freed value.
            self.free_owned_from(0, "give back")
            self.emit(f"    movq {self.slot_offset(fn['result_slot'])}(%rbp), %rax")
            self.emit(f"    jmp .L{fn['name']}_done")
        elif kind == "if":
            t = self.check_expr(s["cond"], env, fn)
            if t != "truth":
                raise HumbleError(line, f"An 'if' needs a yes/no answer, not {t}. "
                                        f"Try a comparison like: if count is more than 0:")
            else_label = self.new_label("otherwise")
            end_label = self.new_label("if_done")
            self.comment("if ...")
            self.gen_expr(s["cond"], env, fn)
            self.emit("    testq %rax, %rax")
            self.emit(f"    je {else_label}")
            self.process_block(s["then"], env, fn)
            self.emit(f"    jmp {end_label}")
            self.emit(f"{else_label}:")
            if s["otherwise"]:
                self.comment("otherwise ...")
                self.process_block(s["otherwise"], env, fn)
            self.emit(f"{end_label}:")
        elif kind == "repeat_while":
            t = self.check_expr(s["cond"], env, fn)
            if t != "truth":
                raise HumbleError(line, f"'repeat while' needs a yes/no answer, not {t}.")
            top = self.new_label("repeat_top")
            end = self.new_label("repeat_done")
            self.comment("repeat while ...")
            self.emit(f"{top}:")
            self.gen_expr(s["cond"], env, fn)
            self.emit("    testq %rax, %rax")
            self.emit(f"    je {end}")
            self.process_block(s["body"], env, fn)
            self.emit(f"    jmp {top}")
            self.emit(f"{end}:")
        elif kind == "repeat_times":
            t = self.check_expr(s["count"], env, fn)
            if t != "number":
                raise HumbleError(line, f"'repeat ... times' needs a number, not {t}.")
            self.comment("repeat ... times")
            self.gen_expr(s["count"], env, fn)
            self.emit(f"    movq %rax, {self.slot_offset(s['limit_slot'])}(%rbp)")
            self.emit(f"    movq $0, {self.slot_offset(s['slot'])}(%rbp)")
            top = self.new_label("repeat_top")
            end = self.new_label("repeat_done")
            self.emit(f"{top}:")
            self.emit(f"    movq {self.slot_offset(s['slot'])}(%rbp), %rax")
            self.emit(f"    cmpq {self.slot_offset(s['limit_slot'])}(%rbp), %rax")
            self.emit(f"    jge {end}")
            inner_env = env
            if s["name"]:
                if s["name"] in env:
                    raise HumbleError(line, f"{s['name']!r} already has a value here.")
                inner_env = dict(env)
                inner_env[s["name"]] = {"type": "number", "mutable": False,
                                        "moved": False, "slot": s["slot"],
                                        "is_param": False}
                self.process_scoped_body(s["body"], inner_env, fn)
                for name in env:
                    env[name]["moved"] = inner_env[name]["moved"]
            else:
                self.process_block(s["body"], env, fn)
            self.emit(f"    incq {self.slot_offset(s['slot'])}(%rbp)")
            self.emit(f"    jmp {top}")
            self.emit(f"{end}:")
        elif kind == "repeat_with":
            for key in ("start", "end"):
                t = self.check_expr(s[key], env, fn)
                if t != "number":
                    raise HumbleError(line, f"'repeat with' counts numbers, not {t}.")
            if s["name"] in env:
                raise HumbleError(line, f"{s['name']!r} already has a value here.")
            self.comment(f"repeat with {s['name']} from ... to ...")
            self.gen_expr(s["start"], env, fn)
            self.emit(f"    movq %rax, {self.slot_offset(s['slot'])}(%rbp)")
            self.gen_expr(s["end"], env, fn)
            self.emit(f"    movq %rax, {self.slot_offset(s['limit_slot'])}(%rbp)")
            top = self.new_label("repeat_top")
            end = self.new_label("repeat_done")
            self.emit(f"{top}:")
            self.emit(f"    movq {self.slot_offset(s['slot'])}(%rbp), %rax")
            self.emit(f"    cmpq {self.slot_offset(s['limit_slot'])}(%rbp), %rax")
            self.emit(f"    jg {end}")
            inner_env = dict(env)
            inner_env[s["name"]] = {"type": "number", "mutable": False,
                                    "moved": False, "slot": s["slot"],
                                    "is_param": False}
            self.process_scoped_body(s["body"], inner_env, fn)
            for name in env:
                env[name]["moved"] = inner_env[name]["moved"]
            # Stop before incrementing past the largest number.
            self.emit(f"    movq {self.slot_offset(s['slot'])}(%rbp), %rax")
            self.emit(f"    cmpq {self.slot_offset(s['limit_slot'])}(%rbp), %rax")
            self.emit(f"    je {end}")
            self.emit(f"    incq {self.slot_offset(s['slot'])}(%rbp)")
            self.emit(f"    jmp {top}")
            self.emit(f"{end}:")
        elif kind == "add":
            sym = env.get(s["name"])
            if sym is None:
                raise HumbleError(line, f"I do not know any value called {s['name']!r} here.")
            if not is_list_type(sym["type"]):
                raise HumbleError(line, f"'add ... to' grows a list, but "
                                        f"{s['name']!r} is {sym['type']}.")
            if not sym["mutable"]:
                if sym["is_param"]:
                    raise HumbleError(line, f"{s['name']!r} is a parameter, so nothing "
                                            f"can be added to it. If this task should "
                                            f"grow it, declare it changeable in the task "
                                            f"header, like: to grow a changeable "
                                            f"{s['name']} as {sym['type']}:")
                raise HumbleError(line, f"{s['name']!r} is not changeable, so nothing "
                                        f"can be added to it. Declare it with "
                                        f"'changeable {s['name']} be a list of ...' "
                                        f"to grow it.")
            if sym["moved"]:
                raise HumbleError(line, f"{s['name']!r} was already given away, so it "
                                        f"cannot be used again.")
            t = self.check_expr(s["expr"], env, fn, expect=elem_type(sym["type"]))
            if not types_match(t, elem_type(sym["type"])):
                raise HumbleError(line, f"That is a {sym['type']}, so {t} cannot "
                                        f"be added to it.")
            self.comment(f"add ... to {s['name']}")
            self.gen_expr(s["expr"], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit(f"    movq {self.slot_offset(sym['slot'])}(%rbp), %rdi")
            self.emit("    call humble_list_add")
            # Lists are shared when named/lent, so forget known lengths.
            for other in env.values():
                other["known_len"] = None
        elif kind == "add_to":
            tt = self.check_expr(s["target"], env, fn)
            if not is_list_type(tt):
                raise HumbleError(line, f"'add ... to' grows a list, but "
                                        f"that is {tt}.")
            # The container must be changeable: root name mutable.
            root = s["target"]
            while root[0] in ("field", "item", "first_last"):
                root = root[3]
            if root[0] in ("name", "lend", "give"):
                sym = env.get(root[2])
                if sym is not None:
                    if sym["moved"]:
                        raise HumbleError(line, f"{root[2]!r} was already given "
                                                f"away, so it cannot be used again.")
                    if not sym["mutable"]:
                        if sym["is_param"]:
                            raise HumbleError(line, f"{root[2]!r} is a parameter, so "
                                                    f"nothing can be added through it. "
                                                    f"If this task should grow it, "
                                                    f"declare it changeable in the task "
                                                    f"header, like: to grow a changeable "
                                                    f"{root[2]} as {header_kind(sym['type'])}:")
                        raise HumbleError(line, f"{root[2]!r} is not changeable, so "
                                                f"nothing can be added through it. "
                                                f"Declare it changeable if it needs "
                                                f"to grow.")
            t = self.check_expr(s["expr"], env, fn, expect=elem_type(tt))
            if not types_match(t, elem_type(tt)):
                raise HumbleError(line, f"That is a {tt}, so {t} cannot "
                                        f"be added to it.")
            self.comment("add ... through its owner")
            self.gen_expr(s["target"], env, fn)
            self.emit("    pushq %rax  # the list, through its owner")
            self.gen_expr(s["expr"], env, fn)
            self.emit("    movq %rax, %rsi")
            self.emit("    popq %rdi")
            self.emit("    call humble_list_add")
            for other in env.values():
                other["known_len"] = None
        elif kind == "for_each":
            if s["name"] in env:
                raise HumbleError(line, f"{s['name']!r} already has a value here.")
            t = self.check_expr(s["expr"], env, fn)
            if not is_list_type(t):
                raise HumbleError(line, f"'for each' walks through a list, not {t}.")
            self.comment(f"for each {s['name']} in ...")
            self.gen_expr(s["expr"], env, fn)
            self.emit(f"    movq %rax, {self.slot_offset(s['limit_slot'])}(%rbp)")
            self.emit(f"    movq $0, {self.slot_offset(s['slot'])}(%rbp)")
            top = self.new_label("each_top")
            end = self.new_label("each_done")
            self.emit(f"{top}:")
            self.emit(f"    movq {self.slot_offset(s['limit_slot'])}(%rbp), %rax")
            self.emit("    movq (%rax), %rcx  # how many items")
            self.emit(f"    cmpq %rcx, {self.slot_offset(s['slot'])}(%rbp)")
            self.emit(f"    jae {end}")
            self.emit("    movq 16(%rax), %rax  # the items")
            self.emit(f"    movq {self.slot_offset(s['slot'])}(%rbp), %rcx")
            self.emit("    movq (%rax,%rcx,8), %rax")
            self.emit(f"    movq %rax, {self.slot_offset(s['name_slot'])}(%rbp)"
                      f"  # {s['name']}")
            inner_env = dict(env)
            inner_env[s["name"]] = {"type": elem_type(t), "mutable": False,
                                    "moved": False, "slot": s["name_slot"],
                                    "is_param": False}
            self.process_scoped_body(s["body"], inner_env, fn)
            for name in env:
                env[name]["moved"] = inner_env[name]["moved"]
            self.emit(f"    incq {self.slot_offset(s['slot'])}(%rbp)")
            self.emit(f"    jmp {top}")
            self.emit(f"{end}:")
        elif kind == "when":
            self.process_when(s, env, fn)
        else:  # pragma: no cover
            raise AssertionError(kind)

    def process_when(self, s, env, fn):
        line = s["line"]
        t = self.check_expr(s["expr"], env, fn)
        if t.startswith("choice "):
            choice = t[len("choice "):]
            wanted = list(self.choices[choice])
            binding_types = {}
        elif is_maybe_type(t):
            wanted = ["some", "nothing"]
            binding_types = {"some": inner_type(t)}
        elif is_outcome_type(t):
            wanted = ["worked", "failed"]
            binding_types = {"worked": inner_type(t), "failed": "text"}
        else:
            raise HumbleError(line, f"'when' looks inside a choice, a maybe or an "
                                    f"outcome, not {t}.")
        seen = []
        for case in s["cases"]:
            if case["case"] not in wanted:
                raise HumbleError(case["line"],
                                  f"{case['case']!r} is not a case of {t}. "
                                  f"Its cases are: {', '.join(wanted)}.")
            if case["case"] in seen:
                raise HumbleError(case["line"],
                                  f"The case {case['case']!r} is handled twice. "
                                  f"Each case gets one block.")
            seen.append(case["case"])
            if case["case"] in ("some", "worked", "failed") and not case["binding"]:
                raise HumbleError(case["line"],
                                  f"Name the value inside, like: {case['case']} value:")
            if case["binding"] and case["case"] not in binding_types:
                raise HumbleError(case["line"],
                                  f"The case {case['case']!r} holds no value to name.")
        missing = [c for c in wanted if c not in seen]
        if missing:
            raise HumbleError(line, f"This 'when' does not handle every case of {t}: "
                                    f"missing {', '.join(repr(m) for m in missing)}. "
                                    f"Every case must be handled, so nothing is "
                                    f"silently ignored.")
        self.comment("when ... is:")
        self.gen_expr(s["expr"], env, fn)
        self.emit(f"    movq %rax, {self.slot_offset(s['slot'])}(%rbp)")
        end = self.new_label("when_done")
        for case in s["cases"]:
            next_label = self.new_label("when_next")
            if t.startswith("choice "):
                tag = wanted.index(case["case"])
                self.emit(f"    cmpq ${tag}, {self.slot_offset(s['slot'])}(%rbp)"
                          f"  # is it {case['case']}?")
                self.emit(f"    jne {next_label}")
            else:
                want_tag = 1 if case["case"] in ("some", "worked") else 0
                self.emit(f"    movq {self.slot_offset(s['slot'])}(%rbp), %rax")
                self.emit(f"    cmpq ${want_tag}, (%rax)  # is it {case['case']}?")
                self.emit(f"    jne {next_label}")
                if case["binding"]:
                    self.emit("    movq 8(%rax), %rax  # the value inside")
                    self.emit(f"    movq %rax, {self.slot_offset(case['slot'])}(%rbp)"
                              f"  # {case['binding']}")
            inner_env = dict(env)
            if case["binding"]:
                if case["binding"] in env:
                    raise HumbleError(case["line"],
                                      f"{case['binding']!r} already has a value here.")
                inner_env[case["binding"]] = {
                    "type": binding_types[case["case"]], "mutable": False,
                    "moved": False, "slot": case["slot"], "is_param": False}
            self.comment(f"{case['case']}:")
            self.process_scoped_body(case["body"], inner_env, fn)
            for name in env:
                env[name]["moved"] = inner_env[name]["moved"]
            self.emit(f"    jmp {end}")
            self.emit(f"{next_label}:")
        self.emit(f"{end}:")

    def gen_contract_checks(self, fn, env, which):
        for contract in fn["contracts"]:
            if contract["kind"] != which:
                continue
            label = "needs" if which == "needs" else "promises"
            if contract.get("proven"):
                self.comment(f"contract proven at compile time: {label} {contract['words']}")
                continue
            ok = self.new_label("contract_ok")
            msg_index = len(self.contract_messages)
            who = "main" if fn["name"] == "main" else fn["name"]
            self.contract_messages.append(
                f"Contract broken in {who}: {label} {contract['words']} "
                f"(line {contract['line']})")
            self.comment(f"contract checked at run time: {label} {contract['words']}")
            self.gen_expr(contract["expr"], env, fn)
            self.emit("    testq %rax, %rax")
            self.emit(f"    jne {ok}")
            self.emit(f"    leaq .Lcontract_{msg_index}(%rip), %rdi")
            self.emit("    call humble_fail")
            self.emit(f"{ok}:")

    def compile_function(self, fn):
        self.allocate_slots(fn)
        self.owned_live = []
        self.escaped_names = self.escape_names(fn)
        env = {}
        for pname, _ in fn["params"]:
            env[pname] = {"type": self.param_types[(fn["name"], pname)],
                          "mutable": pname in fn.get("mutable_params", ())
                          or pname in fn.get("given_params", ()),
                          "moved": False,
                          "slot": fn["param_slots"][pname], "is_param": True}
        env["result"] = {"type": fn["return_type"], "mutable": False,
                         "moved": False, "slot": fn["result_slot"],
                         "is_param": False}
        # Check contracts up front (types, names). 'result' only in promises.
        for contract in fn["contracts"]:
            if contract["kind"] == "needs" and self._mentions(contract["expr"], "result"):
                raise HumbleError(contract["line"],
                                  "'the result' does not exist yet in a 'needs' contract. "
                                  "Use it in 'promises'.")
            t = self.check_expr(contract["expr"], env, fn)
            if t != "truth":
                raise HumbleError(contract["line"],
                                  f"A contract needs a yes/no answer, not {t}.")
            contract["proven"] = self.contract_proven(fn, contract)
        # 'result' is not a normal value outside promises.
        body_env = {k: v for k, v in env.items() if k != "result"}

        frame = (fn["frame_slots"] * 8 + 15) // 16 * 16
        if fn["name"] == "main":
            self.emit("    .globl main")
            self.emit("main:  # the program starts here")
        else:
            params = ", ".join(p for p, _ in fn["params"])
            self.emit(f"humble_{fn['name']}:  # to {fn['name']}({params})")
        self.emit("    pushq %rbp")
        self.emit("    movq %rsp, %rbp")
        if fn["name"] == "main":
            self.emit("    movq %rdi, humble_argc(%rip)  # how many arguments")
            self.emit("    movq %rsi, humble_argv(%rip)  # the arguments")
        if frame:
            self.emit(f"    subq ${frame}, %rsp  # room for named values")
        for pname, reg in zip([p for p, _ in fn["params"]], PARAM_REGS):
            off = self.slot_offset(fn["param_slots"][pname])
            self.emit(f"    movq {reg}, {off}(%rbp)  # parameter {pname}")
        self.gen_contract_checks(fn, env, "needs")
        self.process_scoped_body(fn["body"], body_env, fn)
        if fn["name"] == "main":
            self.emit("    movq $0, %rax  # finished happily")
        elif fn["return_type"] != "nothing":
            self.emit("    leaq .Lno_return(%rip), %rdi")
            self.emit("    call humble_fail  # reached the end without giving back")
        else:
            self.emit("    movq $0, %rax")
        self.emit(f".L{fn['name']}_done:")
        self.emit("    leave")
        self.emit("    ret")
        self.emit()

    def _mentions(self, e, name):
        if e[0] == "name" and e[2] == name:
            return True
        for p in e[2:]:
            if isinstance(p, tuple) and self._mentions(p, name):
                return True
            if isinstance(p, list) and any(
                    isinstance(i, tuple) and self._mentions(i, name) for i in p):
                return True
        return False

    def copy_helper(self, t):
        if t not in self.copy_types:
            self.copy_types.append(t)
        safe = re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")
        return f"humble_copy_{safe}"

    def emit_copy_helpers(self):
        # Deep-copy helpers, one per kind actually copied. Text copies
        # its letters; a list copies each item; a record copies each
        # field; a maybe/outcome box copies its payload if present.
        # Small values (number/truth/choice) are copied by the machine
        # and never reach here.
        i = 0
        while i < len(self.copy_types):
            t = self.copy_types[i]; i += 1
            label = self.copy_helper(t)
            self.emit(f"    # {label}(value) -> a fresh deep copy of a {t}")
            self.emit(f"{label}:")
            if t == "text":
                self.emit("    jmp humble_text_copy")
                continue
            self.emit("    pushq %rbp")
            self.emit("    movq %rsp, %rbp")
            self.emit("    pushq %rbx")
            self.emit("    pushq %r12")
            self.emit("    pushq %r13")
            self.emit("    movq %rdi, %rbx  # the original")
            if is_list_type(t):
                elem = elem_type(t)
                self.emit("    call humble_list_new")
                self.emit("    movq %rax, %r12  # the copy")
                self.emit("    movq $1, %r13  # item number, from 1")
                top = self.new_label("copy_top"); done = self.new_label("copy_done")
                self.emit(f"{top}:")
                self.emit("    cmpq (%rbx), %r13")
                self.emit(f"    ja {done}")
                self.emit("    movq %rbx, %rdi")
                self.emit("    movq %r13, %rsi")
                self.emit("    call humble_list_get")
                if elem == "text" or self._heap_type(elem):
                    self.emit("    movq %rax, %rdi")
                    self.emit(f"    call {self.copy_helper(elem)}")
                self.emit("    movq %rax, %rsi")
                self.emit("    movq %r12, %rdi")
                self.emit("    call humble_list_add")
                self.emit("    incq %r13")
                self.emit(f"    jmp {top}")
                self.emit(f"{done}:")
                self.emit("    movq %r12, %rax")
            elif is_record_type(t):
                record = t[len("record "):]
                fields = self.records[record]
                self.emit(f"    movq ${len(fields)}, %rdi")
                self.emit(f"    call humble_record_new  # a new {record}")
                self.emit("    movq %rax, %r12")
                for idx, (field, ftype) in enumerate(fields):
                    self.emit(f"    movq {idx*8}(%rbx), %rax  # field {field}")
                    if ftype == "text" or self._heap_type(ftype):
                        self.emit("    movq %rax, %rdi")
                        self.emit(f"    call {self.copy_helper(ftype)}")
                    self.emit(f"    movq %rax, {idx*8}(%r12)")
                self.emit("    movq %r12, %rax")
            elif is_maybe_type(t) or is_outcome_type(t):
                inner = inner_type(t)
                self.emit("    movq 8(%rbx), %rax  # the value inside")
                if inner == "text" or self._heap_type(inner):
                    # Only copy payload when tag says present; failed
                    # outcome payload is text either way.
                    if is_maybe_type(t):
                        skip = self.new_label("copy_skip")
                        self.emit("    cmpq $0, (%rbx)")
                        self.emit(f"    je {skip}  # nothing inside")
                        self.emit("    movq %rax, %rdi")
                        self.emit(f"    call {self.copy_helper(inner)}")
                        self.emit(f"{skip}:")
                    else:
                        # worked: inner kind; failed: text reason.
                        worked = self.new_label("copy_worked")
                        done = self.new_label("copy_box_done")
                        self.emit("    cmpq $0, (%rbx)")
                        self.emit(f"    jne {worked}")
                        self.emit("    movq %rax, %rdi")
                        self.emit(f"    call {self.copy_helper('text')}")
                        self.emit(f"    jmp {done}")
                        self.emit(f"{worked}:")
                        self.emit("    movq %rax, %rdi")
                        self.emit(f"    call {self.copy_helper(inner)}")
                        self.emit(f"{done}:")
                self.emit("    movq %rax, %rsi")
                self.emit("    movq (%rbx), %rdi  # the tag")
                self.emit("    call humble_box")
            else:
                self.emit("    movq %rbx, %rax")
            self.emit("    popq %r13")
            self.emit("    popq %r12")
            self.emit("    popq %rbx")
            self.emit("    leave")
            self.emit("    ret")
            self.emit()

    def compile(self):
        self.infer()
        self.emit("# Assembly made by the Humble compiler (v" + VERSION + ").")
        self.emit("# Read it top to bottom: each task is a labelled block,")
        self.emit("# and comments say what the Humble lines meant.")
        self.emit("    .text")
        self.emit()
        for name in self.order:
            try:
                self.compile_function(self.functions[name])
            except HumbleError as err:
                raise err.in_file(self.functions[name].get("file"))
        self.emit_copy_helpers()
        self.emit(HELPERS)
        # Data: text literals and messages.
        self.emit("    .section .rodata")
        for i, text in enumerate(self.text_literals):
            self.emit(f".Ltext_{i}:  # text {text!r}")
            self.emit(f"    .quad {len(text.encode('utf-8'))}  # length first")
            self.emit(f"    .ascii {gas_string(text)}")
            self.emit("    .byte 0")
        for i, msg in enumerate(self.contract_messages):
            self.emit(f".Lcontract_{i}:")
            self.emit(f"    .asciz {gas_string(msg)}")
        self.emit(".Lno_return:")
        self.emit('    .asciz "A task reached its end without giving back a value."')
        self.emit('    .section .note.GNU-stack,"",@progbits')
        return "\n".join(self.out) + "\n"


class _Unknown:
    pass


_UNKNOWN = _Unknown()


def gas_string(text):
    out = []
    for ch in text:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        else:
            for b in ch.encode("utf-8"):
                out.append(f"\\{b:03o}")
    return '"' + "".join(out) + '"'


HELPERS = r'''
# ---------------------------------------------------------------------
# Small helpers written by hand in assembly. They only use the C library
# for printing and memory; there is no interpreter or garbage collector.
# Text values are: 8-byte length, then the letters, then a zero byte.
# ---------------------------------------------------------------------

    # humble_fail(message): print the message and stop with exit code 1.
humble_fail:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq %rdi, (%rsp)
    movq stderr@GOTPCREL(%rip), %rax
    movq (%rax), %rdi
    leaq .Lfmt_line(%rip), %rsi
    movq (%rsp), %rdx
    xorl %eax, %eax
    call fprintf
    movl $1, %edi
    call exit

    # humble_text_copy(text) -> a fresh copy of the same letters.
humble_text_copy:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)          # the original
    movq (%rdi), %rdi          # its length
    addq $9, %rdi              # length word + letters + zero byte
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 8(%rsp)         # the copy
    movq (%rsp), %rcx
    movq (%rcx), %rdx
    addq $9, %rdx
    movq %rax, %rdi
    movq %rcx, %rsi
    call memcpy
    movq 8(%rsp), %rax
    leave
    ret

humble_fail_divide_by_zero:
    leaq .Lmsg_divide_by_zero(%rip), %rdi
    jmp humble_fail

humble_fail_overflow:
    leaq .Lmsg_overflow(%rip), %rdi
    jmp humble_fail

    # humble_say_number(value)
humble_say_number:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq %rdi, %rsi
    leaq .Lfmt_number(%rip), %rdi
    xorl %eax, %eax
    call printf
    leave
    ret

    # humble_say_text(text)
humble_say_text:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq (%rdi), %rsi          # length
    leaq 8(%rdi), %rdx         # letters
    leaq .Lfmt_text(%rip), %rdi
    xorl %eax, %eax
    call printf
    leave
    ret

    # humble_say_truth(value): prints yes or no.
humble_say_truth:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    testq %rdi, %rdi
    je .Lsay_no
    leaq .Lword_yes(%rip), %rdi
    jmp .Lsay_truth_go
.Lsay_no:
    leaq .Lword_no(%rip), %rdi
.Lsay_truth_go:
    call puts
    leave
    ret

    # humble_free_value(value): free one allocation (text, record or
    # box) whose single owner is done with it. Nested values inside
    # are not freed here; phase 1 freeing is shallow.
humble_free_value:
    jmp free

    # humble_free_list(list): free a list's item storage, then the
    # list itself. The items are not freed here (shallow, phase 1).
humble_free_list:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq %rdi, (%rsp)
    movq 16(%rdi), %rdi        # the items
    call free
    movq (%rsp), %rdi
    call free
    leave
    ret

    # humble_concat(left, right) -> new text joining both.
    # Joined text with a single owner is freed at scope end.
humble_concat:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $48, %rsp
    movq %rdi, (%rsp)          # left
    movq %rsi, 8(%rsp)         # right
    movq (%rdi), %rax
    addq (%rsi), %rax
    movq %rax, 24(%rsp)        # total length
    leaq 17(%rax), %rdi        # length field + letters + zero byte
    call malloc
    testq %rax, %rax
    je .Lconcat_no_memory
    movq %rax, 16(%rsp)        # new text
    movq 24(%rsp), %rcx
    movq %rcx, (%rax)
    movq (%rsp), %rsi
    movq (%rsi), %rdx
    leaq 8(%rsi), %rsi
    leaq 8(%rax), %rdi
    call memcpy
    movq (%rsp), %rax
    movq (%rax), %rcx          # left length = offset for right part
    movq 16(%rsp), %rdi
    leaq 8(%rdi,%rcx), %rdi
    movq 8(%rsp), %rsi
    movq (%rsi), %rdx
    leaq 8(%rsi), %rsi
    call memcpy
    movq 16(%rsp), %rax
    movq 24(%rsp), %rcx
    movb $0, 8(%rax,%rcx)
    leave
    ret
.Lconcat_no_memory:
    leaq .Lmsg_no_memory(%rip), %rdi
    call humble_fail

    # humble_text_equal(left, right) -> 1 if the same letters, else 0.
humble_text_equal:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    movq %rsi, 8(%rsp)
    movq (%rdi), %rax
    cmpq (%rsi), %rax
    jne .Ltext_not_equal
    movq %rax, %rdx
    leaq 8(%rdi), %rdi
    movq 8(%rsp), %rsi
    leaq 8(%rsi), %rsi
    call memcmp
    testl %eax, %eax
    sete %al
    movzbq %al, %rax
    leave
    ret
.Ltext_not_equal:
    xorl %eax, %eax
    leave
    ret

    # humble_starts_with(text, beginning) -> 1 or 0.
humble_starts_with:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    movq %rsi, 8(%rsp)
    movq (%rsi), %rax          # beginning length
    cmpq (%rdi), %rax
    ja .Lstarts_no             # beginning longer than the text
    movq %rax, %rdx
    leaq 8(%rdi), %rdi
    movq 8(%rsp), %rsi
    leaq 8(%rsi), %rsi
    call memcmp
    testl %eax, %eax
    sete %al
    movzbq %al, %rax
    leave
    ret
.Lstarts_no:
    xorl %eax, %eax
    leave
    ret

    # humble_contains(text, piece) -> 1 or 0.
humble_contains:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    leaq 8(%rdi), %rdi
    leaq 8(%rsi), %rsi
    call strstr
    testq %rax, %rax
    setne %al
    movzbq %al, %rax
    leave
    ret

    # ---- lists -------------------------------------------------------
    # A list is: 8-byte count, 8-byte room, pointer to the items.
    # Items are 8 bytes each (number, truth, or pointer to text/list).
    # Lists are shared when named or lent; adding grows the items and
    # every name for the list sees the new item. A list with a single
    # provable owner is freed at scope end (shallow: items are not).

    # humble_fail_item(index, count): plain bounds message, then stop.
humble_fail_item:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq %rsi, %rcx
    movq %rdi, %rdx
    movq stderr@GOTPCREL(%rip), %rax
    movq (%rax), %rdi
    leaq .Lfmt_item(%rip), %rsi
    xorl %eax, %eax
    call fprintf
    movl $1, %edi
    call exit

    # humble_fail_letter(index, count)
humble_fail_letter:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq %rsi, %rcx
    movq %rdi, %rdx
    movq stderr@GOTPCREL(%rip), %rax
    movq (%rax), %rdi
    leaq .Lfmt_letter(%rip), %rsi
    xorl %eax, %eax
    call fprintf
    movl $1, %edi
    call exit

    # humble_list_new() -> empty list with room for 8 items.
humble_list_new:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq $24, %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, (%rsp)
    movq $0, (%rax)            # count
    movq $8, 8(%rax)           # room
    movq $64, %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq (%rsp), %rcx
    movq %rax, 16(%rcx)        # items
    movq %rcx, %rax
    leave
    ret

    # humble_list_add(list, value) -> the same list, one item longer.
humble_list_add:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)          # list
    movq %rsi, 8(%rsp)         # value
    movq (%rdi), %rax          # count
    cmpq 8(%rdi), %rax
    jb .Ladd_room              # count < room: space already
    movq 8(%rdi), %rax
    addq %rax, %rax            # double the room
    movq %rax, 8(%rdi)
    leaq (,%rax,8), %rsi
    movq 16(%rdi), %rdi
    call realloc
    testq %rax, %rax
    je .Lno_memory
    movq (%rsp), %rcx
    movq %rax, 16(%rcx)
.Ladd_room:
    movq (%rsp), %rcx
    movq (%rcx), %rax          # count = where the new item goes
    movq 16(%rcx), %rdx
    movq 8(%rsp), %rsi
    movq %rsi, (%rdx,%rax,8)
    incq (%rcx)
    movq %rcx, %rax
    leave
    ret

    # humble_list_get(list, index) -> item, counting from 1, checked.
humble_list_get:
    cmpq $1, %rsi
    jl .Lget_bad
    cmpq (%rdi), %rsi
    jg .Lget_bad
    movq 16(%rdi), %rax
    decq %rsi
    movq (%rax,%rsi,8), %rax
    ret
.Lget_bad:
    movq (%rdi), %rax
    movq %rsi, %rdi
    movq %rax, %rsi
    jmp humble_fail_item

    # humble_list_contains_value(list, value) -> 1 or 0 (numbers/truth).
humble_list_contains_value:
    xorl %ecx, %ecx
.Lcontains_value_top:
    cmpq (%rdi), %rcx
    jae .Lcontains_no
    movq 16(%rdi), %rax
    cmpq %rsi, (%rax,%rcx,8)
    je .Lcontains_yes
    incq %rcx
    jmp .Lcontains_value_top
.Lcontains_yes:
    movq $1, %rax
    ret
.Lcontains_no:
    xorl %eax, %eax
    ret

    # humble_list_contains_text(list, text) -> 1 or 0.
humble_list_contains_text:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    movq %rsi, 8(%rsp)
    movq $0, 16(%rsp)          # index
.Lcontains_text_top:
    movq (%rsp), %rax
    movq 16(%rsp), %rcx
    cmpq (%rax), %rcx
    jae .Lcontains_text_no
    movq 16(%rax), %rax
    movq (%rax,%rcx,8), %rdi
    movq 8(%rsp), %rsi
    call humble_text_equal
    testq %rax, %rax
    jne .Lcontains_text_yes
    incq 16(%rsp)
    jmp .Lcontains_text_top
.Lcontains_text_yes:
    movq $1, %rax
    leave
    ret
.Lcontains_text_no:
    xorl %eax, %eax
    leave
    ret

    # ---- fuller text ---------------------------------------------------
    # humble_letter(text, index) -> one-letter text, counting from 1.
humble_letter:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    movq %rsi, 8(%rsp)
    cmpq $1, %rsi
    jl .Lletter_bad
    cmpq (%rdi), %rsi
    jg .Lletter_bad
    movq $17, %rdi             # length field + 1 letter + zero byte, rounded
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq $1, (%rax)
    movq (%rsp), %rcx
    movq 8(%rsp), %rdx
    movb 7(%rcx,%rdx), %dl     # letters start at +8, index counts from 1
    movb %dl, 8(%rax)
    movb $0, 9(%rax)
    leave
    ret
.Lletter_bad:
    movq (%rsp), %rax
    movq (%rax), %rsi
    movq 8(%rsp), %rdi
    call humble_fail_letter

    # humble_slice(text, from, to) -> letters from..to inclusive, from 1.
    # An empty piece is letters N+1 to N. Anything else out of range stops.
humble_slice:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $48, %rsp
    movq %rdi, (%rsp)          # text
    movq %rsi, 8(%rsp)         # from
    movq %rdx, 16(%rsp)        # to
    cmpq $1, %rsi
    jl .Lslice_bad_from
    cmpq (%rdi), %rdx
    jg .Lslice_bad_to
    movq %rdx, %rax
    incq %rax
    cmpq %rax, %rsi
    jg .Lslice_bad_from        # from > to+1 goes backwards
    movq %rdx, %rax
    subq %rsi, %rax
    incq %rax                  # new length, may be 0
    cmpq $0, %rax
    jge .Lslice_len_ok
    xorl %eax, %eax
.Lslice_len_ok:
    movq %rax, 24(%rsp)
    leaq 17(%rax), %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 32(%rsp)
    movq 24(%rsp), %rcx
    movq %rcx, (%rax)
    movq (%rsp), %rsi
    movq 8(%rsp), %rcx
    leaq 7(%rsi,%rcx), %rsi    # first wanted letter
    leaq 8(%rax), %rdi
    movq 24(%rsp), %rdx
    call memcpy
    movq 32(%rsp), %rax
    movq 24(%rsp), %rcx
    movb $0, 8(%rax,%rcx)
    leave
    ret
.Lslice_bad_from:
    movq (%rsp), %rax
    movq (%rax), %rsi
    movq 8(%rsp), %rdi
    call humble_fail_letter
.Lslice_bad_to:
    movq (%rsp), %rax
    movq (%rax), %rsi
    movq 16(%rsp), %rdi
    call humble_fail_letter

    # humble_split(text, separator) -> list of text pieces.
    # "a,,b" splits into "a", "", "b"; a trailing separator leaves an
    # empty last piece. Splitting by empty text stops with a message.
humble_split:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $64, %rsp
    movq %rdi, (%rsp)          # text
    movq %rsi, 8(%rsp)         # separator
    cmpq $0, (%rsi)
    je .Lsplit_empty_sep
    call humble_list_new
    movq %rax, 16(%rsp)        # list
    movq $0, 24(%rsp)          # start (0-based)
    movq $0, 32(%rsp)          # scan position (0-based)
.Lsplit_top:
    movq (%rsp), %rax
    movq 32(%rsp), %rcx
    movq 8(%rsp), %rdx
    movq (%rdx), %rdx          # separator length
    movq %rcx, %rsi
    addq %rdx, %rsi
    cmpq (%rax), %rsi
    ja .Lsplit_tail            # no room for the separator here
    leaq 8(%rax,%rcx), %rdi
    movq 8(%rsp), %rsi
    leaq 8(%rsi), %rsi
    call memcmp                # rdx still holds separator length
    testl %eax, %eax
    jne .Lsplit_step
    # Found it: piece is letters start+1 .. scan (1-based inclusive).
    movq (%rsp), %rdi
    movq 24(%rsp), %rsi
    incq %rsi
    movq 32(%rsp), %rdx
    call humble_slice
    movq %rax, %rsi
    movq 16(%rsp), %rdi
    call humble_list_add
    movq 8(%rsp), %rax
    movq (%rax), %rax
    addq %rax, 32(%rsp)
    movq 32(%rsp), %rax
    movq %rax, 24(%rsp)
    jmp .Lsplit_top
.Lsplit_step:
    incq 32(%rsp)
    jmp .Lsplit_top
.Lsplit_tail:
    movq (%rsp), %rdi
    movq 24(%rsp), %rsi
    incq %rsi
    movq (%rdi), %rdx
    call humble_slice
    movq %rax, %rsi
    movq 16(%rsp), %rdi
    call humble_list_add
    movq 16(%rsp), %rax
    leave
    ret
.Lsplit_empty_sep:
    leaq .Lmsg_split_empty(%rip), %rdi
    call humble_fail

    # humble_join(list of text, separator) -> one piece of text.
humble_join:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $64, %rsp
    movq %rdi, (%rsp)          # list
    movq %rsi, 8(%rsp)         # separator
    movq $0, 16(%rsp)          # total length
    movq $0, 24(%rsp)          # index
.Ljoin_measure:
    movq (%rsp), %rax
    movq 24(%rsp), %rcx
    cmpq (%rax), %rcx
    jae .Ljoin_alloc
    testq %rcx, %rcx
    je .Ljoin_no_sep_yet
    movq 8(%rsp), %rdx
    movq (%rdx), %rdx
    addq %rdx, 16(%rsp)
.Ljoin_no_sep_yet:
    movq (%rsp), %rax
    movq 16(%rax), %rax
    movq (%rax,%rcx,8), %rax
    movq (%rax), %rax
    addq %rax, 16(%rsp)
    incq 24(%rsp)
    jmp .Ljoin_measure
.Ljoin_alloc:
    movq 16(%rsp), %rax
    leaq 17(%rax), %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 32(%rsp)        # new text
    movq 16(%rsp), %rcx
    movq %rcx, (%rax)
    movq $0, 40(%rsp)          # write position
    movq $0, 24(%rsp)          # index
.Ljoin_copy:
    movq (%rsp), %rax
    movq 24(%rsp), %rcx
    cmpq (%rax), %rcx
    jae .Ljoin_done
    testq %rcx, %rcx
    je .Ljoin_piece
    movq 32(%rsp), %rdi
    movq 40(%rsp), %rcx
    leaq 8(%rdi,%rcx), %rdi
    movq 8(%rsp), %rsi
    movq (%rsi), %rdx
    leaq 8(%rsi), %rsi
    call memcpy
    movq 8(%rsp), %rax
    movq (%rax), %rax
    addq %rax, 40(%rsp)
.Ljoin_piece:
    movq (%rsp), %rax
    movq 16(%rax), %rax
    movq 24(%rsp), %rcx
    movq (%rax,%rcx,8), %rsi
    movq (%rsi), %rdx
    leaq 8(%rsi), %rsi
    movq 32(%rsp), %rdi
    movq 40(%rsp), %rcx
    leaq 8(%rdi,%rcx), %rdi
    call memcpy
    movq (%rsp), %rax
    movq 16(%rax), %rax
    movq 24(%rsp), %rcx
    movq (%rax,%rcx,8), %rax
    movq (%rax), %rax
    addq %rax, 40(%rsp)
    incq 24(%rsp)
    jmp .Ljoin_copy
.Ljoin_done:
    movq 32(%rsp), %rax
    movq 16(%rsp), %rcx
    movb $0, 8(%rax,%rcx)
    leave
    ret

    # humble_case(text, upper?) -> copy in upper or lower case (ASCII).
humble_case:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    movq %rsi, 8(%rsp)
    movq (%rdi), %rax
    leaq 17(%rax), %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 16(%rsp)
    movq (%rsp), %rcx
    movq (%rcx), %rdx
    movq %rdx, (%rax)
    leaq 8(%rcx), %rsi
    leaq 8(%rax), %rdi
    call memcpy
    movq 16(%rsp), %rax
    movq (%rax), %rcx
    movb $0, 8(%rax,%rcx)
    xorl %ecx, %ecx
.Lcase_top:
    movq 16(%rsp), %rax
    cmpq (%rax), %rcx
    jae .Lcase_done
    movb 8(%rax,%rcx), %dl
    cmpq $0, 8(%rsp)
    je .Lcase_lower
    cmpb $97, %dl              # 'a'
    jb .Lcase_next
    cmpb $122, %dl             # 'z'
    ja .Lcase_next
    subb $32, %dl
    jmp .Lcase_store
.Lcase_lower:
    cmpb $65, %dl              # 'A'
    jb .Lcase_next
    cmpb $90, %dl              # 'Z'
    ja .Lcase_next
    addb $32, %dl
.Lcase_store:
    movb %dl, 8(%rax,%rcx)
.Lcase_next:
    incq %rcx
    jmp .Lcase_top
.Lcase_done:
    movq 16(%rsp), %rax
    leave
    ret

    # humble_trim(text) -> copy without spaces/tabs/newlines at the ends.
humble_trim:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    xorl %ecx, %ecx            # start (0-based)
.Ltrim_start:
    movq (%rsp), %rax
    cmpq (%rax), %rcx
    jae .Ltrim_have_start
    movb 8(%rax,%rcx), %dl
    cmpb $32, %dl
    je .Ltrim_start_step
    cmpb $9, %dl
    je .Ltrim_start_step
    cmpb $10, %dl
    je .Ltrim_start_step
    cmpb $13, %dl
    je .Ltrim_start_step
    jmp .Ltrim_have_start
.Ltrim_start_step:
    incq %rcx
    jmp .Ltrim_start
.Ltrim_have_start:
    movq %rcx, 8(%rsp)
    movq (%rsp), %rax
    movq (%rax), %rcx          # end (exclusive)
.Ltrim_end:
    cmpq 8(%rsp), %rcx
    jbe .Ltrim_slice
    movq (%rsp), %rax
    movb 7(%rax,%rcx), %dl     # last remaining letter
    cmpb $32, %dl
    je .Ltrim_end_step
    cmpb $9, %dl
    je .Ltrim_end_step
    cmpb $10, %dl
    je .Ltrim_end_step
    cmpb $13, %dl
    je .Ltrim_end_step
    jmp .Ltrim_slice
.Ltrim_end_step:
    decq %rcx
    jmp .Ltrim_end
.Ltrim_slice:
    movq %rcx, %rdx            # to (1-based inclusive = exclusive end)
    movq 8(%rsp), %rsi
    incq %rsi                  # from (1-based)
    movq (%rsp), %rdi
    call humble_slice
    leave
    ret

    # humble_replace(text, old, new) -> text with every old swapped for new.
humble_replace:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $64, %rsp
    movq %rdi, (%rsp)          # text
    movq %rsi, 8(%rsp)         # old
    movq %rdx, 16(%rsp)        # new
    cmpq $0, (%rsi)
    je .Lreplace_empty
    movq %rdi, %rdi
    movq $1, %rsi
    xorl %edx, %edx
    call humble_slice          # empty text to build on
    movq %rax, 24(%rsp)        # result so far
    movq $0, 32(%rsp)          # position (0-based)
.Lreplace_top:
    movq (%rsp), %rdi
    movq 32(%rsp), %rcx
    leaq 8(%rdi,%rcx), %rdi
    movq 8(%rsp), %rsi
    leaq 8(%rsi), %rsi
    call strstr
    testq %rax, %rax
    je .Lreplace_tail
    movq (%rsp), %rcx
    leaq 8(%rcx), %rcx
    subq %rcx, %rax            # match position (0-based)
    movq %rax, 40(%rsp)
    movq (%rsp), %rdi
    movq 32(%rsp), %rsi
    incq %rsi
    movq %rax, %rdx
    call humble_slice          # text before the match
    movq %rax, %rsi
    movq 24(%rsp), %rdi
    call humble_concat
    movq %rax, %rdi
    movq 16(%rsp), %rsi
    call humble_concat         # ... plus the new piece
    movq %rax, 24(%rsp)
    movq 8(%rsp), %rax
    movq (%rax), %rax
    addq 40(%rsp), %rax
    movq %rax, 32(%rsp)
    jmp .Lreplace_top
.Lreplace_tail:
    movq (%rsp), %rdi
    movq 32(%rsp), %rsi
    incq %rsi
    movq (%rdi), %rdx
    call humble_slice
    movq %rax, %rsi
    movq 24(%rsp), %rdi
    call humble_concat
    leave
    ret
.Lreplace_empty:
    leaq .Lmsg_replace_empty(%rip), %rdi
    call humble_fail

    # humble_number_text(value) -> the number written out as text.
humble_number_text:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $48, %rsp
    movq %rdi, (%rsp)
    movq $32, %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 8(%rsp)
    movq %rax, %rdi
    movq $32, %rsi
    leaq .Lfmt_plain_number(%rip), %rdx
    movq (%rsp), %rcx
    xorl %eax, %eax
    call snprintf
    movq 8(%rsp), %rdi
    call humble_text_from_cstr
    leave
    ret

    # humble_arguments() -> list of text: words given to the program,
    # not counting the program's own name.
humble_arguments:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    call humble_list_new
    movq %rax, (%rsp)          # the list
    movq $1, 8(%rsp)           # start after the program name
.Largs_top:
    movq 8(%rsp), %rax
    cmpq humble_argc(%rip), %rax
    jae .Largs_done
    movq humble_argv(%rip), %rcx
    movq (%rcx,%rax,8), %rdi
    call humble_text_from_cstr
    movq %rax, %rsi
    movq (%rsp), %rdi
    call humble_list_add
    incq 8(%rsp)
    jmp .Largs_top
.Largs_done:
    movq (%rsp), %rax
    leave
    ret

    .bss
    .align 8
humble_argc: .quad 0
humble_argv: .quad 0
    .text

    # humble_record_new(field count) -> a record: one 8-byte slot
    # per field, in declaration order, starting at zero.
humble_record_new:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    movq $8, %rsi
    call calloc
    testq %rax, %rax
    je .Lno_memory
    leave
    ret

    # ---- maybe / outcome boxes -----------------------------------------
    # A box is: 8-byte tag (1 = some/worked, 0 = nothing/failed),
    # then the value inside (or the failure reason, as text).
humble_box:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    movq %rsi, 8(%rsp)
    movq $16, %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq (%rsp), %rcx
    movq %rcx, (%rax)
    movq 8(%rsp), %rcx
    movq %rcx, 8(%rax)
    leave
    ret

    # humble_text_from_cstr(c string) -> Humble text.
humble_text_from_cstr:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $32, %rsp
    movq %rdi, (%rsp)
    call strlen
    movq %rax, 8(%rsp)
    leaq 17(%rax), %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 16(%rsp)
    movq 8(%rsp), %rcx
    movq %rcx, (%rax)
    movq (%rsp), %rsi
    leaq 8(%rax), %rdi
    movq 8(%rsp), %rdx
    call memcpy
    movq 16(%rsp), %rax
    movq 8(%rsp), %rcx
    movb $0, 8(%rax,%rcx)
    leave
    ret

    # Reason text for a failed file operation, from the system.
humble_file_reason:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $16, %rsp
    call __errno_location
    movl (%rax), %edi
    call strerror
    movq %rax, %rdi
    call humble_text_from_cstr
    leave
    ret

    # humble_read_file(path) -> outcome text (never crashes).
humble_read_file:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $48, %rsp
    leaq 8(%rdi), %rdi
    leaq .Lmode_read(%rip), %rsi
    call fopen
    testq %rax, %rax
    je .Lread_failed
    movq %rax, (%rsp)          # file
    movq %rax, %rdi
    xorl %esi, %esi
    movl $2, %edx              # SEEK_END
    call fseek
    testl %eax, %eax
    jne .Lread_failed_close
    movq (%rsp), %rdi
    call ftell
    cmpq $0, %rax
    jl .Lread_failed_close
    movq %rax, 8(%rsp)         # length
    movq (%rsp), %rdi
    call rewind
    movq 8(%rsp), %rax
    leaq 17(%rax), %rdi
    call malloc
    testq %rax, %rax
    je .Lno_memory
    movq %rax, 16(%rsp)        # new text
    movq 8(%rsp), %rcx
    movq %rcx, (%rax)
    leaq 8(%rax), %rdi
    movq $1, %rsi
    movq 8(%rsp), %rdx
    movq (%rsp), %rcx
    call fread
    cmpq 8(%rsp), %rax
    jne .Lread_failed_close
    movq (%rsp), %rdi
    call fclose
    movq 16(%rsp), %rax
    movq 8(%rsp), %rcx
    movb $0, 8(%rax,%rcx)
    movq %rax, %rsi
    movq $1, %rdi              # worked
    call humble_box
    leave
    ret
.Lread_failed_close:
    movq (%rsp), %rdi
    call fclose
.Lread_failed:
    call humble_file_reason
    movq %rax, %rsi
    xorl %edi, %edi            # failed, with the reason
    call humble_box
    leave
    ret

    # humble_write_file(text, path) -> outcome truth (never crashes).
humble_write_file:
    pushq %rbp
    movq %rsp, %rbp
    andq $-16, %rsp
    subq $48, %rsp
    movq %rdi, (%rsp)          # text
    leaq 8(%rsi), %rdi
    leaq .Lmode_write(%rip), %rsi
    call fopen
    testq %rax, %rax
    je .Lwrite_failed
    movq %rax, 8(%rsp)         # file
    movq (%rsp), %rax
    leaq 8(%rax), %rdi
    movq $1, %rsi
    movq (%rax), %rdx
    movq 8(%rsp), %rcx
    call fwrite
    movq (%rsp), %rcx
    cmpq (%rcx), %rax
    jne .Lwrite_failed_close
    movq 8(%rsp), %rdi
    call fclose
    testl %eax, %eax
    jne .Lwrite_failed
    movq $1, %rsi              # worked: yes
    movq $1, %rdi
    call humble_box
    leave
    ret
.Lwrite_failed_close:
    movq 8(%rsp), %rdi
    call fclose
.Lwrite_failed:
    call humble_file_reason
    movq %rax, %rsi
    xorl %edi, %edi
    call humble_box
    leave
    ret

.Lno_memory:
    leaq .Lmsg_no_memory(%rip), %rdi
    call humble_fail

    .section .rodata
.Lfmt_line:   .asciz "%s\n"
.Lfmt_number: .asciz "%ld\n"
.Lfmt_plain_number: .asciz "%ld"
.Lfmt_text:   .asciz "%.*s\n"
.Lword_yes:   .asciz "yes"
.Lword_no:    .asciz "no"
.Lmsg_divide_by_zero: .asciz "Stopped: tried to divide by zero."
.Lmsg_overflow: .asciz "Stopped: a number grew too big to hold safely."
.Lmsg_no_memory: .asciz "Stopped: out of memory."
.Lfmt_item:   .asciz "Stopped: there is no item %ld in that list: it has %ld item(s), counting from 1.\n"
.Lfmt_letter: .asciz "Stopped: there is no letter %ld in that text: it has %ld letter(s), counting from 1.\n"
.Lmsg_split_empty: .asciz "Stopped: splitting by empty text makes no sense."
.Lmsg_replace_empty: .asciz "Stopped: replacing empty text makes no sense."
.Lmode_read:  .asciz "rb"
.Lmode_write: .asciz "wb"
'''


def compile_source(source, base_dir=None, source_path=None):
    return Compiler(source, base_dir, source_path).compile()


def ownership_report_source(source, base_dir=None, source_path=None):
    return Compiler(source, base_dir, source_path).ownership_report()


def ownership_warnings_source(source, base_dir=None, source_path=None):
    return Compiler(source, base_dir, source_path).ownership_warnings()


# --------------------------------------------------------------------------
# Command line: humble compile|build|run file.hum [-o out]
# --------------------------------------------------------------------------

def build_executable(source, out_path, base_dir=None, source_path=None):
    asm = compile_source(source, base_dir, source_path)
    with tempfile.TemporaryDirectory() as tmp:
        asm_path = os.path.join(tmp, "program.s")
        with open(asm_path, "w", encoding="utf-8") as f:
            f.write(asm)
        result = subprocess.run(["cc", asm_path, "-o", out_path],
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise HumbleError(None, "The assembler refused the program:\n" + result.stderr)


def main(argv):
    if len(argv) < 3 or argv[1] not in ("compile", "build", "run"):
        print("Humble v" + VERSION)
        print("Usage:")
        print("  humble compile program.hum [-o program.s]   # write assembly")
        print("  humble build   program.hum [-o program]     # make an executable")
        print("  humble run     program.hum [-- words...]    # build and run it")
        return 2
    command, path = argv[1], argv[2]
    out = None
    if "-o" in argv:
        out = argv[argv.index("-o") + 1]
    try:
        with open(path, encoding="utf-8") as f:
            source = f.read()
        base_dir = os.path.dirname(os.path.abspath(path))
        if command == "compile" and "--ownership-report" in argv:
            sys.stdout.write(
                ownership_report_source(source, base_dir, path))
            return 0
        for warning in ownership_warnings_source(source, base_dir, path):
            print(warning, file=sys.stderr)
        if command == "compile":
            asm = compile_source(source, base_dir, path)
            if out:
                with open(out, "w", encoding="utf-8") as f:
                    f.write(asm)
            else:
                sys.stdout.write(asm)
            return 0
        if command == "build":
            build_executable(source, out or "program", base_dir, path)
            return 0
        rest = argv[3:]
        if rest[:1] == ["--"]:
            rest = rest[1:]
        with tempfile.TemporaryDirectory() as tmp:
            exe = os.path.join(tmp, "program")
            build_executable(source, exe, base_dir, path)
            return subprocess.run([exe] + rest).returncode
    except HumbleError as err:
        print(str(err), file=sys.stderr)
        return 1
    except FileNotFoundError:
        print(f"I cannot find the file {path!r}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
