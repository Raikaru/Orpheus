/* The audio mixer's deterministic math; see p4snd_detmath.h. */
#include "p4snd_detmath.h"
#include "p4snd.h"
#include "p4snd_detmath_table.h"
#include "p4pc/hostmath.h"

#include <string.h>

#pragma STDC FP_CONTRACT OFF
#pragma STDC FENV_ACCESS ON /* the thread's rounding mode is read and set (p4pc_fpu_host_enter): no arithmetic may move across it */

double p4snd_db10_amp(int32_t vol_db10)
{
    if (vol_db10 > 0) {
        vol_db10 = 0;
    }
    if (vol_db10 <= -960) {
        return 0.0;
    }
    return p4snd_db10_amp_table[-vol_db10];
}

/* exp(z) for -0.5 <= z <= 0.5 by Horner's rule over the Taylor series up to z^13, each step one multiply and one add in double (never fused). */
static double exp_taylor(double z)
{
    double e = p4snd_exp_taylor[13];
    int n;

    for (n = 12; n >= 0; n--) {
        e = e * z + p4snd_exp_taylor[n];
    }
    return e;
}

/* exp(x) for 0 <= x <= 40: x = k ln 2 + r with k the nearest integer (|r| <= 0.347, the reduction in two steps so that k * hi is exact), the series for exp(r),
 * and the power of two 2^k made from its bits. */
static double exp_pos(double x)
{
    const int k = (int)(x * P4SND_INV_LN2 + 0.5);
    const double kd = (double)k;
    const double r = (x - kd * P4SND_LN2_HI) - kd * P4SND_LN2_LO;
    const uint64_t bits = (uint64_t)(1023 + k) << 52;
    double scale;

    memcpy(&scale, &bits, sizeof scale);
    return exp_taylor(r) * scale;
}

float p4snd_decay_factor(float seconds, double rate)
{
    /* the thread's rounding mode (the game thread is in the EE's round-toward-zero) must not reach the divide, the series or the final float */
    const unsigned csr = p4pc_fpu_host_enter();
    /* ln(0.001f) over the number of output frames the decay lasts: the exponent of the factor of one frame */
    const float factor = (float)exp_taylor(P4SND_LN_0P001F / ((double)seconds * rate));

    p4pc_fpu_host_leave(csr);
    return factor;
}

double p4snd_adsr_ln_level(int level)
{
    return p4snd_ln_level[level];
}

double p4snd_adsr_ln_step(int j)
{
    return p4snd_ln_one_minus_pow2[j - 1];
}

/* The volume of a CRI sound in 1/10 dB (0 and below) and its pan (-15 left .. +15 right) as the left and right gain of a mixer voice. The doubles are
 * rounded to nearest whatever mode the calling thread is in (the game thread runs the EE's round-toward-zero), so that every host rounds alike. */
void p4snd_cri_gains(int32_t vol_db10, int32_t pan, float *left, float *right)
{
    const unsigned csr = p4pc_fpu_host_enter();
    const double amp = p4snd_db10_amp(vol_db10);

    if (pan < -15) {
        pan = -15;
    }
    if (pan > 15) {
        pan = 15;
    }
    /* balance law: both sides full at the centre, the far side falls linearly to 0 at +-15 */
    *left = (float)(amp * (pan <= 0 ? 1.0 : (double)(15 - pan) / 15.0));
    *right = (float)(amp * (pan >= 0 ? 1.0 : (double)(15 + pan) / 15.0));
    p4pc_fpu_host_leave(csr);
}

/* The output stage's limiter. A sum of voices past full scale used to be cut flat at +-1 (a hard clip: the buzz a small phone speaker makes worst of). Below the
 * knee (0.9f) the sample passes unchanged, bit for bit; above it the excess is bent through tanh into the last 10% of the range, so the output stays continuous
 * with the same slope at the knee and never exceeds +-1: y = K + (1 - K) tanh((|x| - K) / (1 - K)), K = 0.9f. It has no state and no look-ahead: nothing pumps, and it
 * costs nothing on a mix that stays under the knee. tanh(t) is (e - 1) / (e + 1) with e = exp(2t) from exp_pos, all in double and in round-to-nearest, and exactly 1 from
 * t = 10 on (where it rounds to 1.0f anyway): not the host's tanhf, whose last bit differs between libms (a sample near full scale was one LSB off between the builds). */
float p4snd_soft_limit(float x)
{
    const double knee = 0.9f;
    const double room = 1.0 - knee;
    const double ax = x < 0.0f ? -(double)x : (double)x;
    unsigned csr;
    double y;
    float out;

    if (!(ax > knee)) {
        return x; /* under the knee (and a NaN, which the hard clamp never changed either) */
    }
    csr = p4pc_fpu_host_enter();
    {
        const double t = (ax - knee) / room;

        if (t >= 10.0) {
            y = 1.0;
        } else {
            const double e = exp_pos(t + t);

            y = knee + room * ((e - 1.0) / (e + 1.0));
        }
    }
    if (y > 1.0) {
        y = 1.0;
    }
    out = x < 0.0f ? -(float)y : (float)y;
    p4pc_fpu_host_leave(csr);
    return out;
}

#pragma STDC FENV_ACCESS OFF
