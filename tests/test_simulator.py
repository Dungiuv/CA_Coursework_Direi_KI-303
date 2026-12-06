import pytest
from lc2k.assembler import assemble_text
from lc2k.simulator import Machine
from lc2k.isa import MASK

def execute(src, limit=10000):
    return Machine(assemble_text(src)).run(limit)

@pytest.mark.parametrize('value,expected', [(0,1),(1,2),(5,6),(10,11),(127,128),(255,256),(1023,1024)])
def test_inc(value,expected):
    m=execute(f'lw 0 1 value\nINC 1\nhalt\nvalue .fill {value}')
    assert m.reg[1]==expected

@pytest.mark.parametrize('a,b,expected', [(7,9,16),(0,0,0),(100,50,150),(1,2,3),(255,1,256)])
def test_xadd_and_swap(a,b,expected):
    m=execute(f'lw 0 1 aa\nlw 0 2 bb\nXADD 1 2 3\nhalt\naa .fill {a}\nbb .fill {b}')
    assert (m.reg[1],m.reg[2],m.reg[3])==(b,a,expected)

@pytest.mark.parametrize('a,b,expected', [(10,3,7),(3,10,MASK-6),(9,9,0),(0,0,0),(100,1,99)])
def test_sub(a,b,expected):
    m=execute(f'lw 0 1 aa\nlw 0 2 bb\nSUB 1 2 3\nhalt\naa .fill {a}\nbb .fill {b}')
    assert m.reg[3]==expected

@pytest.mark.parametrize('a,b', [(0x55,0x0f),(0,0),(MASK,1),(12345,6789)])
def test_xor(a,b):
    m=execute(f'lw 0 1 aa\nlw 0 2 bb\nXOR 1 2 3\nhalt\naa .fill {a}\nbb .fill {b}')
    assert m.reg[3]==(a^b)

def test_adc_carry():
    m=execute(f'lw 0 1 aa\nlw 0 2 one\nADC 1 2 3\nhalt\naa .fill {MASK}\none .fill 1')
    assert m.reg[3]==0 and m.cf==1

def test_sbb_borrow():
    m=execute('lw 0 1 zero\nlw 0 2 one\nSBB 1 2 3\nhalt\nzero .fill 0\none .fill 1')
    assert m.reg[3]==MASK and m.cf==1

def test_clc():
    m=execute('lw 0 1 max\nlw 0 2 one\nADC 1 2 3\nCLC\nhalt\nmax .fill 0xfffffffffffffe\none .fill 1')
    assert m.cf==0

def test_indexed_autoincrement():
    m=execute('SETIR data\nXOR [IR] 0 1\nXOR [IR] 0 2\nhalt\ndata .fill 10\n.fill 12')
    assert m.reg[1]==10 and m.reg[2]==12 and m.ir==6

def test_jmle_signed():
    m=execute('lw 0 1 neg\nJMLE 1 0 done\nINC 2\ndone HALT\nneg .fill -1')
    assert m.reg[2]==0

def test_jma_unsigned():
    m=execute('lw 0 1 a\nlw 0 2 b\nJMA 1 2 yes\nINC 3\nyes HALT\na .fill 9\nb .fill 4')
    assert m.reg[3]==0

