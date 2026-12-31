"""Check the Z80 church against the Python model, TV frame by TV frame.

test_church.py program.bin symbols first pictures real|speccy [film.raw]

Every frame is drawn from what the video chip read while the beam moved,
so flicker, a torn line or a late write counts as wrong pixels.
"real" has the contended memory of a 48K Spectrum. "speccy" has the
simpler timing of the Speccy emulator.
The pictures before `first` are run but not looked at, so a long test can
be split into parts that run side by side. film.raw gets one frame for
each picture of the first crossing.
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'church'))

from beam import Beam, colours  # noqa: E402
from church_model import EMPTY, MOVES, OPEN, PERIOD, Model  # noqa: E402
from spectrum import FRAME, Spectrum, read_symbols  # noqa: E402

PROGRAM = 0x6000
FRAMES = 2                              # TV frames per picture


class Margins:
    """How close any write came to the TV beam, in T-states."""

    def __init__(self):
        self.after = self.before = FRAME

    def add(self, beam):
        """Look at one frame's writes to the pixels and the colours."""
        if not beam.writes:
            return
        data = np.array(beam.writes)
        when = data[:, 0] - beam.began
        at = data[:, 1] - 0x4000
        pixels = at < 6144
        y = np.where(pixels, at >> 5 & 0xC0 | at >> 2 & 0x38 | at >> 8 & 7,
                     (at - 6144 >> 5) * 8)
        gap = when - beam.pixel_read[y, at & 31]
        if (gap > 0).any():
            self.after = min(self.after, int(gap[gap > 0].min()))
        if (gap <= 0).any():
            self.before = min(self.before, int(-gap[gap <= 0].max()))


def nothing_left(beam):
    """Tell whether the sky and the floor's middle hold no pixels at all."""
    line = np.arange(192)
    rows = (line & 0xC0) << 5 | (line & 7) << 8 | (line & 0x38) << 2
    screen = beam.pixels[rows[:, None] + np.arange(32)]
    return not (screen[136:184].any()
                or screen[np.repeat(OPEN, 8, axis=0)].any())


def measure_work(binary, sym, pictures, contended):
    """Return the T-states each picture takes to make, without waiting.

    Stop if a list comes close to the end of its room. Every crossing is
    the same, so one crossing shows the most that is ever used.
    """
    zx = Spectrum(binary, PROGRAM, sym['Entry'], contended)
    zx.run_to(sym['Main_Loop'])
    work, room = [], FRAME
    for _ in range(pictures):
        zx.mem[sym['Pending']] = 0
        zx.reg[26] = 0                  # interrupts off
        began = zx.time
        zx.run_to(sym['Join_Lists'])
        pair = 1 + zx.mem[sym['Make_Second']]
        left = zx.reg[12] - sym[f'Strips_{pair}']
        cells = (zx.reg[8] << 8 | zx.reg[9]) - sym[f'Cells_{pair}']
        if not 64 <= left <= sym['List_Room'] or cells > 372:
            sys.exit(f'FAIL: a list is too long: {left} bytes left, {cells}')
        room = min(room, left)
        work.append(zx.run_to(sym['Make_Done']) - began)
        zx.run_to(sym['Main_Loop'])
    return np.array(work), room


def main():
    """Run the program and report."""
    sym = read_symbols(sys.argv[2])
    first, pictures = int(sys.argv[3]), int(sys.argv[4])
    mode = sys.argv[5]
    zx = Spectrum(sys.argv[1], PROGRAM, sym['Entry'], mode == 'real')
    model = Model()
    zx.run_to(sym['Show_Done'])
    for _ in range(first):
        zx.run_to(sym['Show_Start'])
        zx.run_to(sym['Show_Done'])
        model.step()
    beam = Beam(zx)                     # part of the frame has gone by
    beam.run_frame()
    beam.show()
    beam.run_frame()
    beam.show()                         # the second frame of `first`
    watch = [sym[n] for n in ('Show_Start', 'Show_Done', 'Make_Done')]
    film, show, spare, margins = [], [], [], Margins()
    wrong_frames = wrong_pixels = dirty = uneven = 0
    first_wrong = None
    ready = [None] * zx.mem[sym['Pending']]     # made before we looked
    for number in range(first + 1, first + 1 + pictures):
        model.step()
        want = model.picture()
        if model.number >= MOVES and (want != EMPTY).any():
            sys.exit('FAIL: the model leaves something behind')
        for frame in range(FRAMES):
            beam.run_frame(watch)
            shown = colours(*beam.show())
            margins.add(beam)
            began = beam.marks.get(sym['Show_Start'])
            uneven += (began is None) == (frame == 0)
            for address, time in beam.log:
                if address == sym['Make_Done']:
                    ready.append(time)
                elif address == sym['Show_Start']:
                    made = ready.pop(0)
                    if made is not None:
                        spare.append(time - made)
                elif address == sym['Show_Done']:
                    show.append(time - beam.began)
            wrong = shown != want
            if wrong.any():
                wrong_frames += 1
                wrong_pixels += int(wrong.sum())
                if first_wrong is None:
                    y, x = np.argwhere(wrong)[0]
                    first_wrong = f'picture {number}, line {y}, pixel {x}'
        if model.number >= MOVES:
            dirty += not nothing_left(beam)
        film.append(shown)
    late = zx.mem[sym['Late']]
    print(f'{mode}, {pictures} pictures from {first + 1} '
          f'({pictures * FRAMES} TV frames): {late} late, {uneven} at the '
          f'wrong moment, {wrong_frames} wrong frames, {wrong_pixels} wrong '
          f'pixels, {dirty} with something left after sunset')
    if first == 0:
        budget = FRAMES * FRAME
        work, room = measure_work(sys.argv[1], sym, pictures, mode == 'real')
        drawn = np.array(show[:pictures])
        total = work[1:pictures] + drawn[:pictures - 1]
        three = np.convolve(total, np.ones(3) / 3, 'valid')
        print(f'  work per picture: average {total.mean():.0f} T, worst '
              f'{total.max()} T, worst three in a row {three.max():.0f} T '
              f'on average, of {budget}')
        print(f'  of that, drawing on the screen: average '
              f'{drawn.mean():.0f} T; it ends {drawn.max()} T into the '
              f'frame at the latest')
        print(f'  the longest list left {room} bytes of its room free')
        print(f'  a finished picture waited at least {min(spare)} T for '
              f'its turn, {np.mean(spare):.0f} T on average')
    print(f'  nearest writes: {margins.before} T before the beam, '
          f'{margins.after} T after it')
    if len(sys.argv) > 6:
        # the picture before the sun appears comes first
        Path(sys.argv[6]).write_bytes(
            np.stack([EMPTY] + film[:PERIOD - 1]).tobytes())
    if late or uneven or wrong_frames or dirty:
        sys.exit(f'FAIL: first wrong at {first_wrong}')
    print('PASS')


if __name__ == '__main__':
    main()
