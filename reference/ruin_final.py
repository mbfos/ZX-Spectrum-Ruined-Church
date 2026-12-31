"""A ruined church: the roof is gone, and the sun crosses the open sky.

The light on the floor works as in gothic_long.py. It is long when the sun is
low and short at noon, and it always points away from the sun. Every pane casts
its own colour. No glass is cyan, because that is the colour of the sky.
The sky is always cyan and the glass never changes: only the sun and the light
on the floor move.

Where the sun passes the wall, the wall's edge follows the 8x8 cells. So a cell
is all sky or all wall there, and the sun never clashes with the stone.
Rows are counted from 16 lines down the screen, so the sky starts at -16.
"""
import numpy as np

from common import save

SKY = 16
HORIZON, FOOT = 72, 112         # eye level, and the foot of the wall
FRONT = 168                     # the front paving starts here
LIGHT = (121, 163)              # the light keeps clear of the paving
NOON, LOW = .0642, .035         # how far light travels for its height
EDGES = (72, 56, 40)            # window rows where the glass changes colour
YEL, RED, MAG, GRN = 14, 10, 11, 12
CENTRES, HALF, PITCH = np.array([32, 80, 128, 176, 224]), 15.5, 48
# four bands for each window, from the bottom: neighbours always differ
COLOURS = np.array([[RED, YEL, GRN, MAG], [GRN, MAG, RED, YEL],
                    [YEL, RED, MAG, GRN], [MAG, GRN, YEL, RED],
                    [GRN, RED, MAG, YEL]])
DAY = 320                       # updates for the whole arc
PAUSE = 8                       # updates with the sun behind the wall
CYAN_SKY, SUN = 13, 14          # bright cyan and bright yellow
SUN_R, EDGE = 8.6, 100
# the top of the wall: where each step ends, and its height
STEPS = ((64, 0), (72, 8), (168, 16), (192, 8), (256, 0))


def height_on_floor(r, reach):
    """Return the height in the window that lights floor row r."""
    b = (1 - (FOOT - HORIZON) / (r - HORIZON)) / reach
    return np.floor(b * 20) / 20 + .025         # half a pixel of the window


def band_of(y):
    """Return the band of glass, 0 to 3, at window row y."""
    return sum((y < edge).astype(int) for edge in EDGES)


def glass(u, b):
    """Return window * 4 + band + 1 where light passes at u, b; or 0."""
    y = FOOT - 10 * b
    k = np.clip(np.round((u - CENTRES[0]) / PITCH), 0, 4)
    a = u - CENTRES[0] - PITCH * k
    s = np.abs(a)
    lift = (y - 24.5) / 27
    inside = (s < HALF) & (y < 87.5) & (y > 24.3) & (
        (lift > 1) | (np.hypot(s + HALF, (1 - lift) * 1.732 * HALF)
                      < 2 * HALF))
    band = band_of(y)
    lead = (band == 0) & (np.abs((s + y - 72) % 8 - 4) > 3.4)
    lead |= (band == 1) & (
        (np.abs((s + (y - 64) * .8) % 9.6 - 4.8) > 4.1)
        | (np.abs((s - (y - 64) * .8) % 9.6 - 4.8) > 4.1))
    lead |= (band == 2) & (np.abs(np.hypot(s - 7.6, y - 48) - 5) < .7)
    r = np.hypot(s, y - 35)
    lead |= (band == 3) & ((np.abs(r - 4.4) < .7)
                           | (np.abs(s - np.abs(y - 35)) < .6) & (r > 5))
    lead |= s < .9
    for edge in EDGES:
        lead |= np.abs(y - edge) < 1.1
    return np.where(inside & ~lead, k * 4 + band + 1, 0).astype(int)


def ruin(xx, yy):
    """Return the open sky and the stone."""
    rng = np.random.default_rng(6)
    top, start, x = np.zeros(256), 0, np.arange(256) + .5
    for end, height in STEPS:
        top[start:end] = height
        start = end
    # smooth curves, only where the sun never goes
    top -= np.where(x < 48, 6 * (1 + np.cos(np.pi * x / 48)), 0)
    top -= np.where(x > 208, 7 * (1 - np.cos(np.pi * (x - 208) / 48)), 0)
    sky = yy < top[None]
    first = CENTRES[0] - PITCH / 2
    d = xx - first - np.round((xx - first) / PITCH) * PITCH
    s = np.abs(d)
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
    # panelling, with stones fallen out of it, and rubble in front
    c = np.abs((xx - CENTRES[0] + 8) % 16 - 8)
    niche = (c < 5) & (yy > 97) & ((yy > 102)
                                   | (np.hypot(c + 5, 102 - yy) < 10))
    wall = ((yy > 89) & (yy < 91)) | ((yy > 92) & (yy < 93)) | (
        (yy > 94) & (yy < 111) & ~niche & (np.abs(c - 8) > .6))
    stone |= wall & (s > 8.5) & (worn > .2)
    for x, w, h in ((118, 7, 6), (127, 5, 9), (135, 8, 5), (72, 6, 5),
                    (86, 7, 4), (216, 9, 6), (228, 5, 4)):
        near = (np.abs(xx - x) < w + 1) & (yy > 111 - h - 1) & (yy < 112)
        stone &= ~near
        stone |= (np.abs(xx - x) < w - (yy - 111) * -.35) & (
            yy > 111 - h) & (yy < 111)
    return sky, stone & ~sky


def cells_of(picture):
    """View a 256x192 picture as 24x32 cells."""
    return picture.reshape(24, 8, 32, 8).swapaxes(1, 2)


def sun_at(day, xx, yy):
    """Return the sun's disc, and its x, at one update of its arc."""
    x = 128 - EDGE + 2 * EDGE * day / (DAY - 1)
    high = 34 * ((x - 128) / 100) ** 2 - 5
    return np.hypot(xx - x, yy - high) < SUN_R, x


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


def main():
    """Draw the ruin once, then run one day."""
    yy, xx = np.mgrid[0:192, 0:256] + .5
    yy -= SKY
    ink = np.concatenate([[0], COLOURS.ravel()])
    panes = np.where(yy < FOOT, glass(xx, (FOOT - yy) / 10), 0)
    sky, stone = ruin(xx, yy)
    airy = np.repeat(np.repeat(cells_of(sky).any((2, 3)), 8, 0), 8, 1)
    glassy = np.repeat(np.repeat(cells_of(panes).any((2, 3)), 8, 0), 8, 1)
    free = ~airy & ~glassy & (yy < FOOT)
    # stone in the sky's cells is a black outline
    base = np.where(free, np.where(stone, 7, 0), 0)
    base = np.where(paving(xx, yy), 7, base)
    # everything that never changes: sky, stone and glass
    base = np.where(sky, CYAN_SKY, base)
    base = np.where(panes > 0, ink[panes], base)
    # the part of the arc where the sun shows above the wall
    seen = [d for d in range(DAY) if (sky & sun_at(d, xx, yy)[0]).any()]
    first, last = seen[0], seen[-1]
    rows_of = np.arange(192) - SKY + .5
    middle = np.arange(24).repeat(8) * 8 + 4. - SKY
    frames, dropped, clash = [], 0, 0
    for day in range(first - PAUSE, last + PAUSE):
        disc, x = sun_at(day, xx, yy)
        k, side = (128 - x) / 40, ((x - 128) / 100) ** 2
        out = base.copy()
        lit = first <= day <= last
        if lit:
            view, spot, air = cells_of(out), cells_of(disc), cells_of(sky)
            for cy, cx in np.argwhere((spot & air).any((2, 3))):
                sun = spot[cy, cx] & air[cy, cx]
                clash += not air[cy, cx].all()
                rest = air[cy, cx] & ~sun
                cell = view[cy, cx]
                if air[cy, cx].all() or not rest.any():
                    cell[sun] = SUN
                elif sun.sum() >= rest.sum():
                    cell[air[cy, cx]] = SUN     # wall, sun: no room for sky
        # the light on the floor
        if lit:
            reach = NOON + LOW * min(1, side * (100 / 96) ** 2)
            b = height_on_floor(np.maximum(rows_of, 113), reach)[:, None]
            u = 128 + (xx - 128 - k * (yy - FOOT)) * 40 / np.maximum(
                yy - HORIZON, 1)
            spot = glass(u, b)
            row = band_of(FOOT - 10 * height_on_floor(
                np.maximum(middle, 113), reach))[:, None]
            good = (spot > 0) & ((spot - 1) % 4 == row)
            edge = 120 + 8 * min((day - first) // 2, (last - day) // 2)
            good &= (yy > LIGHT[0]) & (yy < min(edge, LIGHT[1]))
            beam = np.where(good, ink[spot] & 7, 0)
            view = cells_of(beam)
            for cy, cx in np.argwhere((view > 0).any((2, 3))):
                n = np.bincount(view[cy, cx].ravel(), minlength=8)
                n[0] = 0
                if (n > 0).sum() > 1:
                    dropped += int(n.sum() - n.max())
                    cell = view[cy, cx]
                    cell[cell != n.argmax()] = 0
            out = np.where((yy > 120) & (yy < FRONT), beam, out)
        frames.append(out.astype(np.uint8))
    print('floor pixels dropped', dropped, 'in', len(frames), 'pictures;',
          'cells where the sun, sky and wall meet', clash)
    wall = np.stack(frames)[:, 48:128]
    print('pixels of glass and stone that ever change',
          int((wall != wall[0]).any(0).sum()))
    print('colours on the floor',
          np.unique(np.stack(frames)[:, 136:]).tolist(),
          '| in the windows', np.unique(ink[panes]).tolist())
    save('ruin_final', frames)


if __name__ == '__main__':
    main()
