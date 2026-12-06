"""Two-pass, error-collecting assembler for coursework variant 6."""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from .isa import OPCODES, encode_r, encode_i, encode_o, MASK, MEM_SIZE, WORD_BITS

LABEL_RE = re.compile(r'^[A-Za-z][A-Za-z0-9]{0,5}$')
REG3 = {"add", "nand", "xadd", "sub", "xor", "sal", "rol", "adc", "sbb"}
BRANCH = {"beq", "jma", "jmle"}
MEM = {"lw", "sw"}
NOARG = {"halt", "noop", "clc"}
INDEXED = {"xor", "sal", "rol"}

class AssemblyError(ValueError):
    def __init__(self, errors):
        self.errors = list(errors) if not isinstance(errors, str) else [errors]
        super().__init__('\n'.join(self.errors))

def _reg(token: str) -> int:
    t = token.strip().lower()
    if t.startswith('r'):
        t = t[1:]
    if not t.isdigit():
        raise ValueError(f"invalid register '{token}' (expected R0..R127)")
    value = int(t)
    if not 0 <= value < 128:
        raise ValueError(f"register '{token}' outside R0..R127")
    return value

def _number(token: str, symbols: dict[str, int]) -> int:
    if token in symbols:
        return symbols[token]
    try:
        return int(token, 0)
    except ValueError:
        raise ValueError(f"undefined label or invalid number '{token}'")

def _parse(source: str):
    """Parse rows without aborting; malformed rows are returned as diagnostics."""
    rows, errors = [], []
    for lineno, raw in enumerate(source.splitlines(), 1):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        # A label must be separated from its mnemonic by actual whitespace.
        parts = line.replace(',', ' ').split()
        label = None
        first = parts[0].lower()
        if first not in OPCODES and first != '.fill':
            # If the second token looks like an operand rather than a mnemonic,
            # the first token is an unknown opcode (e.g. `MAGIC 1 2 3`), not a label.
            second = parts[1].lower() if len(parts) > 1 else ''
            second_is_operand = (second.lstrip('+-').isdigit() or second.startswith('r') or second.startswith('['))
            if len(parts) > 1 and second_is_operand:
                rows.append((lineno, None, first, parts[1:]))
                continue
            # Reject comma-delimited pseudo-labels: the specification requires
            # at least one literal whitespace character after a label.
            raw_first = line.split()[0]
            if raw_first.endswith(','):
                errors.append(f"line {lineno}: whitespace is required after label")
            label = parts.pop(0)
            if not LABEL_RE.fullmatch(label):
                errors.append(f"line {lineno}: invalid label '{label}' (must match [A-Za-z][A-Za-z0-9]{{0,5}})")
            if not parts:
                errors.append(f"line {lineno}: label without instruction")
                continue
        rows.append((lineno, label, parts[0].lower(), parts[1:]))
    return rows, errors

def _valid_fill(value: int) -> int:
    if not (-(1 << (WORD_BITS - 1)) <= value <= MASK):
        raise ValueError(".fill value outside 56-bit signed/unsigned range")
    return value & MASK

def _encode_row(addr, op, args, symbols):
    if op not in OPCODES and op != '.fill':
        raise ValueError(f"unknown opcode '{op}'")
    if op == '.fill':
        if len(args) != 1: raise ValueError(".fill expects one value")
        return _valid_fill(_number(args[0], symbols))
    code = OPCODES[op]
    if op in {"add", "nand"}:
        if len(args) != 3: raise ValueError(f"{op} expects 3 registers")
        return encode_r(code, *map(_reg, args))
    if op in {"xadd", "sub", "xor", "sal", "rol", "adc", "sbb"}:
        if len(args) != 3: raise ValueError(f"{op} expects 3 operands")
        indexed = args[0].upper() == '[IR]'
        if '[' in args[0] or ']' in args[0]:
            if not indexed: raise ValueError(f"invalid indexed operand '{args[0]}'")
        if indexed and op not in INDEXED:
            raise ValueError(f"{op} does not support [IR]")
        a = 0 if indexed else _reg(args[0])
        return encode_r(code, a, _reg(args[1]), _reg(args[2]), indexed)
    if op == 'inc':
        if len(args) != 1: raise ValueError("inc expects one register")
        return encode_r(code, _reg(args[0]))
    if op in MEM | BRANCH:
        if len(args) != 3: raise ValueError(f"{op} expects regA regB offset/label")
        a, b = _reg(args[0]), _reg(args[1])
        token = args[2]
        value = _number(token, symbols)
        if op in BRANCH and token in symbols:
            value -= addr + 1
        return encode_i(code, a, b, value)
    if op == 'jalr':
        if len(args) != 2: raise ValueError("jalr expects regA regB")
        return encode_r(code, _reg(args[0]), _reg(args[1]))
    if op == 'setir':
        if len(args) != 1: raise ValueError("setir expects one address or register")
        token = args[0]
        if token.lower().startswith('r'):
            reg = _reg(token)
            return encode_o(code, (1 << 49) | reg)
        value = _number(token, symbols)
        if not 0 <= value < MEM_SIZE:
            raise ValueError(f"SETIR address {value} outside 0..{MEM_SIZE - 1}")
        return encode_o(code, value)
    if op in NOARG:
        if args: raise ValueError(f"{op} takes no operands")
        return encode_o(code)
    raise ValueError(f"unsupported instruction '{op}'")

def assemble_text(source: str) -> list[int]:
    rows, errors = _parse(source)
    symbols = {}
    # Pass one: assign every instruction/data row an address and collect label errors.
    for addr, (ln, label, _op, _args) in enumerate(rows):
        if label and LABEL_RE.fullmatch(label):
            if label in symbols:
                errors.append(f"line {ln}: duplicate label '{label}'")
            else:
                symbols[label] = addr
    if len(rows) > MEM_SIZE:
        errors.append(f"line {rows[-1][0] if rows else 1}: program exceeds memory capacity ({MEM_SIZE} words)")
    # Pass two: encode every row, continuing after errors.
    output = []
    for addr, (ln, _label, op, args) in enumerate(rows):
        try:
            output.append(_encode_row(addr, op, args, symbols))
        except (ValueError, IndexError) as exc:
            errors.append(f"line {ln}: {exc}")
            output.append(0)
    if errors:
        raise AssemblyError(errors)
    return output

def assemble_file(input_path: str, output_path: str) -> list[int]:
    words = assemble_text(Path(input_path).read_text(encoding='utf-8'))
    Path(output_path).write_text(''.join(f'{w}\n' for w in words), encoding='utf-8')
    return words

def main(argv=None):
    parser = argparse.ArgumentParser(description="Variant 6 56-bit assembler")
    parser.add_argument('source', nargs='?', default='input.as')
    parser.add_argument('output', nargs='?', default='output.mc')
    ns = parser.parse_args(argv)
    try:
        words = assemble_file(ns.source, ns.output)
        print(f"Assembled {len(words)} words -> {ns.output} (56-bit)")
        return 0
    except (OSError, AssemblyError) as exc:
        print(f"Assembler error:\n{exc}", file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
