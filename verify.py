import json
import os
from pathlib import Path
import resource
import select
import signal
import sqlite3
import subprocess
import tempfile
import time


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def rpc(child, message, *args):
    print(json.dumps(dict(message=message, args=args), ensure_ascii=False), file=child.stdin, flush=True)
    if not select.select([child.stdout], [], [], 45 if message != "status" else 5)[0]:
        raise TimeoutError(message)
    line = child.stdout.readline()
    if not line:
        raise RuntimeError(f"process exited during {message}")
    value = json.loads(line)["reply"]
    return value["string"] if isinstance(value, dict) else value


def check(child, message, expected, *args):
    assert rpc(child, message, *args) is True
    if message == "slow":
        time.sleep(0.2)
        assert rpc(child, "cancel") is True
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        time.sleep(0.02)
        result = rpc(child, "status")
        if result != "pending":
            print(message, result, flush=True)
            assert (result if isinstance(expected, str) else json.loads(result)) == expected
            return
    raise TimeoutError(message)


def exercise(command, db, write=False):
    started = time.monotonic()
    with subprocess.Popen([*command, "--native", f"db={db}"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, start_new_session=True, preexec_fn=limits) as child:
        try:
            title = "Wings '中文'"
            if write:
                check(child, "save", {"changes": 1}, title)
                check(child, "rollback", "failed")
            check(child, "list", {"rows": [[title]]})
            check(child, "scalars", {"rows": [[-42, 2.75, 1, None]]})
            if write and db != ":memory:":
                check(child, "slow", "cancelled")
                check(child, "list", {"rows": [[title]]})
            child.stdin.close()
            assert child.wait(timeout=5) == 0
            print(command[0], round(time.monotonic() - started, 2), "seconds", flush=True)
        finally:
            if child.returncode is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait(timeout=5)


def main():
    wings = os.environ.get("WINGS", "wings")
    vm = Path(wings).with_name("wings-vm")
    source = Path(__file__).resolve().parent / "examples/notes"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        db = root / "notes.db"
        for action, target in [("build-app", "bundle"), ("build-exe", "notes")]:
            subprocess.run([wings, action, source, "-o", root / target], check=True, timeout=30)
        denied = subprocess.run([root / "notes"], capture_output=True, timeout=10)
        assert denied.returncode != 0 and b"native.db" in denied.stderr
        exercise([vm, "serve", "--trusted", root / "bundle"], db, write=True)
        with sqlite3.connect(db) as connection:
            assert connection.execute("SELECT title FROM notes").fetchall() == [("Wings '中文'",)]
        exercise([root / "notes"], db)
        exercise([wings, "run", source, "--"], db)
        exercise([root / "notes"], ":memory:", write=True)


if __name__ == "__main__":
    main()
