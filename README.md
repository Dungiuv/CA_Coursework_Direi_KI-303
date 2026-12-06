# Coursework variant 6 — 56-bit LC2K

## Architecture
- Data word: 56 bits; arithmetic/logical results wrap modulo `2^56`.
- Physical memory: 33,554,432 bytes, word-addressed in 7-byte words: 4,793,490 complete word locations (2 trailing bytes are not addressable as words).
- 128 registers (`R0..R127`); `R0` is hardwired to zero.
- Sparse memory: loaded words are stored explicitly; uninitialized locations read as zero.
- R format: opcode(6), regA(7), regB(7), destReg(7), indexed(1), reserved(28).
- I format: opcode(6), regA(7), regB(7), signed offset(23), reserved(13); offset range `-4194304..4194303`.
- O format: opcode(6), immediate/address(50).
- Base opcodes 0..7: ADD, NAND, LW, SW, BEQ, JALR, HALT, NOOP.
- Variant instructions: INC, XADD, SUB, XOR, SAL, ROL, JMA, JMLE, ADC, SBB, CLC.
- `ROL` follows the coursework variant's described behavior: rotate right.
- Indexed `[IR]` operands are supported by XOR, SAL and ROL. Successful indexed reads post-increment IR; an increment beyond physical memory raises a machine fault.
- `SETIR address` sets IR to an immediate word address; `SETIR Rn` copies a register value to IR. Register form is encoded with an internal marker in the O-format immediate; legal physical addresses cannot overlap that marker.
- `XADD` swaps source registers, then writes the sum to the destination. If destination aliases a source, the destination result wins; `R0` remains zero.
- `JALR` captures the old target before writing `PC+1`, including when both register operands are the same.

## Assembler
- Two-pass symbol resolution.
- Labels must match `^[A-Za-z][A-Za-z0-9]{0,5}$`; underscore is not allowed and labels are case-sensitive.
- Errors are accumulated and reported with source line numbers.
- Branch labels (BEQ/JMA/JMLE) are PC-relative: `target - (current_pc + 1)`.
- LW/SW labels are absolute word addresses; `.fill label` stores the label address.
- `.fill` accepts signed 56-bit values and unsigned values through `2^56-1`.
- CLI exits 0 on success and 1 on assembly errors.

## Simulator
- Initializes PC, IR, CF and all registers to zero.
- Checks physical memory bounds for LW/SW, indexed access, SETIR and control-flow targets.
- Invalid opcode, bad PC, memory fault and max-step exhaustion produce explicit errors and non-zero CLI exit status.
- Full log contains a pre-instruction snapshot (PC, IR, CF, all registers, all words loaded from the `.mc`) and a final state after HALT. HALT increments PC and counts as an executed instruction.

## Multiplication program
`multiply.as` implements unsigned 15-bit shift-and-add multiplication (not repeated addition).
- Inputs: `mcand` and `mplier`, values 0..32767.
- Result: R1 and memory label `prodct` (six characters, respecting the label-length rule; this is the result cell referred to as product in the coursework description).
- 26 assembled words / 30 physical source lines including comments and blank lines; 15 fixed iterations.
- The executed instruction count is fixed at 158 for all valid input pairs, below the 1000-instruction limit.

## Tests
- 20 real assembler fixture files, each containing at least 50 assembly statements.
- 20 real simulator fixture files, each executing at least 200 instructions.
- Negative assembler cases, multi-error reporting, label grammar, offset/fill overflow, indexed mode restrictions, register SETIR, machine faults, XADD aliasing, JALR same-register, R0, CF, IR post-increment and CLI exit codes.
- Multiplication includes boundary cases and deterministic pseudo-random 15-bit input pairs.

## Run
```bash
python -m pip install pytest
python -m pytest tests -v
python assemble.py multiply.as multiply.mc
python simulate.py multiply.mc --quiet --log multiply_result.txt
```
Bundled example: `13 * 7 = 91`; expected R1 = 91, MEM[25] = 91, instructions executed = 158.
