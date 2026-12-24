    .section .text.start
    .globl _start
_start:
    li sp, 0x3ff0
    call main
    li t0, 0x1000
    sw a0, 0(t0)
    ecall
