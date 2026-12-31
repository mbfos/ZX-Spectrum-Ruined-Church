"""Turn recorded films into GIF files (needs Pillow).

images.py film output.gif film.raw
    One film, as a TV picture at twice the size.
images.py compare output.gif sheet.png label film ...
    Films of the same length side by side, and a sheet of still pictures.
images.py choices output.gif sheet.png columns label film ...
    Mock-ups in a grid, from films with every second picture. The sheet
    shows each one with long, medium and short light.

A film holds 192 x 256 bytes per picture, each a Spectrum colour number
with 8 added for BRIGHT. Pictures last 40 ms, the same as on a Spectrum.
"""
import sys

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 256, 192
SIZE = WIDTH * HEIGHT
CAPTION = 22                            # pixels above each picture
STILLS = 8
PALETTE = [level * (n >> part & 1) for n in range(16)
           for level in (255 if n > 7 else 205,) for part in (1, 2, 0)]


def load(path):
    """Return the pictures of a film as palette images."""
    with open(path, 'rb') as file:
        data = file.read()
    pictures = []
    for at in range(0, len(data), SIZE):
        image = Image.frombytes('P', (WIDTH, HEIGHT), data[at:at + SIZE])
        image.putpalette(PALETTE)
        pictures.append(image)
    return pictures


def save(path, pictures, length=40):
    """Save a looping GIF. Each picture lasts `length` milliseconds."""
    pictures[0].save(path, save_all=True, append_images=pictures[1:],
                     duration=length, loop=0, optimize=False)


def film(output, source):
    """Make a GIF of one film with a black border."""
    pictures = []
    for picture in load(source):
        canvas = Image.new('P', (576, 448))
        canvas.putpalette(PALETTE)
        canvas.paste(picture.resize((512, 384), Image.NEAREST), (32, 32))
        pictures.append(canvas)
    save(output, pictures)


def compare(output, sheet_path, pairs):
    """Make a side-by-side GIF and a sheet of still pictures."""
    films = [(label, load(path))
             for label, path in zip(pairs[::2], pairs[1::2])]
    count = len(films[0][1])
    if any(len(pictures) != count for _, pictures in films):
        sys.exit('FAIL: the films do not have the same length')
    wide, high = 2 * WIDTH, 2 * HEIGHT
    gap = 8
    base = Image.new('P', (wide * len(films) + gap * (len(films) - 1),
                           high + CAPTION))
    base.putpalette(PALETTE)
    font = ImageFont.load_default(14)
    for i, (label, _) in enumerate(films):
        ImageDraw.Draw(base).text((i * (wide + gap) + 8, 2), label, 7, font)
    canvases = []
    for number in range(count):
        canvas = base.copy()
        for i, (_, pictures) in enumerate(films):
            canvas.paste(pictures[number].resize((wide, high),
                                                 Image.NEAREST),
                         (i * (wide + gap), CAPTION))
        canvases.append(canvas)
    save(output, canvases)
    sheet = Image.new('RGB', (2 * base.width, STILLS // 2 * base.height))
    for i in range(STILLS):
        still = canvases[(2 * i + 1) * count // (2 * STILLS)]
        sheet.paste(still.convert('RGB'),
                    (i % 2 * base.width, i // 2 * base.height))
    sheet.save(sheet_path)


def choices(output, sheet_path, columns, pairs):
    """Make a GIF with mock-ups in a grid, and a sheet of stills."""
    films = [(label, load(path))
             for label, path in zip(pairs[::2], pairs[1::2])]
    count = len(films[0][1])
    wide, high, gap = 2 * WIDTH, 2 * HEIGHT + CAPTION, 8
    font = ImageFont.load_default(14)
    rows = (len(films) + columns - 1) // columns
    base = Image.new('P', (columns * (wide + gap) - gap, rows * high))
    base.putpalette(PALETTE)
    sheet = Image.new('P', (3 * (wide + gap) - gap, len(films) * high))
    sheet.putpalette(PALETTE)
    canvases = [base.copy() for _ in range(count)]
    for i, (label, pictures) in enumerate(films):
        x, y = i % columns * (wide + gap), i // columns * high
        for canvas, picture in zip(canvases, pictures):
            ImageDraw.Draw(canvas).text((x + 8, y + 2), label, 7, font)
            canvas.paste(picture.resize((wide, high - CAPTION),
                                        Image.NEAREST), (x, y + CAPTION))
        for j, part in enumerate((.09, .28, .476)):
            ImageDraw.Draw(sheet).text((j * (wide + gap) + 8, i * high + 2),
                                       label, 7, font)
            sheet.paste(pictures[int(part * count)].resize(
                (wide, high - CAPTION), Image.NEAREST),
                (j * (wide + gap), i * high + CAPTION))
    save(output, canvases, 80)
    sheet.convert('RGB').save(sheet_path)


if __name__ == '__main__':
    if sys.argv[1] == 'film':
        film(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == 'choices':
        choices(*sys.argv[2:4], int(sys.argv[4]), sys.argv[5:])
    else:
        compare(*sys.argv[2:4], sys.argv[4:])
