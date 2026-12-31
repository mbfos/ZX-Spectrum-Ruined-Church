"""The parts of the ruined church that never change.

This is the drawing of the approved mock-up (reference/ruin_final.py): the
open sky, the stone, the glass and the paving. test_model.py checks that it
is the same picture, pixel for pixel. Colours are Spectrum colour numbers,
with 8 added for BRIGHT.

Rows are counted from 16 lines down the screen, so the sky starts at -16.
"""
import os

import numpy as np

import glass

# the mock-ups set these; the demo uses what stands here
GLASS = os.environ.get('CHURCH_GLASS', 'current')
RUIN = os.environ.get('CHURCH_RUIN', 'none')
SKY = 16                                # screen line = row + SKY
HORIZON, FOOT = 72, 112                 # eye level, and the wall's foot
FRONT = 168                             # the front paving starts here
YEL, RED, MAG, GRN = 14, 10, 11, 12     # bright glass
STONE, CYAN, SUN = 7, 13, 14
CENTRES, HALF, PITCH = np.array([32, 80, 128, 176, 224]), 15.5, 48
EDGES = (72, 56, 40)                    # window rows between the bands
# four bands for each window, from the bottom: neighbours always differ
COLOURS = np.array([[RED, YEL, GRN, MAG], [GRN, MAG, RED, YEL],
                    [YEL, RED, MAG, GRN], [MAG, GRN, YEL, RED],
                    [GRN, RED, MAG, YEL]])
# the top of the wall: where each step ends, and its height
STEPS = ((64, 0), (72, 8), (168, 16), (192, 8), (256, 0))


def band_of(y):
    """Return the band of glass, 0 to 3, at window row y."""
    return sum((y < edge).astype(int) for edge in EDGES)


def light_passes(s, y):
    """Tell whether light passes s pixels from a window's middle, row y."""
    lift = (y - 24.5) / 27
    inside = (s < HALF) & (y < 87.5) & (y > 24.3) & (
        (lift > 1) | (np.hypot(s + HALF, (1 - lift) * 1.732 * HALF)
                      < 2 * HALF))
    band = band_of(y)
    lead = glass.DESIGNS[GLASS](s, y, band)
    for edge in EDGES:
        lead |= np.abs(y - edge) < 1.1
    return inside & ~lead


def windows(xx, yy):
    """Return the glass in its own colours, black where there is none."""
    k = np.clip(np.round((xx - CENTRES[0]) / PITCH), 0, 4).astype(int)
    lit = light_passes(np.abs(xx - CENTRES[0] - PITCH * k), yy)
    return np.where(lit & (yy < FOOT), COLOURS[k, band_of(yy)], 0)


def wall_top():
    """Return the row where the wall starts, for each column of pixels."""
    top, start, x = np.zeros(256), 0, np.arange(256) + .5
    for end, height in STEPS:
        top[start:end] = height
        start = end
    # smooth curves, only where the sun never goes
    top -= np.where(x < 48, 6 * (1 + np.cos(np.pi * x / 48)), 0)
    top -= np.where(x > 208, 7 * (1 - np.cos(np.pi * (x - 208) / 48)), 0)
    return top


def stonework(xx, yy):
    """Return where the stone is, and where its joints are not."""
    rng = np.random.default_rng(6)      # the same worn stones every time
    first = CENTRES[0] - PITCH / 2
    d = xx - first - np.round((xx - first) / PITCH) * PITCH
    s = np.abs(d)
    # columns between the windows
    shaft = ((d > -3.2) & (d < 1.2)) | ((d > 2) & (d < 3))
    shaft |= ((s > 5) & (s < 7)) & ((d < 0) | (s < 6))
    stone = shaft & (yy > 33) & (yy < 96)
    stone |= ((yy > 25) & (yy < 27) & (s < 8)) | (
        (yy > 28) & (yy < 32) & (s < 7.6 - (yy - 28) * .5))
    stone |= (yy > 60) & (yy < 62) & (s < 7.6)
    stone |= ((yy > 97) & (yy < 100) & (s < 7)) | (
        (yy > 101) & (yy < 111) & (s < 7.8))
    # rough blocks above the windows
    course = np.floor((yy + 16) / 6)
    split = (xx + course % 2 * 7 + course * 3 % 5) % 14
    block = (yy < 24) & ((yy + 16) % 6 > 1) & (split > 1)
    worn = np.repeat(np.repeat(rng.random((32, 43)), 6, 0), 6, 1)[:192, :256]
    stone |= block & (worn > .10)
    # panelling, with stones fallen out of it
    c = np.abs((xx - CENTRES[0] + 8) % 16 - 8)
    niche = (c < 5) & (yy > 97) & ((yy > 102)
                                   | (np.hypot(c + 5, 102 - yy) < 10))
    wall = ((yy > 89) & (yy < 91)) | ((yy > 92) & (yy < 93)) | (
        (yy > 94) & (yy < 111) & ~niche & (np.abs(c - 8) > .6))
    stone |= wall & (s > 8.5) & (worn > .2)
    # rubble
    for x, w, h in ((118, 7, 6), (127, 5, 9), (135, 8, 5), (72, 6, 5),
                    (86, 7, 4), (216, 9, 6), (228, 5, 4)):
        near = (np.abs(xx - x) < w + 1) & (yy > 111 - h - 1) & (yy < 112)
        stone &= ~near
        stone |= (np.abs(xx - x) < w - (yy - 111) * -.35) & (
            yy > 111 - h) & (yy < 111)
    return damage(stone, xx, yy)


# Damage for each choice. Cracks are lines from corner to corner. Bites are
# circles knocked out of edges. A break takes a piece out of one column:
# its middle, its top and bottom, and which way the break slopes.
CRACKS = {
    'cracked': (((13, 2), (17, 8), (14, 14), (21, 23)),
                ((240, 1), (235, 9), (239, 15), (233, 23)),
                ((53, 40), (57, 47), (54, 54), (59, 60)),
                ((203, 66), (198, 74), (202, 82), (197, 91))),
    'broken': (((13, 2), (17, 8), (14, 14), (21, 23)),
               ((240, 1), (235, 9), (239, 15), (233, 23)),
               ((107, 38), (102, 47), (106, 56)))}
BITES = {
    'cracked': ((49, 29, 3), (207, 31, 3), (0, 102, 5), (255, 98, 4),
                (111, 103, 3.5), (97, 90, 2.5), (145, 102, 3)),
    'broken': ((97, 26, 4), (111, 103, 4), (0, 102, 6), (255, 99, 5),
               (145, 102, 4), (207, 101, 4), (160, 31, 3))}
BREAKS = {'cracked': (),
          'broken': ((56, 42, 53, .9), (248, 66, 80, -.8),
                     (152, 68, 76, -.7))}
LUMPS = {'cracked': ((40, 5, 3), (184, 6, 4)),
         'broken': ((36, 8, 6), (27, 5, 4), (184, 8, 5), (173, 5, 7))}


def damage(stone, xx, yy):
    """Return the stonework with more of it cracked or fallen."""
    if RUIN == 'none':
        return stone
    stone = stone.copy()
    for path in CRACKS[RUIN]:
        for start, end in zip(path, path[1:]):
            stone &= ~glass.segment(xx, yy, start, end, .95)
    for x, y, size in BITES[RUIN]:
        # an angular bite: stone breaks along straight lines
        stone &= (np.abs(xx - x) + np.abs(yy - y) * .8) > size
    for x, top, bottom, slope in BREAKS[RUIN]:
        # both ends slope the same way, each with its own teeth
        lean = slope * (xx - x) * .7
        above = lean + np.floor(xx / 3) * 7 % 5
        below = lean + np.floor(xx / 4) * 5 % 7
        stone &= ~((np.abs(xx - x) < 8) & (yy > top + above)
                   & (yy < bottom + below))
    for x, w, h in LUMPS[RUIN]:
        near = (np.abs(xx - x) < w + 1) & (yy > 111 - h - 1) & (yy < 112)
        stone &= ~near
        stone |= (np.abs(xx - x) < w - (yy - 111) * -.35) & (
            yy > 111 - h) & (yy < 111)
    return stone


def paving(xx, yy):
    """Return the joints between paving slabs, in perspective."""
    scale = (yy - HORIZON) / (FOOT - HORIZON)
    across = (xx - 128) / scale
    joints = np.zeros(xx.shape, bool)
    thick = np.maximum(.8, np.abs(across) / 80)     # no gaps where they lean
    for near, far, shift in ((112, 117, 0), (FRONT, 176, 9)):
        row = (yy > near) & (yy < far)
        gap = np.abs((across + shift + 9) % 18 - 9) * scale
        joints |= row & ((gap < thick) | (yy < near + 1))
    return joints


def cells(picture):
    """View a 192 x 256 picture as 24 x 32 cells of 8 x 8."""
    return picture.reshape(24, 8, 32, 8).swapaxes(1, 2)


def spread(flags):
    """Turn 24 x 32 flags for cells into 192 x 256 for pixels."""
    return np.repeat(np.repeat(flags, 8, 0), 8, 1)


def draw():
    """Return the empty scene, and which cells hold nothing but sky."""
    yy, xx = np.mgrid[0:192, 0:256] + .5
    yy -= SKY
    sky = yy < wall_top()[None]
    panes = windows(xx, yy)
    airy = spread(cells(sky).any((2, 3)))
    glassy = spread(cells(panes > 0).any((2, 3)))
    # stone in the sky's cells is a black outline
    free = ~airy & ~glassy & (yy < FOOT)
    scene = np.where(free & stonework(xx, yy), STONE, 0)
    scene = np.where(paving(xx, yy), STONE, scene)
    scene = np.where(sky, CYAN, scene)
    scene = np.where(panes > 0, panes, scene)
    return scene.astype(np.uint8), cells(sky).all((2, 3))
