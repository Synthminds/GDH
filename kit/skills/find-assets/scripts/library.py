#!/usr/bin/env python3
"""library.py: reach the owner's design library when no connector to it is loaded.

Subcommands:
  locate [--library DIR]
          Find a local checkout of the library. Looks at --library, then the
          GDH_LIBRARY environment variable, then folders named DAM or dam beside
          the current folder and beside each folder above it. Starts nothing.
  call <tool> [name=value ...] --library DIR [--owner] [-o FILE]
          name=value sends text and name:=value sends JSON, so limit:=5 is a
          number. One JSON object works too, and - reads that object from stdin.
          Start the checkout's own read-only server, make one tool call and stop
          the server. DIR may come from GDH_LIBRARY. A folder that locate found by
          name is never started until you name it, because starting it runs its code.

A checkout holds collection/ and scripts/mcp/server.ts. The server applies its own
access rules, so use this script and do not read the collection folder.

Python 3.9+, standard library only. No network calls. Writes only the -o path.
Exit code 0 on pass, 1 when nothing was found or the tool answered with an error,
2 on a usage or setup error. --json prints one JSON object on stdout.
"""

import argparse
import base64
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time

VERSION = "0.1.0"
ENV = "GDH_LIBRARY"
NAMES = ("DAM", "dam")
SERVER = os.path.join("scripts", "mcp", "server.ts")
PROTOCOL = "2025-06-18"
# Default: seconds for the whole call. A cold start takes a few seconds.
TIMEOUT = 60


class SetupError(Exception):
    """The library cannot start, or it did not answer."""


def is_checkout(path):
    return os.path.isdir(os.path.join(path, "collection")) and os.path.isfile(os.path.join(path, SERVER))


def is_ready(path):
    return os.path.isdir(os.path.join(path, "node_modules", "tsx"))


def locate(named=None, start=None, environ=None):
    """Return a list of {path, foundBy, ready}. A valid named folder ends the search."""
    environ = os.environ if environ is None else environ
    for path, how in ((named, "--library"), (environ.get(ENV), ENV)):
        if path:
            path = os.path.realpath(os.path.expanduser(path))
            if is_checkout(path):
                return [{"path": path, "foundBy": how, "ready": is_ready(path)}]
            print("library.py: %s names a folder that is not a library checkout: %s" % (how, path), file=sys.stderr)
            if how == "--library":
                return []
    start = os.path.realpath(start or os.getcwd())
    above = [os.path.dirname(start)]
    while os.path.dirname(above[-1]) != above[-1]:
        above.append(os.path.dirname(above[-1]))
    found, seen = [], set()
    for base in above:
        for name in NAMES:
            path = os.path.realpath(os.path.join(base, name))
            if path not in seen and path != start and is_checkout(path):
                seen.add(path)
                found.append({"path": path, "foundBy": "folder name", "ready": is_ready(path)})
    return found


def command(path, owner=False):
    node = shutil.which("node")
    if not node:
        raise SetupError("node is not installed")
    if not is_ready(path):
        raise SetupError("the checkout has no installed packages; its owner runs `npm ci` in it once")
    return [node, "--import", "tsx", SERVER] + (["--owner"] if owner else [])


def call(argv, cwd, tool, arguments, timeout=TIMEOUT):
    """Start the server, make one tool call, stop the server. Return the result object."""
    deadline = time.monotonic() + timeout
    log = tempfile.TemporaryFile()
    try:
        proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=log, text=True, encoding="utf-8", errors="replace")
    except OSError:
        log.close()
        raise
    lines = queue.Queue()

    def read():
        for line in proc.stdout:
            lines.put(line)
        lines.put(None)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()

    def stopped():
        try:
            proc.wait(1)
        except subprocess.TimeoutExpired:
            pass
        log.seek(0)
        said = [line for line in log.read().decode("utf-8", "replace").splitlines() if line.strip()]
        return SetupError("the library server stopped before it answered" +
                          ("; its log ends: " + " | ".join(said[-3:])[-400:] if said else ""))

    def send(message):
        try:
            proc.stdin.write(json.dumps(dict(message, jsonrpc="2.0")) + "\n")
            proc.stdin.flush()
        except OSError:
            raise stopped()

    def answer(ident):
        while True:
            try:
                line = lines.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise SetupError("no answer from the library server in %d seconds" % timeout)
            if line is None:
                raise stopped()
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if not isinstance(message, dict) or message.get("id") != ident:
                continue
            if "error" in message:
                error = message["error"]
                text = error.get("message") if isinstance(error, dict) else error
                raise SetupError("the library server refused the request: %s" % text)
            return message.get("result") or {}

    try:
        send({"id": 1, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL, "capabilities": {},
            "clientInfo": {"name": "gdh-library", "version": VERSION}}})
        answer(1)
        send({"method": "notifications/initialized"})
        send({"id": 2, "method": "tools/call", "params": {"name": tool, "arguments": arguments}})
        return answer(2)
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        reader.join(1)
        # A child of the server can still hold the pipe. Closing it would then wait for that child.
        if not reader.is_alive():
            proc.stdout.close()
        log.close()


def save(result, path):
    """Write the image or the file text of a result to one path. Return the byte count.

    A file answer has two text parts: one line that names the license, then the file.
    """
    parts = [p for p in result.get("content") or [] if isinstance(p, dict)]
    images = [p for p in parts if p.get("type") == "image" and p.get("data")]
    texts = [p.get("text", "") for p in parts if p.get("type") == "text"]
    if images:
        data = base64.b64decode(images[0]["data"])
    elif texts:
        data = texts[-1].encode("utf-8")
        for line in texts[:-1]:
            print(line, file=sys.stderr)
    else:
        raise SetupError("the answer holds no text and no image, so nothing was written")
    with open(path, "wb") as handle:
        handle.write(data)
    return len(data)


def parse_arguments(words):
    """Turn name=value and name:=value words, one JSON object, or - (stdin) into a dict."""
    if words == ["-"]:
        words = [sys.stdin.read()]
    if len(words) == 1 and words[0].lstrip().startswith("{"):
        try:
            return json.loads(words[0])
        except ValueError as error:
            raise SetupError("the arguments are not JSON: %s; name=value needs no quotes" % error)
    out = {}
    for word in words:
        name, sign, value = word.partition("=")
        if not sign or not name.rstrip(":"):
            raise SetupError("write each argument as name=value, not %r" % word)
        if name.endswith(":"):
            try:
                value = json.loads(value)
            except ValueError:
                raise SetupError("%s takes a JSON value, not %r" % (name + "=", value))
        out[name.rstrip(":")] = value
    return out


def cmd_locate(args):
    found = locate(args.library)
    if args.json:
        print(json.dumps({"found": found}))
    elif not found:
        print("library: none found")
    for item in [] if args.json else found:
        print("library: %s (found by %s, %s%s)" % (
            item["path"], item["foundBy"], "ready" if item["ready"] else "needs `npm ci` once",
            "; ask before the first call" if item["foundBy"] == "folder name" else ""))
    return 0 if found else 1


def cmd_call(args):
    arguments = parse_arguments(args.arguments)
    if not (args.library or os.environ.get(ENV)):
        raise SetupError("name the checkout with --library or %s; run `locate` to find it" % ENV)
    found = [item for item in locate(args.library) if item["foundBy"] != "folder name"]
    if not found:
        raise SetupError("nothing was started")
    path = found[0]["path"]
    result = call(command(path, args.owner), path, args.tool, arguments)
    failed = bool(result.get("isError"))
    if args.json:
        print(json.dumps(result))
    else:
        for part in result.get("content") or []:
            if part.get("type") == "text" and (failed or not args.output):
                print(part.get("text", ""))
            elif part.get("type") == "image" and not args.output:
                print("[image: %s; use -o to save it]" % part.get("mimeType", "unknown type"))
    if args.output and not failed:
        size = save(result, args.output)
        print("wrote %s (%d bytes)" % (args.output, size), file=sys.stderr)
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reach the owner's design library.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    find = sub.add_parser("locate", help="find a local checkout; starts nothing")
    one = sub.add_parser("call", help="make one read-only tool call")
    one.add_argument("tool")
    one.add_argument("arguments", nargs="*", metavar="name=value")
    one.add_argument("--owner", action="store_true", help="only when the user owns the library")
    one.add_argument("-o", "--output", help="write the returned file or image here")
    for item in (find, one):
        item.add_argument("--library", metavar="DIR")
        item.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    # Library text holds arrows and symbols. A Windows pipe defaults to a code page that has none.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        return cmd_locate(args) if args.cmd == "locate" else cmd_call(args)
    except (SetupError, OSError) as error:
        print("library.py: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
