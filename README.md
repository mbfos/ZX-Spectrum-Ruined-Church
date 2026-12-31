# Ruined church

![The sun crosses the ruined church, and a child walks through the light of its windows](builds/ruined-church.gif)

A demo for the ZX Spectrum 48K. You stand inside a roofless, ruined church. The
sun rises behind the broken wall, crosses the sky and sets again. Its light
falls through five stained-glass windows and throws their colours across the
dark floor: long when the sun is low, short at noon, always pointing away from
the sun.

The glass is plain leaded work with diamonds. The stone is cracked and chipped,
away from the glass and the sun's path.

Around noon a child walks past below the windows, and casts a shadow across the
coloured light.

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
| Work per picture, average | 117,263 |
| Worst single picture | 194,865 |
| Worst three pictures in a row, average | 159,753 |
| Drawing on the screen, average (part of the work) | 8,823 |
| Drawing on the screen, latest end after the interrupt | 17,210 |
| Shortest wait of a finished picture before it was shown | 68,095 |

- **Steady 25 fps.** Three crossings (1,569 pictures, 3,138 TV frames) had no
  late picture. The worst pictures are well over the budget of one picture. The
  program works one picture ahead, so a busy picture borrows time from quiet
  ones. The tightest one was still ready 68,095 T early.
- **The child moves at 12.5 steps per second**, 2 pixels at a time. The sun and
  the light stay at 25 fps. Moving the child in every picture as well would take
  too much time.
- **No tearing and no wrong colours.** Every one of those TV frames matches the
  Python model in every pixel, with the timing of a real 48K and again with the
  timing of Speccy.
- **Not 50 fps.** That leaves 69,888 T per picture, and the average needs
  117,263 T.
- **Nothing left behind** in the sky or on the floor after sunset.
- 174 of 1,716,328 lit pixels in a crossing go black, because their cell belongs
  to the neighbouring window's colour.

One crossing takes 498 pictures (19.9 seconds), then the sun stays behind the
wall for one second.

## Memory

| Address | Bytes | What |
|---|---|---|
| 0x6000 | 6,912 | The still scene, copied to the screen once |
| 0x8000 | 3,840 | Code, variables and drawing routines |
| 0x8F00 | 14,034 | Tables, and the drawing routines for the child |
| 0xC600 | 14,252 | Work space: strips of light and draw lists |
| 0xFDF0 | | Stack below, interrupt table above |

The space above 0x8000 is full: only small gaps are left. The 8K below it is free
once the demo has started, but it is slower on a real Spectrum.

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

The child and the shadow first took 40,000 T per picture on average, and
pictures came late. Now they take about 29,000 T, because the shadow has a draw
list of its own that serves for two pictures.

## Worked out live, or prepared on the PC?

**Live on the Spectrum, for every picture:** the sun's height and its disc, the
length of the light (with a real division), its slant, which half row of the
window lights each floor row, the strips of light at 8 pixel positions, where
each of the 210 pieces of light goes, and where the colours change. Also
where the child is, and the shadow: which way it leans, how long it is and which
pixels of each floor row it darkens.

**Prepared on the PC:** the still scene, the glass of one window as a list of
edges for each half row, how those edges scale on each floor row, the width of
the sun's disc by height, and some bit masks. Also eight drawings of the child
walking, with the outline of each at 32 heights for the shadow. Those eight
poses are the only thing that is drawn beforehand and repeated. The sun and the
light have no stored animation.

## What is not realistic

- The sun is drawn lower than a real sun would be. Light this short at noon would
  need a sun far above the top of the picture.
- A row of 8x8 cells on the floor can hold only one band of glass. So when the
  light stretches, a whole row of cells changes to the next band at once. This
  happens 8 times in a crossing, and at most 971 pixels change at that moment.

- A thin grey edge of light around the child keeps the figure visible against the
  broken stone. It is left out in front of the glass, where grey would clash.
- The child stands in the dark gap between the paving and the light, so that the
  feet can be seen. The shadow begins on the first lit row and is drawn a third
  longer than it should be. Otherwise most of it would be lost near the wall.
- The shadow only shows where there is light to block, so it fades from sight in
  the dark gaps between the windows.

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

The child is only black and stone grey, and the shadow only takes light away, so
neither can cause a clash. The shadow is drawn after the light. When the child
takes a step, the light under the old shadow is drawn again first.

If more than 10 floor rows need a new shape in one picture, the rest wait for
the next one. With this timing no row waits longer than 40 ms.

## Tests

- `tools/church/test_model.py` checks the model against the colour rules and
  the mock-up. Only 308 pixels of damaged stone differ in the still scene.
- `tools/harness/test_beam.py` checks the TV recorder on 3,840 simple cases
  whose answers are worked out separately.
- `tools/harness/test_church.py` compares every TV frame with the model, and
  checks that no draw list outgrows its room.
- `tools/harness/test_tape.py` loads the tape with the ROM's own loader.

All of this is emulation. Nothing has been tried on a real Spectrum. The tape
has also been seen running in Speccy 5.9.

## Who did what

[mbfos](https://github.com/mbfos) set the goals and the limits, chose between the mock-ups and judged
the results by eye. Claude, Anthropic's AI model, wrote the code, the tests and
this page.
