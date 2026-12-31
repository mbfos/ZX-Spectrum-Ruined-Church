"""The reference model: what every picture must look like.

The Z80 has to match this pixel for pixel. The model uses the same whole
numbers as the Z80, but it asks for each pixel "is there light here?",
while the Z80 builds strips and copies them. So a mistake in either one
shows up as a difference.

The sun's place X follows from the number of the picture. Everything else
follows from X: the sun's height, the length of the light and its direction.
The child walks past once in each crossing, with a shadow that follows the
same light. child.py has the poses.
"""
import math

import numpy as np

import child
import scene

# ---- the movement ----
STEP = 73                       # 256ths of a pixel the sun moves per picture
PAUSE = 25                      # pictures with the sun behind the wall
# ---- the light ----
FIRST_ROW, LAST_ROW = 121, 162  # floor rows that light can reach
CELL_ROWS = 6                   # rows of cells they lie in, from row 120
NOON, LOW = .0642, .035         # how far light travels for its height
FAR = 96                        # LOW is reached this far from noon
SLANT = 40                      # k = (128 - x) / SLANT
G_BASE = 236                    # less than any 20 / reach
SPREAD = 256                    # sun travel per cell row of light, 1/256 px
BUILDS = 10                     # floor rows that may change shape at once
# ---- the sun ----
RADIUS = 8.6
SUN_LINES = 20                  # lines drawn, from 10 above its middle
HEIGHTS = 128                   # half rows of a window, from row 88 up
FINE = 8                        # steps per pixel across a window

ROWS = np.arange(FIRST_ROW, LAST_ROW + 1)
SCALE = (ROWS + .5 - scene.HORIZON) / 40


def nearest(value):
    """Round to the nearest whole number."""
    return math.floor(value + .5)


def share(row):
    """Return the part of the light's path that floor row has used up."""
    return 1 - 40 / (row - scene.HORIZON)


# ---- tables, shared with make_church_tables.py ----
# where glass starts and stops across half a window, for each half row
_s = (np.arange(HEIGHTS) + .5) / FINE
_y = 112 - (np.arange(HEIGHTS)[:, None] + 48) / 2 - .25
GLASS = scene.light_passes(_s[None], _y)
WINDOW_EDGES = [np.flatnonzero(np.diff(np.r_[0, line, 0])).tolist()
                for line in GLASS.astype(int)]
# half rows that look the same share one number, and 0 is no light at all
SAME_AS = []
for _h, _edges in enumerate(WINDOW_EDGES):
    if not _edges:
        SAME_AS.append(0)
    elif _edges == WINDOW_EDGES[_h - 1]:
        SAME_AS.append(SAME_AS[-1])
    else:
        SAME_AS.append(_h)
# pixels whose middles lie nearer than each edge, for each floor row
EDGE_PIXELS = np.array([[math.ceil(q / FINE * s - .5) for q in
                         range(HEIGHTS)] for s in SCALE])
WIDTH = EDGE_PIXELS[:, nearest(scene.HALF * FINE)]      # half a window
STRIP_BYTES = np.array([math.ceil((2 * w + 9) / 8) for w in WIDTH])
CENTRE = WIDTH + 1              # a strip starts with one black pixel
OFFSETS = scene.CENTRES - 128
BASE = np.array([[nearest(64 * (128.5 + c * s - m)) for c in OFFSETS]
                 for s, m in zip(SCALE, CENTRE)])       # 64ths of a pixel
LENGTH_BASE = [nearest(256 * G_BASE * share(r + .5)) for r in ROWS]
LENGTH_SLOPE = [nearest(256 * share(r + .5)) for r in ROWS]
# the middle line of each row of cells
MIDDLES = [124 + 8 * c for c in range(CELL_ROWS)]
MIDDLE_BASE = [nearest(256 * G_BASE * share(r)) for r in MIDDLES]
MIDDLE_SLOPE = [nearest(256 * share(r)) for r in MIDDLES]
# middles of the four gaps between the lights, in 64ths of a pixel
GAP_BASE = [[nearest(64 * (132 + c * (r - scene.HORIZON) / 40))
             for c in (-72, -24, 24, 72)] for r in MIDDLES]
SUN_WIDTH = [nearest(8 * math.sqrt(max(0, RADIUS ** 2 - (d / 8) ** 2)))
             for d in range(256)]
K_FACTOR = nearest(65536 * .8)
SUN_FACTOR = nearest(65536 * 8 * 34 / 100 ** 2 / 4)
REACH_UNIT = 2 ** 19
REACH_BASE = nearest(NOON * REACH_UNIT)
REACH_FACTOR = nearest(65536 * LOW * REACH_UNIT / FAR ** 2 / 4)
LENGTH_TOP = 0x5000             # 20 * 128 * REACH_UNIT, its high word
SUN_TOP = 8 * (scene.SKY - 5)   # the sun's middle at noon, 8ths of a line
# the child's shadow: places are 9.7, counted from SHADOW_ZERO pixels left
# of the screen
LEAN_FACTOR = nearest(65536 / (child.FOOT - scene.HORIZON))
SHADOW_ZERO = 112


def state_at(x):
    """Return what follows from the sun's place x (in 256ths).

    The result is (slant, length, sun): the slide in 64 * 256ths of a
    pixel per row, 20 / reach - G_BASE in 256ths, and the line of the
    sun's middle in 8ths.
    """
    d = abs(x - 128 * 256)
    slant = 2 * d * K_FACTOR >> 16
    square = 4 * d * d >> 16
    reach = REACH_BASE + (square * REACH_FACTOR >> 16)
    length = (LENGTH_TOP << 16) // reach - 128 * G_BASE << 1
    sun = SUN_TOP + (square * SUN_FACTOR >> 16)
    return (slant if x < 128 * 256 else -slant), length, sun


def height_of(base, slope, length):
    """Return the half row of the window that lights a floor row."""
    return max(0, min(HEIGHTS - 1,
                      (base + (slope * length >> 8) >> 8) - 48))


EMPTY, OPEN = scene.draw()
# where the child is drawn: pixels in cells without glass
GREY = scene.spread(np.isin(scene.cells(EMPTY), (0, scene.STONE)).all((2, 3)))[
    child.TOP_ROW + scene.SKY:][:child.ROWS]


def sun_disc(x, middle):
    """Return the sun's disc as 192 x 256 flags."""
    disc = np.zeros((192, 256), bool)
    place = x >> 5
    top = (middle >> 3) - 10
    for line in range(max(0, top), min(32, top + SUN_LINES)):
        half = SUN_WIDTH[abs(8 * line + 4 - middle)]
        if half:
            disc[line, (place - half + 4) >> 3:(place + half + 4) >> 3] = 1
    return disc & scene.spread(OPEN)


def find_ends():
    """Return the first and last x of a crossing, sun just hidden."""
    def hidden(x):
        return not sun_disc(x, state_at(x)[2]).any()
    first = 60 * 256
    while not hidden(first):
        first -= 1
    last = 196 * 256
    while not hidden(last):
        last += 1
    return first, last


FIRST_X, LAST_X = find_ends()
MOVES = math.ceil((LAST_X - FIRST_X) / STEP)            # in one crossing
PERIOD = MOVES + PAUSE


class Model:
    """The scene, one picture after another."""

    def __init__(self):
        self.number = 0                 # pictures into this crossing
        self.dropped = 0                # light that had to go black
        self.heights = [0] * len(ROWS)  # the half row each one shows
        self.moved = None               # how far the child has walked
        self.shadow = np.zeros((len(ROWS), 256), bool)
        self.place(self.x, self.lit)

    @property
    def x(self):
        """Return the sun's place in 256ths of a pixel."""
        return FIRST_X + STEP * min(self.number, MOVES)

    @property
    def lit(self):
        """Return how many rows of cells the light has reached."""
        end = FIRST_X + STEP * MOVES
        return min(CELL_ROWS, (self.x - FIRST_X) // SPREAD,
                   (end - self.x) // SPREAD)

    def step(self):
        """Move on to the next picture."""
        self.number = (self.number + 1) % PERIOD
        self.place(self.x, self.lit)
        walked = self.number - child.FIRST
        if not 0 <= walked < child.PICTURES:
            self.moved = None
        elif walked % child.STEP == 0:
            self.moved = walked
            self.shadow = np.array(list(self._find_shadow()))

    def _find_shadow(self):
        """Return which pixels of each floor row the child darkens.

        A point of the child and its shadow lie on a line away from the
        sun, so on the floor they lie on a line through the sun's place on
        the horizon. The height that lights a row tells which part of the
        child stands in its way. The feet are in the dark gap by the wall.
        So that no part of the shadow is lost there, it begins on the first
        lit row, and it is drawn a third longer than it should be.
        """
        left = child.place(self.moved) - child.ORIGIN
        feet = (left + SHADOW_ZERO) * 128 + 64
        lean = left * 128 - (self.sun_x >> 1)
        step = abs(lean) * LEAN_FACTOR >> 16
        if lean < 0:
            step = -step
        # 3/4 of 20 / reach
        unit = 3 * (G_BASE + (state_at(self.sun_x)[1] >> 8)) >> 2
        spans = child.SPANS[self.moved // child.STEP % child.POSES]
        at = feet + (step >> 1) + (FIRST_ROW - child.FOOT) * step
        for i in range(len(ROWS)):
            line = np.zeros(256, bool)
            level = (LENGTH_SLOPE[i] - LENGTH_SLOPE[0]) * unit >> 9
            if level < child.LEVELS:
                pixel = (at >> 7) - SHADOW_ZERO
                stop = (pixel & -8) + 32        # four bytes at most
                ends = [pixel + EDGE_PIXELS[i, q] for q in spans[level]]
                for a, b in zip(ends[::2], ends[1::2]):
                    line[max(a, 0):max(min(b, stop), 0)] = True
            at += step
            yield line

    def place(self, x, lit, builds=BUILDS):
        """Put the sun at x. At most `builds` rows get a new shape.

        A row that has to wait keeps its old light for one picture more,
        or stays dark if that light is of another colour.
        """
        self.sun_x = x
        self.slant, length, self.middle = state_at(x)
        self.bands = [height_of(MIDDLE_BASE[c], MIDDLE_SLOPE[c], length)
                      >> 5 for c in range(lit)]
        self.built = 0
        for i, row in enumerate(ROWS):
            c = (row - 120) // 8
            band = self.bands[c] if c < lit else None
            new = height_of(LENGTH_BASE[i], LENGTH_SLOPE[i], length)
            if new >> 5 != band:
                new = 0                 # light from another band: black
            new = SAME_AS[new]
            if new and new != self.heights[i]:
                if self.built < builds:
                    self.built += 1
                else:
                    new = self.heights[i]
                    if new >> 5 != band:
                        new = 0
            self.heights[i] = new

    def picture(self, with_child=True):
        """Return the 192 x 256 colours."""
        out = EMPTY.copy()
        out[sun_disc(self.sun_x, self.middle)] = scene.SUN
        self.dropped = 0
        for c, band in enumerate(self.bands):
            slide = self.slant * (MIDDLES[c] - 112) >> 8
            limits = [0] + [8 * max(0, min(32, base + slide >> 9))
                            for base in GAP_BASE[c]] + [256]
            for row in range(120 + 8 * c, 128 + 8 * c):
                if FIRST_ROW <= row <= LAST_ROW:
                    self._light(out[row + scene.SKY], row - FIRST_ROW, band,
                                limits)
        if with_child and self.moved is not None:
            self._add_child(out)
        return out

    def _add_child(self, out):
        """Draw the child and the shadow."""
        black, edge = child.DRAWN[self.moved // child.STEP % child.POSES]
        left = 8 * child.first_column(self.moved)
        columns = np.arange(left, left + 8 * child.COLUMNS)
        seen = (columns >= 0) & (columns < 256)
        columns = columns[seen]
        top = child.TOP_ROW + scene.SKY
        wall = out[top:top + child.ROWS]
        part = wall[:, columns]
        part[black[:, seen]] = 0
        part[edge[:, seen] & GREY[:, columns]] = scene.STONE
        wall[:, columns] = part
        top = FIRST_ROW + scene.SKY
        out[top:top + len(ROWS)][self.shadow] = 0

    def _light(self, line, i, band, limits):
        """Draw the light on floor row FIRST_ROW + i."""
        if not self.heights[i]:
            return
        # the pixels of half a window, from the middle out
        edges = EDGE_PIXELS[i, WINDOW_EDGES[self.heights[i]]]
        half = [(edges <= n).sum() % 2 == 1 for n in range(WIDTH[i])]
        strip = np.array(half[::-1] + half)
        slide = self.slant * (2 * i + 19) >> 9
        for j in range(5):
            start = (BASE[i, j] + slide >> 6) + 1
            at = start + np.flatnonzero(strip)
            at = at[(at >= 0) & (at < 256)]
            good = at[(at >= limits[j]) & (at < limits[j + 1])]
            self.dropped += len(at) - len(good)
            line[good] = scene.COLOURS[j, band] & 7
