#!/usr/bin/env python3
"""Record only explicitly supplied, non-secret lab commands and real output."""
import datetime
import pathlib
import shlex
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMMANDS = ROOT / "homework/session_17/exercise_01/linux_commands.txt"
COMMANDS.parent.mkdir(parents=True, exist_ok=True)
if len(sys.argv) < 4 or sys.argv[2] != "--":
    sys.exit("Usage: record-command.py OUTPUT -- COMMAND [ARG ...]")
output = ROOT / sys.argv[1]
output.parent.mkdir(parents=True, exist_ok=True)
command = sys.argv[3:]
header = f"\n# {datetime.datetime.now(datetime.timezone.utc).isoformat()}\n$ {shlex.join(command)}\n"
with COMMANDS.open("a") as log:
    log.write(header)
with output.open("a") as evidence:
    evidence.write(header)
    evidence.flush()
    print(header, end="", flush=True)
    proc = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for data in iter(proc.stdout.readline, b""):
        text = data.decode(errors="replace")
        evidence.write(text)
        evidence.flush()
        print(text, end="", flush=True)
    status = proc.wait()
    trailer = f"\n[exit={status}]\n"
    evidence.write(trailer)
    print(trailer, end="", flush=True)
with COMMANDS.open("a") as log:
    log.write(f"# Exit status: {status}; output: {output.relative_to(ROOT)}\n")
sys.exit(status)
