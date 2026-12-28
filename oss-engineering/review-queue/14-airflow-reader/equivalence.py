"""Compare a clean and patched socket reader, including exceptions and early stops."""

import argparse
import random
from pathlib import Path

from probe import load_reader


class Socket:
    def __init__(self, events):
        self.events = iter(events)

    def recv_into(self, target):
        event = next(self.events)
        if isinstance(event, type):
            raise event("synthetic failure")
        assert len(event) <= len(target)
        target[: len(event)] = event
        return len(event)


def trace(reader, seed, size, events, limit, fail):
    result = []

    def receive():
        count = 0
        while True:
            if count == limit:
                if fail:
                    raise ValueError("stopped")
                return
            line = yield
            result.append((type(line), bytes(line)))
            count += 1

    def on_close(sock):
        result.append("closed")

    try:
        callback, close = reader(
            receive(), data=seed, buffer_size=size, on_close=on_close
        )
    except (StopIteration, ValueError) as exc:
        return [(type(exc), exc.args)]
    assert close is on_close
    socket = Socket(events)
    for _ in events:
        try:
            result.append(callback(socket))
        except (OSError, ValueError) as exc:
            result.append((type(exc), exc.args))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    readers = (load_reader(args.base), load_reader(args.after))
    rng = random.Random(66158)
    modes = [(None, False)] + [
        (n, error) for n in (0, 1, 2, 4) for error in (True, False)
    ]
    for i in range(2500):
        size = rng.choice([1, 2, 7, 8, 23, 64, 1024, 4096])
        seed = b"\n".join(
            rng.randbytes(rng.randrange(20)) for _ in range(rng.randrange(5))
        )
        events = []
        for _ in range(rng.randrange(1, 14)):
            data = rng.randbytes(rng.randrange(1, size + 1))
            if rng.randrange(3) == 0:
                data = data[:-1] + b"\n"
            events.append(data)
        events.insert(
            rng.randrange(len(events)),
            rng.choice(
                [OSError, BlockingIOError, BrokenPipeError, ConnectionResetError]
            ),
        )
        events.extend([b"", b"", b"x", b"\n", b""])
        for limit, fail in modes:
            old, new = (trace(r, seed, size, events, limit, fail) for r in readers)
            assert old == new, (i, size, limit, fail, old, new)
    print(2500 * len(modes), "reader traces matched, seed 66158")


if __name__ == "__main__":
    main()
