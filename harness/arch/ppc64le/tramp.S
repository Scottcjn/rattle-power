// Copyright 2026 Elyan Labs
// SPDX-License-Identifier: GPL-3.0-or-later
/* ppc64le (ELFv2) entry trampoline and signal entry stub.
 *
 * hx_arch_enter(code, blk)
 *   Saves everything the C caller needs (non-volatile GPRs, r2, r13, LR, CR)
 *   in an ordinary stack frame, records the stack pointer in blk->host_sp
 *   and calls the generated code with r4 = blk.  The generated code may
 *   change EVERY general register; before returning it reloads r1 from
 *   blk->host_sp and returns through the saved link value, and this
 *   function then restores the rest from the frame.
 *
 * hx_arch_sig_stub(signo, info, ucontext)
 *   Entered by the kernel on the alternate signal stack when the test
 *   faults.  At that point r2 (TOC) and r13 (thread pointer) hold test
 *   values, so they are rebuilt before any C code runs: r2 from the stub's
 *   own address, r13 from a copy taken before the test.
 */
	.abiversion 2
	.machine power9

	.set FRAME, 192

	.section .bss
	.balign 8
	.globl hx_saved_tp
	.hidden hx_saved_tp
	.type hx_saved_tp, @object
	.size hx_saved_tp, 8
hx_saved_tp:
	.space 8

	.text
	.balign 16
	.globl hx_arch_enter
	.type hx_arch_enter, @function
hx_arch_enter:
0:	addis 2, 12, (.TOC. - 0b)@ha
	addi 2, 2, (.TOC. - 0b)@l
	.localentry hx_arch_enter, . - hx_arch_enter
	mflr 0
	std 0, 16(1)
	mfcr 0
	stw 0, 8(1)
	stdu 1, -FRAME(1)
	std 2, 24(1)
	std 13, 32(1)
	std 14, 40(1)
	std 15, 48(1)
	std 16, 56(1)
	std 17, 64(1)
	std 18, 72(1)
	std 19, 80(1)
	std 20, 88(1)
	std 21, 96(1)
	std 22, 104(1)
	std 23, 112(1)
	std 24, 120(1)
	std 25, 128(1)
	std 26, 136(1)
	std 27, 144(1)
	std 28, 152(1)
	std 29, 160(1)
	std 30, 168(1)
	std 31, 176(1)
	std 1, 0(4)		/* blk->host_sp */
	mtctr 3
	bctrl
	/* Only r1 is trustworthy here. */
	ld 2, 24(1)
	ld 13, 32(1)
	ld 14, 40(1)
	ld 15, 48(1)
	ld 16, 56(1)
	ld 17, 64(1)
	ld 18, 72(1)
	ld 19, 80(1)
	ld 20, 88(1)
	ld 21, 96(1)
	ld 22, 104(1)
	ld 23, 112(1)
	ld 24, 120(1)
	ld 25, 128(1)
	ld 26, 136(1)
	ld 27, 144(1)
	ld 28, 152(1)
	ld 29, 160(1)
	ld 30, 168(1)
	ld 31, 176(1)
	addi 1, 1, FRAME
	ld 0, 16(1)
	mtlr 0
	lwz 0, 8(1)
	mtcrf 0xff, 0
	blr
	.size hx_arch_enter, . - hx_arch_enter

	.balign 16
	.globl hx_arch_sig_stub
	.type hx_arch_sig_stub, @function
hx_arch_sig_stub:
	bl 1f
1:	mflr 12
	addis 2, 12, (.TOC. - 1b)@ha
	addi 2, 2, (.TOC. - 1b)@l
	addis 9, 2, hx_saved_tp@toc@ha
	ld 13, hx_saved_tp@toc@l(9)
	bl hx_sig_c
	nop
	trap			/* hx_sig_c does not return */
	.size hx_arch_sig_stub, . - hx_arch_sig_stub

	.section .note.GNU-stack, "", @progbits
