"""Variant 6 ISA: 56-bit words, 128 GPRs, sparse word-addressed memory."""
WORD_BITS = 56
WORD_BYTES = 7
MASK = (1 << WORD_BITS) - 1
SIGN_BIT = 1 << (WORD_BITS - 1)
NUM_REGS = 128
MEM_SIZE_BYTES = 33_554_432
MEM_SIZE = MEM_SIZE_BYTES // WORD_BYTES  # 4,793,490 complete words; 2 bytes unused

# Six-bit opcode leaves room for the 19 instructions plus SETIR pseudo-hardware command.
OPCODES = {
    "add": 0, "nand": 1, "lw": 2, "sw": 3, "beq": 4,
    "jalr": 5, "halt": 6, "noop": 7,
    "inc": 8, "xadd": 9, "sub": 10, "xor": 11,
    "sal": 12, "rol": 13, "jma": 14, "jmle": 15,
    "adc": 16, "sbb": 17, "clc": 18, "setir": 19,
}
NAMES = {v: k for k, v in OPCODES.items()}
OP_BITS = 6
REG_BITS = 7
# R format: op[6], a[7], b[7], d[7], indexed[1], unused[28]
# I format: op[6], a[7], b[7], offset[23], unused[13]
# O format: op[6], immediate/address[50]
R_SHIFT = (50, 43, 36, 29, 28)
I_SHIFT = (50, 43, 36, 13)
I_MASK = (1 << 23) - 1


def u56(x: int) -> int:
    return int(x) & MASK


def signed(x: int) -> int:
    x &= MASK
    return x - (1 << WORD_BITS) if x & SIGN_BIT else x


def encode_r(op: int, a: int = 0, b: int = 0, d: int = 0, indexed: bool = False) -> int:
    for name, value in (("regA", a), ("regB", b), ("destReg", d)):
        if not 0 <= value < NUM_REGS:
            raise ValueError(f"{name} must be in range 0..127, got {value}")
    return ((op & 0x3F) << 50) | (a << 43) | (b << 36) | (d << 29) | (int(indexed) << 28)


def encode_i(op: int, a: int = 0, b: int = 0, offset: int = 0) -> int:
    if not (-(1 << 22) <= offset < (1 << 22)):
        raise ValueError(f"offset {offset} does not fit signed 23 bits")
    if not 0 <= a < NUM_REGS or not 0 <= b < NUM_REGS:
        raise ValueError("register must be in range 0..127")
    return ((op & 0x3F) << 50) | (a << 43) | (b << 36) | (offset & I_MASK)


def encode_o(op: int, value: int = 0) -> int:
    if not 0 <= value < (1 << 50):
        raise ValueError("O-type immediate must fit 50 bits")
    return ((op & 0x3F) << 50) | value


def decode(word: int) -> dict:
    word &= MASK
    op = (word >> 50) & 0x3F
    name = NAMES.get(op, "<invalid>")
    return {
        "op": op, "name": name,
        "a": (word >> 43) & 0x7F,
        "b": (word >> 36) & 0x7F,
        "d": (word >> 29) & 0x7F,
        "indexed": bool((word >> 28) & 1),
        "offset": sign_extend(word & I_MASK, 23),
        "immediate": word & ((1 << 50) - 1),
    }


def sign_extend(value: int, bits: int) -> int:
    value &= (1 << bits) - 1
    return value - (1 << bits) if value & (1 << (bits - 1)) else value
