"""Tests for kit/skills/find-assets/scripts/library.py.

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "kit", "skills", "find-assets", "scripts", "library.py")

_spec = importlib.util.spec_from_file_location("gdh_library", SCRIPT)
lib = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lib)

# A stand-in for the library server: one JSON-RPC message for each line on stdio.
FAKE = r'''
import base64, json, os, subprocess, sys, time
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
            print("needs a newer runtime", file=sys.stderr, flush=True)
            sys.exit(3)
        if name == "hang":
            with open(args["pid"], "w") as handle:
                handle.write(str(os.getpid()))
            time.sleep(30)
        if name == "chatter":
            for _ in range(200):
                print("still working", flush=True)
                time.sleep(0.1)
        if name == "child":
            subprocess.Popen([sys.executable, "-c", "import time; time.sleep(8)"])
        if name == "refuse":
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32602, "message": "bad tool"}}), flush=True)
            continue
        if name == "missing":
            r = {"isError": True, "content": [{"type": "text", "text": "NOT_FOUND: no such id"}]}
        elif name == "cover":
            r = {"content": [{"type": "text", "text": "{}"},
                             {"type": "image", "mimeType": "image/png", "data": base64.b64encode(b"\x89PNG").decode()}]}
        elif name == "where":
            r = {"content": [{"type": "text", "text": os.getcwd()}]}
        elif name == "symbols":
            r = {"content": [{"type": "text", "text": "a \u2192 b \u2318"}]}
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
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual([], lib.locate(os.path.join(self.tmp, "absent"), start, {}))

    def test_finds_a_folder_beside_a_far_ancestor(self):
        path = self.checkout("DAM")
        found = lib.locate(start=os.path.join(self.tmp, "a", "b", "c", "d"), environ={})
        self.assertEqual([path], [f["path"] for f in found])

    def test_a_bad_variable_is_named_and_does_not_hide_a_neighbour(self):
        path = self.checkout("DAM")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            found = lib.locate(start=os.path.join(self.tmp, "site"), environ={lib.ENV: os.path.join(self.tmp, "gone")})
        self.assertEqual([(path, "folder name")], [(f["path"], f["foundBy"]) for f in found])
        self.assertIn("GDH_LIBRARY names a folder that is not", err.getvalue())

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
        for argv in (("die",), ("refuse",), ("search", "not json"), ("search", "[1]"), ("search", "{bad}"),
                     ("search", "limit:=x"), ("search", "=x")):
            with self.subTest(argv=argv):
                code, _, err = self.run_call(*argv, "--library", path)
                self.assertEqual(2, code)
                self.assertIn("library.py: ", err)

    def test_a_silent_server_is_stopped(self):
        pid = os.path.join(self.tmp, "pid")
        with self.assertRaisesRegex(lib.SetupError, "no answer"):
            lib.call(self.fake(), self.tmp, "hang", {"pid": pid}, timeout=2)
        if os.name == "posix":
            with open(pid, encoding="utf-8") as handle, self.assertRaises(ProcessLookupError):
                os.kill(int(handle.read()), 0)

    def test_the_time_limit_covers_the_whole_call(self):
        start = time.monotonic()
        with self.assertRaisesRegex(lib.SetupError, "no answer"):
            lib.call(self.fake(), self.tmp, "chatter", {}, timeout=1)
        self.assertLess(time.monotonic() - start, 10)

    def test_a_child_of_the_server_does_not_hold_the_call(self):
        start = time.monotonic()
        lib.call(self.fake(), self.tmp, "child", {})
        self.assertLess(time.monotonic() - start, 6)

    def test_a_stopped_server_shows_the_end_of_its_log(self):
        with self.assertRaisesRegex(lib.SetupError, "needs a newer runtime"):
            lib.call(self.fake(), self.tmp, "die", {})

    def test_arguments_need_no_quotes(self):
        self.assertEqual({"query": "a=b", "limit": 5}, lib.parse_arguments(["query=a=b", "limit:=5"]))
        self.assertEqual({}, lib.parse_arguments([]))
        with mock.patch.object(lib.sys, "stdin", io.StringIO('{"id": "a"}')):
            self.assertEqual({"id": "a"}, lib.parse_arguments(["-"]))

    def test_the_server_starts_in_the_checkout(self):
        path = self.checkout("DAM")
        code, out, _ = self.run_call("where", "--library", path)
        self.assertEqual((0, path), (code, os.path.realpath(out.strip())))

    def test_symbols_survive_a_windows_code_page(self):
        path = self.checkout("DAM")
        wrapper = os.path.join(self.tmp, "run.py")
        with open(wrapper, "w", encoding="utf-8") as handle:
            handle.write("import importlib.util, sys\n"
                         "s = importlib.util.spec_from_file_location('l', %r)\n"
                         "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                         "m.command = lambda *a: %r\n"
                         "sys.exit(m.main(['call', 'symbols', '--library', %r]))\n" % (SCRIPT, self.fake(), path))
        done = subprocess.run([sys.executable, wrapper], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=dict(os.environ, PYTHONIOENCODING="cp1252"))
        self.assertEqual((0, "a \u2192 b \u2318"), (done.returncode, done.stdout.decode("utf-8").strip()))

    def test_owner_mode_is_opt_in_and_packages_are_required(self):
        path = self.checkout("DAM")
        with mock.patch.object(lib.shutil, "which", return_value="/bin/node"):
            plain = ["/bin/node", "--import", "tsx", lib.SERVER]
            self.assertEqual(plain, lib.command(path))
            self.assertEqual(plain + ["--owner"], lib.command(path, True))
            for flags, owner in (([], False), (["--owner"], True)):
                with mock.patch.object(lib, "command", return_value=self.fake()) as command:
                    self.assertEqual(0, self.run_main("call", "where", "--library", path, *flags)[0])
                command.assert_called_once_with(path, owner)
            with self.assertRaisesRegex(lib.SetupError, "npm ci"):
                lib.command(self.checkout("bare", ready=False))


if __name__ == "__main__":
    unittest.main()
