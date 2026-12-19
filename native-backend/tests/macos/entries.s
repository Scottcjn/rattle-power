// The code of `entries_code` in targets/m64/Runtime.antt. X0: how many entries; X3: the buffer.
.text
 sxtw x0, w0
 mov x1, x3
 mov x2, x3
1: ldr w4, [x1]
 add x4, x1, x4
 add x5, x1, #24
 ldrsw x6, [x5]
 add x5, x5, x6
 ldr w6, [x1, #32]
 ldur x7, [x1, #36]
 cmp w6, #7
 csel w6, w6, wzr, ls
 lsl w6, w6, #3
 movz x9, #0x0800
 movk x9, #0x0604, lsl #16
 movk x9, #0x0a02, lsl #32
 movk x9, #0x010c, lsl #48
 lsr x9, x9, x6
 str x7, [x2]
 str xzr, [x2, #8]
 strb w9, [x2, #18]
 add x10, x2, #19
2: ldrb w11, [x5], #1
 strb w11, [x10], #1
 cbnz w11, 2b
3: sub x12, x10, x2
 and x11, x12, #7
 cbz x11, 4f
 strb wzr, [x10], #1
 b 3b
4: strh w12, [x2, #16]
 mov x2, x10
 mov x1, x4
 sub x0, x0, #1
 cbnz x0, 1b
 sub x0, x2, x3
