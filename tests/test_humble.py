"""Humble v0.1 tests: compile to assembly, assemble+link with cc, run.

Run from the humble/ directory:  python3 -m unittest discover tests
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import humble  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "examples")


def run_source(source, cwd=None, base_dir=None, args=None):
    """Compile Humble source to a native executable and run it."""
    asm = humble.compile_source(source, base_dir=base_dir)
    with tempfile.TemporaryDirectory() as tmp:
        asm_path = os.path.join(tmp, "program.s")
        exe_path = os.path.join(tmp, "program")
        with open(asm_path, "w", encoding="utf-8") as f:
            f.write(asm)
        build = subprocess.run(["cc", asm_path, "-o", exe_path],
                               capture_output=True, text=True)
        if build.returncode != 0:
            raise AssertionError("assembler refused:\n" + build.stderr + "\n" + asm)
        result = subprocess.run([exe_path] + (args or []),
                                capture_output=True, text=True,
                                timeout=10, cwd=cwd)
        return result.returncode, result.stdout, result.stderr


def run_example(name, cwd=None):
    with open(os.path.join(EXAMPLES, name), encoding="utf-8") as f:
        return run_source(f.read(), cwd=cwd)


class ExampleTests(unittest.TestCase):
    def test_hello(self):
        code, out, _ = run_example("hello.hum")
        self.assertEqual((code, out), (0, "Hello, world!\n"))

    def test_greet_with_contract(self):
        code, out, _ = run_example("greet.hum")
        self.assertEqual((code, out), (0, "Hello, Joel\nHello, Joel\n"))

    def test_countdown(self):
        code, out, _ = run_example("countdown.hum")
        self.assertEqual((code, out),
                         (0, "3\n2\n1\nLift off!\nagain\nagain\n"))

    def test_fizzbuzz(self):
        code, out, _ = run_example("fizzbuzz.hum")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(),
                         ["1", "2", "Fizz", "4", "Buzz", "Fizz", "7", "8",
                          "Fizz", "Buzz", "11", "Fizz", "13", "14", "FizzBuzz"])

    def test_safe_divide(self):
        code, out, _ = run_example("safe_divide.hum")
        self.assertEqual((code, out), (0, "5\n2\n"))

    def test_ownership_lend_then_give(self):
        code, out, _ = run_example("ownership.hum")
        self.assertEqual((code, out), (0, "humble!\nhumble!\n"))


class OwnershipReportTests(unittest.TestCase):
    """v0.4 phase 0: --ownership-report measures, never refuses."""

    def test_report_counts_alias_and_stored_lent(self):
        source = (
            "record Node:\n"
            "    children is a list of Node\n"
            "done\n"
            "to add_child a changeable parent as Node and a child as Node:\n"
            "    changeable kids be parent's children\n"
            "    add child to kids\n"
            "done\n"
            "main:\n"
            "    changeable names be a list of \"Joel\"\n"
            "    let same be names\n"
            "    say how many in same\n"
            "done\n")
        report = humble.ownership_report_source(source)
        self.assertIn("bare_alias: 1", report)
        self.assertIn("field_alias: 1", report)
        self.assertIn("stored_lent: 1", report)
        self.assertIn("shared_mutation: 1", report)
        self.assertIn("changeable_param_task: 1", report)
        # Measure only: the same program still compiles.
        self.assertIn(".text", humble.compile_source(source))

    def test_report_ignores_text_alias(self):
        report = humble.ownership_report_source(
            "main:\n"
            "    let name be \"Joel\" + \"!\"\n"
            "    let same be name\n"
            "    say same\n"
            "done\n")
        self.assertIn("total findings: 0", report)

    def test_report_cli_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.hum")
            with open(path, "w", encoding="utf-8") as f:
                f.write("main:\n"
                        "    changeable names be a list of \"Joel\"\n"
                        "    let same be names\n"
                        "    say how many in same\n"
                        "done\n")
            result = subprocess.run(
                [sys.executable, os.path.join(EXAMPLES, "..", "humble"),
                 "compile", path, "--ownership-report"],
                capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("bare_alias: 1", result.stdout)


class PhaseTwoWarningTests(unittest.TestCase):
    """v0.4 phase 2: plain warnings, programs still compile and run."""

    def warnings(self, source):
        # Every warning case must still compile: warn, never refuse.
        self.assertIn(".text", humble.compile_source(source))
        return humble.ownership_warnings_source(source)

    def test_warn_bare_alias(self):
        w = self.warnings(
            "main:\n"
            "    changeable names be a list of \"Joel\"\n"
            "    let same be names\n"
            "    say how many in same\n"
            "done\n")
        self.assertEqual(len(w), 1)
        self.assertIn("Line 3: warning: this will be an error in v0.4: "
                      "'same' would be a second name for the list "
                      "'names'", w[0])
        self.assertIn("'a copy of names'", w[0])

    def test_warn_field_alias(self):
        w = self.warnings(
            "record Address:\n"
            "    city is text\n"
            "done\n"
            "record Person:\n"
            "    home is Address\n"
            "done\n"
            "main:\n"
            "    let joel be a Person with home an Address with "
            "city \"Lake Havasu City\"\n"
            "    let home be joel's home\n"
            "    say home's city\n"
            "done\n")
        self.assertEqual(len(w), 1)
        self.assertIn("'home' would be a second name for the record "
                      "in joel's home", w[0])

    def test_warn_stored_lent(self):
        w = self.warnings(
            "record Node:\n"
            "    children is a list of Node\n"
            "done\n"
            "to add_child a changeable parent as Node and a child "
            "as Node:\n"
            "    changeable kids be parent's children\n"
            "    add child to kids\n"
            "done\n"
            "main:\n"
            "    say \"hi\"\n"
            "done\n")
        self.assertTrue(any("'child' is only lent to this task, so "
                            "it cannot be kept" in x for x in w), w)

    def test_warn_use_after_store(self):
        w = self.warnings(
            "main:\n"
            "    changeable names be a list of \"Joel\"\n"
            "    changeable boxes be an empty list of list of text\n"
            "    add names to boxes\n"
            "    say how many in names\n"
            "done\n")
        self.assertEqual(len(w), 1)
        self.assertIn("'names' is used after being stored on line 4",
                      w[0])

    def test_warn_shared_mutation(self):
        w = self.warnings(
            "main:\n"
            "    changeable names be a list of \"Joel\"\n"
            "    changeable same be names\n"
            "    add \"Erin\" to same\n"
            "    say how many in names\n"
            "done\n")
        self.assertTrue(any("adding to 'same' also changes the "
                            "original" in x for x in w), w)

    def test_warn_return_lent(self):
        w = self.warnings(
            "to identity a items as list of text:\n"
            "    give back items\n"
            "done\n"
            "main:\n"
            "    let names be a list of \"Joel\"\n"
            "    say how many in identity(lend names)\n"
            "done\n")
        self.assertEqual(len(w), 1)
        self.assertIn("gives back 'items', but 'items' is only lent",
                      w[0])

    def test_warn_call_alias_exclusive(self):
        w = self.warnings(
            "to pair a changeable items as list of text and a others "
            "as list of text:\n"
            "    add \"Erin\" to items\n"
            "    say how many in others\n"
            "done\n"
            "main:\n"
            "    changeable names be a list of \"Joel\"\n"
            "    pair(names, lend names)\n"
            "done\n")
        self.assertEqual(len(w), 1)
        self.assertIn("'names' is lent to 'pair', which may change "
                      "it", w[0])

    def test_no_warning_for_text_or_stored_local(self):
        # Text is counted invisibly (D4); storing a local is the
        # future move, legal in v0.4, so neither warns.
        self.assertEqual(humble.ownership_warnings_source(
            "main:\n"
            "    let name be \"Joel\" + \"!\"\n"
            "    let same be name\n"
            "    changeable names be a list of \"Joel\"\n"
            "    changeable boxes be an empty list of list of text\n"
            "    add names to boxes\n"
            "    say same\n"
            "done\n"), [])

    def test_warning_cli_stderr_and_still_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.hum")
            with open(path, "w", encoding="utf-8") as f:
                f.write("main:\n"
                        "    changeable names be a list of \"Joel\"\n"
                        "    let same be names\n"
                        "    say how many in same\n"
                        "done\n")
            exe = os.path.join(EXAMPLES, "..", "humble")
            built = subprocess.run(
                [sys.executable, exe, "compile", path, "-o",
                 os.path.join(tmp, "p.s")],
                capture_output=True, text=True, timeout=10)
            self.assertEqual(built.returncode, 0, built.stderr)
            self.assertIn("warning: this will be an error in v0.4",
                          built.stderr)
            ran = subprocess.run([sys.executable, exe, "run", path],
                                 capture_output=True, text=True,
                                 timeout=10)
            self.assertEqual(ran.returncode, 0, ran.stderr)
            self.assertEqual(ran.stdout, "1\n")
            self.assertIn("warning:", ran.stderr)

    def test_examples_and_corpus_zero_warnings(self):
        import glob
        root = os.path.join(EXAMPLES, "..")
        offenders = []
        with open(os.path.join(EXAMPLES, "manifest.json"),
                  encoding="utf-8") as f:
            paths = [os.path.join(EXAMPLES, e["file"])
                     for e in json.load(f) if not e.get("module_only")]
        paths += sorted(glob.glob(
            os.path.join(root, "corpus/humble100/*.hum")))
        for path in paths:
            if True:
                with open(path, encoding="utf-8") as f:
                    source = f.read()
                base = os.path.dirname(os.path.abspath(path))
                for warning in humble.ownership_warnings_source(
                        source, base_dir=base, source_path=path):
                    offenders.append(
                        f"{os.path.relpath(path, root)}: {warning}")
        self.assertEqual(offenders, [])

    def test_book_docs_wiki_zero_warnings_except_taught(self):
        # One snippet teaches the pattern on purpose and quotes
        # its warning in the prose: ch11 shared names. (Ch12's
        # nested-home snippet was resolved in phase 3 by reading
        # through the owner: joel's home's city.)
        sys.path.insert(0, os.path.dirname(__file__))
        from test_examples import book_programs
        taught = {"let same be names"}
        seen_taught = set()
        offenders = []
        for page, _i, source, _expected in book_programs():
            warnings = humble.ownership_warnings_source(source)
            marker = next((m for m in taught if m in source), None)
            if marker and page.startswith("book/"):
                seen_taught.add(marker)
                self.assertEqual(len(warnings), 1, (page, warnings))
                with open(os.path.join(EXAMPLES, "..", page),
                          encoding="utf-8") as f:
                    self.assertIn(warnings[0], f.read(),
                                  f"{page} must quote its warning")
            elif warnings:
                offenders.append((page, warnings))
        self.assertEqual(seen_taught, taught)
        self.assertEqual(offenders, [])


class PhaseOneFreeingTests(unittest.TestCase):
    """v0.4 phase 1: free provably single-owner values, no new errors."""

    def test_owned_locals_freed_at_block_end(self):
        source = (
            "main:\n"
            "    repeat 2 times:\n"
            "        let joined be \"hello\" + \" world\"\n"
            "        let numbers be a list of 1, 2, 3\n"
            "        say joined\n"
            "        say how many in numbers\n"
            "    done\n"
            "done\n")
        asm = humble.compile_source(source)
        self.assertIn("call humble_free_value  # free joined", asm)
        self.assertIn("call humble_free_list  # free numbers", asm)
        code, out, _ = run_source(source)
        self.assertEqual((code, out),
                         (0, "hello world\n3\nhello world\n3\n"))

    def test_shared_or_escaping_value_is_not_freed(self):
        source = (
            "to count a items as list of number:\n"
            "    give back how many in items\n"
            "done\n"
            "main:\n"
            "    changeable names be a list of 1, 2\n"
            "    let same be names\n"
            "    add 3 to names\n"
            "    say how many in same\n"
            "    say count(names)\n"
            "done\n")
        asm = humble.compile_source(source)
        self.assertNotIn("# free names", asm)
        code, out, _ = run_source(source)
        self.assertEqual((code, out), (0, "3\n3\n"))

    def test_set_frees_old_owned_value_and_literal_is_immortal(self):
        source = (
            "main:\n"
            "    changeable word be \"hi\" + \"!\"\n"
            "    set word to word + \"?\"\n"
            "    say word\n"
            "    set word to \"literal\"\n"
            "    say word\n"
            "done\n")
        asm = humble.compile_source(source)
        # Two set-frees (joined, then joined again); the literal
        # installed last is never freed.
        self.assertEqual(asm.count("# free word (set to a fresh value"), 2)
        self.assertNotIn("# free word (end of its block", asm)
        code, out, _ = run_source(source)
        self.assertEqual((code, out), (0, "hi!?\nliteral\n"))

    def test_branch_set_from_literal_never_frees_literal(self):
        # Regression: set inside a branch may not run, so the name
        # may still hold the literal at the next set. It must not
        # become "owned" (freeing a literal crashes).
        source = (
            "main:\n"
            "    changeable params_text be \"\"\n"
            "    if params_text is not empty:\n"
            "        set params_text to params_text + \", \"\n"
            "    done\n"
            "    set params_text to params_text + \"name\"\n"
            "    say params_text\n"
            "done\n")
        asm = humble.compile_source(source)
        self.assertNotIn("# free params_text", asm)
        code, out, _ = run_source(source)
        self.assertEqual((code, out), (0, "name\n"))

    def test_early_give_back_frees_owned_locals(self):
        source = (
            "to measure a word as text:\n"
            "    let joined be word + \"!\"\n"
            "    if length of joined is more than 3:\n"
            "        give back length of joined\n"
            "    done\n"
            "    give back 0\n"
            "done\n"
            "main:\n"
            "    say measure(\"hello\")\n"
            "    say measure(\"hi\")\n"
            "done\n")
        asm = humble.compile_source(source)
        self.assertIn("# free joined (give back; joined owned it)", asm)
        code, out, _ = run_source(source)
        self.assertEqual((code, out), (0, "6\n0\n"))

    def test_say_joined_text_temporary_freed(self):
        asm = humble.compile_source(
            "main:\n    say \"a\" + \"b\"\ndone\n")
        self.assertIn("free the joined text (said once)", asm)

    def test_no_leaks_under_address_sanitizer(self):
        source = (
            "record Point:\n"
            "    x is a number\n"
            "    y is a number\n"
            "done\n"
            "main:\n"
            "    changeable total be 0\n"
            "    repeat 200 times:\n"
            "        let joined be \"hello\" + \" world\"\n"
            "        let numbers be a list of 1, 2, 3\n"
            "        let point be a Point with x 1 and y 2\n"
            "        let maybe_number as maybe number be some 42\n"
            "        set total to total + length of joined"
            " + how many in numbers + point's x\n"
            "    done\n"
            "    say total\n"
            "done\n")
        asm = humble.compile_source(source)
        with tempfile.TemporaryDirectory() as tmp:
            asm_path = os.path.join(tmp, "program.s")
            exe_path = os.path.join(tmp, "program")
            with open(asm_path, "w", encoding="utf-8") as f:
                f.write(asm)
            build = subprocess.run(
                ["cc", "-fsanitize=address", "-g", asm_path,
                 "-o", exe_path], capture_output=True, text=True)
            if build.returncode != 0:
                self.skipTest("address sanitizer unavailable: "
                              + build.stderr[:200])
            env = dict(os.environ, ASAN_OPTIONS="detect_leaks=1")
            result = subprocess.run([exe_path], capture_output=True,
                                    text=True, timeout=30, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "3000\n")
            self.assertNotIn("LeakSanitizer", result.stderr)


class PhaseThreeOwnershipTests(unittest.TestCase):
    """v0.4 phase 3: given, a copy of, through-owner forms, and
    the self-hosted compiler rewritten to zero warnings. Warnings
    are still warnings; phase 4 turns them into errors."""

    def test_selfhost_zero_ownership_warnings(self):
        root = os.path.join(EXAMPLES, "..")
        for name in ("compiler.hum", "parser.hum", "lexer.hum"):
            path = os.path.join(root, "selfhost", name)
            with open(path, encoding="utf-8") as f:
                source = f.read()
            warnings = humble.ownership_warnings_source(
                source, base_dir=os.path.dirname(path),
                source_path=path)
            self.assertEqual(warnings, [], name)

    def test_given_parameter_keeps_the_value(self):
        code, out, _ = run_source(
            "record Node:\n"
            "    children is a list of Node\n"
            "done\n"
            "to add_child a changeable parent as Node and a given "
            "child as Node:\n"
            "    add child to parent's children\n"
            "done\n"
            "main:\n"
            "    changeable kids be an empty list of Node\n"
            "    changeable root be a Node with children kids\n"
            "    changeable leaf_kids be an empty list of Node\n"
            "    let leaf be a Node with children leaf_kids\n"
            "    add_child(root, give leaf)\n"
            "    say how many in root's children\n"
            "done\n")
        self.assertEqual((code, out), (0, "1\n"))
        self.assertEqual(humble.ownership_warnings_source(
            "record Node:\n"
            "    children is a list of Node\n"
            "done\n"
            "to add_child a changeable parent as Node and a given "
            "child as Node:\n"
            "    add child to parent's children\n"
            "done\n"
            "main:\n"
            "    say \"hi\"\n"
            "done\n"), [])

    def test_given_parameter_refuses_plain_or_lent_name(self):
        header = (
            "to keep a given items as list of text:\n"
            "    say how many in items\n"
            "done\n"
            "main:\n"
            "    changeable names be a list of \"Joel\"\n")
        for call in ("keep(names)\n", "keep(lend names)\n"):
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(header + "    " + call + "done\n")
            self.assertIn("keeps items, so it must be given, not lent",
                          str(caught.exception))
            self.assertIn("'give names'", str(caught.exception))
            self.assertIn("'a copy of names'", str(caught.exception))
        # A fresh value and a copy are both fine to give.
        code, out, _ = run_source(
            header +
            "    keep(a copy of names)\n"
            "    keep(a list of \"Erin\")\n"
            "    say how many in names\n"
            "done\n")
        self.assertEqual((code, out), (0, "1\n1\n1\n"))

    def test_given_is_not_a_reserved_word(self):
        # Corpus p098 uses `given` as a plain name; the header
        # phrase is contextual, so that keeps working.
        code, out, _ = run_source(
            "main:\n"
            "    let given be 41\n"
            "    say given + 1\n"
            "done\n")
        self.assertEqual((code, out), (0, "42\n"))

    def test_copy_of_is_deep(self):
        code, out, _ = run_source(
            "record Address:\n"
            "    city is text\n"
            "done\n"
            "record Person:\n"
            "    home is Address\n"
            "    tags is a list of text\n"
            "done\n"
            "main:\n"
            "    changeable joel be a Person with home (an Address "
            "with city \"Lake\") and tags a list of \"a\"\n"
            "    changeable same be a copy of joel\n"
            "    add \"b\" to same's tags\n"
            "    set same's home's city to \"Elsewhere\"\n"
            "    say joel's home's city\n"
            "    say same's home's city\n"
            "    say how many in joel's tags\n"
            "    say how many in same's tags\n"
            "    changeable names be a list of \"Joel\"\n"
            "    changeable copied be a copy of names\n"
            "    add \"Erin\" to copied\n"
            "    say how many in names\n"
            "    say how many in copied\n"
            "done\n")
        self.assertEqual((code, out),
                         (0, "Lake\nElsewhere\n1\n2\n1\n2\n"))

    def test_copy_of_maybe_outcome_and_text(self):
        code, out, _ = run_source(
            "main:\n"
            "    let boxed as maybe list of text be some a list "
            "of \"a\"\n"
            "    changeable copied_box be a copy of boxed\n"
            "    when copied_box is:\n"
            "        some items:\n"
            "            say how many in items\n"
            "        nothing:\n"
            "            say \"none\"\n"
            "    done\n"
            "    let outcome_value as outcome text be failed \"nope\"\n"
            "    let copied_result be a copy of outcome_value\n"
            "    when copied_result is:\n"
            "        worked word:\n"
            "            say word\n"
            "        failed reason:\n"
            "            say reason\n"
            "    done\n"
            "    let greeting be \"hi\" + \"!\"\n"
            "    let copied_greeting be a copy of greeting\n"
            "    say copied_greeting\n"
            "done\n")
        self.assertEqual((code, out), (0, "1\nnope\nhi!\n"))

    def test_nested_field_read_and_through_owner_forms(self):
        code, out, _ = run_source(
            "record Address:\n"
            "    city is text\n"
            "done\n"
            "record Person:\n"
            "    home is Address\n"
            "    tags is a list of text\n"
            "done\n"
            "main:\n"
            "    changeable joel be a Person with home (an Address "
            "with city \"Lake\") and tags an empty list of text\n"
            "    add \"a\" to joel's tags\n"
            "    say joel's home's city\n"
            "    say how many in joel's tags\n"
            "    changeable rows be a list of a list of \"x\"\n"
            "    add \"y\" to item 1 in rows\n"
            "    say how many in item 1 in rows\n"
            "    changeable people be a list of joel\n"
            "    set the city of the home of item 1 in people to "
            "\"Moved\"\n"
            "    say joel's home's city\n"
            "done\n")
        self.assertEqual((code, out), (0, "Lake\n1\n2\nMoved\n"))

    def test_through_owner_needs_changeable_root(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                "record Bag:\n"
                "    items is a list of text\n"
                "done\n"
                "main:\n"
                "    let bag be a Bag with items an empty list "
                "of text\n"
                "    add \"x\" to bag's items\n"
                "done\n")
        self.assertIn("not changeable", str(caught.exception))



class LanguageTests(unittest.TestCase):
    def test_arithmetic_precedence_and_remainder(self):
        code, out, _ = run_source(
            "main:\n say 2 + 3 * 4\n say (2 + 3) * 4\n say 17 % 5\n"
            " say 17 / 5\n say 0 - 7\n done\n".replace(" done", "done"))
        self.assertEqual((code, out), (0, "14\n20\n2\n3\n-7\n"))

    def test_text_join_compare_length_contains(self):
        code, out, _ = run_source(
            'main:\n'
            ' let word be "hum" + "ble"\n'
            ' say word\n'
            ' say word is "humble"\n'
            ' say word is not "proud"\n'
            ' say length of word\n'
            ' say word contains "umb"\n'
            ' say word starts with "hum"\n'
            'done\n')
        self.assertEqual((code, out),
                         (0, "humble\nyes\nyes\n6\nyes\nyes\n"))

    def test_if_otherwise_and_logic(self):
        code, out, _ = run_source(
            "main:\n"
            " changeable n be 7\n"
            " if n is more than 5 and not n is 8:\n"
            "  say \"big\"\n"
            " otherwise:\n"
            "  say \"small\"\n"
            " done\n"
            " if n is less than 5 or n is 7:\n"
            "  say \"seven-ish\"\n"
            " done\n"
            "done\n")
        self.assertEqual((code, out), (0, "big\nseven-ish\n"))

    def test_repeat_times_as_and_recursion(self):
        code, out, _ = run_source(
            "to factorial a number:\n"
            " if number is at most 1:\n"
            "  give back 1\n"
            " done\n"
            " give back number * factorial(number - 1)\n"
            "done\n"
            "main:\n"
            " say factorial(5)\n"
            " repeat 3 times as i:\n"
            "  say i\n"
            " done\n"
            "done\n")
        self.assertEqual((code, out), (0, "120\n0\n1\n2\n"))

    def test_multiple_parameters_and_type_notes(self):
        code, out, _ = run_source(
            "to add a first and a second:\n"
            " give back first + second\n"
            "done\n"
            "to label a word as text:\n"
            " give back \"[\" + word + \"]\"\n"
            "done\n"
            "main:\n say add(20, 22)\n say label(\"ok\")\ndone\n")
        self.assertEqual((code, out), (0, "42\n[ok]\n"))

    def test_assembly_is_commented_and_native(self):
        asm = humble.compile_source('main:\n say "hi"\ndone\n')
        self.assertIn("# Assembly made by the Humble compiler", asm)
        self.assertIn("main:", asm)
        self.assertIn("call humble_say_text", asm)
        self.assertNotIn("interpreter", asm.lower().replace(
            "there is no interpreter", ""))

    def test_deterministic_output(self):
        source = 'main:\n say "same every time"\ndone\n'
        self.assertEqual(humble.compile_source(source),
                         humble.compile_source(source))


class ContractTests(unittest.TestCase):
    def test_needs_proven_at_compile_time(self):
        asm = humble.compile_source(
            "to divide a top by a bottom:\n"
            " needs bottom is not 0\n"
            " give back top / bottom\n"
            "done\n"
            "main:\n say divide(10, 2)\ndone\n")
        self.assertIn("contract proven at compile time: needs bottom is not 0",
                      asm)

    def test_needs_runtime_check_inserted_when_unproven(self):
        asm = humble.compile_source(
            "to divide a top by a bottom:\n"
            " needs bottom is not 0\n"
            " give back top / bottom\n"
            "done\n"
            "main:\n changeable b be 2\n say divide(10, b)\ndone\n")
        self.assertIn("contract checked at run time: needs bottom is not 0",
                      asm)

    def test_needs_violation_fails_at_runtime(self):
        code, out, err = run_source(
            "to divide a top by a bottom:\n"
            " needs bottom is not 0\n"
            " give back top / bottom\n"
            "done\n"
            "main:\n changeable b be 0\n say divide(10, b)\ndone\n")
        self.assertNotEqual(code, 0)
        self.assertIn("Contract broken in divide: needs bottom is not 0", err)

    def test_promises_violation_fails_at_runtime(self):
        code, out, err = run_source(
            "to double a number:\n"
            " promises the result is more than 100\n"
            " give back number * 2\n"
            "done\n"
            "main:\n changeable n be 3\n say double(n)\ndone\n")
        self.assertNotEqual(code, 0)
        self.assertIn("Contract broken in double: promises", err)

    def test_promises_proven_by_prefix(self):
        with open(os.path.join(EXAMPLES, "greet.hum"), encoding="utf-8") as f:
            asm = humble.compile_source(f.read())
        self.assertIn("contract proven at compile time: promises", asm)
        self.assertIn("contract proven at compile time: needs", asm)


class SafetyTests(unittest.TestCase):
    def assert_plain_error(self, source, fragment):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(source)
        self.assertIn(fragment, str(caught.exception))
        self.assertRegex(str(caught.exception), r"^Line \d+: ")

    def test_reassign_immutable_is_error(self):
        self.assert_plain_error(
            "main:\n let count be 1\n set count to 2\ndone\n",
            "'count' is not changeable")

    def test_set_parameter_is_error(self):
        self.assert_plain_error(
            "to bump a number:\n set number to number + 1\n give back number\ndone\n"
            "main:\n say bump(1)\ndone\n",
            "'number' is a parameter")

    def test_use_after_give_is_error(self):
        self.assert_plain_error(
            "to shout a word:\n give back word + \"!\"\ndone\n"
            "main:\n let name be \"hi\"\n say shout(give name)\n say name\ndone\n",
            "'name' was already given away")

    def test_lend_keeps_value_usable(self):
        code, out, _ = run_source(
            "to shout a word:\n give back word + \"!\"\ndone\n"
            "main:\n let name be \"hi\"\n say shout(lend name)\n say name\ndone\n")
        self.assertEqual((code, out), (0, "hi!\nhi\n"))

    def test_undefined_name_is_error(self):
        self.assert_plain_error(
            "main:\n say missing\ndone\n",
            "I do not know any value called 'missing'")

    def test_undefined_task_is_error(self):
        self.assert_plain_error(
            "main:\n say vanish(1)\ndone\n",
            "I do not know any instructions called 'vanish'")

    def test_number_text_mismatch_is_error(self):
        self.assert_plain_error(
            "main:\n say 1 + \"one\"\ndone\n",
            "I cannot add number and text")

    def test_compare_mismatch_is_error(self):
        self.assert_plain_error(
            "main:\n if 1 is \"one\":\n  say \"same\"\n done\ndone\n",
            "I cannot compare number with text")

    def test_if_needs_truth(self):
        self.assert_plain_error(
            "main:\n if 1:\n  say \"yes\"\n done\ndone\n",
            "needs a yes/no answer")

    def test_divide_by_zero_checked_at_runtime(self):
        code, out, err = run_source(
            "main:\n changeable zero be 0\n say 10 / zero\ndone\n")
        self.assertNotEqual(code, 0)
        self.assertIn("divide by zero", err)

    def test_overflow_checked_at_runtime(self):
        code, out, err = run_source(
            "main:\n say 9223372036854775807 + 1\ndone\n")
        self.assertNotEqual(code, 0)
        self.assertIn("too big", err)

    def test_multiply_overflow_checked_at_runtime(self):
        code, out, err = run_source(
            "main:\n changeable big be 3037000500\n say big * big\ndone\n")
        self.assertNotEqual(code, 0)
        self.assertIn("too big", err)

    def test_missing_done_is_plain_error(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source("main:\n say \"hi\"\n")
        self.assertIn("done", str(caught.exception))

    def test_wrong_argument_count_is_error(self):
        self.assert_plain_error(
            "to add a first and a second:\n give back first + second\ndone\n"
            "main:\n say add(1)\ndone\n",
            "'add' needs 2 value(s) but got 1")


class ListTests(unittest.TestCase):
    def assert_plain_error(self, source, fragment):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(source)
        self.assertIn(fragment, str(caught.exception))
        self.assertRegex(str(caught.exception), r"^Line \d+: ")

    def test_lists_example(self):
        code, out, _ = run_example("lists.hum")
        self.assertEqual((code, out),
                         (0, "3\nJoel\nErin\nJoel\nErin\nAngel\n42\n"))

    def test_list_basics_one_based(self):
        code, out, _ = run_source(
            "main:\n"
            " changeable scores be a list of 10, 20, 30\n"
            " add 40 to scores\n"
            " say how many in scores\n"
            " say item 1 in scores\n"
            " say the last of scores\n"
            " say scores contains 20\n"
            " say scores contains 99\n"
            " say scores is empty\n"
            "done\n")
        self.assertEqual((code, out), (0, "4\n10\n40\nyes\nno\nno\n"))

    def test_empty_list_and_grow(self):
        code, out, _ = run_source(
            "main:\n"
            " changeable names be an empty list of text\n"
            " say names is empty\n"
            " add \"Joel\" to names\n"
            " say the first of names\n"
            "done\n")
        self.assertEqual((code, out), (0, "yes\nJoel\n"))

    def test_list_as_parameter_and_return_with_ownership(self):
        code, out, _ = run_source(
            "to doubled a numbers as list of number:\n"
            " changeable out be an empty list of number\n"
            " for each n in numbers:\n"
            "  add n * 2 to out\n"
            " done\n"
            " give back out\n"
            "done\n"
            "main:\n"
            " let numbers be a list of 1, 2, 3\n"
            " let bigger be doubled(lend numbers)\n"
            " say how many in numbers\n"
            " say item 3 in bigger\n"
            "done\n")
        self.assertEqual((code, out), (0, "3\n6\n"))

    def test_mixed_list_is_plain_error(self):
        self.assert_plain_error(
            'main:\n let things be a list of 1, "two"\ndone\n',
            "A list holds one kind of value")

    def test_add_wrong_kind_is_plain_error(self):
        self.assert_plain_error(
            'main:\n changeable names be a list of "Joel"\n add 7 to names\ndone\n',
            "cannot be added")

    def test_add_to_immutable_is_plain_error(self):
        self.assert_plain_error(
            'main:\n let names be a list of "Joel"\n add "Erin" to names\ndone\n',
            "not changeable")

    def test_add_to_parameter_hints_task_header(self):
        self.assert_plain_error(
            'to grow items as list of text:\n add "Angel" to items\ndone\n'
            'main:\n changeable names be a list of "Joel"\n grow(names)\ndone\n',
            "declare it changeable in the task header, like: "
            "to grow a changeable items as list of text:")

    def test_set_parameter_hints_task_header(self):
        self.assert_plain_error(
            'to double a number:\n set number to number * 2\n'
            ' give back number\ndone\n'
            'main:\n say double(3)\ndone\n',
            "'number' is a parameter, so it cannot be set. If this task "
            "should change it, declare it changeable in the task header, "
            "like: to change a changeable number as number:")

    def test_set_field_parameter_hints_task_header(self):
        self.assert_plain_error(
            'record Account:\n balance is number\ndone\n'
            'to deposit an amount in an account as Account:\n'
            " set account's balance to account's balance + amount\ndone\n"
            'main:\n changeable mine be an Account with balance 10\n'
            ' deposit(5, mine)\ndone\n',
            "'account' is a parameter, so its field 'balance' cannot be "
            "set. If this task should change it, declare it changeable "
            "in the task header, like: to change a changeable account "
            "as Account:")

    def test_item_out_of_range_compile_time_when_known(self):
        self.assert_plain_error(
            'main:\n let names be a list of "Joel", "Erin"\n say item 3 in names\ndone\n',
            "There is no item 3")

    def test_item_zero_is_plain_error(self):
        self.assert_plain_error(
            'main:\n let names be a list of "Joel"\n say item 0 in names\ndone\n',
            "counting from 1")

    def test_item_out_of_range_checked_at_runtime(self):
        code, out, err = run_source(
            "main:\n"
            " changeable names be a list of \"Joel\", \"Erin\"\n"
            " changeable which be 5\n"
            " say item which in names\n"
            "done\n")
        self.assertNotEqual(code, 0)
        self.assertIn("there is no item 5 in that list: it has 2 item(s)", err)

    def test_say_whole_list_is_plain_error(self):
        self.assert_plain_error(
            'main:\n let names be a list of "Joel"\n say names\ndone\n',
            "cannot be said at once")

    def test_use_after_give_list_is_error(self):
        self.assert_plain_error(
            "to count a names as list of text:\n give back how many in names\ndone\n"
            'main:\n let names be a list of "Joel"\n say count(give names)\n'
            " say how many in names\ndone\n",
            "already given away")

    def test_list_contract_runtime_check(self):
        code, out, err = run_source(
            "to first_name a names as list of text:\n"
            " needs how many in names is more than 0\n"
            " give back the first of names\n"
            "done\n"
            "main:\n"
            " changeable names be an empty list of text\n"
            " say first_name(names)\n"
            "done\n")
        self.assertNotEqual(code, 0)
        self.assertIn("Contract broken in first_name: needs how many in names", err)


class TextTests(unittest.TestCase):
    def assert_plain_error(self, source, fragment):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(source)
        self.assertIn(fragment, str(caught.exception))

    def test_text_example(self):
        code, out, _ = run_example("text.hum")
        self.assertEqual((code, out), (0,
            "humble\nHUMBLE\nloud\nh\ne\numb\n3\n"
            "Joel and Erin and Angel\ndog and dog\n"))

    def test_split_keeps_empty_pieces_and_join_round_trip(self):
        code, out, _ = run_source(
            "main:\n"
            ' let parts be split "a,,b," by ","\n'
            " say how many in parts\n"
            ' say join parts with ","\n'
            ' say item 2 in parts is empty\n'
            "done\n")
        self.assertEqual((code, out), (0, "4\na,,b,\nyes\n"))

    def test_letter_and_slice_bounds_compile_time_when_known(self):
        self.assert_plain_error(
            'main:\n say letter 7 of "humble"\ndone\n',
            "There is no letter 7")
        self.assert_plain_error(
            'main:\n say letters 2 to 9 of "humble"\ndone\n',
            "letters up to 9 do not exist")

    def test_letter_bounds_checked_at_runtime(self):
        code, out, err = run_source(
            "main:\n"
            ' changeable word be "hi"\n'
            " changeable which be 5\n"
            " say letter which of word\n"
            "done\n")
        self.assertNotEqual(code, 0)
        self.assertIn("there is no letter 5 in that text: it has 2 letter(s)", err)

    def test_slice_bounds_checked_at_runtime(self):
        code, out, err = run_source(
            "main:\n"
            ' changeable word be "hi"\n'
            " changeable up_to be 9\n"
            " say letters 1 to up_to of word\n"
            "done\n")
        self.assertNotEqual(code, 0)
        self.assertIn("there is no letter 9", err)

    def test_empty_slice_and_trim_all_spaces(self):
        code, out, _ = run_source(
            "main:\n"
            ' say letters 3 to 2 of "hi" is empty\n'
            ' say trim "   " is empty\n'
            "done\n")
        self.assertEqual((code, out), (0, "yes\nyes\n"))

    def test_split_by_empty_is_plain_error(self):
        self.assert_plain_error(
            'main:\n let parts be split "abc" by ""\ndone\n',
            "Splitting by empty text")

    def test_join_needs_list_of_text(self):
        self.assert_plain_error(
            'main:\n say join a list of 1, 2 with ", "\ndone\n',
            "Join works on a list of text")

    def test_replace_and_case_in_task_with_contract(self):
        code, out, _ = run_source(
            "to shout a word as text:\n"
            ' needs word is not empty\n'
            ' promises the result starts with "HEY"\n'
            ' give back "HEY " + upper case of word\n'
            "done\n"
            'main:\n say shout("joel")\ndone\n')
        self.assertEqual((code, out), (0, "HEY JOEL\n"))


class ChoiceMaybeOutcomeTests(unittest.TestCase):
    def assert_plain_error(self, source, fragment):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(source)
        self.assertIn(fragment, str(caught.exception))

    def test_choices_example(self):
        code, out, _ = run_example("choices.hum")
        self.assertEqual((code, out),
                         (0, "green\ngo\nfound Erin\ncannot divide by zero\n"))

    def test_choice_equality_and_qualified_case(self):
        code, out, _ = run_source(
            "choice Colour:\n red\n green\ndone\n"
            "main:\n"
            " let favourite be Colour.red\n"
            " say favourite is red\n"
            " say favourite is green\n"
            "done\n")
        self.assertEqual((code, out), (0, "yes\nno\n"))

    def test_when_missing_case_names_it(self):
        self.assert_plain_error(
            "choice Colour:\n red\n green\n blue\ndone\n"
            "main:\n let favourite be red\n"
            " when favourite is:\n"
            "  red:\n   say \"warm\"\n"
            "  green:\n   say \"go\"\n"
            " done\ndone\n",
            "missing 'blue'")

    def test_when_unknown_and_duplicate_case(self):
        self.assert_plain_error(
            "choice Colour:\n red\n green\ndone\n"
            "main:\n let favourite be red\n"
            " when favourite is:\n"
            "  red:\n   say \"warm\"\n"
            "  purple:\n   say \"hmm\"\n"
            " done\ndone\n",
            "'purple' is not a case")
        self.assert_plain_error(
            "choice Colour:\n red\n green\ndone\n"
            "main:\n let favourite be red\n"
            " when favourite is:\n"
            "  red:\n   say \"warm\"\n"
            "  red:\n   say \"again\"\n"
            "  green:\n   say \"go\"\n"
            " done\ndone\n",
            "handled twice")

    def test_maybe_nothing_with_kind_note_and_predicates(self):
        code, out, _ = run_source(
            "main:\n"
            " let name as maybe text be nothing\n"
            " say name is nothing\n"
            " say name is some\n"
            " changeable other as maybe number be some 7\n"
            " set other to nothing\n"
            " say other is nothing\n"
            "done\n")
        self.assertEqual((code, out), (0, "yes\nno\nyes\n"))

    def test_nothing_without_kind_is_plain_error(self):
        self.assert_plain_error(
            "main:\n let name be nothing\ndone\n",
            "let name as maybe text be")

    def test_when_maybe_missing_nothing_is_error(self):
        self.assert_plain_error(
            "main:\n let name as maybe text be some \"Joel\"\n"
            " when name is:\n"
            "  some found:\n   say found\n"
            " done\ndone\n",
            "missing 'nothing'")

    def test_outcome_worked_failed_predicates(self):
        code, out, _ = run_source(
            "to halve a number:\n"
            " if number is 0:\n"
            '  give back failed "nothing to halve"\n'
            " done\n"
            " give back worked number / 2\n"
            "done\n"
            "main:\n"
            " say halve(10) worked\n"
            " say halve(0) failed\n"
            "done\n")
        self.assertEqual((code, out), (0, "yes\nyes\n"))

    def test_say_maybe_is_plain_error(self):
        self.assert_plain_error(
            'main:\n let name as maybe text be some "Joel"\n say name\ndone\n',
            "might not hold a value")

    def test_say_maybe_and_outcome_articles(self):
        self.assert_plain_error(
            'main:\n let name as maybe text be some "Joel"\n say name\ndone\n',
            "A maybe text might not hold a value")
        self.assert_plain_error(
            'main:\n let contents be read the file "nope.txt"\n'
            ' say contents\ndone\n',
            "An outcome text might not hold a value")

    def test_filler_word_cannot_be_parameter_name(self):
        self.assert_plain_error(
            "to copy from from to to:\n give back from\ndone\n"
            "main:\n say copy(1, 2)\ndone\n",
            "'from' is a filler word in task headers")

    def test_maybe_as_parameter(self):
        code, out, _ = run_source(
            "to greet a name as maybe text:\n"
            " when name is:\n"
            '  some person:\n   give back "Hello, " + person\n'
            '  nothing:\n   give back "Hello, stranger"\n'
            " done\n"
            "done\n"
            'main:\n say greet(some "Joel")\n say greet(nothing)\ndone\n')
        self.assertEqual((code, out), (0, "Hello, Joel\nHello, stranger\n"))


class FileTests(unittest.TestCase):
    def test_files_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = run_example("files.hum", cwd=tmp)
            self.assertEqual((code, out), (0,
                "written\nhello from Humble\n"
                "could not read: No such file or directory\n"))
            with open(os.path.join(tmp, "humble-example.txt")) as f:
                self.assertEqual(f.read(), "hello from Humble")

    def test_write_then_read_round_trip_with_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = run_source(
                "main:\n"
                ' let written be write "one\\ntwo" to the file "notes.txt"\n'
                " say written worked\n"
                ' let contents be read the file "notes.txt"\n'
                " when contents is:\n"
                "  worked text:\n"
                '   let lines be split text by "\\n"\n'
                "   say how many in lines\n"
                "   say item 2 in lines\n"
                "  failed problem:\n"
                "   say problem\n"
                " done\n"
                "done\n", cwd=tmp)
            self.assertEqual((code, out), (0, "yes\n2\ntwo\n"))

    def test_read_missing_is_outcome_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run_source(
                "main:\n"
                ' let contents be read the file "missing.txt"\n'
                " say contents failed\n"
                "done\n", cwd=tmp)
            self.assertEqual((code, out, err), (0, "yes\n", ""))

    def test_write_to_missing_folder_is_outcome(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = run_source(
                "main:\n"
                ' let written be write "x" to the file "no-folder/x.txt"\n'
                " say written failed\n"
                "done\n", cwd=tmp)
            self.assertEqual((code, out), (0, "yes\n"))

    def test_bare_write_must_be_checked(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                'main:\n write "x" to the file "x.txt"\ndone\n')
        self.assertIn("outcome must be looked at", str(caught.exception))


class RecordTests(unittest.TestCase):
    PERSON = ("record Person:\n"
              " name is text\n"
              " age is a number\n"
              "done\n")

    def test_records_example(self):
        code, out, _ = run_example("records.hum")
        self.assertEqual((code, out), (0, "Joel\n40\n41\nHello, Joel\n"
                                          "Joel\n2\nErin\n0\n"))

    def test_record_fields_both_readings_and_set(self):
        code, out, _ = run_source(
            self.PERSON +
            "main:\n"
            ' changeable joel be a Person with age 40 and name "Joel"\n'
            " say joel's name\n"
            " say the age of joel\n"
            " set the age of joel to 41\n"
            " say joel's age\n"
            "done\n")
        self.assertEqual((code, out), (0, "Joel\n40\n41\n"))

    def test_record_as_parameter_return_and_list(self):
        code, out, _ = run_source(
            self.PERSON +
            "to make a name:\n"
            " give back a Person with name name and age 1\n"
            "done\n"
            "to describe a person as Person:\n"
            " give back person's name\n"
            "done\n"
            "main:\n"
            ' let people be a list of make("Joel"), make("Erin")\n'
            " for each person in people:\n"
            "  say describe(lend person)\n"
            " done\n"
            "done\n")
        self.assertEqual((code, out), (0, "Joel\nErin\n"))

    def test_record_field_kinds_list_maybe_choice(self):
        code, out, _ = run_source(
            "choice Colour:\n red\n blue\ndone\n"
            "record Person:\n"
            " name is text\n"
            " favourite is Colour\n"
            " tags is a list of text\n"
            " nickname is maybe text\n"
            "done\n"
            "main:\n"
            ' let joel be a Person with name "Joel" and favourite blue '
            'and tags a list of "a", "b" and nickname some "Jo"\n'
            " say joel's favourite\n"
            " say how many in joel's tags\n"
            " when joel's nickname is:\n"
            "  some nick:\n   say nick\n"
            "  nothing:\n   say \"none\"\n"
            " done\n"
            "done\n")
        self.assertEqual((code, out), (0, "blue\n2\nJo\n"))

    def test_record_missing_extra_wrong_kind_name_the_field(self):
        for body, needle in [
                ('let p be a Person with name "Joel"', "'age' is missing"),
                ('let p be a Person with name "Joel" and age 1 and height 2',
                 "no field called 'height'"),
                ('let p be a Person with name 9 and age 1',
                 "field 'name' of Person holds text"),
                ('let p be a Person with name "a" and name "b" and age 1',
                 "given twice")]:
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(self.PERSON + "main:\n " + body + "\ndone\n")
            self.assertIn(needle, str(caught.exception))

    def test_record_set_immutable_and_unknown_field_are_plain_errors(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                self.PERSON + "main:\n"
                ' let p be a Person with name "Joel" and age 40\n'
                " set p's age to 41\ndone\n")
        self.assertIn("not changeable", str(caught.exception))
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                self.PERSON + "main:\n"
                ' let p be a Person with name "Joel" and age 40\n'
                " say p's height\ndone\n")
        self.assertIn("no field called 'height'", str(caught.exception))

    def test_record_ownership_give_then_use_is_error(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                self.PERSON +
                "to describe a person:\n give back person's name\ndone\n"
                "main:\n"
                ' let p be a Person with name "Joel" and age 40\n'
                " say describe(give p)\n"
                " say p's name\ndone\n")
        self.assertIn("given away", str(caught.exception))

    def test_say_whole_record_is_plain_error(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                self.PERSON + "main:\n"
                ' let p be a Person with name "Joel" and age 40\n'
                " say p\ndone\n")
        self.assertIn("Say its fields", str(caught.exception))


class ModuleTests(unittest.TestCase):
    def write(self, tmp, name, text):
        path = os.path.join(tmp, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_using_modules_example(self):
        with open(os.path.join(EXAMPLES, "using_modules.hum"),
                  encoding="utf-8") as f:
            code, out, _ = run_source(f.read(), base_dir=EXAMPLES)
        self.assertEqual((code, out), (0, "Hello, Joel\n40\n"))

    def test_module_tasks_records_choices_and_diamond(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "lib/people.hum",
                       "record Person:\n name is text\ndone\n"
                       "choice Colour:\n red\n blue\ndone\n")
            self.write(tmp, "greet.hum",
                       'use "lib/people.hum"\n'
                       "to greet a person:\n"
                       ' give back "Hello, " + person\'s name\ndone\n')
            code, out, _ = run_source(
                'use "greet.hum"\nuse "lib/people.hum"\n'
                "main:\n"
                ' let joel be a Person with name "Joel"\n'
                " say greet(lend joel)\n say blue\ndone\n",
                base_dir=tmp)
            self.assertEqual((code, out), (0, "Hello, Joel\nblue\n"))

    def test_module_missing_file_is_plain_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source('use "nope.hum"\nmain:\n say 1\ndone\n',
                                      base_dir=tmp)
            self.assertIn("cannot find the file 'nope.hum'",
                          str(caught.exception))

    def test_module_cycle_is_plain_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "a.hum", 'use "b.hum"\nmain:\n say 1\ndone\n')
            self.write(tmp, "b.hum",
                       'use "a.hum"\nto x:\n give back 1\ndone\n')
            with open(os.path.join(tmp, "a.hum"), encoding="utf-8") as f:
                source = f.read()
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(source, base_dir=tmp,
                                      source_path=os.path.join(tmp, "a.hum"))
            self.assertIn("in a circle", str(caught.exception))

    def test_module_name_clash_names_both_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "one.hum",
                       "to greet a person:\n give back person\ndone\n")
            self.write(tmp, "two.hum",
                       "to greet a person:\n give back person\ndone\n")
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(
                    'use "one.hum"\nuse "two.hum"\nmain:\n say 1\ndone\n',
                    base_dir=tmp)
            message = str(caught.exception)
            self.assertIn("already instructions called 'greet'", message)
            self.assertIn("one.hum", message)
            self.assertIn("two.hum", message)

    def test_module_with_main_is_plain_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "hasmain.hum", "main:\n say 2\ndone\n")
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(
                    'use "hasmain.hum"\nmain:\n say 1\ndone\n',
                    base_dir=tmp)
            self.assertIn("cannot have a 'main:' part",
                          str(caught.exception))

    def test_module_error_names_its_file_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "bad.hum",
                       "to broken a value:\n give back missing_name\ndone\n")
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(
                    'use "bad.hum"\nmain:\n say broken(1)\ndone\n',
                    base_dir=tmp)
            self.assertIn("bad.hum", str(caught.exception))

    def test_use_must_be_at_the_top(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, "x.hum", "to x:\n give back 1\ndone\n")
            with self.assertRaises(humble.HumbleError) as caught:
                humble.compile_source(
                    'main:\n say 1\ndone\nuse "x.hum"\n', base_dir=tmp)
            self.assertIn("at the top of the file", str(caught.exception))


class StageOneTests(unittest.TestCase):
    def test_arguments_and_text_of(self):
        code, out, _ = run_source(
            "main:\n"
            " let args be the arguments\n"
            " say how many in args\n"
            " for each arg in args:\n  say arg\n done\n"
            ' say "count: " + text of how many in args\n'
            " say text of (0 - 42)\n"
            " say text of yes\n"
            "done\n", args=["hello", "two words"])
        self.assertEqual((code, out),
                         (0, "2\nhello\ntwo words\ncount: 2\n-42\nyes\n"))

    def test_changeable_parameter_grows_callers_list(self):
        code, out, _ = run_source(
            "to grow a changeable items as list of text:\n"
            ' add "x" to items\ndone\n'
            "main:\n"
            " changeable items be an empty list of text\n"
            " grow(items)\n grow(items)\n"
            " say how many in items\ndone\n")
        self.assertEqual((code, out), (0, "2\n"))

    def test_changeable_parameter_needs_changeable_value(self):
        with self.assertRaises(humble.HumbleError) as caught:
            humble.compile_source(
                "to grow a changeable items as list of text:\n"
                ' add "x" to items\ndone\n'
                "main:\n let items be an empty list of text\n"
                " grow(items)\ndone\n")
        self.assertIn("may change items", str(caught.exception))

    def test_nested_if_done_closes_inner_not_outer_otherwise(self):
        code, out, _ = run_source(
            "main:\n changeable x be 2\n"
            " if x is 1:\n"
            "  if x is 1:\n   say \"one\"\n  done\n"
            " otherwise if x is 2:\n  say \"two\"\n"
            " otherwise:\n  say \"other\"\n done\ndone\n")
        self.assertEqual((code, out), (0, "two\n"))

    def run_lexer(self, target):
        lexer = os.path.join(os.path.dirname(__file__), "..",
                             "selfhost", "lexer.hum")
        with open(lexer, encoding="utf-8") as f:
            return run_source(f.read(),
                              base_dir=os.path.dirname(lexer),
                              args=[os.path.abspath(target)])

    def test_selfhost_lexer_on_hello(self):
        code, out, _ = self.run_lexer(os.path.join(EXAMPLES, "hello.hum"))
        self.assertEqual((code, out), (0,
            "line 2: word main\n"
            "line 2: symbol :\n"
            "line 3: word say\n"
            "line 3: text Hello, world!\n"
            "line 4: word done\n"))

    def test_selfhost_lexer_on_greet(self):
        code, out, _ = self.run_lexer(os.path.join(EXAMPLES, "greet.hum"))
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines[0], "line 3: word to")
        self.assertIn("line 5: text Hello", lines)
        self.assertIn("line 6: text Hello, ", lines)
        self.assertIn("line 11: symbol (", lines)
        self.assertEqual(lines[-1], "line 13: word done")
        self.assertEqual(len(lines), 40)

    def test_selfhost_lexer_missing_and_unterminated(self):
        code, out, _ = self.run_lexer("/tmp/humble-no-such-file.hum")
        self.assertEqual(code, 1)
        self.assertIn("could not read", out)
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.hum")
            with open(bad, "w", encoding="utf-8") as f:
                f.write('main:\n say "oops\ndone\n')
            code, out, _ = self.run_lexer(bad)
            self.assertEqual((code, out),
                             (1, "problem: text that never ends, "
                                 "started on line 2\n"))

    def run_parser(self, target):
        parser = os.path.join(os.path.dirname(__file__), "..",
                              "selfhost", "parser.hum")
        with open(parser, encoding="utf-8") as f:
            return run_source(f.read(),
                              base_dir=os.path.dirname(parser),
                              args=[os.path.abspath(target)])

    def test_selfhost_parser_on_hello(self):
        code, out, _ = self.run_parser(os.path.join(EXAMPLES, "hello.hum"))
        self.assertEqual((code, out), (0,
            "program\n"
            "  main (line 2)\n"
            "    say (line 3)\n"
            '      text "Hello, world!" (line 3)\n'))

    def test_selfhost_parser_on_greet(self):
        code, out, _ = self.run_parser(os.path.join(EXAMPLES, "greet.hum"))
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            "program",
            "  task greet (line 3)",
            "    param person (line 3)",
            "    needs (line 4)",
            "      is-empty not empty (line 4)",
            "        name person (line 4)",
            "    promises (line 5)",
            "      starts-with (line 5)",
            "        result the result (line 5)",
            '        text "Hello" (line 5)',
            "    give-back (line 6)",
            "      binary + (line 6)",
            '        text "Hello, " (line 6)',
            "        name person (line 6)",
            "  main (line 9)",
            "    let name (line 10)",
            '      text "Joel" (line 10)',
            "    say (line 11)",
            "      call greet (line 11)",
            "        lend name (line 11)",
            "    say (line 12)",
            "      call greet (line 12)",
            "        name name (line 12)",
        ])

    def test_selfhost_parser_records_choices_and_modules(self):
        code, out, _ = self.run_parser(os.path.join(EXAMPLES, "records.hum"))
        self.assertEqual(code, 0)
        for needle in ("  record Person (line 2)",
                       "    field tags is list of text (line 5)",
                       "      record-make Person (line 15)",
                       "        field-value nickname (line 15)",
                       "    set-field joel's age (line 18)"):
            self.assertIn(needle, out.splitlines())
        code, out, _ = self.run_parser(os.path.join(EXAMPLES, "choices.hum"))
        self.assertEqual(code, 0)
        for needle in ("  choice Colour (line 3)",
                       "      choice-value Colour.green (line 26)",
                       "      when-case red (line 29)"):
            self.assertIn(needle, out.splitlines())
        code, out, _ = self.run_parser(
            os.path.join(EXAMPLES, "using_modules.hum"))
        self.assertEqual(code, 0)
        self.assertIn('  use "greetings.hum" (line 2)', out.splitlines())
        # A module file has no main: and still parses.
        code, out, _ = self.run_parser(
            os.path.join(EXAMPLES, "greetings.hum"))
        self.assertEqual(code, 0)
        self.assertIn("  record Person (line 3)", out.splitlines())

    def test_selfhost_parser_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "prec.hum")
            with open(target, "w", encoding="utf-8") as f:
                f.write("main:\n say 2 + 3 * 4\n say not 1 is 2\n"
                        " say yes and no or yes\ndone\n")
            code, out, _ = self.run_parser(target)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        # * binds tighter than +: the binary * sits under binary +.
        self.assertLess(lines.index("      binary + (line 2)"),
                        lines.index("        binary * (line 2)"))
        # not wraps the whole comparison; and binds tighter than or.
        self.assertLess(lines.index("      not (line 3)"),
                        lines.index("        compare == (line 3)"))
        self.assertLess(lines.index("      or (line 4)"),
                        lines.index("        and (line 4)"))

    def test_selfhost_parser_parses_everything(self):
        # Every example, every corpus program, and the stage 1
        # sources themselves, including the parser parsing itself.
        root = os.path.join(os.path.dirname(__file__), "..")
        parser = os.path.join(root, "selfhost", "parser.hum")
        with open(parser, encoding="utf-8") as f:
            asm = humble.compile_source(
                f.read(), base_dir=os.path.dirname(parser))
        targets = []
        for folder in ("examples", os.path.join("corpus", "humble100"),
                       "selfhost"):
            folder_path = os.path.join(root, folder)
            targets += [os.path.join(folder_path, name)
                        for name in sorted(os.listdir(folder_path))
                        if name.endswith(".hum")]
        self.assertGreaterEqual(len(targets), 139)
        with tempfile.TemporaryDirectory() as tmp:
            asm_path = os.path.join(tmp, "parser.s")
            exe_path = os.path.join(tmp, "parser")
            with open(asm_path, "w", encoding="utf-8") as f:
                f.write(asm)
            build = subprocess.run(["cc", asm_path, "-o", exe_path],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            for target in targets:
                result = subprocess.run([exe_path, os.path.abspath(target)],
                                        capture_output=True, text=True,
                                        timeout=10)
                self.assertEqual(result.returncode, 0,
                                 target + ": " + result.stdout)
                self.assertTrue(result.stdout.startswith("program\n"),
                                target)
            # The parser parsing its own syntax module: a real
            # tree, not a stub.
            syntax = os.path.join(root, "selfhost", "syntax.hum")
            result = subprocess.run([exe_path, os.path.abspath(syntax)],
                                    capture_output=True, text=True,
                                    timeout=10)
            self.assertIn("  task parse_program", result.stdout)
            self.assertGreater(len(result.stdout.splitlines()), 1000)

    def test_selfhost_parser_forward_decls_and_nesting(self):
        # Records and choices may be used before they are declared
        # (stage 0 pre-scans; so does the Humble parser), a nested
        # if closed by done does not steal the outer otherwise, and
        # shape-only parsing accepts what only the compiler rejects.
        source = (
            "main:\n"
            " let favourite be green\n"
            " changeable joel be a Person with name \"Joel\"\n"
            " changeable x be 2\n"
            " if x is 1:\n"
            "  if x is 1:\n"
            "   say \"one\"\n"
            "  done\n"
            " otherwise if x is 2:\n"
            "  say \"two\"\n"
            " otherwise:\n"
            "  say mystery_name + 1\n"
            " done\n"
            " say -42\n"
            "done\n"
            "choice Colour:\n red\n green\ndone\n"
            "record Person:\n name is text\ndone\n")
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "forward.hum")
            with open(target, "w", encoding="utf-8") as f:
                f.write(source)
            code, out, _ = self.run_parser(target)
            code2, out2, _ = self.run_parser(target)
        self.assertEqual(code, 0, out)
        self.assertEqual(out, out2)  # deterministic dump
        lines = out.splitlines()
        self.assertIn("      choice-value Colour.green (line 2)", lines)
        self.assertIn("      record-make Person (line 3)", lines)
        self.assertIn("      negate (line 14)", lines)
        # otherwise-if is a nested if inside the otherwise branch.
        otherwise_at = lines.index("      otherwise (line 9)")
        self.assertEqual(lines[otherwise_at + 1], "        if (line 9)")

    def test_selfhost_parser_text_escapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "escapes.hum")
            with open(target, "w", encoding="utf-8") as f:
                f.write('main:\n say "a\\nb\\"c\\\\"\ndone\n')
            code, out, _ = self.run_parser(target)
        self.assertEqual(code, 0, out)
        self.assertIn('      text "a\\nb\\"c\\\\" (line 2)',
                      out.splitlines())

    def test_selfhost_parser_problems(self):
        code, out, _ = self.run_parser("/tmp/humble-no-such-file.hum")
        self.assertEqual(code, 1)
        self.assertIn("could not read", out)
        bad_programs = {
            "missing done": "main:\n say 1\n",
            "trailing junk": "main:\n say 1 2\ndone\n",
            "missing when case": (
                "choice Colour:\n red\n green\ndone\nmain:\n"
                " let c be red\n when c is:\n  red:\n   say 1\n"
                " done\ndone\n"),
            "duplicate task": (
                "to f:\n give back 1\ndone\nto f:\n give back 2\ndone\n"
                "main:\n say f()\ndone\n"),
            "use after code": 'main:\n say 1\ndone\nuse "x.hum"\n',
            "empty": "# nothing here\n",
            "contract in block": (
                "to f:\n if yes:\n  needs yes\n done\ndone\n"
                "main:\n say 1\ndone\n"),
            "ambiguous case": (
                "choice A:\n x\ndone\nchoice B:\n x\ndone\n"
                "main:\n let v be x\ndone\n"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, source in bad_programs.items():
                with self.subTest(name=name):
                    target = os.path.join(tmp, "bad.hum")
                    with open(target, "w", encoding="utf-8") as f:
                        f.write(source)
                    code, out, _ = self.run_parser(target)
                    self.assertEqual(code, 1, out)
                    self.assertTrue(out.startswith("problem: "), out)


class StageOneCodegenTests(unittest.TestCase):
    """The assembly writer in Humble, and the stage 2 proof."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = os.path.join(os.path.dirname(__file__), "..")
        compiler = os.path.join(root, "selfhost", "compiler.hum")
        with open(compiler, encoding="utf-8") as f:
            asm = humble.compile_source(
                f.read(), base_dir=os.path.dirname(compiler))
        cls.stage1 = cls.build(asm, "stage1")

    @classmethod
    def build(cls, asm, name):
        asm_path = os.path.join(cls.tmp.name, name + ".s")
        exe_path = os.path.join(cls.tmp.name, name)
        with open(asm_path, "w", encoding="utf-8") as f:
            f.write(asm)
        build = subprocess.run(["cc", asm_path, "-o", exe_path],
                               capture_output=True, text=True)
        if build.returncode != 0:
            raise AssertionError("assembler refused:\n" + build.stderr)
        return exe_path

    def compile_with(self, compiler, target):
        result = subprocess.run([compiler, os.path.abspath(target)],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, target + ": " + result.stdout)
        return result.stdout

    def run_compiled(self, compiler, target, args=()):
        asm = self.compile_with(compiler, target)
        with tempfile.TemporaryDirectory() as tmp:
            asm_path = os.path.join(tmp, "program.s")
            exe_path = os.path.join(tmp, "program")
            with open(asm_path, "w", encoding="utf-8") as f:
                f.write(asm)
            build = subprocess.run(["cc", asm_path, "-o", exe_path],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([exe_path] + list(args),
                                    capture_output=True, text=True,
                                    timeout=10, cwd=tmp)
            return result.returncode, result.stdout

    def test_stage1_compiles_every_example_and_corpus_program(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        checked = 0
        for folder in ("examples", os.path.join("corpus", "humble100")):
            with open(os.path.join(root, folder, "manifest.json"),
                      encoding="utf-8") as f:
                manifest = json.load(f)
            for entry in manifest:
                if entry.get("module_only"):
                    continue
                with self.subTest(program=entry["file"]):
                    code, out = self.run_compiled(
                        self.stage1,
                        os.path.join(root, folder, entry["file"]),
                        entry.get("args", []))
                    with open(os.path.join(root, folder,
                                           entry["expected"]),
                              encoding="utf-8") as f:
                        expected = f.read()
                    self.assertEqual((code, out), (0, expected))
                    checked += 1
        lanterns = os.path.join(root, "corpus", "angel-fresh",
                                "humble-fresh", "lanterns.hum")
        code, out = self.run_compiled(self.stage1, lanterns)
        with open(lanterns.replace(".hum", ".expected.txt"),
                  encoding="utf-8") as f:
            self.assertEqual((code, out), (0, f.read()))
        self.assertEqual(checked, 135)

    def test_stage2_self_compile_fixpoint(self):
        # Stage 1 compiles compiler.hum; the result (stage 2)
        # compiles compiler.hum again. The two assemblies must be
        # byte-identical: the compiler written in Humble compiles
        # itself to the same compiler.
        root = os.path.join(os.path.dirname(__file__), "..")
        compiler = os.path.join(root, "selfhost", "compiler.hum")
        first = self.compile_with(self.stage1, compiler)
        stage2 = self.build(first, "stage2")
        second = self.compile_with(stage2, compiler)
        self.assertEqual(first, second)
        code, out = self.run_compiled(
            stage2, os.path.join(root, "examples", "greet.hum"))
        self.assertEqual((code, out), (0, "Hello, Joel\nHello, Joel\n"))


    def run_stage1_source(self, source, args=()):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "program.hum")
            with open(target, "w", encoding="utf-8") as f:
                f.write(source)
            return self.run_compiled(self.stage1, target, args)

    def compile_stage1_source(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "program.hum")
            with open(target, "w", encoding="utf-8") as f:
                f.write(source)
            return self.compile_with(self.stage1, target)

    def test_stage1_new_ownership_forms(self):
        code, out = self.run_stage1_source(
            "record Address:\n"
            "    city is text\n"
            "done\n"
            "record Person:\n"
            "    home is Address\n"
            "    tags is a list of text\n"
            "done\n"
            "to keep a changeable people as list of Person and a "
            "given person as Person:\n"
            "    add person to people\n"
            "done\n"
            "main:\n"
            "    changeable people be an empty list of Person\n"
            "    let joel be a Person with home (an Address with "
            "city \"Lake\") and tags a list of \"a\"\n"
            "    say joel's home's city\n"
            "    changeable same be a copy of joel\n"
            "    add \"b\" to same's tags\n"
            "    say how many in joel's tags\n"
            "    say how many in same's tags\n"
            "    keep(people, give same)\n"
            "    say how many in people\n"
            "    changeable rows be a list of a list of \"x\"\n"
            "    add \"y\" to item 1 in rows\n"
            "    say how many in item 1 in rows\n"
            "done\n")
        self.assertEqual((code, out), (0, "Lake\n1\n2\n1\n2\n"))

    def test_stage1_warnings_match_stage0(self):
        source = (
            "main:\n"
            "    changeable names be a list of \"Joel\"\n"
            "    changeable same be names\n"
            "    add \"Erin\" to same\n"
            "    say how many in names\n"
            "done\n")
        asm = self.compile_stage1_source(source)
        for warning in humble.ownership_warnings_source(source):
            self.assertIn("# " + warning, asm)
        code, out = self.run_stage1_source(source)
        self.assertEqual((code, out), (0, "2\n"))

    def test_stage1_freeing_emission(self):
        asm = self.compile_stage1_source(
            "main:\n"
            "    repeat 2 times:\n"
            "        let joined be \"hello\" + \" world\"\n"
            "        let numbers be a list of 1, 2, 3\n"
            "        say joined\n"
            "        say how many in numbers\n"
            "    done\n"
            "    say \"a\" + \"b\"\n"
            "done\n")
        self.assertIn("call humble_free_value  # free joined", asm)
        self.assertIn("call humble_free_list  # free numbers", asm)
        self.assertIn("free the joined text (said once)", asm)

    def test_stage1_given_refusal_is_plain(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "bad.hum")
            with open(target, "w", encoding="utf-8") as f:
                f.write(
                    "to keep a given items as list of text:\n"
                    "    say how many in items\n"
                    "done\n"
                    "main:\n"
                    "    changeable names be a list of \"Joel\"\n"
                    "    keep(names)\n"
                    "done\n")
            result = subprocess.run(
                [self.stage1, target], capture_output=True,
                text=True, timeout=10)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("keeps items, so it must be given",
                          result.stdout)
            self.assertNotIn(".text", result.stdout)

    def test_stage1_problems_are_plain_and_emit_no_assembly(self):
        bad_programs = {
            "module only": "to greet a person:\n give back person\ndone\n",
            "unknown name": "main:\n say mystery\ndone\n",
            "unknown task": "main:\n say mystery()\ndone\n",
            "use after give": (
                "to take a thing:\n give back thing\ndone\n"
                "main:\n let name be \"Joel\"\n"
                " say take(give name)\n say name\ndone\n"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, source in bad_programs.items():
                with self.subTest(name=name):
                    target = os.path.join(tmp, "bad.hum")
                    with open(target, "w", encoding="utf-8") as f:
                        f.write(source)
                    result = subprocess.run(
                        [self.stage1, target], capture_output=True,
                        text=True, timeout=10)
                    self.assertEqual(result.returncode, 1, result.stdout)
                    self.assertTrue(result.stdout.startswith("problem: "),
                                    result.stdout)
                    self.assertNotIn(".text", result.stdout)


if __name__ == "__main__":
    unittest.main()
