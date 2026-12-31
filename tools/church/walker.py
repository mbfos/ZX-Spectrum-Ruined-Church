"""Mock-up: a black figure walks across the floor, through the light.

walker.py output.raw person|child

The Z80 is not used. The figure is only ever black, which every cell of the
wall and the floor can show, so it cannot cause a clash.
"""
import sys
from pathlib import Path

import numpy as np

import church_model as model
import scene
from test_model import check_cells

ROW = 160                               # floor row of its feet
START, END = 100, 400                   # pictures it takes to cross
HOME = 40 / (ROW - scene.HORIZON)       # 1 at the wall, 0 at our eyes
TALL = {'person': 4.3, 'child': 2.6}    # in units of 10 pixels at the wall
STRIDE = .84                            # two steps, in units of its height


def limb(x, y, points, widths):
    """Return a chain of rounded bars, as flags."""
    out = np.zeros(np.broadcast(x, y).shape, bool)
    for (ax, ay), (bx, by), wide, thin in zip(points, points[1:], widths,
                                              widths[1:]):
        dx, dy = bx - ax, by - ay
        along = np.clip(((x - ax) * dx + (y - ay) * dy)
                        / (dx * dx + dy * dy), 0, 1)
        out |= (np.hypot(x - ax - along * dx, y - ay - along * dy)
                < wide + (thin - wide) * along)
    return out


def swing(joint, length, angle):
    """Return the end of a bone that hangs from a joint."""
    return (joint[0] + length * np.sin(angle),
            joint[1] - length * np.cos(angle))


def walking(x, y, phase, young):
    """Return somebody walking to the right. Height 1, feet at y = 0."""
    head = .09 if young else .07
    hip = (0, .47 + .012 * np.cos(2 * phase))
    neck = (.035, hip[1] + (.33 if young else .36))
    out = np.hypot((x - neck[0] - .02) / .92,
                   y - neck[1] - head * 1.05) < head
    # a thin neck, and shoulders well below the head, or the two merge
    chest = (neck[0], neck[1] - .1)
    out |= limb(x, y, [chest, neck], [.03, .03])
    out |= limb(x, y, [hip, chest], [.062, .068])
    # a short coat
    out |= limb(x, y, [chest, (-.01, hip[1] - .06)],
                [.06, .085]) & (y > hip[1] - .1)
    for side in (0, np.pi):
        turn = phase + side
        thigh = .45 * np.sin(turn)
        bend = .12 + .75 * max(0, np.cos(turn)) ** 2
        knee = swing(hip, .235, thigh)
        ankle = swing(knee, .215, thigh - bend)
        toe = (ankle[0] + .075, max(.012, ankle[1] - .012))
        out |= limb(x, y, [hip, knee, ankle, toe], [.055, .042, .03, .02])
        shoulder = (neck[0] - .01, neck[1] - .085)
        elbow = swing(shoulder, .17, -.5 * np.sin(turn))
        hand = swing(elbow, .155, -.5 * np.sin(turn) + .35)
        out |= limb(x, y, [shoulder, elbow, hand], [.034, .027, .023])
    return out & (y > 0)


def add_figure(picture, number, kind):
    """Return the picture with the figure in it, and the figure."""
    if not START <= number < END:
        return picture, np.zeros(picture.shape, bool)
    yy, xx = np.mgrid[0:192, 0:256] + .5
    yy -= scene.SKY
    size = TALL[kind] * 10 / HOME
    margin = size + 4
    place = -margin + (256 + 2 * margin) * (number - START) / (END - START)
    phase = 2 * np.pi * place / (STRIDE * size)
    black = walking((xx - place) / size, (ROW - yy) / size, phase,
                    kind == 'child')
    if (black & (picture == scene.CYAN)).any():
        sys.exit('FAIL: the figure reaches the sky')
    return np.where(black, 0, picture).astype(np.uint8), black


def main():
    """Film the crossing, and count the screen bytes the figure needs."""
    kind, church = sys.argv[2], model.Model()
    film, before, used, changed = [], None, [], []
    for number in range(model.PERIOD):
        picture, black = add_figure(church.picture(), number, kind)
        check_cells(picture, number)
        film.append(picture.tobytes())
        flags = black.reshape(192, 32, 8)
        if before is not None and flags.any():
            used.append(int(flags.any(2).sum()))
            changed.append(int((flags != before).any(2).sum()))
        before = flags
        church.step()
    Path(sys.argv[1]).write_bytes(b''.join(film))
    print(f'{kind}: at most {max(used)} screen bytes, of which at most '
          f'{max(changed)} change in a picture')


if __name__ == '__main__':
    main()
