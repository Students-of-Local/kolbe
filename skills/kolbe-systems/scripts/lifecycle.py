#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate a handle schedule or check a JSON recording against its history."""
import argparse
import json
import random
import sys


def schedule(seed):
    rng = random.Random(seed)
    events, handles = [], []

    def emit(op, handle):
        events.append([len(events), op, handles[handle - 1], handle])

    def acquire(slot):
        handles.append(slot)
        emit("open", len(handles))
        return len(handles)

    # Pin the hard cases before exploring additional completion orders.
    a, b, c = rng.sample(range(3), 3)
    first = acquire(a)
    other = acquire(b)
    second = acquire(a)
    emit("error", first)
    emit("ok", first)
    emit("ok", other)
    third = acquire(a)
    emit("ok", third)
    emit("error", second)
    ordinary = acquire(c)
    emit("ok", ordinary)
    pending = []
    for _ in range(20):
        pending.append(acquire(rng.randrange(3)))
        if rng.randrange(3):
            emit(rng.choice(["ok", "error"]), pending.pop(rng.randrange(len(pending))))
        if rng.randrange(4) == 0:
            emit("error", rng.choice([first, other, ordinary]))
    rng.shuffle(pending)
    for handle in pending:
        emit(rng.choice(["ok", "error"]), handle)
    return events


def snapshot(prefix):
    """Derive each checkpoint from the entire prefix, without calling a registry."""
    openings = [(slot, h) for _, op, slot, h in prefix if op == "open"]
    ended = dict.fromkeys(h for _, op, _, h in prefix if op != "open")
    latest = dict(openings)
    active = [latest.get(slot, 0) if latest.get(slot) not in ended else 0 for slot in range(3)]
    return {"event": prefix[-1], "active": active,
            "live": sorted(h for _, h in openings if h not in ended), "released": list(ended)}


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("duplicate JSON field")
    return dict(items)


def check(seed, events, raw):
    if len(raw) > 131072:
        raise ValueError("recording too large")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(data) is not dict or set(data) != {"seed", "rows"}:
        raise ValueError("recording shape")
    if type(data["seed"]) is not int or data["seed"] != seed:
        raise ValueError("unexpected seed")
    if type(data["rows"]) is not list or len(data["rows"]) != len(events):
        raise ValueError("wrong observation count")
    for i, row in enumerate(data["rows"]):
        expected = snapshot(events[:i+1])
        if type(row) is not dict or set(row) != set(expected):
            raise ValueError(f"event {i}: invalid fields")
        for key, value in expected.items():
            # These fields contain only flat, ordered arrays of integers and strings.
            # JSON comparison distinguishes true, 1 and 1.0.
            if json.dumps(row[key]) != json.dumps(value):
                raise ValueError(f"event {i}: unexpected {key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=int)
    parser.add_argument("--check", action="store_true", help="read a recording from standard input")
    args = parser.parse_args()
    if not 0 <= args.seed < 2**31:
        parser.error("seed must be between 0 and 2147483647")
    events = schedule(args.seed)
    if not args.check:
        print(json.dumps({"seed": args.seed, "events": events}))
        return
    try:
        check(args.seed, events, sys.stdin.buffer.read(131073))
    except RecursionError:
        parser.error("invalid nesting")
    except (ValueError, OSError) as exc:
        parser.error(f"invalid recording: {exc}")
    print(json.dumps({"seed": args.seed, "checked": len(events)}))


if __name__ == "__main__":
    main()
