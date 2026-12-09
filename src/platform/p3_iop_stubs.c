/* Persona 3 FES: IOP-side SDK entry points the game calls at boot that the port answers on the host (docs/p3/M2-REPORT.md).
 * The IOP modules (SIO2MAN, PADMAN, DBCMAN, MC2_S1, ...) are never loaded (overrides/00197030.c), so their EE-side RPC binders have nothing to bind. */
#include <stdint.h>

/* sceDbcInit (libdbc.a, 0x0051C3B8): binds the DBC server (RPC ids 0x80001300..0x8000131f on retail) and returns 1 when it is up. The
 * memory-card layer (H_Memcard_Init) calls it once; the host has no IOP, and the port's memory card natives (memcard/ps2_memcard.c) do not use
 * the server, so it reports success. */
int func_0051c3b8(void)
{
    return 1;
}

/* sceSifBindRpc (retail 0x00507050): binds an RPC client to a server on the IOP. The IOP modules are emulated on the host (src/cri/adxi_rpc.c answers CRI_ADXI's
 * calls in sceSifCallRpc), so a bind always succeeds: the server field (offset 0x24 of SifRpcClientData: header 16 bytes, command, buffer, callback buffer,
 * end function, end parameter) is what the callers poll, and gets the server id. Returns 0. */
int func_00507050(void *client, int server_id, int mode)
{
    (void)mode;
    ((uint32_t *)client)[9] = (uint32_t)server_id;
    return 0;
}

/* sceSifAllocIopHeap (retail 0x0050B620): `size` bytes of IOP memory over the IOP heap RPC (it returns 0 until sceSifInitIopHeap has bound the server, which the port never
 * runs). Served from the same first-fit table as the sound driver's three-argument allocator (src/platform/sound/ps2_sndcom.c, retail 0x0050B690). */
extern int32_t func_0050b690(int32_t mode, uint32_t size, int32_t address);

int32_t func_0050b620(uint32_t size)
{
    return func_0050b690(0, size, 0);
}
