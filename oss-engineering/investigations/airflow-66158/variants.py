"""Build reader variants from the *installed upstream source* by text substitution, so nothing is re-typed."""
from __future__ import annotations

import inspect
import textwrap

from airflow.sdk.execution_time import supervisor as sup

SRC = textwrap.dedent(inspect.getsource(sup.make_buffered_socket_reader))


def _sub(src: str, pairs) -> str:
    for old, new in pairs:
        if src.count(old) != 1:
            raise RuntimeError(f"upstream source changed, cannot patch: {old!r}")
        src = src.replace(old, new)
    return src


# Option A: remember how far the buffer was already searched (same idea as stale-closed PR #71669).
CURSOR = [
    ("    def process(buffer: bytearray) -> bytearray:\n",
     "    search_from = 0\n\n    def process(buffer: bytearray) -> bytearray:\n        nonlocal search_from\n"),
    ('buffer.find(b"\\n")', 'buffer.find(b"\\n", search_from)'),
    ("  # Update the buffer with remaining data\n",
     "  # Update the buffer with remaining data\n            search_from = 0\n        search_from = len(buffer)\n"),
    ("                buffer = bytearray()\n            return False\n",
     "                buffer = bytearray()\n                nonlocal search_from\n                search_from = 0\n            return False\n"),
]
# Option B: also walk the buffer by offset, so many short lines per read do not re-copy the remainder each time.
OFFSETS = [
    ("""        while (newline_pos := buffer.find(b"\\n")) != -1:
            line = buffer[: newline_pos + 1]
            gen.send(line)
            buffer = buffer[newline_pos + 1 :]  # Update the buffer with remaining data
        return buffer
""", """        start = 0
        while (newline_pos := buffer.find(b"\\n", max(start, search_from))) != -1:
            gen.send(buffer[start : newline_pos + 1])
            start = newline_pos + 1
        if start:
            buffer = buffer[start:]
        search_from = len(buffer)
        return buffer
"""),
    CURSOR[0], CURSOR[3],
]
BIG = [("buffer_size: int = 4096", "buffer_size: int = 65536")]


def build(pairs):
    src = _sub(SRC, pairs)
    if "nonlocal search_from\n                search_from" in src:  # nonlocal must precede use in cb()
        src = src.replace("                nonlocal search_from\n", "")
        src = src.replace("        nonlocal buffer, read_buffer\n", "        nonlocal buffer, read_buffer, search_from\n")
    ns: dict = {}
    exec(compile("from __future__ import annotations\n" + src, "<variant>", "exec"), sup.__dict__ | {}, ns)
    return ns["make_buffered_socket_reader"]


VARIANTS = {
    "upstream": sup.make_buffered_socket_reader,
    "A_cursor": build(CURSOR),
    "64KiB_only": build(BIG),
    "A_cursor_64KiB": build(CURSOR + BIG),
    "B_offsets_4KiB": build(OFFSETS),
    "B_offsets_64KiB": build(OFFSETS + BIG),
}
