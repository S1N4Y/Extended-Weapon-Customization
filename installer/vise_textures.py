"""Texture tiling and .dgtex files. Taken from VISE (https://github.com/letilav0/VISE), MIT License, Copyright (c) 2026 letilav0.
See licences/VISE - MIT.txt. Only difference: reading of the 64 KiB patterns, size 16 (PATTERNS_64K[4])."""
from __future__ import annotations
import struct
ELEMENT_BYTES = {
    71: 8, 72: 8,
    77: 16, 78: 16,
    80: 8, 81: 8,
    83: 16, 84: 16,
    95: 16, 96: 16,
    98: 16, 99: 16,
}
BLOCK_FORMATS = set(range(70, 85)) | {95, 96, 98, 99}

PATTERNS_4K = [
    [1, 2, 3, 4, -1, -2, -3, -4, -5, 5, -6, 6],
    [0, 1, 2, 3, -1, -2, -3, 4, -4, 5, -5, 6],
    [0, 0, 1, 2, -1, -2, -3, 3, -4, 4, -5, 5],
    [0, 0, 0, 1, -1, -2, 2, 3, -3, 4, -4, 5],
    [0, 0, 0, 0, -1, -2, 1, 2, -3, 3, -4, 4],
]
PATTERNS_64K = [
    [1, 2, 3, -2, -1, -3, 4, -4, -5, 5, -6, 6, -7, 7, -8, 8],
    [0, 1, 2, 3, -1, -2, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8],
    [0, 0, 1, 2, -1, -2, 3, -3, -4, 4, -5, 5, -6, 6, -7, 7],
    [0, 0, 0, 1, -1, 2, 3, -2, -3, 4, -4, 5, -5, 6, -6, 7],
    [0, 0, 0, 0, 1, -1, 2, -2, -3, 3, -4, 4, -5, 5, -6, 6],
]
TAIL_GRID = [(16, 16), (16, 8), (8, 8), (8, 4), (4, 4)]



PATTERNS_64K[4] = [0, 0, 0, 0, 1, -1, 2, -2, -3, 3, -4, 4, -5, 5, -6, 6]
HEAD_BYTES = 512
VERSION = 2
REPLACE = 1
ADD = 2

def tile_for_mode(mode: int) -> int:
    """Stock pools with mode 0 use 64 KiB tiles; other modes (e.g. 4) use 4 KiB tiles."""
    return 65536 if ((mode >> 1) & 0xF) == 0 else 4096


def element_bytes(fmt: int) -> int:
    if fmt not in ELEMENT_BYTES:
        raise ValueError(f"unsupported texture format {fmt}")
    return ELEMENT_BYTES[fmt]


def descriptor_fields(desc: bytes) -> dict:
    a, b, c = struct.unpack_from("<III", desc)
    base = (c & 0x1FFFFF) * 4096 if (c & 0x1FFFFF) not in (0, 0x1FFFFF) else None
    return {
        "width": (a & 0x3FFF) + 1,
        "height": ((a >> 14) & 0x3FFF) + 1,
        "mips": (a >> 28) + (b & 7),
        "format": (b >> 3) & 0x7F,
        "depth": ((b >> 10) & 0x7FF) + 1,
        "dimension": (b >> 21) & 3,
        "mode": b >> 23,
        "base": base,
    }


# ---- Gfx10 tiling ---------------------------------------------------------------------------------

def _part(pattern, v: int, from_x: bool) -> int:
    acc = 0
    for bit, shift in enumerate(pattern):
        if from_x and shift > 0:
            acc |= ((v >> (shift - 1)) & 1) << bit
        elif not from_x and shift < 0:
            acc |= ((v >> (-shift - 1)) & 1) << bit
    return acc


class Level:
    __slots__ = ("across", "down", "stored_across", "tile_x", "tile_y", "offset", "region", "tail")

    def __init__(self, across, down, stored_across, tile_x, tile_y, region, tail=False):
        self.across = across
        self.down = down
        self.stored_across = stored_across
        self.tile_x = tile_x
        self.tile_y = tile_y
        self.offset = 0
        self.region = region
        self.tail = tail


class Layout:
    """Maps mip levels of one 2D texture into a tiled GPU allocation."""

    def __init__(self, width: int, height: int, mips: int, fmt: int, tile: int):
        if tile not in (4096, 65536):
            raise ValueError(f"unsupported tile size {tile}")
        element = element_bytes(fmt)
        log = element.bit_length() - 1
        block = 4 if fmt in BLOCK_FORMATS else 1
        across = (width + block - 1) // block
        down = (height + block - 1) // block
        if mips < 1:
            raise ValueError("mips must be >= 1")
        half_bits, max_tail = (6, 8) if tile == 4096 else (8, 12)
        self.tile = tile
        self.element = element
        self.tile_across = 1 << (half_bits - log // 2)
        self.tile_down = 1 << (half_bits - (log + 1) // 2)

        def size_of(level):
            return max(1, (across + (1 << level) - 1) >> level), max(1, (down + (1 << level) - 1) >> level)

        levels = []
        tail = mips
        for i in range(mips):
            w, h = size_of(i)
            if mips > 1 and w <= self.tile_across // 2 and h <= self.tile_down and mips - i <= max_tail:
                tail = i
                break
            stored_across = ((w + self.tile_across - 1) // self.tile_across) * self.tile_across
            stored_down = ((h + self.tile_down - 1) // self.tile_down) * self.tile_down
            levels.append(Level(w, h, stored_across, 0, 0, stored_across * stored_down * element))
        offset = tile if tail < mips else 0
        for level in reversed(levels):
            level.offset = offset
            offset += level.region
        grid_x, grid_y = TAIL_GRID[log]
        for i in range(tail, mips):
            entry = max_tail - 1 - (i - tail)
            place = (16 << entry) if entry > 6 else (entry << 8)
            x = y = 0
            for bit in range(6):
                x |= ((place >> (9 + 2 * bit)) & 1) << bit
                y |= ((place >> (8 + 2 * bit)) & 1) << bit
            w, h = size_of(i)
            levels.append(Level(w, h, self.tile_across, x * grid_x, y * grid_y, tile, tail=True))
        self.levels = levels
        self.tail = tail
        self.size = offset

    def _encode_level(self, level_index: int, data: bytes, out: bytearray, tail_buf: bytearray | None):
        level = self.levels[level_index]
        element = self.element
        expect = level.across * level.down * element
        if len(data) != expect:
            raise ValueError(f"level {level_index}: expected {expect} bytes, got {len(data)}")
        pattern = PATTERNS_4K if self.tile == 4096 else PATTERNS_64K
        pat = pattern[element.bit_length() - 1]
        tiles_across = level.stored_across // self.tile_across
        xparts = [_part(pat, x + level.tile_x, True) for x in range(level.across)]
        src = 0
        if level.tail:
            for y in range(level.down):
                ypart = _part(pat, y + level.tile_y, False)
                for x in range(level.across):
                    at = xparts[x] | ypart
                    tail_buf[at:at + element] = data[src:src + element]
                    src += element
            return
        for y in range(level.down):
            row = (y // self.tile_down) * tiles_across
            ypart = _part(pat, y, False)
            for x in range(level.across):
                tile_index = row + x // self.tile_across
                at = level.offset + tile_index * self.tile + (xparts[x] | ypart)
                out[at:at + element] = data[src:src + element]
                src += element

    def tiled(self, levels: list[bytes]) -> bytes:
        """Tile mip payloads (largest first, linear block rows) into one allocation."""
        if len(levels) != len(self.levels):
            raise ValueError(f"expected {len(self.levels)} mip levels, got {len(levels)}")
        out = bytearray(self.size)
        tail_buf = bytearray(self.tile) if self.tail < len(self.levels) else None
        for i, data in enumerate(levels):
            self._encode_level(i, data, out, tail_buf)
        if tail_buf is not None:
            out[0:self.tile] = tail_buf
        return bytes(out)


def octets_dgtex(*, action: int, key: int, record: bytes, align: int,
                pool_rel: str, data: bytes, pieces: list[int]) -> bytes:
    """A DGTX v2 file. `record` is the 16-byte stock template record."""
    if not 0 <= key <= 0xFFFFFFFFFFFFFFFF:
        raise ValueError("key must fit in 64 bits")
    if action not in (REPLACE, ADD):
        raise ValueError("unknown action")
    if align not in (4096, 65536):
        raise ValueError("alignment must be 4096 or 65536")
    if len(record) != 16 or len(data) % 4096 != 0 or not (1 <= len(pieces) <= 32):
        raise ValueError("bad .dgtex inputs")
    if sum(pieces) != len(data) or any(piece <= 0 or piece % 4096 for piece in pieces):
        raise ValueError("pieces must be 4 KiB multiples summing to the texture data")
    rel_text = pool_rel.replace("/", "\\")
    rel = rel_text.encode("ascii")
    rec = bytearray(record)
    address_word = struct.unpack_from("<I", rec, 8)[0] & ~0x1FFFFF
    struct.pack_into("<I", rec, 8, address_word)
    head = bytearray(HEAD_BYTES)
    head[0:4] = b"DGTX"
    struct.pack_into("<IIIQ", head, 4, VERSION, action, align, key)
    head[24:40] = rec
    struct.pack_into("<II", head, 40, len(data), len(pieces))
    struct.pack_into(f"<{len(pieces)}I", head, 48, *pieces)
    struct.pack_into("<H", head, 176, len(rel))
    head[178:178 + len(rel)] = rel
    return bytes(head) + data
