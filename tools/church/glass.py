"""The lead in the windows: four designs to choose from.

Each design says where the lead is, for a point s pixels from the middle of
a window, at window row y. So both halves of a window mirror each other, as
the Z80 needs. The glass changes colour at rows 72, 56 and 40, and there is
always lead between the colours.

The light on the floor squeezes the lowest band to a third of its height,
so that band only has upright and slanting lines.
"""
import numpy as np


def near(distance, half=.75):
    """Return where a lead line of the given half width lies."""
    return np.abs(distance) < half


def segment(s, y, start, end, half=.75):
    """Return a straight lead line between two (s, y) points."""
    ds, dy = end[0] - start[0], end[1] - start[1]
    along = np.clip(((s - start[0]) * ds + (y - start[1]) * dy)
                    / (ds * ds + dy * dy), 0, 1)
    return np.hypot(s - start[0] - along * ds,
                    y - start[1] - along * dy) < half


def current(s, y, band):
    """Return the design of the approved mock-up."""
    lead = (band == 0) & (np.abs((s + y - 72) % 8 - 4) > 3.4)
    lead |= (band == 1) & (
        (np.abs((s + (y - 64) * .8) % 9.6 - 4.8) > 4.1)
        | (np.abs((s - (y - 64) * .8) % 9.6 - 4.8) > 4.1))
    lead |= (band == 2) & (np.abs(np.hypot(s - 7.6, y - 48) - 5) < .7)
    r = np.hypot(s, y - 35)
    lead |= (band == 3) & ((np.abs(r - 4.4) < .7)
                           | (np.abs(s - np.abs(y - 35)) < .6) & (r > 5))
    return lead | (s < .9)


def frame(s, y, middle, width, height, thick):
    """Return a square of lead around the middle of a band."""
    down = np.abs(y - middle)
    outer = (s < width) & (down < height)
    return outer & ~((s < width - thick[0]) & (down < height - thick[1]))


def flower(s, y, middle, size, petals, heart):
    """Return a rose: a round heart and petals with curved ends."""
    down = y - middle
    r = np.hypot(s, down)
    turn = np.arctan2(s, down) * petals / (2 * np.pi)
    edge = size * (.72 + .28 * np.abs(np.cos(np.pi * turn)))
    gap = r * np.abs(turn % 1 - .5) * 2 * np.pi / petals
    return (near(r - edge, .95) | (gap < .8) & (r < edge) | (r < heart))


def roses(s, y, band):
    """Return a large rose, a smaller one below it and a bud at the top."""
    lead = (band == 0) & (near(s - 8, .9) | (s < .9))
    lead |= (band == 1) & (near(np.hypot(s, (y - 64) * 1.1) - 6.8, 1.1)
                           | (np.hypot(s, y - 64) < 2.4))
    lead |= (band == 2) & flower(s, y, 48, 7.6, 6, 1.9)
    lead |= (band == 3) & (near(np.hypot(s, y - 34.5) - 4.2, 1.)
                           | (s < 1) & (y < 31))
    return lead


def saints(s, y, band):
    """Return a saint facing us, with a halo and hands together."""
    lead = (band == 2) & (near(np.hypot(s, y - 48.2) - 7, .9)
                          | near(np.hypot(s / .85, y - 48.6) - 4.1, .8)
                          | (np.hypot(s - 1.7, y - 47.8) < .8)
                          | (y > 54) & (s < 3.4) & (s > 2))
    lead |= (band == 1) & (segment(s, y, (4, 56), (10.5, 60.5), 1.)
                           | segment(s, y, (10.5, 60.5), (11, 72), 1.)
                           | segment(s, y, (0, 60), (3.4, 66), 1.)
                           | segment(s, y, (3.4, 66), (3.4, 72), 1.))
    lead |= (band == 0) & (segment(s, y, (11, 72), (11.6, 88), 1.)
                           | (s < .9))
    lead |= (band == 3) & ((s < 1.1) & (y < 38)
                           | (s < 4.6) & near(y - 32.6, 1.1))
    return lead


def patterns(s, y, band):
    """Return plain, bold shapes: bars, a diamond, a square, chevrons."""
    diamond = s + np.abs(y - 64) * 1.3
    lead = (band == 0) & near(s - 6.4, .9)
    lead |= (band == 1) & (near(diamond - 10.5, 1.2) | (diamond < 3.6))
    lead |= (band == 2) & (frame(s, y, 48, 8.6, 6, (1.6, 2))
                           | (s < 2.6) & near(y - 48, 1.6))
    lead |= (band == 3) & near(s + 32.5 - y, 1.1)
    return lead


DESIGNS = {'current': current, 'roses': roses, 'saints': saints,
           'patterns': patterns}
