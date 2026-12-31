;----------------------------------------------------------------
; Interrupt - count television frames and show the pictures
;
; It can arrive while the next picture is being worked out, so it keeps
; every register it uses. SP may then be the end of a list that is being
; written. That is safe: only the free space below it is used here.
; Interrupts stay off while SP reads a list. A list takes far less than a
; frame, so no interrupt is lost.
;----------------------------------------------------------------
Install_Interrupt:
        LD      HL, Int_Table           ; 257 bytes of 0xFD
        LD      DE, Int_Table + 1
        LD      BC, 256
        LD      (HL), HIGH Int_Jump
        LDIR
        LD      A, 0xC3                 ; JP Interrupt
        LD      (Int_Jump), A
        LD      HL, Interrupt
        LD      (Int_Jump + 1), HL
        LD      A, HIGH Int_Table
        LD      I, A
        IM      2
        RET

Interrupt:
        PUSH    AF
        PUSH    HL
        LD      HL, (Frames)
        INC     HL
        LD      (Frames), HL
        LD      HL, Countdown
        DEC     (HL)
        JR      NZ, Not_Yet
        INC     (HL)
        LD      A, (Pending)
        OR      A
        JR      Z, Not_Ready
        LD      (HL), FRAMES_PER_PICTURE
        PUSH    BC
        PUSH    DE
Show_Start:
        LD      HL, Show_Second
        LD      A, (HL)
        XOR     1
        LD      (HL), A
        LD      (Blit_End + 1), SP
        LD      SP, Cells_1
        JR      Z, Show_List
        LD      SP, Cells_2
Show_List:
        RET                             ; to the first routine in the list
Shown:                                  ; and the last one comes here
        LD      HL, Pending
        DEC     (HL)
Show_Done:
        POP     DE
        POP     BC
Not_Yet:
        POP     HL
        POP     AF
        EI
        RET
Not_Ready:
        LD      HL, Late                ; the last picture stays a frame longer
        INC     (HL)
        JR      Not_Yet

Frames:         DEFW 0                  ; frames the TV has shown

Stack           EQU 0xFDF0
Int_Jump        EQU 0xFDFD
Int_Table       EQU 0xFE00
