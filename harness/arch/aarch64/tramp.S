// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* aarch64 entry trampoline.
 *
 * hx_arch_enter(code, blk)
 *   Saves the registers the C caller expects to survive a call (X19..X28,
 *   the frame pointer X29 and the return address X30) in an ordinary stack
 *   frame, records the stack pointer in blk->host_sp and calls the
 *   generated code with X1 = blk.  The generated code may change EVERY
 *   general register and SP; before returning it reloads SP from
 *   blk->host_sp and returns through the address it saved in blk->host_lr,
 *   and this function then restores the rest from the frame.
 *   The low halves of V8..V15 are also callee-saved, but the generated
 *   code never touches FP/SIMD state.
 */
	.text
	.balign 16
	.globl hx_arch_enter
	.type hx_arch_enter, %function
hx_arch_enter:
	stp x29, x30, [sp, #-96]!
	mov x29, sp
	stp x19, x20, [sp, #16]
	stp x21, x22, [sp, #32]
	stp x23, x24, [sp, #48]
	stp x25, x26, [sp, #64]
	stp x27, x28, [sp, #80]
	mov x2, sp
	str x2, [x1, #0]		/* blk->host_sp */
	blr x0
	/* Only SP is trustworthy here. */
	ldp x19, x20, [sp, #16]
	ldp x21, x22, [sp, #32]
	ldp x23, x24, [sp, #48]
	ldp x25, x26, [sp, #64]
	ldp x27, x28, [sp, #80]
	ldp x29, x30, [sp], #96
	ret
	.size hx_arch_enter, . - hx_arch_enter

	.section .note.GNU-stack, "", %progbits
