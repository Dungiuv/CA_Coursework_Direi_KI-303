"""56-bit variant 6 simulator with explicit machine faults and state tracing."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from .isa import MASK, NUM_REGS, MEM_SIZE, WORD_BITS, signed, decode

class SimulationError(RuntimeError):
    pass

class Machine:
    def __init__(self, program):
        if len(program) > MEM_SIZE:
            raise SimulationError(f"program exceeds physical memory ({MEM_SIZE} words)")
        self.mem = {i: (v & MASK) for i, v in enumerate(program)}
        self.loaded_addresses = set(range(len(program)))
        self.program_len = len(program)
        self.reg = [0] * NUM_REGS
        self.pc = 0
        self.cf = 0
        self.ir = 0
        self.steps = 0
        self.halted = False
        self.trace = []

    def _check_addr(self, addr, what):
        if not 0 <= addr < MEM_SIZE:
            raise SimulationError(f"{what} out of range: {addr} (valid 0..{MEM_SIZE - 1})")

    def read(self, addr):
        self._check_addr(addr, "memory read address")
        return self.mem.get(addr, 0)

    def write(self, addr, value):
        self._check_addr(addr, "memory write address")
        self.mem[addr] = value & MASK

    def snapshot(self):
        lines = [f"PC={self.pc} IR={self.ir} CF={self.cf}"]
        lines.extend(f"R{i:03d}={v}" for i, v in enumerate(self.reg))
        lines.extend(f"MEM[{i}]={self.mem.get(i, 0)}" for i in sorted(self.loaded_addresses))
        return '\n'.join(lines)

    def _check_pc_target(self, target):
        self._check_addr(target, "PC jump target")

    def step(self):
        if self.halted:
            return
        self._check_addr(self.pc, "PC")
        oldpc = self.pc
        self.trace.append(self.snapshot())
        word = self.read(oldpc)
        ins = decode(word)
        op, a, b, d = ins['name'], ins['a'], ins['b'], ins['d']
        if op == '<invalid>':
            raise SimulationError(f"invalid opcode {ins['op']} at PC={oldpc}")
        next_pc = oldpc + 1

        if op == 'add': self.reg[d] = (self.reg[a] + self.reg[b]) & MASK
        elif op == 'nand': self.reg[d] = (~(self.reg[a] & self.reg[b])) & MASK
        elif op == 'lw': self.reg[b] = self.read(self.reg[a] + ins['offset'])
        elif op == 'sw': self.write(self.reg[a] + ins['offset'], self.reg[b])
        elif op == 'beq' and self.reg[a] == self.reg[b]: next_pc = oldpc + 1 + ins['offset']
        elif op == 'jalr':
            target = self.reg[a]  # Capture before writing: also handles a == b.
            self.reg[b] = oldpc + 1
            next_pc = target
        elif op == 'halt': self.halted = True
        elif op == 'noop': pass
        elif op == 'inc': self.reg[a] = (self.reg[a] + 1) & MASK
        elif op == 'xadd':
            av, bv = self.reg[a], self.reg[b]
            total = (av + bv) & MASK
            self.reg[a], self.reg[b] = bv, av
            if d != 0: self.reg[d] = total  # destination wins over swapped source aliases
        elif op == 'sub': self.reg[d] = (self.reg[a] - self.reg[b]) & MASK
        elif op in ('xor', 'sal', 'rol'):
            indexed = ins['indexed']
            av = self.read(self.ir) if indexed else self.reg[a]
            if indexed:
                next_ir = self.ir + 1
                if next_ir >= MEM_SIZE:
                    raise SimulationError(f"IR post-increment out of range after indexed read at {self.ir}")
                self.ir = next_ir
            count = self.reg[b] % WORD_BITS
            if op == 'xor': result = av ^ self.reg[b]
            elif op == 'sal': result = (av << count) & MASK
            else: result = ((av >> count) | (av << (WORD_BITS - count))) & MASK if count else av
            self.reg[d] = result & MASK
        elif op == 'jma':
            if self.reg[a] > self.reg[b]: next_pc = oldpc + 1 + ins['offset']
        elif op == 'jmle':
            if signed(self.reg[a]) <= signed(self.reg[b]): next_pc = oldpc + 1 + ins['offset']
        elif op == 'adc':
            total = self.reg[a] + self.reg[b] + self.cf
            self.reg[d] = total & MASK
            self.cf = int(total > MASK)
        elif op == 'sbb':
            diff = self.reg[a] - self.reg[b] - self.cf
            self.reg[d] = diff & MASK
            self.cf = int(diff < 0)
        elif op == 'clc': self.cf = 0
        elif op == 'setir':
            immediate = ins['immediate']
            if immediate & (1 << 49):
                reg_index = immediate & 0x7F
                self.ir = self.reg[reg_index]
            else:
                self.ir = immediate
            self._check_addr(self.ir, "SETIR value")
        else:
            raise SimulationError(f"unsupported opcode {op} at PC={oldpc}")

        if not self.halted:
            self._check_pc_target(next_pc)
            self.pc = next_pc
        else:
            self.pc = next_pc  # HALT increments PC before stopping.
        self.reg[0] = 0
        self.steps += 1

    def run(self, max_steps=1_000_000):
        if max_steps < 0:
            raise ValueError("max_steps must be non-negative")
        while not self.halted:
            if self.steps >= max_steps:
                raise SimulationError(f"step limit exceeded ({max_steps}) at PC={self.pc}")
            self.step()
        return self

    def report(self):
        lines = [f"machine halted", f"instructions executed: {self.steps}",
                 f"pc: {self.pc}", f"IR: {self.ir}", f"CF: {self.cf}",
                 "final state of machine:", self.snapshot()]
        return '\n'.join(lines)

    def full_log(self):
        blocks = []
        for index, state in enumerate(self.trace):
            blocks.append(f"@@@ instruction {index + 1}\n{state}")
        blocks.append(f"@@@ final state\n{self.report()}")
        return '\n\n'.join(blocks) + '\n'

def load_mc(path):
    words = []
    for lineno, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        token = line.split('#', 1)[0].strip()
        if not token: continue
        try: value = int(token, 0)
        except ValueError: raise SimulationError(f"{path}:{lineno}: invalid machine word '{token}'")
        if not 0 <= value <= MASK:
            raise SimulationError(f"{path}:{lineno}: word outside 56-bit range")
        words.append(value)
    return words

def main(argv=None):
    parser = argparse.ArgumentParser(description="Variant 6 56-bit simulator")
    parser.add_argument('program', nargs='?', default='output.mc')
    parser.add_argument('--quiet', action='store_true')
    parser.add_argument('--log', default='result.txt')
    parser.add_argument('--max-steps', type=int, default=1_000_000)
    ns = parser.parse_args(argv)
    try:
        machine = Machine(load_mc(ns.program)).run(ns.max_steps)
        log = machine.full_log()
        Path(ns.log).write_text(log, encoding='utf-8')
        if not ns.quiet: print(machine.report())
        print(f"Halted after {machine.steps} instructions; result written to {ns.log}")
        return 0
    except (OSError, SimulationError, ValueError) as exc:
        print(f"Simulator error: {exc}", file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
