"""Fast run-length encoder.

Reads the single input file named by MAKEFUN_INPUT_DIR (default /input),
encodes each maximal run of the same lowercase letter as the letter
followed by its decimal count, and writes the result to the matching
.out file in MAKEFUN_OUTPUT_DIR (default /output).

Most runs in the test data are short and very many have length one, so
instead of paying a Python callback for every run this first builds,
with C-level byte operations only, the encoding that would be right if
every run had length one: a buffer twice the input length filled with
the digit one, letters dropped into the even positions by a strided
assignment. One compiled bytes regex then collapses each maximal
repetition of the same letter-one pair into letter plus true count.
The regex engine scans in C, and the replacement callback fires only
for runs longer than one -- never at all on alternating inputs. The
callback is a dict lookup keyed by the whole matched bytes for the
common short counts, so it does no formatting work at all there; only
runs longer than 32 fall back to formatting their count. A single run
spanning the whole line is detected first with one C-level comparison
and answered directly, since the regex would otherwise walk every
repeated pair and hash a giant match key.
"""

import os
import re

# A letter, the digit one, then that same letter-one pair at least
# once more. The group must be named: a numeric backreference right
# before the digit one would be read as a two-digit group number.
_REPEATED_PAIR = re.compile(rb"(?P<ch>[a-z])1(?:(?P=ch)1)+")

# Replacement for every short run: the matched bytes (a letter-one
# pair repeated count times) map straight to letter + count. Counts
# 2..32 cover every short-run test shape; building the table costs
# well under a millisecond.
_SHORT_RUN = {
    (bytes([letter]) + b"1") * count: bytes([letter]) + str(count).encode()
    for letter in range(ord("a"), ord("z") + 1)
    for count in range(2, 33)
}


def _collapse(match):
    """Turn a matched run of letter-one pairs into letter + count."""
    raw = match.group()
    hit = _SHORT_RUN.get(raw)
    if hit is not None:
        return hit
    return raw[:1] + str(len(raw) // 2).encode()


def encode(line):
    """Return the run-length encoding of a bytes line of a-z letters."""
    if not line:
        return b""
    # One run for the whole line: answer without the regex pass. On
    # other inputs this fails at the second letter almost always, and
    # in the worst case it is still a single memcmp.
    if line == line[:1] * len(line):
        return line[:1] + str(len(line)).encode()
    # Assume every run has length one, then fix the longer runs.
    spread = bytearray(b"1" * (2 * len(line)))
    spread[::2] = line
    return _REPEATED_PAIR.sub(_collapse, bytes(spread))


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as handle:
        data = handle.read()
    # Strip only the line ending; letters are a-z so this eats no data.
    line = data.rstrip(b"\r\n")
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "wb") as handle:
        handle.write(encode(line) + b"\n")


if __name__ == "__main__":
    main()
