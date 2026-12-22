#!/usr/bin/env python3
"""Miso on the Night Shift.

A tiny orange tabby runs the 3 a.m. till: uniform vest, MISO name
tag, one paw on the scanner, and a receipt for a single carton of
milk that spools all the way to the floor.

The picture ships beside this file as cat.png. This program checks
it really is a whole 1024x1024 PNG within the 1 MiB cap (signature,
IHDR dimensions, every chunk's CRC, and a closing IEND), then writes
it atomically to /output/entry.png.
"""

import binascii
import os
import struct
import sys

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1_048_576
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
OUTPUT_PATH = "/output/entry.png"


def load_picture(path):
    with open(path, "rb") as handle:
        return handle.read()


def check_signature(data):
    if len(data) < len(PNG_SIGNATURE) or not data.startswith(PNG_SIGNATURE):
        raise ValueError("cat.png does not start with the PNG signature")


def walk_chunks(data):
    """Yield (kind, payload) for each chunk, verifying every CRC."""
    offset = len(PNG_SIGNATURE)
    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError("cat.png ends inside a chunk header")
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        kind = data[offset + 4 : offset + 8]
        start = offset + 8
        end = start + length
        if end + 4 > len(data):
            raise ValueError(f"cat.png chunk {kind!r} overruns the file")
        payload = data[start:end]
        (stored_crc,) = struct.unpack(">I", data[end : end + 4])
        if binascii.crc32(kind + payload) & 0xFFFFFFFF != stored_crc:
            raise ValueError(f"cat.png chunk {kind!r} fails its CRC check")
        yield kind, payload
        offset = end + 4
        if kind == b"IEND":
            if offset != len(data):
                raise ValueError("cat.png has trailing bytes after IEND")
            return
    raise ValueError("cat.png has no IEND chunk")


def picture_size(data):
    for kind, payload in walk_chunks(data):
        if kind == b"IHDR":
            if len(payload) != 13:
                raise ValueError("cat.png IHDR chunk has the wrong length")
            width, height = struct.unpack(">II", payload[:8])
            return width, height
    raise ValueError("cat.png has no IHDR chunk")


def validate(data):
    if not data:
        raise ValueError("cat.png is empty")
    if len(data) > MAX_BYTES:
        raise ValueError(f"cat.png is {len(data)} bytes, over the 1 MiB cap")
    check_signature(data)
    width, height = picture_size(data)
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise ValueError(
            f"cat.png is {width}x{height}, expected "
            f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
        )
    # Walk the whole file once more so every chunk CRC is checked,
    # not just the header's.
    for _kind, _payload in walk_chunks(data):
        pass
    return width, height


def write_atomically(target, data):
    folder = os.path.dirname(target)
    os.makedirs(folder, exist_ok=True)
    temporary = target + ".tmp"
    with open(temporary, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, target)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "cat.png")
    data = load_picture(source)
    width, height = validate(data)
    write_atomically(OUTPUT_PATH, data)
    print(f"wrote {OUTPUT_PATH}: {len(data)} bytes, {width}x{height}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
