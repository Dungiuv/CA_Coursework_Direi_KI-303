"""Requirement-driven tests: 20 substantial assembler and simulator programs."""
import pytest
import random
from lc2k.assembler import assemble_text
from lc2k.simulator import Machine


@pytest.mark.parametrize("case", range(20))
def test_assembler_accepts_twenty_programs_of_at_least_fifty_lines(case):
    # Each independent program contains 50+ real instruction lines. Vary the
    # register fields and operation mix so the cases are not identical fixtures.
    ops = ("ADD", "NAND", "SUB", "XOR", "SAL", "ROL", "INC")
    lines = []
    for i in range(50 + case):
        op = ops[(i + case) % len(ops)]
        a, b, d = (1 + (i + case) % 20,
                   1 + (i * 3 + case) % 20,
                   1 + (i * 7 + case) % 20)
        if op == "INC":
            lines.append(f"INC {a}")
        else:
            lines.append(f"{op} {a} {b} {d}")
    words = assemble_text("\n".join(lines))
    assert len(words) == len(lines) >= 50


@pytest.mark.parametrize("case", range(20))
def test_simulator_twenty_programs_each_execute_at_least_200_instructions(case):
    # 5 loop passes, with 40..59 useful INC operations per pass. The body is
    # intentionally long enough that every test executes >200 instructions.
    increments = 40 + case
    lines = ["lw 0 2 count", "lw 0 3 one", "loop INC 1"]
    lines.extend("INC 1" for _ in range(increments - 1))
    lines.extend(["SUB 2 3 2", "JMA 2 0 loop", "HALT",
                  "count .fill 5", "one .fill 1"])
    machine = Machine(assemble_text("\n".join(lines))).run(max_steps=5000)
    assert machine.halted
    assert machine.steps >= 200
    assert machine.reg[1] == increments * 5
    assert machine.reg[0] == 0


@pytest.mark.parametrize("a,b", [
    (0, 0), (0, 32767), (1, 1), (1, 32767), (2, 3), (3, 2),
    (7, 13), (13, 7), (255, 255), (256, 257), (1023, 31),
    (4095, 4095), (16384, 2), (32767, 1), (32767, 32767),
])
def test_shift_add_multiply_program(a, b):
    from pathlib import Path
    source = Path(__file__).parents[1].joinpath("multiply.as").read_text()
    source = source.replace("mcand   .fill 13", f"mcand   .fill {a}")
    source = source.replace("mplier  .fill 7", f"mplier  .fill {b}")
    machine = Machine(assemble_text(source)).run(max_steps=1000)
    assert machine.reg[1] == a * b
    assert machine.read(len(assemble_text(source)) - 1) == a * b
    assert machine.steps == 158  # fixed 15-bit loop, independent of input bits


@pytest.mark.parametrize("a,b", [(random.Random(20261206 + i).randrange(32768), random.Random(9000 + i).randrange(32768)) for i in range(12)])
def test_shift_add_multiply_random_pairs(a, b):
    from pathlib import Path
    source = Path(__file__).parents[1].joinpath("multiply.as").read_text()
    source = source.replace("mcand   .fill 13", f"mcand   .fill {a}")
    source = source.replace("mplier  .fill 7", f"mplier  .fill {b}")
    words = assemble_text(source)
    machine = Machine(words).run(max_steps=1000)
    assert machine.steps <= 1000
    assert machine.reg[1] == a * b
    assert machine.read(len(words) - 1) == a * b
