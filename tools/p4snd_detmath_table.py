#!/usr/bin/env python3
"""Generate the constants of src/platform/sound/p4snd_detmath.c (the audio mixer's deterministic math).

The mixer must give the same samples on every host, so it may not call the host libm (glibc, mingw's i686 and x86_64
libm, Wine's ucrtbase differ in the last bit of pow/powf/log). What it needs is a finite set of constants, which this
script writes as C99 hexadecimal floating-point literals (exact, no decimal parsing):

  p4snd_db10_amp_table[960]   10^(-i/200), i = 0..959, each the double nearest the exact value (the mixer's volume in
                        1/10 dB units, -959..0: the amplitude for -i/10 dB)
  p4snd_ln_level[16]    ln(0.001) at 0 (the -60 dB level of the ADSR decays) and ln(i/16) for 1..15 (sustain levels)
  p4snd_ln_one_minus_pow2[12]   ln(1 - 2^-j), j = 1..12 (one SPU2 exponential-envelope step: level *= 1 - k/32768,
                        k = 8 << m, m = 0..11)
  p4snd_exp_taylor[14]  1/n!, n = 0..13 (exp on [-0.5, 0] by Horner's rule in plain double arithmetic)
  P4SND_LN_0P001F       ln(0.001f), the base of the envelope decay factor 0.001f^(1/(seconds*rate))
  P4SND_INV_LN2, P4SND_LN2_HI, P4SND_LN2_LO   1/ln 2, and ln 2 split into a 32-bit-significand high part (k * hi is exact for |k| < 2^21) and the nearest double of the
                        rest: the argument reduction of the exp behind the output limiter's tanh

Nothing here uses a libm, at generation time either: the values come from Python's decimal module (correctly rounded
ln/power at 90 digits) and are then proved against exact rational arithmetic: a double is accepted only when the exact value lies
strictly inside its rounding interval with a margin of at least 1e-30 relative, and for the 10^(-i/200) table the check
is exact (d^200 against 10^-i for the two rounding midpoints, integers only).

  python tools/p4snd_detmath_table.py --out src/platform/sound/p4snd_detmath_table.h          # write
  python tools/p4snd_detmath_table.py --out src/platform/sound/p4snd_detmath_table.h --check  # compare, exit 1 on a difference
"""
import argparse
import struct
import sys
from decimal import Decimal, getcontext
from fractions import Fraction
from math import factorial
from pathlib import Path

PREC = 90


def next_double(d, direction):
    bits = struct.unpack('<Q', struct.pack('<d', d))[0]
    assert d > 0.0
    bits += direction
    return struct.unpack('<d', struct.pack('<Q', bits))[0]


def nearest_double(x):
    """The double nearest to the Decimal x; proves the rounding with a margin, from the exact value of x."""
    d = float(str(x))
    frac = Fraction(x)
    lo, hi = Fraction(next_double(abs(d), -1)), Fraction(next_double(abs(d), 1))
    mid_lo, mid_hi = (lo + Fraction(abs(d))) / 2, (hi + Fraction(abs(d))) / 2
    ax = abs(frac)
    margin = min(ax - mid_lo, mid_hi - ax)
    assert margin > ax * Fraction(1, 10 ** 30), 'value too close to a rounding midpoint: %r' % (d,)
    return d


def exact_amp(i):
    """The double nearest 10^(-i/200), proved with integers: the 200th powers of the two rounding midpoints
    bracket 10^-i."""
    getcontext().prec = PREC
    d = nearest_double(Decimal(10) ** (Decimal(-i) / Decimal(200)))
    if i == 0:
        assert d == 1.0
        return d
    target = Fraction(1, 10 ** i)
    for neighbour, want_above in ((next_double(d, -1), False), (next_double(d, 1), True)):
        mid = (Fraction(d) + Fraction(neighbour)) / 2
        # mid^200 against 10^-i: the lower midpoint's 200th power is below it, the upper one's above it
        assert (mid ** 200 > target) == want_above, 'rounding midpoint check failed for i=%d' % i
    return d


def ln_double(x):
    getcontext().prec = PREC
    return nearest_double(Decimal(x).ln())


def ln2_parts():
    """ln 2 as hi + lo: hi has 32 significant bits (floor(ln2 * 2^32) / 2^32), lo is the nearest double of the exact remainder."""
    getcontext().prec = PREC
    ln2 = Decimal(2).ln()
    hi = Fraction(int(ln2 * 2 ** 32), 2 ** 32)
    lo = nearest_double(ln2 - Decimal(hi.numerator) / Decimal(hi.denominator))
    assert float(hi) == hi
    return float(hi), lo


def hexf(d):
    return d.hex()


def table(name, values, per_line=2):
    lines = ['static const double %s[%d] = {' % (name, len(values))]
    row = []
    for v in values:
        row.append(hexf(v))
        if len(row) == per_line:
            lines.append('    ' + ', '.join(row) + ',')
            row = []
    if row:
        lines.append('    ' + ', '.join(row) + ',')
    lines.append('};')
    return lines


def build():
    getcontext().prec = PREC
    amp = [exact_amp(i) for i in range(960)]
    ln_level = [ln_double(Decimal(0.001))] + [ln_double(Decimal(i) / Decimal(16)) for i in range(1, 16)]
    ln_step = [ln_double(Decimal(1) - Decimal(1) / Decimal(2 ** j)) for j in range(1, 13)]
    taylor = [float(Fraction(1, factorial(n))) for n in range(14)]
    base = Decimal(struct.unpack('<f', struct.pack('<f', 0.001))[0])  # the float 0.001f, exactly
    ln_base = ln_double(base)
    out = [
        '/* Generated by tools/p4snd_detmath_table.py (exact arithmetic, no libm): do not edit.',
        ' * The constants of the mixer\'s deterministic math, src/platform/sound/p4snd_detmath.c. */',
        '#ifndef P4PC_P4SND_DETMATH_TABLE_H',
        '#define P4PC_P4SND_DETMATH_TABLE_H',
        '',
        '/* 10^(-i/200), i = 0..959: the double nearest the exact value */',
    ]
    out += table('p4snd_db10_amp_table', amp)
    out += ['', '/* ln(0.001) at 0, ln(i/16) for i = 1..15 */']
    out += table('p4snd_ln_level', ln_level)
    out += ['', '/* ln(1 - 2^-j) at index j - 1, j = 1..12 */']
    out += table('p4snd_ln_one_minus_pow2', ln_step)
    out += ['', '/* 1/n!, n = 0..13 */']
    out += table('p4snd_exp_taylor', taylor)
    inv_ln2 = nearest_double(Decimal(1) / Decimal(2).ln())
    hi, lo = ln2_parts()
    out += ['', '/* ln(0.001f): 0.001f is %s */' % base, '#define P4SND_LN_0P001F (%s)' % hexf(ln_base)]
    out += ['', '/* 1/ln 2, and ln 2 = hi + lo (hi: 32 significant bits) */', '#define P4SND_INV_LN2 (%s)' % hexf(inv_ln2),
            '#define P4SND_LN2_HI (%s)' % hexf(hi), '#define P4SND_LN2_LO (%s)' % hexf(lo), '', '#endif', '']
    return '\n'.join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--check', action='store_true', help='compare the checked-in header without modifying it')
    args = parser.parse_args()
    text = build()
    if args.check:
        have = args.out.read_bytes().decode('ascii').replace('\r\n', '\n')
        if have != text:
            print('%s differs from the generated table' % args.out, file=sys.stderr)
            return 1
        print('p4snd_detmath_table: %s is current (960 gains, 16 + 12 logs, 14 coefficients)' % args.out)
        return 0
    args.out.write_bytes(text.encode('ascii'))
    print('wrote %s' % args.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
