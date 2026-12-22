"""Tests for kit/skills/find-assets/scripts/library.py.

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "kit", "skills", "find-assets", "scripts", "library.py")

_spec = importlib.util.spec_from_file_location("gdh_library", SCRIPT)
lib = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lib)

# A stand-in for the library server: one JSON-RPC message for each line on stdio.
FAKE = r'''
import base64, json, sys, time
print("a log line that is not JSON", flush=True)
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    if m["method"] == "initialize":
        r = {"protocolVersion": m["params"]["protocolVersion"]}
    else:
        name, args = m["params"]["name"], m["params"]["arguments"]
        if name == "die":
            sys.exit(3)
        if name == "hang":
            time.sleep(30)
        if name == "refuse":
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32602, "message": "bad tool"}}), flush=True)
            continue
        if name == "missing":
            r = {"isError": True, "content": [{"type": "text", "text": "NOT_FOUND: no such id"}]}
        elif name == "cover":
            r = {"content": [{"type": "text", "text": "{}"},
                             {"type": "image", "mimeType": "image/png", "data": base64.b64encode(b"\x89PNG").decode()}]}
        elif name == "empty":
            r = {"content": []}
        else:
            r = {"content": [{"type": "text", "text": "Button, MIT"}, {"type": "text", "text": json.dumps(args)}]}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
'''


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="gdh-library-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(lib.ENV, None)

    def checkout(self, *parts, ready=True):
        path = os.path.join(self.tmp, *parts)
        os.makedirs(os.path.join(path, "collection"))
        os.makedirs(os.path.join(path, "scripts", "mcp"))
        with open(os.path.join(path, lib.SERVER), "w", encoding="utf-8") as handle:
            handle.write("")
        if ready:
            os.makedirs(os.path.join(path, "node_modules", "tsx"))
        return path

    def fake(self):
        path = os.path.join(self.tmp, "fake.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(FAKE)
        return [sys.executable, path]

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lib.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def run_call(self, *argv):
        with mock.patch.object(lib, "command", return_value=self.fake()):
            return self.run_main("call", *argv)


class Locate(Case):
    def test_finds_a_folder_beside_the_project(self):
        path = self.checkout("DAM")
        found = lib.locate(start=os.path.join(self.tmp, "site"), environ={})
        self.assertEqual([(path, "folder name", True)], [(f["path"], f["foundBy"], f["ready"]) for f in found])

    def test_finds_a_folder_beside_the_parent(self):
        path = self.checkout("dam")
        found = lib.locate(start=os.path.join(self.tmp, "work", "site"), environ={})
        self.assertEqual([path], [f["path"] for f in found])

    def test_ignores_a_folder_with_the_name_and_no_server(self):
        os.makedirs(os.path.join(self.tmp, "DAM", "collection"))
        self.assertEqual([], lib.locate(start=os.path.join(self.tmp, "site"), environ={}))

    def test_a_named_folder_wins_and_ends_the_search(self):
        self.checkout("DAM")
        other = self.checkout("other")
        start = os.path.join(self.tmp, "site")
        self.assertEqual([other], [f["path"] for f in lib.locate(other, start, {})])
        self.assertEqual([other], [f["path"] for f in lib.locate(None, start, {lib.ENV: other})])
        self.assertEqual([], lib.locate(os.path.join(self.tmp, "absent"), start, {}))

    def test_exit_codes_and_the_install_hint(self):
        path = self.checkout("DAM", ready=False)
        code, out, _ = self.run_main("locate", "--library", path)
        self.assertEqual(0, code)
        self.assertIn("needs `npm ci` once", out)
        code, out, _ = self.run_main("locate", "--library", self.tmp, "--json")
        self.assertEqual((1, {"found": []}), (code, json.loads(out)))


class Call(Case):
    def test_prints_the_answer(self):
        code, out, _ = self.run_call("search", '{"query": "dark"}', "--library", self.checkout("DAM"))
        self.assertEqual(0, code)
        self.assertEqual(["Button, MIT", '{"query": "dark"}'], out.splitlines())

    def test_saves_the_file_without_the_license_line(self):
        target = os.path.join(self.tmp, "button.tsx")
        code, out, err = self.run_call("file", '{"id": "a"}', "--library", self.checkout("DAM"), "-o", target)
        self.assertEqual((0, ""), (code, out))
        self.assertIn("Button, MIT", err)
        with open(target, encoding="utf-8") as handle:
            self.assertEqual('{"id": "a"}', handle.read())

    def test_saves_a_cover(self):
        target = os.path.join(self.tmp, "cover.png")
        self.assertEqual(0, self.run_call("cover", "--library", self.checkout("DAM"), "-o", target)[0])
        with open(target, "rb") as handle:
            self.assertEqual(b"\x89PNG", handle.read())

    def test_a_tool_error_exits_1_and_writes_nothing(self):
        target = os.path.join(self.tmp, "x")
        code, out, _ = self.run_call("missing", "--library", self.checkout("DAM"), "-o", target)
        self.assertEqual(1, code)
        self.assertIn("NOT_FOUND", out)
        self.assertFalse(os.path.exists(target))

    def test_an_empty_answer_writes_nothing(self):
        target = os.path.join(self.tmp, "x")
        self.assertEqual(2, self.run_call("empty", "--library", self.checkout("DAM"), "-o", target)[0])
        self.assertFalse(os.path.exists(target))

    def test_a_folder_found_by_name_is_never_started(self):
        self.checkout("DAM")
        site = os.path.join(self.tmp, "site")
        os.makedirs(site)
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        os.chdir(site)
        with mock.patch.object(lib.subprocess, "Popen") as popen:
            code, _, err = self.run_main("call", "search")
        self.assertEqual(2, code)
        self.assertIn("name the checkout", err)
        popen.assert_not_called()

    def test_setup_errors_exit_2(self):
        path = self.checkout("DAM")
        for argv in (("die",), ("refuse",), ("search", "not json"), ("search", "[1]")):
            with self.subTest(argv=argv):
                code, _, err = self.run_call(*argv, "--library", path)
                self.assertEqual(2, code)
                self.assertIn("library.py: ", err)

    def test_a_silent_server_is_stopped(self):
        with self.assertRaisesRegex(lib.SetupError, "no answer"):
            lib.call(self.fake(), self.tmp, "hang", {}, timeout=1)

    def test_owner_mode_is_opt_in_and_packages_are_required(self):
        path = self.checkout("DAM")
        with mock.patch.object(lib.shutil, "which", return_value="/bin/node"):
            self.assertNotIn("--owner", lib.command(path))
            self.assertEqual("--owner", lib.command(path, True)[-1])
            with self.assertRaisesRegex(lib.SetupError, "npm ci"):
                lib.command(self.checkout("bare", ready=False))


if __name__ == "__main__":
    unittest.main()
