"""The child who walks past the windows: poses and movement.

The child is black, with a thin edge of light: the sun is behind. The edge
is stone grey, and is left out in the cells that hold glass. The poses are
drawn here, on the PC. Where the child is, and the shadow, are worked out
live: see church_model.py.

The child moves STEP pixels in every STEP-th picture. Both legs look the
same, so the outline repeats after half of its walk, which is 16 pixels.
"""
import numpy as np

import scene

STEP = 2                                # pixels, and pictures between them
FIRST = 105                             # picture in which the walk begins
START = -16                             # and the child's place then
PICTURES = 288                          # how long it takes to walk past
FOOT = 125                              # floor row the child walks on
SIZE = 3.2 * 10 * (FOOT - scene.HORIZON) / 40       # height in pixels
CYCLE = 16                              # pixels until the outline repeats
POSES = CYCLE // STEP
TOP_ROW, ROWS = 80, 40                  # part in front of the wall
COLUMNS = 5                             # cells, from 16 pixels left of it
LEVELS = 32                             # heights at which a shadow is known
ORIGIN = 10                             # shadows count from here, leftwards
FINE = 8                                # steps per pixel at the wall


def swing(joint, length, angle):
    """Return the end of a bone that hangs from a joint."""
    return (joint[0] + length * np.sin(angle),
            joint[1] - length * np.cos(angle))


def limb(x, y, points, widths):
    """Return a chain of rounded bars that change width, as flags."""
    out = np.zeros(np.broadcast(x, y).shape, bool)
    for (ax, ay), (bx, by), wide, thin in zip(points, points[1:], widths,
                                              widths[1:]):
        dx, dy = bx - ax, by - ay
        along = np.clip(((x - ax) * dx + (y - ay) * dy)
                        / (dx * dx + dy * dy), 0, 1)
        out |= (np.hypot(x - ax - along * dx, y - ay - along * dy)
                < wide + (thin - wide) * along)
    return out


def walking(x, y, phase):
    """Return the child walking to the right. Height 1, feet at y = 0."""
    head = .115
    hip = (0, .42 + .012 * np.cos(2 * phase))
    neck = (.035, hip[1] + .32)
    out = np.hypot((x - neck[0] - .02) / .92,
                   y - neck[1] - head * 1.05) < head
    # a thin neck, and shoulders well below the head, or the two merge
    chest = (neck[0], neck[1] - .1)
    out |= limb(x, y, [chest, neck], [.03, .03])
    out |= limb(x, y, [hip, chest], [.062, .068])
    # a short coat
    out |= limb(x, y, [chest, (-.01, hip[1] - .06)],
                [.06, .085]) & (y > hip[1] - .1)
    for turn in (phase, phase + np.pi):
        thigh = .45 * np.sin(turn)
        bend = .12 + .75 * max(0, np.cos(turn)) ** 2
        knee = swing(hip, .21, thigh)
        ankle = swing(knee, .19, thigh - bend)
        toe = (ankle[0] + .075, max(.012, ankle[1] - .012))
        out |= limb(x, y, [hip, knee, ankle, toe], [.055, .042, .03, .02])
        shoulder = (neck[0] - .01, neck[1] - .085)
        elbow = swing(shoulder, .15, -.5 * np.sin(turn))
        hand = swing(elbow, .13, -.5 * np.sin(turn) + .35)
        out |= limb(x, y, [shoulder, elbow, hand], [.034, .027, .023])
    return out & (y > 0)


def place(moved):
    """Return the child's place after `moved` pixels."""
    return START + moved


def first_column(moved):
    """Return the leftmost column of cells that is drawn."""
    return (place(moved) - 16) >> 3


def draw_pose(moved):
    """Return (black, edge) for the cells in front of the wall."""
    here = place(moved)
    xx = 8 * first_column(moved) + np.arange(8 * COLUMNS) + .5 - here
    yy = FOOT - TOP_ROW - np.arange(-1, ROWS + 1)[:, None] - .5
    black = walking(xx / SIZE, yy / SIZE, np.pi * here / CYCLE)
    if black[:2].any() or black[:, [0, -1]].any():
        raise ValueError('the child does not fit in its cells')
    wide = np.pad(black, ((0, 0), (1, 1)))
    edge = black | wide[:, 2:] | wide[:, :-2]
    edge[1:-1] |= black[:-2] | black[2:]
    return black[1:-1], (edge & ~black)[1:-1]


def find_spans(moved):
    """Return, for each height, where the shadow starts and stops.

    That is at most two pairs, in steps of 1/8 pixel at the wall, counted
    from ORIGIN pixels left of the child.
    """
    here = place(moved)
    steps = np.arange(8 * FINE * 2)
    scale = (FOOT - scene.HORIZON) / 40
    xx = ((steps + .5) / FINE * scale - ORIGIN) / SIZE
    out = []
    for level in range(LEVELS):
        # a level is thicker than a line of the picture: take its middle
        flags = walking(xx, np.full(xx.shape, (level + .5) / LEVELS),
                        np.pi * here / CYCLE)
        if flags[0] or flags[-1]:
            raise ValueError('ORIGIN is too close to the child')
        ends = np.flatnonzero(np.diff(np.r_[0, flags.astype(int), 0]))
        ends = ends.tolist()
        while len(ends) > 4:            # close the narrowest gap
            gaps = [ends[i + 1] - ends[i] for i in range(1, len(ends) - 1, 2)]
            at = 1 + 2 * gaps.index(min(gaps))
            del ends[at:at + 2]
        out.append(ends)
    return out


DRAWN = [draw_pose(n * STEP) for n in range(POSES)]
SPANS = [find_spans(n * STEP) for n in range(POSES)]
