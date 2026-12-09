#ifndef P4PC_EE_DLIBM_H
#define P4PC_EE_DLIBM_H

#include <stdint.h>

/* The retail soft-double ABI passes the bit pattern in one 64-bit GPR. */
uint64_t func_00528ae0(uint64_t x);              /* acos */
uint64_t func_005290a0(uint64_t x);              /* log */
uint64_t func_00529578(uint64_t x);              /* log10 */
uint64_t func_005296f0(uint64_t x, uint64_t y);  /* pow */
uint64_t func_0052a8c8(uint64_t x);              /* sqrt */
#include "p4pc/ee_dfloat.h"


#endif
