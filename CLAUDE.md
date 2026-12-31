# Project: ZX Spectrum Z80 Assembly



## Coding rules

- Output ONLY complete, ready-to-assemble .asm files. Never snippets unless asked.

- Do not narrate reasoning. No "First I need to...", no "Let me think about...".

- Do not ask clarifying questions. Make a decision and write the code.

- When fixing a bug, add ONE comment line explaining it, then fix it. No prose.

- Never write pseudocode. Write real Z80 assembly (sjasmplus syntax).

- If something is uncertain, pick the simpler option and implement it.

- For any complex math (sine tables, cosine tables, fixed-point scaling,
  screen address calculations, etc.) write a Python script to compute the
  values. build.ps1 runs it, and the .asm files include the result.
  Do not calculate by hand or approximate.



## Python table workflow

- tools/church/church_model.py is the reference model: what every picture must
  look like. Change it first, look at its frames, then change the Z80.
  scene.py draws the parts that never change.

- tools/church/make_church_tables.py writes src/gen from the model.
  To regenerate everything: powershell -ExecutionPolicy Bypass -File build.ps1

- Follow PEP 8. Use the math module or NumPy

- Round with math.floor(x + 0.5) for nearest-integer rounding

- Output format: 16 values per DEFB line with a comment showing the index range



## Project context

- Assembler: sjasmplus

- Target: ZX Spectrum 48K, one load, no sound, a steady 25 fps

- Entry point: 0x8000 (src/ruined_church.asm). The program loads at 0x6000:
  0x6000-0x7AFF holds the still scene, read once at the start

- Output: builds/ruined-church.tap

- Interrupt mode: IM 2. It counts frames and draws the finished picture

- Screen base: 0x4000, attributes: 0x5800. Both are contended: keep code,
  time-critical tables and the stack at 0x8000 or above

- Stack: 0xFDF0 (0xFDFD-0xFF00 holds the interrupt jump and table). While a
  picture is made, SP is the end of a draw list instead. Leave nothing pushed
  when an entry is added



## Picture rules (they prevent attribute clash)

- The sky is always plain cyan, and glass and stone never change

- Glass, stone, sky and floor light never share an 8x8 cell

- On the floor, a row of cells holds one band of glass. Light from any other
  band goes black. A pixel that cannot have its own colour goes black

- The light stays within floor rows 121-162, clear of the paving

- The child is black with an edge in stone grey, only in cells without glass or
  light. The shadow only blacks out light

- No cyan glass, no white light, no dither

- The glass is plain leaded work with diamonds. No religious symbols anywhere



## Testing rules

- Judge pictures only through tools/harness/beam.py: memory at the end of a
  frame does not show what the TV showed

- The tape must draw correctly in Speccy (no contended memory, whole TV lines)
  as well as with the timing of a real 48K. build.ps1 tests both
