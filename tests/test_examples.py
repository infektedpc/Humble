"""Every example is a test, and every runnable program in the book,
the docs and the wiki is a test too — documentation cannot drift
from the compiler.

Conventions:
- examples/manifest.json lists every examples/*.hum file exactly once.
  Runnable entries name an expected-output file under examples/expected/
  and may name command-line arguments. Module-only files (no main:)
  are marked "module_only" and carry a "# module-only" first line.
- In book/, docs/ and wiki/, a full program is written as a
  ```humble run block immediately followed by a ```output block with
  its exact output. Bare ```humble blocks are not allowed there:
  if it is shown to a reader as a program, it is run here.

Run from the humble/ directory:  python3 -m unittest discover tests
"""

import glob
import json
import os
import re
import subprocess
import tempfile
import unittest

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import humble  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXAMPLES = os.path.join(ROOT, "examples")


def run_source(source, cwd=None, base_dir=None, args=None):
    asm = humble.compile_source(source, base_dir=base_dir)
    with tempfile.TemporaryDirectory() as tmp:
        asm_path = os.path.join(tmp, "program.s")
        exe_path = os.path.join(tmp, "program")
        with open(asm_path, "w", encoding="utf-8") as f:
            f.write(asm)
        build = subprocess.run(["cc", asm_path, "-o", exe_path],
                               capture_output=True, text=True)
        if build.returncode != 0:
            raise AssertionError("assembler refused:\n" + build.stderr)
        result = subprocess.run([exe_path] + (args or []),
                                capture_output=True, text=True,
                                timeout=10, cwd=cwd or tmp)
        return result.returncode, result.stdout, result.stderr


def load_manifest():
    with open(os.path.join(EXAMPLES, "manifest.json"),
              encoding="utf-8") as f:
        return json.load(f)


class ManifestTests(unittest.TestCase):
    def test_manifest_covers_every_example_exactly_once(self):
        manifest = load_manifest()
        listed = [entry["file"] for entry in manifest]
        on_disk = sorted(os.path.basename(p)
                          for p in glob.glob(os.path.join(EXAMPLES, "*.hum")))
        self.assertEqual(sorted(listed), on_disk)
        self.assertEqual(len(listed), len(set(listed)))

    def test_at_least_25_runnable_examples(self):
        runnable = [e for e in load_manifest() if not e.get("module_only")]
        self.assertGreaterEqual(len(runnable), 25)

    def test_module_only_files_are_marked_and_have_no_main(self):
        for entry in load_manifest():
            path = os.path.join(EXAMPLES, entry["file"])
            with open(path, encoding="utf-8") as f:
                source = f.read()
            if entry.get("module_only"):
                self.assertIn("module-only", source.splitlines()[0],
                              entry["file"])
                with self.assertRaises(humble.HumbleError):
                    humble.compile_source(source, base_dir=EXAMPLES)
            else:
                self.assertNotIn("module-only", source.splitlines()[0],
                                 entry["file"])


def _make_example_test(entry):
    def test(self):
        path = os.path.join(EXAMPLES, entry["file"])
        with open(path, encoding="utf-8") as f:
            source = f.read()
        with open(os.path.join(EXAMPLES, entry["expected"]),
                  encoding="utf-8") as f:
            expected = f.read()
        code, out, err = run_source(source, base_dir=EXAMPLES,
                                    args=entry.get("args"))
        self.assertEqual(code, 0, err)
        self.assertEqual(out, expected)
    return test


class ExampleProgramTests(unittest.TestCase):
    pass


for _entry in load_manifest():
    if not _entry.get("module_only"):
        _name = "test_example_" + _entry["file"][:-4]
        setattr(ExampleProgramTests, _name, _make_example_test(_entry))


RUN_BLOCK = re.compile(
    r"```humble run\n(.*?)```\n+```output\n(.*?)```", re.DOTALL)
BARE_BLOCK = re.compile(r"```humble\n")


def book_programs():
    """(page, index, source, expected) for every runnable program in
    the book, the docs and the wiki."""
    found = []
    for area in ("book", "docs", "wiki"):
        for path in sorted(glob.glob(os.path.join(ROOT, area, "**", "*.md"),
                                     recursive=True)):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            rel = os.path.relpath(path, ROOT)
            for i, match in enumerate(RUN_BLOCK.finditer(text), 1):
                found.append((rel, i, match.group(1), match.group(2)))
    return found


class DocumentationTests(unittest.TestCase):
    def test_no_bare_humble_blocks_in_book_docs_wiki(self):
        offenders = []
        for area in ("book", "docs", "wiki"):
            for path in sorted(glob.glob(
                    os.path.join(ROOT, area, "**", "*.md"), recursive=True)):
                with open(path, encoding="utf-8") as f:
                    if BARE_BLOCK.search(f.read()):
                        offenders.append(os.path.relpath(path, ROOT))
        self.assertEqual(offenders, [],
                         "use ```humble run + ```output so it is tested")

    def test_book_has_at_least_25_runnable_programs(self):
        book = [p for p in book_programs() if p[0].startswith("book/")]
        self.assertGreaterEqual(len(book), 25)


def _make_book_test(source, expected):
    def test(self):
        code, out, err = run_source(source)
        self.assertEqual(code, 0, err)
        self.assertEqual(out, expected)
    return test


class BookProgramTests(unittest.TestCase):
    pass


for _page, _i, _source, _expected in book_programs():
    _slug = re.sub(r"[^a-z0-9]+", "_", _page.lower()).strip("_")
    setattr(BookProgramTests, f"test_{_slug}_{_i}",
            _make_book_test(_source, _expected))


if __name__ == "__main__":
    unittest.main()
