/* The audio mixer's deterministic math: the few non-trivial functions the mixer and the envelope converter need, with a specification that does not
 * depend on the host's libm.
 *
 * glibc, i686 mingw, x86_64 mingw and Wine's ucrtbase return different last bits for pow / powf / log of the same arguments (the an earlier batch survey,
 * docs/p3/bug-classes.md: pow(10, -624/200.0) differs between the two mingw libms, powf(0.001f, ...) between glibc and mingw), and the envelope decay
 * factor compounds a one-ulp difference over 48,000 samples into a percent of the signal. Everything here is either a table of correctly rounded
 * constants (tools/p4snd_detmath_table.py writes it with exact arithmetic) or plain IEEE double arithmetic (+ - * /) in a fixed order, which is the
 * same on every target the port builds for (SSE2 / AArch64, -ffp-contract=off, no x87 extended precision; tools/check_no_fma.py guards the flag).
 * p4snd_decay_factor also does not depend on the calling thread's rounding mode (the game thread runs the EE's round-toward-zero): it computes in
 * round-to-nearest (p4pc_fpu_host_enter / leave, include/p4pc/hostmath.h). The table lookups have no rounding at all.
 *
 * tools/p4snd_detmath_test.c runs the functions over their whole domains and prints a hash: equal on Linux i386, Linux x86-64, win32 and win64. */
#ifndef P4PC_P4SND_DETMATH_H
#define P4PC_P4SND_DETMATH_H

#include <stdint.h>

/* The amplitude of a CRI volume in 1/10 dB units (-960 and below is silence): 10^(vol_db10 / 200) for -959..0, the double nearest the exact value; 0 at or
 * below -960; vol_db10 above 0 is treated as 0. */
double p4snd_db10_amp(int32_t vol_db10);

/* The per-output-frame factor of an exponential envelope that falls 60 dB in `seconds` at `rate` frames per second: 0.001f ^ (1 / (seconds * rate)), as a
 * float. seconds must be above 0.0005 (what the mixer checks before it calls; the exponent is then in [-0.29, 0]); the result is 1.0f for an infinite
 * `seconds`. Evaluated as exp(ln(0.001f) / (seconds * rate)) in double: exp by Horner's rule over the Taylor series (14 terms: the truncation is
 * below 3e-19 on that range), ln(0.001f) a constant. */
float p4snd_decay_factor(float seconds, double rate);

/* The mixer's output limiter (declared in p4snd.h): the tanh knee of p4snd_mixer.c, with a tanh that is the same on every host. */

/* ln of the level an SPU2 ADSR segment falls to: level 0 is 0.001 (-60 dB), 1..15 is level / 16. Correctly rounded table entries. */
double p4snd_adsr_ln_level(int level);

/* ln(1 - 2^-j), j = 1..12: the per-cycle factor of the SPU2 exponential envelope, 1 - (8 << m) / 32768 with j = 12 - m. Correctly rounded table entries. */
double p4snd_adsr_ln_step(int j);

#endif
