"""The lead in the windows, and a helper that draws straight lines.

The lead is given for a point s pixels from the middle of a window, at
window row y. So both halves of a window mirror each other, as the Z80
needs. The glass changes colour at rows 72, 56 and 40.
"""
import numpy as np


def segment(s, y, start, end, half):
    """Return a straight lead line between two (s, y) points."""
    ds, dy = end[0] - start[0], end[1] - start[1]
    along = np.clip(((s - start[0]) * ds + (y - start[1]) * dy)
                    / (ds * ds + dy * dy), 0, 1)
    return np.hypot(s - start[0] - along * ds,
                    y - start[1] - along * dy) < half


def leadwork(s, y, band):
    """Return the lead: slanting lines, diamonds, circles and a tip."""
    lead = (band == 0) & (np.abs((s + y - 72) % 8 - 4) > 3.4)
    lead |= (band == 1) & (
        (np.abs((s + (y - 64) * .8) % 9.6 - 4.8) > 4.1)
        | (np.abs((s - (y - 64) * .8) % 9.6 - 4.8) > 4.1))
    lead |= (band == 2) & (np.abs(np.hypot(s - 7.6, y - 48) - 5) < .7)
    r = np.hypot(s, y - 35)
    lead |= (band == 3) & ((np.abs(r - 4.4) < .7)
                           | (np.abs(s - np.abs(y - 35)) < .6) & (r > 5))
    return lead | (s < .9)
