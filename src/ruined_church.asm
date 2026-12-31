;================================================================
; Ruined church - the sun crosses a roofless ruin, and its light throws
; the colours of five stained-glass windows across the floor
;
; ZX Spectrum 48K, sjasmplus syntax.
;
; Every picture is made in two halves:
;   Make_Picture  works out where the sun is, how long the light is and
;                 which way it leans. It rebuilds the strips of light whose
;                 part of the window has changed, and lists what must
;                 change on the screen. It works one picture ahead, so a
;                 busy picture can borrow time from a quiet one.
;   Interrupt     carries out a list at the start of every second frame. It
;                 is over before the TV beam reaches the floor, so pixels
;                 and colours always change together.
;
; Each entry in a list starts with the address of the routine that does it.
; SP points into the list, so RET jumps to the next routine and POP fetches
; what it needs. There are two lists for a picture. The first colours cells
; and grows upwards from IY. The second has the sun and the strips of light.
; It is written with PUSH, so it grows downwards, and what is written last
; is drawn first. While it grows, it is also the stack.
;
; A child walks past once in each crossing, 2 pixels in every second
; picture. The child is drawn over the still wall, cell by cell. The shadow
; is worked out for each floor row. It has a list of its own, which comes
; last: it blacks out pixels after the light has been drawn, so it can
; never bring in a wrong colour. The same list serves for two pictures.
;
; Fixed-point numbers are written as whole.fraction bits: 10.6 has 6 bits
; of fraction. The tables come from tools/church/make_church_tables.py.
;================================================================
        DEVICE  ZXSPECTRUM48

        IFNDEF  FRAMES_PER_PICTURE
FRAMES_PER_PICTURE EQU 2                ; 2 = 25 pictures per second
        ENDIF

        INCLUDE "config.asm"

        ORG     0x6000
Program:
Scene:
        INCLUDE "scene.asm"             ; only read once, at the start

        ORG     0x8000
;----------------------------------------------------------------
; Start here
;----------------------------------------------------------------
Entry:
        DI
        LD      SP, Stack
        XOR     A
        OUT     (0xFE), A               ; black border
        LD      HL, Work_Start          ; clear the strips and the list
        LD      DE, Work_Start + 1
        LD      BC, Work_End - Work_Start - 1
        LD      (HL), A
        LDIR
        LD      HL, Scene               ; the scene
        LD      DE, 0x4000
        LD      BC, 6912
        LDIR
        CALL    Install_Interrupt
        EI
;----------------------------------------------------------------
; Main loop - stay one picture ahead of the screen
;----------------------------------------------------------------
Main_Loop:
        LD      A, (Pending)
        CP      2                       ; both pairs of lists are full
        JR      C, Make_Picture
        HALT
        JR      Main_Loop
Made:                                   ; Make_Picture comes back here
        LD      HL, Pending
        INC     (HL)
Make_Done:
        CALL    Move_Sun
        JR      Main_Loop

;----------------------------------------------------------------
; Move_Sun - steady to the right, then a pause behind the wall
;----------------------------------------------------------------
Move_Sun:
        LD      HL, (Number)
        INC     HL
        LD      (Number), HL
        LD      DE, PERIOD
        OR      A
        SBC     HL, DE
        JR      NZ, Still_Day
        LD      (Number), HL            ; 0
        LD      HL, FIRST_X
        LD      (Sun_X), HL
        RET
Still_Day:
        LD      HL, MOVES
        LD      DE, (Number)
        OR      A
        SBC     HL, DE
        RET     C                       ; it has set: wait
        LD      HL, (Sun_X)
        LD      DE, STEP_X
        ADD     HL, DE
        LD      (Sun_X), HL
        RET

;----------------------------------------------------------------
; Make_Picture - work everything out from Sun_X
;
; SP is the end of the second list. Calls and interrupts may use the free
; space below it. But no PUSH may be left over when an entry is added.
;----------------------------------------------------------------
Make_Picture:
        LD      HL, Make_Second         ; use the two pairs in turn
        LD      A, (HL)
        XOR     1
        LD      (HL), A
        LD      IY, Cells_1
        LD      SP, Strips_1_End
        JR      Z, Lists_Chosen
        LD      IY, Cells_2
        LD      SP, Strips_2_End
Lists_Chosen:

        ; how many rows of cells are lit: one more for each pixel the sun
        ; has moved since it appeared, and the same before it disappears
        LD      HL, (Sun_X)
        LD      DE, FIRST_X
        OR      A
        SBC     HL, DE
        LD      B, H
        LD      HL, END_X
        LD      DE, (Sun_X)
        OR      A
        SBC     HL, DE
        LD      A, H
        CP      B
        JR      C, Ebbing
        LD      A, B
Ebbing:
        CP      CELL_ROWS
        JR      C, Partly_Lit
        LD      A, CELL_ROWS
Partly_Lit:
        LD      (Lit), A
        LD      A, BUILDS
        LD      (Builds_Left), A

        ; distance from noon, doubled, in 256ths of a pixel
        LD      HL, (Sun_X)
        LD      A, H
        ADD     A, 0x80
        LD      H, A
        JP      P, Afternoon            ; bit 7 set: x is below 128
        XOR     A
        SUB     L
        LD      L, A
        SBC     A, A
        SUB     H
        LD      H, A
Afternoon:
        ADD     HL, HL
        LD      (Twice), HL

        ; slant = how far each floor row slides more than the one above
        EX      DE, HL
        LD      BC, K_FACTOR
        CALL    Multiply
        LD      A, (Sun_X + 1)
        RLCA
        JR      NC, Slant_Right         ; morning: the light leans right
        XOR     A
        SUB     L
        LD      L, A
        SBC     A, A
        SUB     H
        LD      H, A
Slant_Right:
        LD      (Slant), HL
        LD      (Add_Slant + 1), HL
        LD      A, H
        RLCA
        SBC     A, A
        LD      (Slant + 2), A          ; made 24 bits long
        LD      (Add_Slant_Top + 1), A

        ; square of the distance: the sun's height and the light's length
        LD      DE, (Twice)
        LD      B, D
        LD      C, E
        CALL    Multiply
        LD      (Square), HL
        EX      DE, HL
        LD      BC, SUN_FACTOR
        CALL    Multiply
        LD      A, L
        ADD     A, SUN_TOP
        LD      (Sun_Middle), A
        LD      DE, (Square)
        LD      BC, REACH_FACTOR
        CALL    Multiply
        LD      BC, REACH_BASE
        ADD     HL, BC
        LD      B, H
        LD      C, L
        CALL    Divide                  ; HL = 20 / reach, 9.7
        LD      BC, LENGTH_BASE
        OR      A
        SBC     HL, BC
        ADD     HL, HL
        LD      (Length), HL            ; 8.8, above G_BASE

        ; the height grows by Length * slope from row to row, and the
        ; slope grows by 0 to 4: have those multiples ready
        EX      DE, HL
        LD      HL, 0
        XOR     A
        LD      IX, Multiples
        LD      B, 5
        LD      C, A
Next_Multiple:
        LD      (IX + 0), L
        LD      (IX + 1), H
        LD      (IX + 2), A
        ADD     HL, DE
        ADC     A, C
        INC     IX
        INC     IX
        INC     IX
        DJNZ    Next_Multiple
        LD      BC, FIRST_SLOPE
        CALL    Multiply
        LD      (Product), DE           ; Length * slope of this row
        LD      A, L
        LD      (Product + 2), A

        ; where the slides start and how they grow (all 24 bits: A and HL)
        LD      HL, (Slant)
        LD      A, (Slant + 2)
        ADD     HL, HL
        ADC     A, A
        ADD     HL, HL
        ADC     A, A                    ; 4 rows' worth
        LD      D, H
        LD      E, L
        LD      C, A
        ADD     HL, HL
        ADC     A, A                    ; 8 rows' worth
        LD      (Slide_Step), HL
        LD      (Slide_Step + 2), A
        ADD     HL, DE
        ADC     A, C                    ; 12: the middle of the first cells
        LD      (Middle_Slide), HL
        LD      (Middle_Slide + 2), A
        LD      HL, (Slide_Step)        ; 9.5: the middle of row 121
        LD      A, (Slide_Step + 2)
        LD      DE, (Slant)
        LD      BC, (Slant + 2)         ; C
        ADD     HL, DE
        ADC     A, C
        SRA     D
        RR      E
        ADD     HL, DE
        ADC     A, C
        LD      (Slide), HL
        LD      (Slide + 2), A

        CALL    Place_Child
        LD      A, (Child_Here)
        CP      2
        JP      Z, Cast_Shadow
Shadow_Cast:
        LD      A, (Child_Here)
        OR      A
        LD      HL, Blit_End            ; the last thing to do
        JR      Z, List_Begun
        LD      HL, (Shadow_List)       ; or the shadow, just before that
        PUSH    HL
        LD      HL, Blit_Join
List_Begun:
        PUSH    HL
        LD      HL, Row_Data
        LD      (Row_At), HL
        LD      IX, Cell_Data
        XOR     A
Cell_Loop:
        LD      (Cell_Number), A
        CALL    Prepare_Cells
        LD      A, (IX + 3)             ; floor rows in these cells
        LD      (Rows_Left), A
        LD      (Cell_At), IX
        LD      IX, (Row_At)

;----------------------------------------------------------------
; The light on one floor row. IX = its record:
; 0 height, 2 which of Multiples leads to the next row, 3 shift that puts
; the strip on whole bytes, 4 bytes in a strip, 5 and 7 entries into the
; shifters, 6 page of its strips, 8 routine that copies a whole strip,
; 9 middle of the aligned strip, 10 page to copy from (its strips, or
; Blank), 11 page of Edge_Pixels, 12 start of the strips in their page,
; 13 screen address, 15 the half row now in the strips (0 = no light),
; 16 for each window its place (10.6) and its last place, low byte,
; 31 width of the light, for Is_Column_Dark.
;----------------------------------------------------------------
Row_Loop:
        LD      A, (Cell_Band)
        LD      C, A
        INC     A
        JR      Z, New_Height           ; dark: height 0
        LD      HL, (Product + 1)
        LD      E, (IX + 0)
        LD      D, (IX + 1)
        ADD     HL, DE
        LD      A, H
        SUB     48
        JR      C, No_Glass
        CP      128
        JR      C, On_Glass
        LD      A, 127
On_Glass:
        LD      B, A
        RLCA
        RLCA
        RLCA
        AND     3
        CP      C                       ; light from another band than the
        JR      NZ, No_Glass            ; cell's goes black
        LD      L, B
        LD      H, HIGH Same_As         ; half rows that look the same
        LD      A, (HL)
        JR      New_Height
No_Glass:
        XOR     A
New_Height:
        CP      (IX + 15)
        JR      Z, Same_Height
        OR      A
        JR      Z, Go_Dark
        LD      B, A
        LD      HL, Builds_Left         ; only so many rows per picture
        LD      A, (HL)
        OR      A
        JR      Z, Wait_Turn
        DEC     (HL)
        LD      A, B
        LD      (IX + 15), A
        CALL    Build_Strips
        LD      A, (IX + 6)
        JR      Draw_Again
Wait_Turn:
        LD      A, (IX + 15)            ; keep the old strip one picture
        OR      A                       ; longer if its colour is right
        JP      Z, Row_Done
        RLCA
        RLCA
        RLCA
        AND     3
        CP      C
        JR      Z, Slide_Row
        XOR     A
Go_Dark:
        LD      (IX + 15), A
        LD      A, HIGH Blank
Draw_Again:
        LD      (IX + 10), A
        LD      A, 1                    ; draw all five windows again
        LD      (IX + 18), A
        LD      (IX + 21), A
        LD      (IX + 24), A
        LD      (IX + 27), A
        LD      (IX + 30), A
        JR      Slide_Row
Same_Height:
        OR      A
        JP      Z, Row_Done             ; still dark

Slide_Row:
        LD      BC, (Slide + 1)         ; 10.6
        LD      A, IXH
        LD      H, A
        LD      A, IXL
        ADD     A, 16
        LD      L, A
        ; a window moves less than 4 pixels at a time, so the low two bits
        ; of its pixel are enough to see that it has moved
        MACRO   WINDOW number
        LD      A, (HL)                 ; its place at noon, low byte
        ADD     A, C                    ; its place now
        INC     L
        INC     L
        AND     0xC0                    ; whole pixels
        CP      (HL)
        JR      Z, .Still
        LD      (HL), A
        DEC     L
        LD      D, (HL)
        DEC     L
        LD      E, (HL)
        INC     L
        INC     L
        EX      DE, HL
        ADD     HL, BC                  ; all of it
        EX      DE, HL
        SRA     D                       ; column, may be off the screen
        RRA
        RRCA
        AND     0x70                    ; 16 * pixel within the column
        ADD     A, (IX + 12)
        LD      E, A                    ; the strip shifted by that much
        LD      BC, (Limits + number)   ; C = first column, B = after last
        LD      A, D
        SUB     C
        JP      M, .Clip
        LD      A, D
        ADD     A, (IX + 4)
        DEC     A
        CP      B
        JR      NC, .Clip
        LD      C, D
        LD      B, (IX + 8)
.Add:                                   ; E = from, C = column, B = routine
        LD      D, (IX + 10)
        PUSH    DE
        LD      A, (IX + 13)
        ADD     A, C
        LD      E, A
        LD      D, (IX + 14)
        PUSH    DE
        LD      E, B
        LD      D, HIGH Blit_Entries
        PUSH    DE
.Nothing:
        LD      BC, (Slide + 1)
        JR      .Still
.Clip:
        CALL    Clip_Strip
        JR      C, .Add
        JR      .Nothing
.Still:
        INC     L
        ENDM
Window_0:
        WINDOW  0
Window_1:
        WINDOW  1
Window_2:
        WINDOW  2
Window_3:
        WINDOW  3
Window_4:
        WINDOW  4

Row_Done:
        LD      HL, (Slide)             ; the next row slides further
Add_Slant:
        LD      DE, 0
        ADD     HL, DE
        LD      (Slide), HL
        LD      HL, Slide + 2
        LD      A, (HL)
Add_Slant_Top:
        ADC     A, 0
        LD      (HL), A
        LD      L, (IX + 2)             ; and its slope is steeper
        LD      H, HIGH Multiples
        LD      E, (HL)
        INC     L
        LD      D, (HL)
        INC     L
        LD      A, (HL)
        LD      HL, (Product)
        ADD     HL, DE
        LD      (Product), HL
        LD      HL, Product + 2
        ADC     A, (HL)
        LD      (HL), A
        LD      BC, 32
        ADD     IX, BC
        LD      HL, Rows_Left
        DEC     (HL)
        JP      NZ, Row_Loop

        LD      (Row_At), IX
        LD      IX, (Cell_At)
        LD      HL, (Middle_Slide)
        LD      DE, (Slide_Step)
        ADD     HL, DE
        LD      (Middle_Slide), HL
        LD      HL, Middle_Slide + 2
        LD      A, (Slide_Step + 2)
        ADC     A, (HL)
        LD      (HL), A
        LD      BC, 24
        ADD     IX, BC
        LD      A, (Cell_Number)
        INC     A
        CP      CELL_ROWS
        JP      C, Cell_Loop
        LD      A, (Child_Here)
        CP      2
        JP      Z, Draw_Child
Child_Drawn:

        ;--------------------------------------------------------
        ; The sun: 20 TV lines around its middle.
        ;
        ; All the cells it can enter have cyan paper and yellow ink for
        ; good, so only pixels change. Each line is 4 bytes wide, which
        ; always covers the place where the sun was before. Near the wall
        ; the wall's own pixels are kept.
        ;--------------------------------------------------------
        LD      A, (Sun_Middle)
        LD      C, A
        AND     7
        LD      B, A
        LD      A, 180                  ; -76 - (middle & 7)
        SUB     B
        LD      IXL, A                  ; distance to this line, in 8ths
        LD      A, C
        RRCA
        RRCA
        RRCA
        AND     0x1F
        SUB     SUN_LINES / 2
        LD      IXH, A                  ; TV line
        LD      HL, (Sun_X)
        LD      A, H
        SUB     12
        RRCA
        RRCA
        RRCA
        AND     0x1F
        LD      (Sun_Column + 1), A
        LD      (Sun_Clear + 1), A
        LD      C, A
        SUB     FIRST_CLEAR             ; between the curves of the wall
        CP      LAST_CLEAR - FIRST_CLEAR + 1
        SBC     A, A                    ; the top 16 lines are all sky
        AND     16
        LD      (Sun_Clear_Lines + 1), A
        LD      A, C
        RRCA
        RRCA
        AND     0xC0
        LD      B, A
        ADD     HL, HL
        ADD     HL, HL
        ADD     HL, HL
        LD      A, H                    ; low byte of x in 8ths
        SUB     B
        ADD     A, 4                    ; to round to whole pixels
        LD      (Sun_Place + 1), A
        LD      A, SUN_LINES
Sun_Loop:
        LD      (Sun_Left), A
        LD      A, IXH
        CP      32
        JP      NC, Join_Lists          ; the rest is behind the wall
        LD      A, IXL
        LD      L, A
        LD      H, HIGH Sun_Width
        LD      C, (HL)                 ; half its width here, in 8ths
Sun_Place:
        LD      B, 0
        LD      A, B
        ADD     A, C
        SRL     A
        AND     0x7C
        EX      AF, AF'                 ; 4 * right edge
        LD      A, B
        SUB     C
        SRL     A
        AND     0x7C
        LD      L, A                    ; 4 * left edge
        LD      H, HIGH Sun_Masks
        LD      C, (HL)
        INC     L
        LD      B, (HL)
        INC     L
        LD      E, (HL)
        INC     L
        LD      D, (HL)
        EX      AF, AF'
        LD      L, A
        LD      A, (HL)
        XOR     C
        LD      C, A
        INC     L
        LD      A, (HL)
        XOR     B
        LD      B, A
        INC     L
        LD      A, (HL)
        XOR     E
        LD      E, A
        INC     L
        LD      A, (HL)
        XOR     D
        LD      D, A                    ; CBED = the sun on this line
        LD      A, IXH
Sun_Clear_Lines:
        CP      0
        JR      NC, Sun_Near_Wall
        LD      L, A
        AND     7
        OR      0x40
        LD      H, A
        LD      A, L
        AND     8
        RLCA
        RLCA
Sun_Clear:
        OR      0
        LD      L, A                    ; HL = screen address
Sun_Listed:
        PUSH    DE
        PUSH    BC
        PUSH    HL
        LD      HL, Blit_Sun
        PUSH    HL
        LD      A, IXL
        ADD     A, 8
        LD      IXL, A
        INC     IXH
        LD      A, (Sun_Left)
        DEC     A
        JP      NZ, Sun_Loop
        JR      Join_Lists
Sun_Near_Wall:
        EXX
Sun_Column:
        LD      B, 0
        LD      A, IXH
        RRCA
        RRCA
        RRCA
        LD      C, A
        AND     0xE0
        OR      B
        LD      E, A
        LD      A, C
        AND     3
        ADD     A, HIGH Wall_Top
        LD      D, A                    ; DE -> the scene here
        LD      A, C
        AND     3
        RRCA
        RRCA
        RRCA
        OR      B
        LD      L, A                    ; HL -> 0xFF where it is all sky
        LD      H, HIGH Open_Sky
        EXX
        LD      L, A
        LD      A, IXH
        AND     7
        OR      0x40
        LD      H, A
        MACRO   SUN_BYTE register
        LD      A, register
        EXX
        AND     (HL)
        EX      DE, HL
        OR      (HL)
        EX      DE, HL
        INC     L
        INC     E
        EXX
        LD      register, A
        ENDM
        SUN_BYTE C
        SUN_BYTE B
        SUN_BYTE E
        SUN_BYTE D
        JR      Sun_Listed
        ; all listed: join the two lists
Join_Lists:
        LD      HL, 0
        ADD     HL, SP
        LD      SP, Stack
        LD      (IY + 0), LOW Blit_Join
        LD      (IY + 1), HIGH Blit_Join
        LD      (IY + 2), L
        LD      (IY + 3), H
        JP      Made

;----------------------------------------------------------------
; Place_Child - where the child is in this picture, and which way the
; shadow leans. Sets Child_Here: 0 = nobody, 1 = as in the last picture,
; 2 = a step further.
;
; A point of the child and its shadow lie on a line away from the sun. So
; from floor row to floor row the shadow moves sideways by the distance
; from the sun, divided by the rows between the horizon and the feet.
; Places are 9.7, counted from SHADOW_ZERO pixels left of the screen.
;----------------------------------------------------------------
Place_Child:
        LD      HL, (Number)
        LD      DE, CHILD_FIRST
        OR      A
        SBC     HL, DE
        JP      C, Nobody
        LD      DE, CHILD_PICTURES
        SBC     HL, DE
        JP      NC, Nobody
        ADD     HL, DE                  ; pixels walked
        LD      A, L
        AND     CHILD_STEP - 1
        LD      A, 1
        JP      NZ, Child_Known
        LD      A, L
        RRCA
        AND     CHILD_POSES - 1
        LD      B, A                    ; the pose
        RRCA                            ; 128 bytes of spans for each
        LD      C, A
        AND     0x80
        LD      (Pose_At), A
        LD      A, C
        AND     0x7F
        ADD     A, HIGH Child_Spans
        LD      (Pose_At + 1), A
        LD      A, B                    ; 25 cells for each
        ADD     A, A
        ADD     A, B
        ADD     A, A
        ADD     A, A
        ADD     A, A
        ADD     A, B
        LD      E, A
        LD      D, 0
        PUSH    HL
        LD      HL, Child_Index
        ADD     HL, DE
        LD      (Cells_At), HL
        POP     HL
        LD      D, H
        LD      E, L
        SRL     D
        RR      E
        SRL     E
        SRL     E
        LD      A, E
        ADD     A, (CHILD_START - 16) / 8
        LD      (Child_Column), A

        LD      DE, SHADOW_START        ; left end of the child
        ADD     HL, DE
        LD      D, L                    ; times 128
        LD      E, 0
        SRA     H
        RR      D
        RR      E
        LD      HL, SHADOW_ZERO * 128 + 64
        ADD     HL, DE
        LD      (Feet_X), HL
        LD      BC, (Sun_X)
        SRL     B
        RR      C
        EX      DE, HL
        OR      A
        SBC     HL, BC                  ; its distance from the sun
        EX      DE, HL
        LD      A, D
        RLCA
        PUSH    AF
        CALL    C, Negate
        LD      BC, LEAN_FACTOR
        CALL    Multiply
        EX      DE, HL
        POP     AF
        CALL    C, Negate
        LD      (Shadow_Step), DE
        SRA     D                       ; back by half a row
        RR      E
        LD      HL, (Feet_X)
        OR      A
        SBC     HL, DE
        LD      (Shadow_X), HL

        ; floor rows count in 256ths of 20 / reach how high a part of the
        ; child they see: have 0 to 4 of those ready, 3 bytes apart
        LD      A, (Length + 1)
        LD      E, A
        LD      D, 0
        LD      HL, G_BASE
        ADD     HL, DE
        EX      DE, HL
        LD      HL, 0
        LD      IX, Units
        LD      B, 5
Next_Unit:
        LD      (IX + 0), L
        LD      (IX + 1), H
        ADD     HL, DE
        INC     IX
        INC     IX
        INC     IX
        DJNZ    Next_Unit
        LD      A, 2
        JR      Child_Known
Nobody:
        XOR     A
Child_Known:
        LD      (Child_Here), A
        RET

Negate:                                 ; DE = -DE
        XOR     A
        SUB     E
        LD      E, A
        SBC     A, A
        SUB     D
        LD      D, A
        RET

;----------------------------------------------------------------
; Cast_Shadow - list the child's shadow; a part of Make_Picture
;
; First the windows that the old shadow lies on are marked, so that their
; light is drawn again. Then each floor row gets its shadow: which part of
; the child stands in its light, and where that part starts and stops.
; The entries are written with PUSH, into one of two lists in turn. The
; other one may still be waiting to be shown.
;----------------------------------------------------------------
Cast_Shadow:
        LD      A, (Shaded_Rows)
        OR      A
        JP      Z, Light_Restored
        LD      (Rows_Left), A
        LD      IX, Row_Data
        LD      HL, Shadow_Notes        ; for each row: 1 + first column,
        LD      DE, Cell_Data + 17      ; and the one after the last
        LD      A, 8 - 1                ; the first cells hold 7 rows
Restore_Cells:                          ; DE -> limits on the screen
        LD      (Restore_Limits + 1), DE
        LD      (Cell_Rows_Left), A
Restore_Row:
        LD      C, (HL)
        INC     HL
        LD      B, (HL)
        INC     HL
        LD      A, B
        OR      A
        JR      Z, Row_Restored         ; it had no shadow
Restore_Limits:
        LD      DE, 0
        MACRO   MARK_WINDOW number
        LD      A, (DE)                 ; the column after this window
        INC     DE
        CP      C
        JR      C, .Next
        LD      (IX + 18 + 3 * number), 1
        CP      B
        JR      NC, Row_Restored
.Next:
        ENDM
Mark_0:
        MARK_WINDOW 0
Mark_1:
        MARK_WINDOW 1
Mark_2:
        MARK_WINDOW 2
Mark_3:
        MARK_WINDOW 3
        LD      (IX + 18 + 3 * 4), 1
Row_Restored:
        LD      DE, 32
        ADD     IX, DE
        LD      A, (Rows_Left)
        DEC     A
        JR      Z, Light_Restored
        LD      (Rows_Left), A
        LD      A, (Cell_Rows_Left)
        DEC     A
        LD      (Cell_Rows_Left), A
        JR      NZ, Restore_Row
        LD      DE, (Restore_Limits + 1)
        LD      A, E                    ; the next record of cells
        ADD     A, 24
        LD      E, A
        ADC     A, D
        SUB     E
        LD      D, A
        LD      A, 8
        JR      Restore_Cells

Light_Restored:
        LD      (Shadow_Return + 1), SP
        LD      HL, Shadow_Second
        LD      A, (HL)
        XOR     1
        LD      (HL), A
        LD      SP, Shades_1_End
        JR      Z, Shades_Chosen
        LD      SP, Shades_2_End
Shades_Chosen:
        LD      HL, Blit_End
        PUSH    HL
        LD      HL, Shadow_Notes
        LD      (Note_Shadow + 1), HL
        LD      HL, (Feet_X)
        LD      (Cast_X + 1), HL
        LD      HL, 0                   ; feet do not lean
        LD      (Cast_Lean + 1), HL
        LD      A, (Pose_At)
        LD      (Cast_Pose + 1), A
        LD      A, (Pose_At + 1)
        LD      (Cast_Pose_Page + 1), A
        LD      IX, Row_Data
        XOR     A
        LD      (Shaded_Rows), A

Cast_Feet:                              ; rows above the lowest: the child's
        LD      B, A                    ; own feet, 3 to 0 rows up
        LD      A, FEET_ROWS
        SUB     B
        SRL     A
        JR      Cast_Level
Cast_Beyond:                            ; the first row behind the feet
        LD      DE, (Shadow_Step)
        LD      (Cast_Lean + 1), DE
        LD      HL, (Shadow_X)
        LD      (Cast_X + 1), HL
        LD      HL, (Units + 3 * FIRST_UNITS)
Cast_Row:                               ; HL = height above the feet
        LD      (Cast_Height + 1), HL
        LD      A, H
        SRL     A
        CP      CHILD_LEVELS
        JP      NC, All_Cast            ; the light passes over the head
Cast_Level:
        ADD     A, A
        ADD     A, A
Cast_Pose:
        ADD     A, 0
        EX      AF, AF'
Cast_X:
        LD      HL, 0                   ; left end of the shadow
Cast_Lean:
        LD      DE, 0
        ADD     HL, DE
        LD      (Cast_X + 1), HL
        ADD     HL, HL                  ; carry and H: whole pixels
        LD      A, H
        RRA
        SRL     A
        SRL     A
        SUB     SHADOW_ZERO / 8
        LD      (Shadow_Column), A      ; may be off the screen
        LD      A, H
        AND     7
        LD      B, A
        ADD     A, A
        ADD     A, A
        ADD     A, B
        LD      B, A                    ; 5 * pixel within the column
        LD      A, (IX + 6)
        RRCA
        AND     0x80
        LD      C, A                    ; this row's half of the page
        LD      D, (IX + 11)
        EX      AF, AF'
        LD      L, A
Cast_Pose_Page:
        LD      H, 0                    ; HL -> where it starts and stops
        LD      A, (HL)
        INC     L
        ADD     A, C
        LD      E, A
        LD      A, (DE)
        ADD     A, B
        EXX
        LD      H, HIGH Half_Masks
        LD      L, A
        LD      B, (HL)                 ; all pixels left of the first edge
        INC     L
        LD      C, (HL)
        INC     L
        LD      D, (HL)
        INC     L
        LD      E, (HL)
        EXX
        MACRO   SHADOW_EDGE             ; flip all pixels left of an edge
        LD      A, (HL)
        INC     L
        ADD     A, C
        LD      E, A
        LD      A, (DE)
        ADD     A, B
        EXX
        LD      L, A
        LD      A, (HL)
        XOR     B
        LD      B, A
        INC     L
        LD      A, (HL)
        XOR     C
        LD      C, A
        INC     L
        LD      A, (HL)
        XOR     D
        LD      D, A
        INC     L
        LD      A, (HL)
        XOR     E
        LD      E, A
        ENDM
        SHADOW_EDGE
        EXX
        INC     L
        LD      A, (HL)
        OR      A
        JR      Z, One_Span
        DEC     L
        SHADOW_EDGE                     ; the other leg
        EXX
        SHADOW_EDGE
        EXX
One_Span:
        EXX                             ; BCDE = the shadow

        ; leave out bytes without shadow, and those off the screen
        LD      A, (Shadow_Column)
        LD      L, A
        LD      H, 4
        LD      A, B
        OR      A
        JR      NZ, Starts_Here
        LD      B, C
        LD      C, D
        LD      D, E
        LD      E, A
        INC     L
Starts_Here:
        LD      A, E
        OR      A
        JR      NZ, Ends_Here
        DEC     H
        OR      D
        JR      NZ, Ends_Here
        DEC     H
        OR      C
        JR      NZ, Ends_Here
        DEC     H
        OR      B
        JR      NZ, Ends_Here
        DEC     H
Ends_Here:
        LD      A, L
        OR      A
        JP      P, Left_Fits
Cut_Left:
        LD      A, H
        OR      A
        JR      Z, Bytes_Known
        LD      B, C
        LD      C, D
        LD      D, E
        DEC     H
        INC     L
        JR      NZ, Cut_Left
Left_Fits:
        LD      A, 32
        SUB     L
        JR      NC, Room_Known
        XOR     A
Room_Known:
        CP      H
        JR      NC, Bytes_Known
        LD      H, A
Bytes_Known:
        LD      A, H
        OR      A
        JR      Z, Note_Shadow          ; nothing: 0 is noted
        PUSH    DE
        PUSH    BC
        LD      E, H
        LD      A, L
        ADD     A, (IX + 13)
        LD      C, A
        LD      B, (IX + 14)
        PUSH    BC
        LD      A, E
        ADD     A, LOW Shadow_Entries - 1
        LD      C, A
        LD      B, HIGH Shadow_Entries
        LD      A, (BC)
        LD      C, A
        PUSH    BC
        LD      A, L
        INC     L
        ADD     A, E
Note_Shadow:
        LD      DE, 0
        EX      DE, HL
        LD      (HL), E
        INC     HL
        LD      (HL), A
        INC     HL
        LD      (Note_Shadow + 1), HL

        LD      A, (IX + 2)             ; the next row
        ADD     A, Units - Multiples
        LD      DE, 32
        ADD     IX, DE
        LD      L, A
        LD      H, HIGH Units
        LD      E, (HL)
        INC     L
        LD      D, (HL)
        LD      HL, Shaded_Rows
        INC     (HL)
        LD      A, (HL)
        CP      FEET_ROWS
        JP      C, Cast_Feet
        JP      Z, Cast_Beyond
        CP      FLOOR_ROWS
        JR      NC, All_Cast
Cast_Height:
        LD      HL, 0
        ADD     HL, DE
        JP      Cast_Row
All_Cast:
        LD      (Shadow_List), SP
Shadow_Return:
        LD      SP, 0
        JP      Shadow_Cast

;----------------------------------------------------------------
; Draw_Child - list the cells of the wall that the child covers now or
; covered before; a part of Make_Picture
;
; Each byte is the wall, less the child, plus the edge of light. The edge
; is left out where there is glass. HL' -> numbers of the child's cells,
; DE' -> numbers of the wall's cells, BC' = screen address.
;----------------------------------------------------------------
Draw_Child:
        LD      HL, (Cells_At)
        LD      A, (Child_Column)
        LD      C, A
        LD      B, CHILD_COLUMNS
Child_Column_Loop:                      ; B = columns left, C = column
        LD      A, C
        CP      32
        JR      C, On_Screen
        LD      DE, CHILD_ROWS          ; off the screen
        ADD     HL, DE
        JP      Column_Done
On_Screen:
        LD      (Column_Left), BC
        PUSH    HL
        LD      HL, Glass_Columns
        LD      E, C
        LD      D, 0
        ADD     HL, DE
        LD      A, (HL)
        LD      (Over_Glass), A
        LD      L, C
        LD      H, D
        ADD     HL, HL
        ADD     HL, HL
        ADD     HL, DE                  ; 5 cells in a column
        LD      DE, Wall_Index
        ADD     HL, DE
        EX      DE, HL
        POP     HL
        LD      A, C
        ADD     A, LOW CHILD_SCREEN
        LD      C, A
        LD      B, HIGH CHILD_SCREEN
        EXX
        LD      IXL, CHILD_ROWS
Child_Cell:
        EXX
        LD      A, (HL)
        INC     HL
        CP      0xFF                    ; not here, and not here before
        JR      NZ, Cell_Needed
        INC     DE
        JP      Cell_Listed
Cell_Needed:
        EX      AF, AF'
        LD      A, (DE)
        INC     DE
        EXX
        LD      L, A
        LD      H, 0
        ADD     HL, HL
        ADD     HL, HL
        ADD     HL, HL
        LD      BC, Wall_Cells + 7      ; its last line
        ADD     HL, BC
        EX      DE, HL
        EX      AF, AF'
        LD      L, A
        LD      H, 0
        ADD     HL, HL
        ADD     HL, HL
        ADD     HL, HL
        ADD     HL, HL
        LD      BC, Child_Cells + 15
        ADD     HL, BC
        LD      A, (Over_Glass)
        OR      A
        JR      NZ, Glass_Cell
        MACRO   CHILD_LINE register
        LD      A, (DE)
        AND     (HL)                    ; less the child
        DEC     L
        OR      (HL)                    ; plus the edge
        DEC     L
        DEC     E
        LD      register, A
        ENDM
        DUP     4
        CHILD_LINE B
        CHILD_LINE C
        PUSH    BC
        EDUP
        JR      Cell_Made
Glass_Cell:
        DUP     4
        LD      A, (DE)
        AND     (HL)
        DEC     E
        DEC     L
        DEC     L
        LD      B, A
        LD      A, (DE)
        AND     (HL)
        DEC     E
        DEC     L
        DEC     L
        LD      C, A
        PUSH    BC
        EDUP
Cell_Made:
        EXX
        PUSH    BC
        EXX
        LD      BC, Blit_Down
        PUSH    BC
        EXX
Cell_Listed:
        LD      A, C                    ; the next row of cells
        ADD     A, 32
        LD      C, A
        JR      NC, Same_Third
        LD      A, B
        ADD     A, 8
        LD      B, A
Same_Third:
        EXX
        XOR     A
        LD      (Over_Glass), A         ; glass only in the first row
        DEC     IXL
        JP      NZ, Child_Cell
        EXX
        LD      BC, (Column_Left)
Column_Done:
        INC     C
        DEC     B
        JP      NZ, Child_Column_Loop
        JP      Child_Drawn

;----------------------------------------------------------------
; Prepare_Cells - colours of one row of 8x8 cells
; In: IX = its record. Sets Cell_Band and Limits.
;
; Record: 0 height of the middle line, 2 its slope, 3 floor rows,
; 4 screen address, 6 attribute address, 8 the middles of the four gaps,
; 16 the band on the screen (0xFF = dark), 17 the four limits in use.
;
; Limits holds the columns where each window's colour starts and ends.
; They lie in the dark gaps between the lights.
;----------------------------------------------------------------
Prepare_Cells:
        LD      A, (Lit)
        LD      B, A
        LD      A, (Cell_Number)
        CP      B
        JR      C, Lit_Cells
        LD      A, 0xFF
        LD      (Cell_Band), A
        LD      (IX + 16), A
        LD      L, (IX + 17)            ; black out what is there, up to
        LD      H, (IX + 18)            ; the limits it was drawn with
        LD      (Limits + 1), HL
        LD      L, (IX + 19)
        LD      H, (IX + 20)
        LD      (Limits + 3), HL
        RET
Lit_Cells:
        LD      A, (IX + 2)
        CALL    Height
        RLCA
        RLCA
        RLCA
        AND     3
        LD      (Cell_Band), A          ; the band at the middle line
        LD      C, A
        ADD     A, A
        ADD     A, A
        ADD     A, C
        LD      HL, Light_Colours
        LD      C, A
        LD      B, 0
        ADD     HL, BC
        LD      (Colours), HL           ; five colours, one per window

        LD      DE, (Middle_Slide + 1)
        LD      L, (IX + 8)
        LD      H, (IX + 9)
        CALL    Find_Limit
        LD      (Limits + 1), A
        LD      L, (IX + 10)
        LD      H, (IX + 11)
        CALL    Find_Limit
        LD      (Limits + 2), A
        LD      L, (IX + 12)
        LD      H, (IX + 13)
        CALL    Find_Limit
        LD      (Limits + 3), A
        LD      L, (IX + 14)
        LD      H, (IX + 15)
        CALL    Find_Limit
        LD      (Limits + 4), A

        LD      A, (Cell_Band)
        CP      (IX + 16)
        JR      Z, Same_Band

        ; a new band of glass: colour the whole row of cells afresh.
        ; Every strip in it changes too, so no old light is left.
        LD      B, (IX + 16)
        LD      (IX + 16), A
        INC     B
        CALL    NZ, Same_Band           ; first settle the limits
        LD      HL, (Limits + 1)
        LD      (IX + 17), L
        LD      (IX + 18), H
        LD      HL, (Limits + 3)
        LD      (IX + 19), L
        LD      (IX + 20), H
        LD      HL, Limits
        LD      DE, (Colours)
        LD      B, 5
Colour_Window:
        LD      C, (HL)
        INC     HL
        LD      A, (HL)
        SUB     C                       ; cells of this window
        JR      Z, No_Cells
        LD      (IY + 0), LOW Blit_Fill
        LD      (IY + 1), HIGH Blit_Fill
        LD      (IY + 5), A
        LD      A, (IX + 6)
        ADD     A, C
        LD      (IY + 2), A
        LD      A, (IX + 7)
        LD      (IY + 3), A
        LD      A, (DE)
        LD      (IY + 4), A
        PUSH    BC
        LD      BC, 6
        ADD     IY, BC
        POP     BC
No_Cells:
        INC     DE
        DJNZ    Colour_Window
        RET

        ; the same band: only move the limits that have changed
Same_Band:
        LD      HL, Limits + 1
        LD      DE, (Colours)
        PUSH    IX
        POP     BC
        LD      A, C
        ADD     A, 17
        LD      C, A
        ADC     A, B
        SUB     C
        LD      B, A                    ; BC = the limits on the screen
        XOR     A                       ; window on the left of this limit
Check_Limit:
        LD      (Window), A
        LD      A, (BC)
        CP      (HL)
        CALL    NZ, Move_Limit
        INC     BC
        INC     HL
        INC     DE
        LD      A, (Window)
        INC     A
        CP      4
        JR      C, Check_Limit
        RET

; One column of cells changes hands: give it the colour of its new owner.
; If any light may lie in it, black it out and have both windows drawn
; there again.
; In: A = old limit, HL = new one, BC = where to note it, DE = colour of
; the window on the left. Keeps all but A.
Move_Limit:
        PUSH    BC
        PUSH    DE
        PUSH    HL
        LD      L, (HL)                 ; the new limit
        CP      L
        LD      H, A
        LD      A, L
        LD      (BC), A
        JR      NC, To_The_Right
        LD      L, H                    ; the left window gains a column
        JR      New_Owner
To_The_Right:
        INC     DE                      ; the right window gains it
New_Owner:
        LD      A, (IX + 6)
        ADD     A, L
        LD      (IY + 2), A             ; attribute address and colour
        LD      A, (IX + 7)
        LD      (IY + 3), A
        LD      A, (DE)
        LD      (IY + 4), A
        LD      C, L                    ; the column
        CALL    Is_Column_Dark
        JR      C, Not_Dark
        LD      (IY + 0), LOW Blit_Colour
        LD      (IY + 1), HIGH Blit_Colour
        LD      DE, 6
        ADD     IY, DE
        JR      Limit_Moved
Not_Dark:
        LD      (IY + 0), LOW Blit_Cell
        LD      (IY + 1), HIGH Blit_Cell
        LD      A, (IX + 4)
        ADD     A, C
        LD      (IY + 6), A
        LD      A, (IX + 5)
        LD      (IY + 7), A
        LD      DE, 8
        ADD     IY, DE
        CALL    Window_Record           ; forget where both windows were
        INC     L
        INC     L
        LD      DE, 32 - 3
        LD      B, (IX + 3)
Forget_Row:
        LD      (HL), 1
        INC     L
        INC     L
        INC     L
        LD      (HL), 1
        ADD     HL, DE
        DJNZ    Forget_Row
Limit_Moved:
        POP     HL
        POP     DE
        POP     BC
        RET

; Window_Record - HL -> place of window number (Window) in the first row
; of these cells. Uses A and DE.
Window_Record:
        LD      A, (Window)
        LD      E, A
        ADD     A, A
        ADD     A, E
        ADD     A, 16
        LD      E, A
        LD      D, 0
        LD      HL, (Row_At)
        ADD     HL, DE
        RET

; Is_Column_Dark - is column C clear of light from the windows on both
; sides, in all the floor rows of these cells? The edges of the light are
; straight, so the first and last rows tell. Carry set = perhaps not.
; Keeps C and IX.
Is_Column_Dark:
        LD      A, C
        ADD     A, A
        LD      (Column_Twice), A
        PUSH    BC
        CALL    Window_Record
        LD      DE, (Slide + 1)
        CALL    Is_Row_Dark
        JR      C, Dark_Known
        LD      HL, (Slide)             ; slide on to the last row
        LD      DE, (Slant)
        LD      A, (Slant + 2)
        LD      C, A
        LD      A, (Slide + 2)
        LD      B, (IX + 3)
        DEC     B
Slide_On:
        ADD     HL, DE
        ADC     A, C
        DJNZ    Slide_On
        LD      L, H
        LD      H, A
        PUSH    HL
        CALL    Window_Record
        LD      A, (IX + 3)
        DEC     A
        RRCA
        RRCA
        RRCA                            ; 32 bytes for each row
        LD      E, A
        ADD     HL, DE                  ; D is 0
        POP     DE
        CALL    Is_Row_Dark
Dark_Known:
        POP     BC
        RET

; In: HL -> place of the left window, DE = slide. Carry set = light may be
; near. The high byte of a place counts in units of 4 pixels.
Is_Row_Dark:
        PUSH    DE
        LD      C, (HL)
        INC     L
        LD      B, (HL)
        INC     L
        INC     L
        PUSH    HL
        LD      A, L
        OR      31
        LD      L, A
        LD      A, (HL)                 ; width of the light, rounded up
        EX      DE, HL
        ADD     HL, BC
        ADD     A, H
        LD      C, A                    ; right edge of the left window
        POP     HL
        POP     DE
        LD      A, (Column_Twice)
        SUB     C
        JP      M, Light_Near
        LD      C, (HL)
        INC     L
        LD      B, (HL)
        EX      DE, HL
        ADD     HL, BC                  ; left edge of the right window
        LD      A, (Column_Twice)
        ADD     A, 2                    ; the far side of the column
        SUB     H                       ; and some room to spare
        JP      P, Light_Near
        OR      A
        RET
Light_Near:
        SCF
        RET

; Find_Limit - HL = middle of a gap (10.6), DE = slide. A = column, 0-32
Find_Limit:
        ADD     HL, DE
        LD      A, H
        SRA     A
        JP      M, Limit_Left
        CP      33
        RET     C
        LD      A, 32
        RET
Limit_Left:
        XOR     A
        RET

;----------------------------------------------------------------
; Height - which half row of the window lights a line of the floor
; In: IX = record whose first word is the height when 20 / reach is
; G_BASE, A = how much it grows with 20 / reach
; Out: A = half row, 0 to 127
;----------------------------------------------------------------
Height:
        LD      DE, (Length)
        LD      HL, 0
        DUP     8                       ; HL = A * DE / 256
        RRA
        JR      NC, $ + 3
        ADD     HL, DE
        SRL     H
        RR      L
        EDUP
        LD      E, (IX + 0)
        LD      D, (IX + 1)
        ADD     HL, DE
        LD      A, H
        SUB     48                      ; no glass is lower than that
        JR      NC, Above_Sill
        XOR     A
        RET
Above_Sill:
        CP      128
        RET     C
        LD      A, 127
        RET

;----------------------------------------------------------------
; Clip_Strip - keep a strip within the columns of its window
; In: D = its column, E = where its bytes are, C = first column it may use,
; B = the column after the last, IX = row record
; Out: carry set, C = column, E = its bytes, B = routine to copy them.
; Carry clear = nothing to copy. Keeps HL.
;----------------------------------------------------------------
Clip_Strip:
        LD      A, D
        ADD     A, (IX + 4)             ; the column after the strip
        SUB     B
        JP      M, Fits_Right
        XOR     A
Fits_Right:
        ADD     A, B
        LD      B, A                    ; B = column to stop at
        LD      A, D
        SUB     C
        JP      P, Fits_Left
        NEG                             ; leave out bytes on the left
        ADD     A, E
        LD      E, A
        JR      Left_Known
Fits_Left:
        LD      C, D
Left_Known:
        LD      A, B
        SUB     C                       ; bytes to copy
        JR      Z, No_Bytes
        JP      M, No_Bytes
        PUSH    HL
        ADD     A, LOW Blit_Entries
        LD      L, A
        LD      H, HIGH Blit_Entries
        LD      B, (HL)
        POP     HL
        SCF
        RET
No_Bytes:
        OR      A
        RET

;----------------------------------------------------------------
; Build_Strips - one window's light on one floor row, at all 8 pixel
; positions
; In: A = half row of the window (not 0), IX = row record
;
; Each row has two sets of strips. The list still waiting to be drawn may
; need the old ones, so the new ones go into the other set.
;
; The glass is stored as the places where light starts and stops, from
; the middle of the window outwards. Edge_Pixels scales them to this row.
; Each edge flips all pixels nearer the middle than itself. That gives
; half a strip, in B, C, D, E and IXL. The other half is its mirror image.
;----------------------------------------------------------------
Build_Strips:
        LD      L, A
        LD      H, 0
        ADD     HL, HL
        LD      DE, Glass_Starts
        ADD     HL, DE
        LD      E, (HL)
        INC     HL
        LD      D, (HL)
        EX      DE, HL                  ; the edges of this half row
        LD      B, (HL)                 ; how many
        INC     HL
        LD      A, (IX + 12)            ; the other set
        XOR     0x80
        LD      (IX + 12), A
        LD      A, (IX + 6)             ; two rows share each page of
        RRCA                            ; Edge_Pixels
        AND     0x80
        LD      C, A
        LD      D, (IX + 11)
        LD      A, B
        EXX
        PUSH    IX
        LD      BC, 0
        LD      D, B
        LD      E, B
        LD      IXL, B
        OR      A
        JR      Z, All_Lead
        EXX
Next_Edge:
        LD      A, (HL)
        INC     HL
        ADD     A, C
        LD      E, A
        LD      A, (DE)                 ; 5 * its distance in pixels
        EXX
        LD      L, A
        LD      H, HIGH Half_Masks
        LD      A, (HL)
        XOR     B
        LD      B, A
        INC     L
        LD      A, (HL)
        XOR     C
        LD      C, A
        INC     L
        LD      A, (HL)
        XOR     D
        LD      D, A
        INC     L
        LD      A, (HL)
        XOR     E
        LD      E, A
        INC     L
        LD      A, (HL)
        XOR     IXL
        LD      IXL, A
        EXX
        DJNZ    Next_Edge
        EXX
All_Lead:
        LD      A, IXL
        POP     IX
        EX      AF, AF'
        LD      A, (IX + 12)
        ADD     A, (IX + 9)
        LD      L, A                    ; the byte right of the middle
        LD      H, (IX + 6)
        EX      AF, AF'
        PUSH    HL
        LD      (HL), B
        INC     L
        LD      (HL), C
        INC     L
        LD      (HL), D
        INC     L
        LD      (HL), E
        INC     L
        LD      (HL), A
        POP     HL
        EXX
        LD      H, HIGH Reversed
        EXX
        MACRO   MIRROR
        EXX
        LD      L, A
        LD      A, (HL)
        EXX
        DEC     L
        LD      (HL), A
        ENDM
        EX      AF, AF'
        LD      A, B
        MIRROR
        LD      A, C
        MIRROR
        LD      A, D
        MIRROR
        LD      A, E
        MIRROR
        EX      AF, AF'
        MIRROR

        ; the other seven positions, each shifted from its neighbour
        LD      A, (IX + 3)
        RLCA
        RLCA
        RLCA
        RLCA
        ADD     A, (IX + 12)
        LD      L, A
        PUSH    HL                      ; the aligned strip
        LD      D, H
        ADD     A, 16
        LD      E, A
        LD      A, (IX + 5)
        LD      (Shift_Call_Right + 1), A
        LD      C, (IX + 4)
        LD      A, 7
        SUB     (IX + 3)
        JR      Z, Right_Done
        LD      B, A
Next_Right:
        OR      A                       ; no carry
Shift_Call_Right:
        CALL    Shift_Right
        LD      A, E
        SUB     C
        LD      L, A
        ADD     A, 16
        LD      E, A
        DJNZ    Next_Right
Right_Done:
        POP     HL
        LD      B, (IX + 3)
        INC     B
        DEC     B
        RET     Z
        LD      A, (IX + 7)
        LD      (Shift_Call_Left + 1), A
        LD      A, L
        ADD     A, C
        DEC     A
        LD      L, A                    ; its last byte
        SUB     16
        LD      E, A
Next_Left:
        OR      A
Shift_Call_Left:
        CALL    Shift_Left
        LD      A, E
        ADD     A, C
        LD      L, A
        SUB     16
        LD      E, A
        DJNZ    Next_Left
        RET

        ALIGN   128                     ; only the low byte of a CALL varies
Shift_Right:                            ; 5 bytes of code for each byte
        DUP     10
        LD      A, (HL)
        RRA
        LD      (DE), A
        INC     L
        INC     E
        EDUP
        RET
Shift_Left:
        DUP     10
        LD      A, (HL)
        RLA
        LD      (DE), A
        DEC     L
        DEC     E
        EDUP
        RET
        ASSERT  HIGH $ == HIGH Shift_Right

;----------------------------------------------------------------
; Multiply - HL = DE * BC / 65536, DE = the low word. Uses A.
;----------------------------------------------------------------
Multiply:
        LD      HL, 0
        LD      A, 16
        SRL     D
        RR      E
Multiply_Bit:
        JR      NC, No_Add
        ADD     HL, BC
No_Add:
        RR      H
        RR      L
        RR      D
        RR      E
        DEC     A
        JR      NZ, Multiply_Bit
        RET

;----------------------------------------------------------------
; Divide - HL = LENGTH_TOP * 65536 / BC. BC must be more than LENGTH_TOP.
;----------------------------------------------------------------
Divide:
        LD      HL, LENGTH_TOP
        LD      A, 16
Divide_Bit:
        ADD     HL, HL
        JR      C, Goes_Once
        OR      A
        SBC     HL, BC
        JR      NC, Went
        ADD     HL, BC
        OR      A                       ; a 0 bit
        JR      Next_Bit
Goes_Once:
        OR      A
        SBC     HL, BC
Went:
        SCF                             ; a 1 bit
Next_Bit:
        RL      E
        RL      D
        DEC     A
        JR      NZ, Divide_Bit
        EX      DE, HL
        RET

        INCLUDE "interrupt.asm"

;----------------------------------------------------------------
; Variables
;----------------------------------------------------------------
Sun_X:          DEFW FIRST_X            ; 8.8
Number:         DEFW 0                  ; pictures into this crossing
Pending:        DEFB 0                  ; pictures made but not yet shown
Make_Second:    DEFB 1                  ; which pair of lists was made last
Show_Second:    DEFB 1                  ; and which was shown last
Countdown:      DEFB 4                  ; frames until the next picture;
                                        ; more at first, to get ahead
Late:           DEFB 0                  ; pictures that were not ready
Sun_Middle:     DEFB 0
Rows_Left:      DEFB 0
Cell_At:        DEFW 0
Lit:            DEFB 0                  ; rows of cells with light
Twice:          DEFW 0
Square:         DEFW 0
Length:         DEFW 0
Slant:          DEFW 0
                DEFB 0                  ; its sign, for 24 bits
                DEFB 0                  ; read together with it, not used
Slide:          DEFS 3                  ; of this floor row, 24 bits
Slide_Step:     DEFS 3                  ; of 8 rows
Middle_Slide:   DEFS 3                  ; of the middle of these cells
Row_At:         DEFW 0
Cell_Number:    DEFB 0
Cell_Band:      DEFB 0
Colours:        DEFW 0
Window:         DEFB 0
Limits:         DEFB 0, 0, 0, 0, 0, 32
Column_Twice:   DEFB 0
Sun_Left:       DEFB 0
Builds_Left:    DEFB 0                  ; rows that may still change shape
Product:        DEFS 3                  ; 16.8
Child_Here:     DEFB 0                  ; see Place_Child
Child_Column:   DEFB 0                  ; of the cells drawn, may be < 0
Cells_At:       DEFW 0                  ; numbers of this pose's cells
Pose_At:        DEFW 0                  ; its shape, for the shadow
Feet_X:         DEFW 0                  ; 9.7, left end of the child
Shadow_X:       DEFW 0                  ; and of the shadow on this row
Shadow_Step:    DEFW 0                  ; from one row to the next
Shadow_List:    DEFW 0                  ; the one made last
Shadow_Second:  DEFB 1                  ; which of the two that is
Shaded_Rows:    DEFB 0                  ; floor rows in it
Cell_Rows_Left: DEFB 0
Shadow_Column:  DEFB 0
Column_Left:    DEFW 0                  ; column, and how many are left
Over_Glass:     DEFB 0

;----------------------------------------------------------------
; The routines the list is made of. Each starts with its data at SP.
;----------------------------------------------------------------
        ALIGN   256
Multiples:      DEFS 15                 ; 0 to 4 times Length, 24 bits each
Units:          DEFS 15                 ; the same for the shadow, 16 bits
Blit_Entries:                           ; low bytes, by number of bytes
        DEFB    0, LOW Blit_1, LOW Blit_2, LOW Blit_3, LOW Blit_4
        DEFB    LOW Blit_5, LOW Blit_6, LOW Blit_7, LOW Blit_8
        DEFB    LOW Blit_9, LOW Blit_10
        MACRO   BLIT count              ; copy part of a strip
        POP     DE
        POP     HL
        DUP     count
        LDI
        EDUP
        RET
        ENDM
Blit_1:
        BLIT    1
Blit_2:
        BLIT    2
Blit_3:
        BLIT    3
Blit_4:
        BLIT    4
Blit_5:
        BLIT    5
Blit_6:
        BLIT    6
Blit_7:
        BLIT    7
Blit_8:
        BLIT    8
Blit_9:
        BLIT    9
Blit_10:
        BLIT    10
Blit_Sun:                               ; four bytes of sky
        POP     HL
        POP     DE
        LD      (HL), E
        INC     L
        LD      (HL), D
        INC     L
        POP     DE
        LD      (HL), E
        INC     L
        LD      (HL), D
        RET
Blit_Fill:                              ; colour some cells in a row
        POP     HL
        POP     BC
Fill_Cell:
        LD      (HL), C
        INC     L
        DJNZ    Fill_Cell
        RET
Blit_Colour:                            ; colour one cell
        POP     HL
        POP     DE
        LD      (HL), E
        RET
Blit_Cell:                              ; black out a cell and colour it
        POP     BC
        POP     DE
        POP     HL
        XOR     A
        DUP     7
        LD      (HL), A
        INC     H
        EDUP
        LD      (HL), A
        LD      A, E
        LD      (BC), A
        RET
Blit_Join:                              ; go on with the second list
        POP     HL
        LD      SP, HL
        RET
Blit_End:
        LD      SP, 0                   ; what was interrupted, filled in
        JP      Shown
        ASSERT  HIGH $ == HIGH Multiples

        ALIGN   256
        INCLUDE "tables.asm"
        ASSERT  LOW Row_Data == 0

;----------------------------------------------------------------
; More routines for the lists: the child and the shadow
;----------------------------------------------------------------
Shadow_Entries: DEFB    LOW Shade_1, LOW Shade_2, LOW Shade_3, LOW Shade_4
        MACRO   SHADE register
        LD      A, (HL)
        OR      register
        XOR     register
        LD      (HL), A
        ENDM
        MACRO   SHADE_START
        POP     HL
        POP     BC
        POP     DE
        SHADE   B
        ENDM
Shade_1:                                ; black out the child's shadow
        SHADE_START
        RET
Shade_2:
        SHADE_START
        INC     L
        SHADE   C
        RET
Shade_3:
        SHADE_START
        INC     L
        SHADE   C
        INC     L
        SHADE   D
        RET
Shade_4:
        SHADE_START
        INC     L
        SHADE   C
        INC     L
        SHADE   D
        INC     L
        SHADE   E
        RET
        ASSERT  HIGH $ == HIGH Shadow_Entries
Blit_Down:                              ; one cell, eight lines
        POP     HL
        DUP     4
        POP     DE
        LD      (HL), E
        INC     H
        LD      (HL), D
        INC     H
        EDUP
        RET

Program_End:

;----------------------------------------------------------------
; Work space, not on the tape
;----------------------------------------------------------------
        ALIGN   512
Work_Start:
Strips:         DEFS FLOOR_ROWS * 256   ; two sets per row, each with 8
                                        ; positions of 16 bytes
Blank:          DEFS 256                ; a strip with no light
Cells_1:        DEFS 376                ; the lists, see the top
Cells_2:        DEFS 376
List_Room       EQU 854                 ; test_church.py checks that the
Strips_1:       DEFS List_Room          ; lists and the calls below them
Strips_1_End:                           ; never need more
Strips_2:       DEFS List_Room
Strips_2_End:
                DEFS 12                 ; for an interrupt
Shades_1:       DEFS FLOOR_ROWS * 8 + 2 ; the two lists for the shadow
Shades_1_End:   DEFS 12
Shades_2:       DEFS FLOOR_ROWS * 8 + 2
Shades_2_End:
Shadow_Notes:   DEFS FLOOR_ROWS * 2     ; columns of the shadow on screen
Work_End:
        ASSERT  Work_End < Stack - 64
        ASSERT  LOW Strips == 0 && LOW Blank == 0

        SAVEBIN "builds/ruined-church.bin", Program, Program_End - Program
