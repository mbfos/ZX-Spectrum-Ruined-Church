"""Check the reference model itself, before the Z80 is compared with it.

test_model.py mock_up.raw film.raw

mock_up.raw comes from reference/ruin_final.py. film.raw gets the mock-up
again, one frame for each of our pictures, with its sun in the same place.
"""
import sys
from pathlib import Path

import numpy as np

import church_model as model
import scene

DAY, FIRST_DAY, PAUSE = 320, 47, 8      # of the mock-up
LIT_LINES = slice(model.FIRST_ROW + scene.SKY,
                  model.LAST_ROW + scene.SKY + 1)


def check_cells(picture, number):
    """Stop if a cell breaks the colour rules."""
    view = scene.cells(picture).reshape(24, 32, 64)
    low, high = view.min(2), view.max(2)
    if ((view != low[..., None]) & (view != high[..., None])).any():
        sys.exit(f'FAIL: three colours in a cell, picture {number}')
    if ((low > 0) & (low >> 3 != high >> 3)).any():
        sys.exit(f'FAIL: bright and dark in a cell, picture {number}')
    if ((low > 0) & (low != high))[17:23].any():
        sys.exit(f'FAIL: two colours of light, picture {number}')


def check_child(plain, picture, number):
    """Check that the child only adds black, and stone colour on stone."""
    check_cells(picture, number)
    changed = picture != plain
    top = model.child.TOP_ROW + scene.SKY
    if changed[:top].any() or changed[LIT_LINES.stop:].any():
        sys.exit(f'FAIL: the child is out of place, picture {number}')
    edge = changed & (picture != 0)
    if (set(np.unique(picture[edge])) - {scene.STONE}
            or edge[top + model.child.ROWS:].any()
            or (edge[top:top + model.child.ROWS] & ~model.GREY).any()):
        sys.exit(f'FAIL: the child has a wrong colour, picture {number}')


def check_picture(church, number):
    """Check one picture against the rules in the README."""
    picture = church.picture(with_child=False)
    check_cells(picture, number)
    check_child(picture, church.picture(), number)
    changed = picture != model.EMPTY
    floor = np.zeros(changed.shape, bool)
    floor[LIT_LINES] = True
    sky = scene.spread(model.OPEN)
    if (changed & ~floor & ~sky).any():
        sys.exit(f'FAIL: stone, glass or paving changed, picture {number}')
    if set(np.unique(picture[changed & sky])) - {scene.SUN}:
        sys.exit(f'FAIL: something else than the sun, picture {number}')
    if set(np.unique(picture[changed & floor])) - {2, 3, 4, 6}:
        sys.exit(f'FAIL: a colour that no glass has, picture {number}')
    for c, band in enumerate(church.bands):
        rows = picture[136 + 8 * c:144 + 8 * c]
        used = set(np.unique(rows)) - {0}
        if used - set((scene.COLOURS[:, band] & 7).tolist()):
            sys.exit(f'FAIL: light from another band, picture {number}')
    return picture


def main():
    """Run one crossing and report."""
    frames = np.fromfile(sys.argv[1], np.uint8).reshape(-1, 240, 320)
    mock_up = frames[:, 24:216, 32:288]
    # only grey stone may differ, never in a cell with sky or glass in it
    differs = mock_up[0] != model.EMPTY
    stony = np.isin(scene.cells(mock_up[0]), (0, scene.STONE)).all((2, 3))
    stony[(scene.FOOT + scene.SKY) // 8:] = False       # the paving
    if (differs & ~scene.spread(stony)).any():
        sys.exit('FAIL: more than the stone differs from the mock-up')
    # neighbouring panes must differ, side by side and up and down
    if ((scene.COLOURS[1:] == scene.COLOURS[:-1]).any()
            or (scene.COLOURS[:, 1:] == scene.COLOURS[:, :-1]).any()):
        sys.exit('FAIL: two neighbouring panes share a colour')
    church, film = model.Model(), []
    dropped = lit = moved = 0
    clash, jumps, unlike = 0, [], []
    looks = np.unique(model.SAME_AS, return_inverse=True)[1]
    before = looks[church.heights]
    bands, flips, busiest, last = [], 0, 0, model.EMPTY
    for number in range(model.PERIOD):
        picture = check_picture(church, number)
        dropped += church.dropped
        lit += int((picture[LIT_LINES] > 0).sum())
        # half rows that look the same do not count as a step
        heights = looks[church.heights]
        both = (heights > 0) & (before > 0)
        jumps.append(np.abs(heights - before)[both].max(initial=0))
        moved += int((heights != before).sum())
        before = heights
        flips += sum(a != b for a, b in zip(bands, church.bands))
        bands = church.bands
        if model.CELL_ROWS == church.lit:
            busiest = max(busiest, int((picture != last)[LIT_LINES].sum()))
        last = picture
        # the mock-up with the sun nearest to ours
        day = round((church.x / 256 - 28) * (DAY - 1) / 200)
        index = min(max(day - FIRST_DAY + PAUSE, 0), len(mock_up) - 1)
        if not church.lit:
            index = 0
        film.append(mock_up[index])
        if 40 < number < model.MOVES - 40:
            unlike.append(((picture > 0) != (film[-1] > 0))[LIT_LINES].mean())
            here = (picture > 0) & (film[-1] > 0)
            here[:LIT_LINES.start] = False
            clash += int((picture != film[-1])[here].sum())
        church.step()
    Path(sys.argv[2]).write_bytes(np.stack(film).tobytes())
    print(f'PASS model: {model.PERIOD} pictures, {model.MOVES} with the sun '
          f'moving from x = {model.FIRST_X / 256:.1f} to '
          f'{model.LAST_X / 256:.1f}')
    print(f'  same scene as the mock-up but for {differs.sum()} pixels of '
          f'damaged stone; on the lit floor '
          f'{100 * np.mean(unlike):.1f}% of the pixels differ (edges), and '
          f'{clash} lit pixels have another colour than there')
    print(f'  light that had to go black: {dropped} of {lit} pixels')
    print(f'  a floor row steps at most {max(jumps)} half pixels of the '
          f'window at a time; {moved} changes of shape')
    print(f'  a row of cells changes to another band {flips} times; at most '
          f'{busiest} pixels change at once in full light')


if __name__ == '__main__':
    main()
