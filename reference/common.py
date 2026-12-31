"""Shared helpers: Spectrum colour checks, text and output."""
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROM = None


def text(s, col, row, words, colour):
    """Print words in a 5x7 font taken from the Spectrum ROM."""
    global ROM
    if ROM is None:
        from skoolkit import ROM48, read_bin_file
        ROM = bytes(read_bin_file(ROM48))
    for i, ch in enumerate(words):
        glyph = ROM[0x3D00 + 8 * (ord(ch) - 32):][:8]
        for y, bits in enumerate(glyph):
            for x in range(8):
                on = bits & (128 >> x)
                s[row * 8 + y, (col + i) * 8 + x] = colour if on else 0


def save(name, frames):
    """Check the colour rules, add a black border and write the frames."""
    bad = 0
    for s in frames:
        cells = s.reshape(24, 8, 32, 8).transpose(0, 2, 1, 3).reshape(768, 64)
        lo, hi = cells.min(1)[:, None], cells.max(1)[:, None]
        bad += int(((cells != lo) & (cells != hi)).any(1).sum())
        bad += int((((lo & 8) != (hi & 8)) & (lo > 0)).sum())
    print(name, len(frames), 'frames, cells breaking the colour rules:', bad)
    full = np.zeros((len(frames), 240, 320), np.uint8)
    full[:, 24:216, 32:288] = np.stack(frames)
    (HERE / f'{name}.raw').write_bytes(full.tobytes())


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9],
                  [15, 7, 13, 5]])


def dither(level):
    """Turn 96x128 block levels (0 to 1) into 192x256 on/off pixels."""
    big = np.repeat(np.repeat(np.floor(level * 16 + .4), 2, 0), 2, 1)
    return big > np.tile(BAYER, (48, 64))


def by_cell(values, pick):
    """Give every 8x8 cell one colour: pick(mean of the 4x4 blocks)."""
    mean = values.reshape(24, 4, 32, 4).mean((1, 3))
    return np.repeat(np.repeat(pick(mean), 8, 0), 8, 1)
