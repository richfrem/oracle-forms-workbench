#!/usr/bin/env python3
"""
crop_anchor.py (CLI)
=====================================

Purpose:
    Crops an anchor image (a button label, a prompt, a message) out of a screenshot for the headless runner, in the
    one order everyone gets wrong: X, Y, width, height (macOS `sips --cropOffset` takes Y then X, and a swapped crop
    of a flat area matches anywhere at 100%). Refuses a flat crop (one colour: it would match anywhere). Standard
    library only; reads and writes 8-bit PNG screenshots as scrot, Java Robot and the runner write them.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 crop_anchor.py shot.png 94 524 34 14 assets/app/btn_check_on.png

CLI Arguments:
    source  Screenshot PNG.   x y  Top-left corner in pixels.   width height  Size in pixels.   out  Anchor PNG to write.

Output / exit codes:
    Prints the written size and the number of distinct colours. 0 = written, 1 = flat or outside the image, 2 = bad input.
"""

import struct
import sys
import zlib
from pathlib import Path
from typing import List, Tuple


def read_png(path: Path) -> Tuple[int, int, int, List[bytearray]]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or inter:
                raise ValueError("need an 8-bit RGB or RGBA PNG that is not interlaced")
        elif kind == b"IDAT":
            idat += body
    bpp = 3 if ctype == 2 else 4
    raw, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, bpp, rows


def write_png(path: Path, w: int, h: int, bpp: int, rows: List[bytes]) -> None:
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2 if bpp == 3 else 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 6 or not all(x.isdigit() for x in a[1:5]) or not Path(a[0]).is_file():
        print("usage: crop_anchor.py SHOT.png X Y WIDTH HEIGHT OUT.png   (X first, then Y)", file=sys.stderr)
        return 2
    x, y, cw, ch = map(int, a[1:5])
    try:
        w, h, bpp, rows = read_png(Path(a[0]))
    except (ValueError, zlib.error, struct.error) as exc:
        print(f"FAIL  {a[0]}: {exc}", file=sys.stderr)
        return 2
    if cw < 1 or ch < 1 or x + cw > w or y + ch > h:
        print(f"FAIL  crop {x},{y} {cw}x{ch} is outside the {w}x{h} image", file=sys.stderr)
        return 1
    crop = [bytes(r[x * bpp:(x + cw) * bpp]) for r in rows[y:y + ch]]
    colours = {r[i:i + bpp] for r in crop for i in range(0, len(r), bpp)}
    if len(colours) < 2:
        print(f"FAIL  the crop at {x},{y} is a single colour: it would match anywhere. Check X and Y (X first).", file=sys.stderr)
        return 1
    write_png(Path(a[5]), cw, ch, bpp, crop)
    print(f"wrote {a[5]} ({cw}x{ch}, {len(colours)} colours) from {a[0]} at x={x} y={y}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
