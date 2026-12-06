# Unsigned multiplication by shift-and-add (binary long multiplication).
# Inputs: 15-bit positive values in memory cells mcand and mplier.
# Output: R1 and memory cell prodct.
# Exactly 15 iterations are performed for every valid input pair.
        lw   0 2 mcand       # R2 = multiplicand
        lw   0 3 mplier       # R3 = multiplier
        lw   0 1 zero         # R1 = result = 0
        lw   0 4 one          # R4 = 1
        lw   0 5 low55        # R5 = 2^55 - 1, clears rotated-in high bit
        lw   0 7 fiftn      # R7 = number of multiplier bits (15)
loop    NAND 3 4 6            # R6 = NOT(multiplier AND 1)
        NAND 6 6 6            # R6 = multiplier bit 0
        JMA  6 0 addit           # If bit is 1, add current multiplicand
        BEQ  0 0 shift         # Otherwise skip the addition
addit   ADD  1 2 1            # result += multiplicand
shift   SAL  2 4 2            # multiplicand <<= 1
        ROL  3 4 3            # rotate multiplier right by one bit
        NAND 3 5 8            # Clear the bit rotated into bit 55
        NAND 8 8 3
        SUB  7 4 7            # Decrement fixed 15-iteration counter
        JMA  7 0 loop
        SW   0 1 prodct
        HALT
mcand   .fill 13
mplier  .fill 7
zero    .fill 0
one     .fill 1
low55   .fill 36028797018963967
fiftn .fill 15
prodct .fill 0
