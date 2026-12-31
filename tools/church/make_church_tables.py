"""Write the tables for the Z80 from the reference model.

make_church_tables.py output_folder

Nothing here is a stored movement. The tables hold the still scene, the
glass of one window, eight poses of the child, and sizes that depend only on
the row of the floor.
"""
import sys
from pathlib import Path

import numpy as np

import child
import church_model as model
import scene

ROW_RECORD = 32                         # bytes, see Row_Data in the .asm
SLOT_START = 2                          # a strip starts here in its 16 bytes


def data_lines(values, kind='DEFB'):
    """Return DEFB or DEFW lines of 16 values with their index range."""
    digits = 2 if kind == 'DEFB' else 4
    limit = 1 << 4 * digits
    lines = []
    for i in range(0, len(values), 16):
        part = [int(v) for v in values[i:i + 16]]
        if min(part) < -limit // 2 or max(part) >= limit:
            raise ValueError(f'{part} does not fit in {kind}')
        words = ', '.join(f'0x{v % limit:0{digits}X}' for v in part)
        lines.append(f'        {kind}    {words}'
                     f'  ; {i}-{i + len(part) - 1}')
    return lines


def pack(pixels):
    """Pack flags into bytes, the leftmost pixel in the top bit."""
    return np.packbits(np.asarray(pixels, bool), axis=-1)


def screen_address(line):
    """Return the address of the first byte of a TV line."""
    return (0x4000 | (line & 0xC0) << 5 | (line & 7) << 8
            | (line & 0x38) << 2)


def encode(picture):
    """Return a picture as 6912 bytes of screen memory."""
    out = np.zeros(6912, np.uint8)
    view = scene.cells(picture)
    paper = np.zeros((24, 32), np.uint8)
    for y, x in np.ndindex(24, 32):
        cell = view[y, x]
        used = set(np.unique(cell).tolist())
        if scene.CYAN in used:          # sky: the sun only sets pixels
            ink = scene.SUN & 7 if used == {scene.CYAN} else 0
            paper[y, x] = scene.CYAN
            attribute = 0x40 | (scene.CYAN & 7) << 3 | ink
        else:
            colours = used - {0}
            if len(colours) > 1:
                sys.exit(f'FAIL: cell {y}, {x} needs colours {used}')
            # stone colour in the empty cells that the child passes, so
            # that the edge of light shows there too
            passed = child.TOP_ROW <= 8 * y - scene.SKY < (
                child.TOP_ROW + child.ROWS)
            colour = colours.pop() if colours else scene.STONE * passed
            attribute = colour & 7 | (colour & 8) << 3
        out[6144 + 32 * y + x] = attribute
    bits = pack(picture != scene.spread(paper))
    for line in range(192):
        at = screen_address(line) - 0x4000
        out[at:at + 32] = bits[line]
    return out


def glass_table():
    """Return, for each half row of a window, its edges as a DEFB line."""
    lines, starts, at = [], [], 0
    for height, edges in enumerate(model.WINDOW_EDGES):
        starts.append(f'Glass + {at}')
        words = ', '.join(map(str, [len(edges)] + edges))
        lines.append(f'        DEFB    {words}  ; half row {height}')
        at += 1 + len(edges)
    pointers = []
    for i in range(0, len(starts), 4):
        pointers.append(f'        DEFW    {", ".join(starts[i:i + 4])}'
                        f'  ; {i}-{i + 3}')
    return lines, pointers


def row_records():
    """Return one 32-byte record for each floor row that light reaches."""
    lines = []
    growth = np.diff(model.LENGTH_SLOPE + model.LENGTH_SLOPE[-1:])
    if growth.min() < 0 or growth.max() > 4:
        sys.exit('FAIL: Multiples holds only 0 to 4 times Length')
    for i, row in enumerate(model.ROWS):
        middle = int(model.CENTRE[i])           # of a strip, in pixels
        aligned = -middle % 8                   # shift that puts it on a byte
        size = int(model.STRIP_BYTES[i])
        centre = aligned * 16 + (middle + aligned) // 8
        lines += [
            f'        DEFW    {model.LENGTH_BASE[i]}'
            f'  ; floor row {row}: its height in the window at G_BASE',
            f'        DEFB    LOW Multiples + {3 * growth[i]}, '
            f'{aligned}, {size}',
            f'        DEFB    LOW (Shift_Right + 5 * {10 - size}), '
            f'HIGH Strips + {i}, LOW (Shift_Left + 5 * {10 - size}), '
            f'LOW Blit_{size}',
            f'        DEFB    {centre}, HIGH Blank, '
            f'HIGH Edge_Pixels + {i // 2}, SLOT_START',
            f'        DEFW    0x{screen_address(int(row) + scene.SKY):04X}',
            '        DEFB    0',
            '        DEFB    ' + ', '.join(
                f'LOW {b}, HIGH {b}, 1' for b in
                (f'0x{int(v) % 65536:04X}' for v in model.BASE[i])),
            f'        DEFB    {(2 * int(model.WIDTH[i]) + 5) // 4 + 1}']
    return lines


def cell_records():
    """Return one record for each row of cells that light reaches."""
    lines = []
    for c, row in enumerate(model.MIDDLES):
        first = max(model.FIRST_ROW, row - 4)
        last = min(model.LAST_ROW, row + 3)
        line = row - 4 + scene.SKY
        lines += [
            f'        DEFW    {model.MIDDLE_BASE[c]}'
            f'  ; cells of floor rows {row - 4}-{row + 3}',
            f'        DEFB    {model.MIDDLE_SLOPE[c]}, {last - first + 1}',
            f'        DEFW    0x{screen_address(line):04X}, '
            f'0x{0x5800 + line // 8 * 32:04X}',
            '        DEFW    ' + ', '.join(
                f'0x{v % 65536:04X}' for v in model.GAP_BASE[c]),
            '        DEFB    0xFF, 0, 0, 0, 0, 0, 0, 0']
    return lines


def number_cells(cells, first=()):
    """Give the same number to the same cells. Return (numbers, cells)."""
    known = {cell: n for n, cell in enumerate(first)}
    numbers = [known.setdefault(cell, len(known)) for cell in cells]
    if len(known) > 255:
        sys.exit('FAIL: too many different cells')
    return numbers, list(known)


def child_tables():
    """Return the child's poses and the wall behind, as named tables."""
    top = child.TOP_ROW + scene.SKY
    wall = pack(model.EMPTY[top:top + child.ROWS] > 0)
    rows = range(0, child.ROWS, 8)
    behind, different = number_cells(
        [bytes(wall[r:r + 8, c]) for c in range(32) for r in rows])
    glassy = ~model.GREY[::8, ::8]
    if glassy[1:].any():
        sys.exit('FAIL: glass below the first row of cells')
    # a cell is 8 pairs: the edge to add, and what to keep of the wall
    empty = b'\0\xff' * 8
    drawn = []
    for black, edge in child.DRAWN:
        pairs = np.stack([pack(edge), pack(~black)], 2)
        drawn.append([bytes(pairs[r:r + 8, c].ravel())
                      for c in range(child.COLUMNS) for r in rows])
    numbers = []
    for n, cells in enumerate(drawn):
        # the pose before this one may lie a column further to the right
        now = child.first_column(n * child.STEP)
        shift = now - child.first_column((n - 1) * child.STEP)
        old = drawn[n - 1]
        if any(cell != empty for cell in old[:shift * len(rows)]):
            sys.exit('FAIL: a pose would leave something behind')
        for i, cell in enumerate(cells):
            at = i + shift * len(rows)
            clean = at >= len(old) or old[at] == empty
            numbers.append(None if cell == empty and clean else cell)
    found, kinds = number_cells([c or empty for c in numbers], [empty])
    index = [255 if c is None else n for c, n in zip(numbers, found)]
    spans = []
    for pose in child.SPANS:
        for ends in pose:
            spans += ends + [0] * (4 - len(ends))
    return (('Child_Spans', 256, spans),
            ('Child_Cells', 16, b''.join(kinds)),
            ('Wall_Cells', 8, b''.join(different)),
            ('Child_Index', 1, index), ('Wall_Index', 1, behind),
            ('Glass_Columns', 1, glassy[0]))


def main():
    """Write config.asm, tables.asm and scene.asm."""
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    end = model.FIRST_X + model.STEP * model.MOVES
    # where the sun's 4 columns lie clear of the wall in the top 16 lines
    clear = [c for c in range(29) if model.OPEN[:2, c:c + 4].all()]
    config = {
        'FIRST_X': model.FIRST_X, 'END_X': end, 'STEP_X': model.STEP,
        'MOVES': model.MOVES, 'PERIOD': model.PERIOD,
        'CELL_ROWS': model.CELL_ROWS, 'FLOOR_ROWS': len(model.ROWS),
        'K_FACTOR': model.K_FACTOR, 'SUN_FACTOR': model.SUN_FACTOR,
        'SUN_TOP': model.SUN_TOP, 'SUN_LINES': model.SUN_LINES,
        'REACH_BASE': model.REACH_BASE, 'REACH_FACTOR': model.REACH_FACTOR,
        'LENGTH_TOP': model.LENGTH_TOP, 'LENGTH_BASE': 128 * model.G_BASE,
        'FIRST_SLOPE': model.LENGTH_SLOPE[0], 'BUILDS': model.BUILDS,
        'FIRST_CLEAR': clear[0], 'LAST_CLEAR': clear[-1],
        'SLOT_START': SLOT_START,
        'CHILD_FIRST': child.FIRST, 'CHILD_PICTURES': child.PICTURES,
        'CHILD_STEP': child.STEP, 'CHILD_POSES': child.POSES,
        'CHILD_START': child.START, 'CHILD_COLUMNS': child.COLUMNS,
        'CHILD_ROWS': child.ROWS // 8, 'CHILD_LEVELS': child.LEVELS,
        'CHILD_SCREEN': screen_address(child.TOP_ROW + scene.SKY),
        'SHADOW_START': child.START - child.ORIGIN,
        'SHADOW_ZERO': model.SHADOW_ZERO,
        'FEET_ROWS': child.FOOT - model.FIRST_ROW,
        'FIRST_UNITS': (model.LENGTH_SLOPE[child.FOOT - model.FIRST_ROW]
                        - model.FOOT_SLOPE),
        'G_BASE': model.G_BASE, 'LEAN_FACTOR': model.LEAN_FACTOR}
    heading = '; Written by tools/church/make_church_tables.py. Do not edit.'
    (folder / 'config.asm').write_text('\n'.join(
        [heading] + [f'{name:15} EQU {value}'
                     for name, value in config.items()]) + '\n')

    screen = encode(scene.draw()[0])
    (folder / 'scene.asm').write_text('\n'.join(
        [heading] + data_lines(screen)) + '\n')

    glass, pointers = glass_table()
    steps = np.arange(40)
    half_masks = pack(steps[None] < np.arange(43)[:, None]).ravel()
    sun_masks = pack(np.arange(32)[None] < np.arange(33)[:, None]).ravel()
    signed = [model.SUN_WIDTH[min(d, 256 - d)] for d in range(256)]
    wall = np.array([screen[screen_address(y) - 0x4000:][:32]
                     for y in range(32)]).ravel()
    sky = np.where(model.OPEN[:4], 255, 0).ravel()
    colours = (scene.COLOURS & 7).T.ravel()
    out = [heading, 'Row_Data:'] + row_records()
    out += ['Cell_Data:'] + cell_records()
    out += ['Light_Colours:'] + data_lines(colours)
    for name, body in (
            ('Edge_Pixels', data_lines((model.EDGE_PIXELS * 5).ravel())),
            ('Sun_Width', data_lines(signed)),
            ('Reversed', data_lines([int(f'{n:08b}'[::-1], 2)
                                     for n in range(256)])),
            ('Wall_Top', data_lines(wall)),
            ('Half_Masks', data_lines(half_masks))):
        out += ['        ALIGN   256', f'{name}:'] + body
    for name, body in (
            ('Sun_Masks', data_lines(sun_masks)),
            ('Same_As', data_lines(model.SAME_AS)),
            ('Open_Sky', data_lines(sky))):
        out += ['        ALIGN   256', f'{name}:'] + body
    for name, align, body in child_tables():
        out += [f'        ALIGN   {align}', f'{name}:'] + data_lines(body)
    out += ['Glass_Starts:'] + pointers + ['Glass:'] + glass
    (folder / 'tables.asm').write_text('\n'.join(out) + '\n')


if __name__ == '__main__':
    main()
