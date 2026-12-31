"""Turn recorded films into GIF files (needs Pillow).

images.py film output.gif film.raw
    One film, as a TV picture at twice the size.
images.py compare output.gif sheet.png label film ...
    Films of the same length side by side, and a sheet of still pictures.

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


def save(path, pictures):
    """Save a looping GIF at 25 pictures per second."""
    pictures[0].save(path, save_all=True, append_images=pictures[1:],
                     duration=40, loop=0, optimize=False)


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


if __name__ == '__main__':
    if sys.argv[1] == 'film':
        film(sys.argv[2], sys.argv[3])
    else:
        compare(*sys.argv[2:4], sys.argv[4:])
