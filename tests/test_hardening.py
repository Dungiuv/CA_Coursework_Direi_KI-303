from pathlib import Path
import pytest
from lc2k.assembler import assemble_text, AssemblyError
from lc2k.simulator import Machine, SimulationError
from lc2k.isa import MASK, MEM_SIZE, OPCODES

ROOT = Path(__file__).parent / 'fixtures'

@pytest.mark.parametrize('path', sorted((ROOT/'assembler').glob('*.as')))
def test_twenty_real_assembler_fixture_files(path):
    source = path.read_text()
    assert len(source.splitlines()) >= 50
    assert len(assemble_text(source)) >= 50

@pytest.mark.parametrize('path', sorted((ROOT/'simulator').glob('*.as')))
def test_twenty_real_simulator_fixture_files(path):
    machine = Machine(assemble_text(path.read_text())).run(max_steps=1000)
    assert machine.halted and machine.steps >= 200

@pytest.mark.parametrize('name', [
    'bad_label.as','long_label.as','duplicate_label.as','undefined_label.as',
    'unknown_opcode.as','bad_register.as','offset_overflow.as','fill_overflow.as',
    'indexed_not_supported.as','setir_overflow.as',
])
def test_negative_assembler_fixtures(name):
    with pytest.raises(AssemblyError) as err:
        assemble_text((ROOT/'negative'/name).read_text())
    assert 'line ' in str(err.value)
    if name == 'unknown_opcode.as':
        assert "unknown opcode 'magic'" in str(err.value)

def test_assembler_collects_multiple_errors():
    with pytest.raises(AssemblyError) as err:
        assemble_text('bad_name INC R128\nagain NOOP\nagain MAGIC 1\nLW 0 1 missing\n')
    message = str(err.value)
    assert message.count('line ') >= 4
    assert 'invalid label' in message and 'duplicate label' in message and 'undefined label' in message

def test_label_six_chars_allowed_seven_rejected():
    assert len(assemble_text('Ab1234 HALT')) == 1
    with pytest.raises(AssemblyError): assemble_text('Ab12345 HALT')

def test_setir_from_register():
    m = Machine(assemble_text('lw 0 1 ptr\nSETIR R1\nHALT\nptr .fill 4'))
    m.run()
    assert m.ir == 4

def test_lw_sw_out_of_range_faults():
    with pytest.raises(SimulationError, match='memory read address out of range'):
        Machine(assemble_text('lw 0 1 huge\nlw 1 2 0\nhalt\nhuge .fill 4793490')).run()
    with pytest.raises(SimulationError, match='memory write address out of range'):
        Machine(assemble_text('lw 0 1 huge\nsw 1 0 0\nhalt\nhuge .fill 4793490')).run()

def test_invalid_opcode_fault():
    with pytest.raises(SimulationError, match='invalid opcode'):
        Machine([63 << 50]).run()

def test_pc_jump_out_of_range_fault():
    with pytest.raises(SimulationError, match='PC jump target out of range'):
        Machine(assemble_text('lw 0 1 one\nJMA 1 0 -4194304\nhalt\none .fill 1')).run()

def test_step_limit_fault_for_infinite_loop():
    with pytest.raises(SimulationError, match='step limit exceeded'):
        Machine(assemble_text('loop BEQ 0 0 loop')).run(max_steps=20)

def test_ir_post_increment_cannot_escape_memory():
    src = f'SETIR {MEM_SIZE - 1}\nXOR [IR] 0 1\nHALT'
    with pytest.raises(SimulationError, match='IR post-increment out of range'):
        Machine(assemble_text(src)).run()

def test_xadd_destination_alias_wins_after_swap():
    m = Machine(assemble_text('lw 0 1 aa\nlw 0 2 bb\nXADD 1 2 1\nhalt\naa .fill 4\nbb .fill 5')).run()
    assert m.reg[1] == 9 and m.reg[2] == 4

def test_jalr_same_register_uses_old_target():
    m = Machine(assemble_text('lw 0 1 dest\nJALR 1 1\nHALT\ndest .fill 2')).run()
    assert m.halted and m.reg[1] == 2 and m.pc == 3

def test_r0_is_hardwired_zero():
    m = Machine(assemble_text('lw 0 1 one\nADD 1 1 0\nINC 0\nHALT\none .fill 1')).run()
    assert m.reg[0] == 0

def test_cf_after_adc_sbb_and_clc():
    m = Machine(assemble_text('lw 0 1 max\nlw 0 2 one\nADC 1 2 3\nSBB 0 2 4\nCLC\nHALT\nmax .fill 72057594037927935\none .fill 1')).run()
    assert m.reg[3] == 0 and m.reg[4] == MASK - 1 and m.cf == 0

def test_indexed_postincrement_and_snapshot_contains_loaded_memory_only():
    m = Machine(assemble_text('SETIR data\nXOR [IR] 0 1\nXOR [IR] 0 2\nHALT\ndata .fill 10\n.fill 12')).run()
    assert (m.reg[1],m.reg[2],m.ir)==(10,12,6)
    assert 'MEM[4]' in m.snapshot()

def test_label_requires_whitespace_separator():
    with pytest.raises(AssemblyError, match='whitespace is required'):
        assemble_text('label, HALT')

def test_cli_wrappers_return_nonzero_on_errors(tmp_path):
    import subprocess, sys
    bad = tmp_path / 'bad.as'
    bad.write_text('INC R128\n')
    result = subprocess.run([sys.executable, str(Path(__file__).parents[1]/'assemble.py'), str(bad), str(tmp_path/'bad.mc')], capture_output=True, text=True)
    assert result.returncode == 1
    bad_mc = tmp_path / 'bad.mc'
    bad_mc.write_text(str(63 << 50) + '\n')
    result = subprocess.run([sys.executable, str(Path(__file__).parents[1]/'simulate.py'), str(bad_mc), '--quiet', '--log', str(tmp_path/'log.txt')], capture_output=True, text=True)
    assert result.returncode == 1
