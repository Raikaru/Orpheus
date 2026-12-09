/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* func_004f1780 (retail 0x004F1780): RpSkyTexCacheRasterLock(raster, lock), the GS texture-memory ring manager of the sky2 driver: it reads the raster's sky extension
 * (`*(raster) + skyRasterExt`, at +23 the locked flag, at +88 the ring entry) and writes the ring's bookkeeping at 0x0077F2xx. The port has no GS texture memory (its rasters,
 * src/render/p4gl_raster.c, have no ring entry), so there is nothing to lock: report success, as Izanagi's twin (P4 0x0040fcd0). A literal translation of the retail bytes
 * (M3 row 61) read the extension of a raster that was never initialised (the free-list block's old contents) and crashed in the shadow texture's destroy. */
int func_004f1780(void *raster, int lock)
{
    (void)raster;
    (void)lock;
    return 1;
}
