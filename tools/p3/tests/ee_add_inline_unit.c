/* The unit that tools/p3/tests/ee_add_inline_test.c runs: plain float arithmetic, compiled through tools/ee_float_cc.py (the launcher's mode decides what its adds
 * and subtractions become: P4_EE_FLOAT_OPS, `addhw` = the inline sequence under test). Every function is noinline so that the test calls the code the launcher
 * wrote, with the operands in registers as the game's code has them; the variants with a literal operand are there because the launcher's asm barrier has to
 * keep the optimiser from folding the constant into the add (docs: tools/ee_float_cc.py, mode addhw). */
#define NOINL __attribute__((noinline))

NOINL float ee_t_add(float a, float b) { return a + b; }
NOINL float ee_t_sub(float a, float b) { return a - b; }

/* a literal operand, on either side */
NOINL float ee_t_add_lit(float a) { return a + 1.5f; }
NOINL float ee_t_lit_sub(float a) { return 0.1f - a; }
NOINL float ee_t_sub_lit(float a) { return a - 3.0e10f; }
NOINL float ee_t_add_zero(float a) { return a + 0.0f; }
NOINL float ee_t_sub_zero(float a) { return a - 0.0f; }
NOINL float ee_t_add_negzero(float a) { return a + -0.0f; }
NOINL float ee_t_one_minus(float a) { return 1.0f - a; }

/* both operands the same value, and an add of a value to its own negation */
NOINL float ee_t_dbl(float a) { return a + a; }
NOINL float ee_t_cancel(float a) { return a - a; }

/* the product is truncated by the mode (mulss under round toward zero), then the EE adder: a * b + c and c - a * b, the shape of the game's madd.s / msub.s chains */
NOINL float ee_t_madd(float a, float b, float c) { return c + a * b; }
NOINL float ee_t_msub(float a, float b, float c) { return c - a * b; }

/* a chain, evaluated in the order written (the adder is not associative) */
NOINL float ee_t_chain(float a, float b, float c, float d) { return ((a + b) - c) + d; }

/* a loop: the adds stay scalar and in order, the operands come from memory */
NOINL void ee_t_loop(float *o, const float *a, const float *b, int n)
{
    int i;

    for (i = 0; i < n; i++) {
        o[i] = a[i] + b[i] - a[n - 1 - i];
    }
}
