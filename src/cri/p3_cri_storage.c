/* Host storage for CRI globals that Izanagi's Persona 4 decomp defines as C variables (src/cri/re4/adx_stmc.c, adx_tlk.c) and the port's
 * CRI translations use by that name. Persona 3's decomp has no definition under these names (its retail objects are placed by the link
 * script); the port owns them, zero-initialised as in the P4 build. */
#include <stdint.h>

int32_t adxstmf_execsvr_flg;
int32_t adxt_def_svrfreq;
uint32_t ahxdetachfunc; /* a guest code address (src/cri/ahx.c) */
void (*pl2enc_err_func)(void *obj, char *msg); /* a function-pointer declarator: gen_port's port-owned check reads only plain externs */
int8_t adxerr_msg[256] __attribute__((aligned(64))); /* src/cri/libadxe/adx_errs.c declares it with an aligned attribute the port-owned scan does not read */
