# Builds the C self-test for c1-rv32i with GCC (RV32I, no C library).
RVCC ?= riscv64-unknown-elf-gcc
OBJCOPY ?= riscv64-unknown-elf-objcopy
selftest.hex: selftest.c crt0.S link.ld
	$(RVCC) -march=rv32i -mabi=ilp32 -Os -nostdlib -ffreestanding -fno-builtin -T link.ld crt0.S selftest.c -o selftest.elf
	$(OBJCOPY) -O binary selftest.elf selftest.bin
	python3 -c "import struct;b=open('selftest.bin','rb').read();b+=b'\0'*(-len(b)%4);open('selftest.hex','w').write(''.join('%08x\n'%w for w in struct.unpack('<%dI'%(len(b)//4),b)))"
clean:
	rm -f selftest.elf selftest.bin selftest.hex
