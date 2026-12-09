/* Carried from Izanagi overrides/003cbf30.c (func_003cbf30): P3 0049c480 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0049c480 (220 bytes): removes a light (arg1) from its world (arg0). Returns arg0.
 *
 * Clears the world pointer stored in the light at the plugin offset held in the global at
 * 0x007CE874 (gp-0x48EC; gp is 0x007D2CF0). Then every node of the light's list head at
 * arg1+0x2C (the list is circular, its head is arg1+0x2C) is unlinked from the list it is on
 * and again from the second list that sits 0x0C bytes below it, and the element (node-0x0C)
 * is returned to the free list whose pointer is at 0x00960074 + *(0x007CE878) (gp-0x48E8) via
 * the function pointer at 0x0096018C (RwFreeListFree). Finally the light's own link at
 * arg1+0x34/+0x38 is unlinked. Links are { next, prev } pairs. */

typedef void (*P4FreeListFreeFn)(u8 *list, u8 *elem);

u8 *func_0049c480(u8 *arg0, u8 *arg1)
{
    u8 *head;
    u32 *node;
    u32 *next;
    u32 *elem;

    head = arg1 + 0x2C;
    *(u32 *)(arg1 + *(s32 *)0x007CE874) = 0;
    node = *(u32 **)head;
    while (node != (u32 *)head) {
        elem = node - 3;
        next = (u32 *)node[0];
        *(u32 *)node[1] = node[0];
        *(u32 *)(node[0] + 4) = node[1];
        *(u32 *)elem[1] = elem[0];
        *(u32 *)(elem[0] + 4) = elem[1];
        (*(P4FreeListFreeFn *)0x0096018C)(*(u8 **)(0x00960074 + *(s32 *)0x007CE878), (u8 *)elem);
        node = next;
    }
    **(u32 **)(arg1 + 0x38) = *(u32 *)(arg1 + 0x34);
    *(u32 *)(*(u32 *)(arg1 + 0x34) + 4) = *(u32 *)(arg1 + 0x38);
    return arg0;
}
