#!/usr/bin/env python3
"""Measure one direct child without installing GNU time; stdout/stderr inherited."""
import json
import os
from pathlib import Path
import sys
import time

start = time.monotonic()
pid = os.fork()
if pid == 0:
    os.execvp(sys.argv[2], sys.argv[2:])
_, status, usage = os.wait4(pid, 0)
Path(sys.argv[1]).write_text(json.dumps({'elapsed_s': time.monotonic() - start, 'max_rss_kib': usage.ru_maxrss}))
sys.exit(os.waitstatus_to_exitcode(status))
