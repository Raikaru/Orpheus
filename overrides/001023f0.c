/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* H_Cdvd_StartPlayback (retail 0x001023F0): starts a movie on a player. Retail builds the upper-case path, selects its directory and hands the file name to Sofdec (func_00584290, the
 * loop player, or func_00580378). The port's player (src/movie/mwply.c) opens the whole path through the VFS (Izanagi's override of the twin, 0x004561a0). */
extern void p4pc_movie_start(void *handle, const char *path, s32 loop);

void H_Cdvd_StartPlayback(void* handle, const char* path, s32 synchronous)
{
    p4pc_movie_start(handle, path, synchronous);
}
