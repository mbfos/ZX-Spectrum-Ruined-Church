"""Film the model for a mock-up. The Z80 is not used.

film.py output.raw [step [first count]]
    Every step-th picture of a crossing, or `count` of them from `first`.
The environment variables CHURCH_GLASS and CHURCH_RUIN choose the look.
"""
import sys
from pathlib import Path

import church_model as model
from test_model import check_picture


def main():
    """Write the film, one byte per pixel, and check the colour rules."""
    step = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    first, count = 0, model.PERIOD
    if len(sys.argv) > 4:
        first, count = int(sys.argv[3]), int(sys.argv[4]) * step
    church, film = model.Model(), []
    for number in range(first + count):
        if number >= first and (number - first) % step == 0:
            film.append(check_picture(church, number).tobytes())
        church.step()
    Path(sys.argv[1]).write_bytes(b''.join(film))


if __name__ == '__main__':
    main()
