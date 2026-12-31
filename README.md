# Ruined church

A demo for the ZX Spectrum 48K. You stand inside a roofless, ruined church. The
sun rises behind the broken wall, crosses the sky and sets again. Its light
falls through five stained-glass windows and throws their colours across the
dark floor: long when the sun is low, short at noon, always pointing away from
the sun.

**This is the Part 1 proof.** The sun, the slide and the stretch all work, and
the scene is the one from the mock-up. The timing is settled: about 20 seconds
for a crossing, and one second behind the wall. So is the glass: the leaded
design of the mock-up, with its diamonds. The damage to the stone is still to be
chosen. `mock_ups.ps1` films the choices from the Python model as
`builds/ruin.gif`.

## Build it

    powershell -ExecutionPolicy Bypass -File build.ps1

This makes the tables, assembles, runs every test and writes to `builds`:

- `ruined-church.tap`: the demo
- `ruined-church.gif`: one crossing as the TV would show it
- `compare.gif` and `compare.png`: the mock-up beside the Z80

Add `-Run` to open the tape in Speccy, or `-Crossings 5` to test for longer.

## Measured

All figures are from an emulated 48K Spectrum with contended memory. The time
for one picture at 25 fps is 139,776 T-states.

| | T-states |
|---|---|
| Work per picture, average | 102,115 |
| Worst single picture | 155,471 |
| Worst three pictures in a row, average | 137,150 |
| Drawing on the screen, average (part of the work) | 6,897 |
| Drawing on the screen, latest end after the interrupt | 12,934 |
| Shortest wait of a finished picture before it was shown | 120,012 |

- **Steady 25 fps.** Three crossings (1,569 pictures, 3,138 TV frames) had no
  late picture. The worst single picture is over the budget of one picture. The
  program works one picture ahead, so a busy picture borrows time from quiet
  ones.
- **No tearing and no wrong colours.** Every one of those TV frames matches the
  Python model in every pixel, with the timing of a real 48K and again with the
  timing of Speccy.
- **Not 50 fps.** That leaves 69,888 T per picture, and the average needs
  102,115 T.
- **Nothing left behind** in the sky or on the floor after sunset.
- 174 of 1,716,328 lit pixels in a crossing go black, because their cell belongs
  to the neighbouring window's colour.

One crossing takes 498 pictures (19.9 seconds), then the sun stays behind the
wall for one second.

## Memory

| Address | Bytes | What |
|---|---|---|
| 0x6000 | 6,912 | The still scene, copied to the screen once |
| 0x8000 | 2,816 | Code, variables and drawing routines |
| 0x8B00 | 10,454 | Tables |
| 0xB400 | 15,104 | Work space: strips of light and draw lists |
| 0xFDF0 | | Stack below, interrupt table above |

About 3,700 bytes above 0x8000 are free, and the 8K below it is free once the
demo has started.

## The budget on paper, and what happened

The first estimate was about 62,000 T for an average picture, of which 5,000 for
the sun, 12,600 for the height of each row in the window, 21,000 to place 210
strips and 13,500 to rebuild strips. The first version needed 117,000 on average
and 194,000 at worst. These changes made it fit:

- each row's height follows from the row above by adding, not multiplying
- the draw list is written with PUSH
- a colour boundary that moves through a dark gap costs one byte, not a redraw
- half rows of the window that look the same are not rebuilt
- the program works one picture ahead, with two sets of strips

## Worked out live, or prepared on the PC?

**Live on the Spectrum, for every picture:** the sun's height and its disc, the
length of the light (with a real division), its slant, which half row of the
window lights each floor row, the strips of light at 8 pixel positions, where
each of the 210 pieces of light goes, and where the colours change.

**Prepared on the PC:** the still scene, the glass of one window as a list of
edges for each half row, how those edges scale on each floor row, the width of
the sun's disc by height, and some bit masks. There is no stored animation.

## What is not realistic

- The sun is drawn lower than a real sun would be. Light this short at noon would
  need a sun far above the top of the picture.
- A row of 8x8 cells on the floor can hold only one band of glass. So when the
  light stretches, a whole row of cells changes to the next band at once. This
  happens 8 times in a crossing, and at most 971 pixels change at that moment.

## How it works

`src/ruined_church.asm` makes a picture and `src/interrupt.asm` shows it.

A picture is made as a list of small jobs: "copy these 8 bytes there", "colour
these cells". Every second frame, the interrupt carries out the list right
after the TV starts a new frame. It is done before the beam reaches the first
line of the picture, so no half-drawn picture is ever seen, and pixels and
colours always change together.

The sun needs no colour changes at all. Every cell it can enter is always cyan
paper with yellow ink.

The strip of light for a floor row has at least one black pixel on each side.
Nothing moves more than one pixel at a time, so a strip wipes out its own old
edge.

If more than 10 floor rows need a new shape in one picture, the rest wait for
the next one. With this timing no row waits longer than 40 ms.

## Tests

- `tools/church/test_model.py` checks the model against the mock-up and the
  colour rules.
- `tools/harness/test_beam.py` checks the TV recorder on 3,840 simple cases
  whose answers are worked out separately.
- `tools/harness/test_church.py` compares every TV frame with the model.
- `tools/harness/test_tape.py` loads the tape with the ROM's own loader.

All of this is emulation. Nothing has been tried on a real Spectrum. The tape
has also been seen running in Speccy 5.9.
