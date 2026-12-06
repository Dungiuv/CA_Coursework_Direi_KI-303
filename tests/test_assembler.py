import pytest
from lc2k.assembler import assemble_text, AssemblyError
from lc2k.isa import decode, MASK, OPCODES

@pytest.mark.parametrize('reg', [0,1,2,3,4,5,6,7,15,31,63,64,95,100,120,126,127])
def test_inc_register_range(reg):
    word=assemble_text(f'INC {reg}')[0]
    assert decode(word)['a']==reg

@pytest.mark.parametrize('line', [
    'ADD 1 2 3','NAND 1 2 3','XADD 1 2 3','SUB 1 2 3','XOR 1 2 3',
    'SAL 1 2 3','ROL 1 2 3','ADC 1 2 3','SBB 1 2 3',
])
def test_three_register_instruction_encodes(line):
    assert len(assemble_text(line))==1

@pytest.mark.parametrize('line', ['JMA 1 2 target\ntarget HALT','JMLE 1 2 target\ntarget HALT','BEQ 1 2 target\ntarget HALT'])
def test_branch_label_resolution(line):
    words=assemble_text(line)
    assert len(words)==2 and decode(words[0])['offset']==0

def test_indexed_xor_flag():
    assert decode(assemble_text('XOR [IR] 2 3')[0])['indexed']

def test_indexed_sal_flag():
    assert decode(assemble_text('SAL [IR] 2 3')[0])['indexed']

def test_indexed_rol_flag():
    assert decode(assemble_text('ROL [IR] 2 3')[0])['indexed']

def test_fill_signed_wrap():
    assert assemble_text('.fill -1')[0]==MASK

def test_setir_address():
    assert decode(assemble_text('SETIR 123')[0])['immediate']==123

def test_reject_register_128():
    with pytest.raises(AssemblyError): assemble_text('INC 128')

def test_reject_bad_register_name():
    with pytest.raises(AssemblyError): assemble_text('INC foo')

def test_reject_duplicate_label():
    with pytest.raises(AssemblyError): assemble_text('again NOOP\nagain HALT')

def test_reject_unknown_opcode():
    with pytest.raises(AssemblyError): assemble_text('MAGIC 1 2 3')

def test_reject_indexing_on_sub():
    with pytest.raises(AssemblyError): assemble_text('SUB [IR] 2 3')
