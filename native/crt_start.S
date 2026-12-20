@ QNX 6.5 (ARM) program entry for the tools built without the QNX SDK (ambient-bdc-qnx), the same steps as crt1's _start in the
@ shipped ID6 Apps collector: r0 = the loader's exit function; [sp] argc, then argv, envp, auxv. _init_libc(argc, argv, envp, auxv,
@ exitfn), then main(argc, argv, envp), then exit. (No C++ constructors here, so no _init / atexit(_fini).)
	.syntax unified
	.arm
	.text
	.globl _start
	.type _start, %function
_start:
	mov	r4, r0
	ldr	r0, [sp]
	add	r1, sp, #4
	add	r2, r1, r0, lsl #2
	add	r2, r2, #4
	mov	r3, r2
1:	ldr	r12, [r3], #4
	teq	r12, #0
	bne	1b
	str	r4, [sp, #-4]!
	mov	r4, r0
	mov	r5, r1
	mov	r6, r2
	bl	_init_libc
	add	sp, sp, #4
	mov	r0, r4
	mov	r1, r5
	mov	r2, r6
	bl	main
	bl	exit
	b	.
