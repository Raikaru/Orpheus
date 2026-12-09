/* Carried from Izanagi overrides/003d53c0.c (func_003d53c0): P3 004b6a40 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004b6a40 (576 bytes): reads one animation object from a stream. arg0 is the stream (func_004c1910
 * reads a word and returns 0 on failure, func_004c18b0 reads a float). Returns the object, or 0.
 *
 * The stream holds the magic 0x100, a type id, a count, a flags word and a float. The id is looked up in
 * the type table (0x30-byte records from 0x0095FBE0, count at 0x007CE8A0 = gp-0x48CC; gp is 0x007D2CF0);
 * a missing id reports error {0x1B7, func_004c1d10(2)} through func_004c1c50 and returns 0. The
 * object is 0x18 + type[0x2C] + count * type[8] bytes from the allocator slot 0x00960178 (tag 0x3001B):
 * +0 the type record, +4 the count, +8 the flags, +0xC the float, +0x10 = object + 0x18, and +0x14 =
 * +0x10 + count * type[8] when type[0x2C] > 0, else 0. The type's reader (slot +0x20 of the record that
 * the first lookup found) is then called as reader(stream, object). */

extern s32 p4c_003df300_003d53c0(s32 stream, void *p, s32 n) __asm__("func_004c18b0");
extern s32 p4c_003df360_003d53c0(s32 stream, void *p, s32 n) __asm__("func_004c1910");
extern void p4c_003df4d0_003d53c0(s32 *err) __asm__("func_004c1c50");
extern s32 p4c_003df590_003d53c0(s32 code, ...) __asm__("func_004c1d10");

typedef void *(*P4AllocFn_003d53c0)(u32 size, u32 tag);
typedef void (*P4ReadFn_003d53c0)(s32 stream, u8 *obj);

static u8 *p4_53c0_find_type(u32 id)
{
    s32 count;
    s32 i;
    u32 *rec;

    count = *(s32 *)0x007CE8A0;
    rec = (u32 *)0x0095FBE0;
    for (i = 0; i < count; i++) {
        if (id == rec[0]) {
            return (u8 *)(0x0095FBE0 + 0x30 * i);
        }
        rec += 12;
    }
    {
        s32 err[2];

        err[0] = 0x1B7;
        err[1] = p4c_003df590_003d53c0(2);
        p4c_003df4d0_003d53c0(err);
    }
    return (u8 *)0;
}

u8 *func_004b6a40(s32 arg0)
{
    s32 magic;
    s32 id;
    s32 count;
    s32 flags;
    f32 fval;
    u8 *first;
    u8 *type;
    u8 *obj;
    s32 bytes;

    if (p4c_003df360_003d53c0(arg0, &magic, 4) == 0) {
        return (u8 *)0;
    }
    if (magic != 0x100) {
        return (u8 *)0;
    }
    if (p4c_003df360_003d53c0(arg0, &id, 4) == 0) {
        return (u8 *)0;
    }
    first = p4_53c0_find_type((u32)id);
    if (first == (u8 *)0) {
        return (u8 *)0;
    }
    if (p4c_003df360_003d53c0(arg0, &count, 4) == 0) {
        return (u8 *)0;
    }
    if (p4c_003df360_003d53c0(arg0, &flags, 4) == 0) {
        return (u8 *)0;
    }
    if (p4c_003df300_003d53c0(arg0, &fval, 4) == 0) {
        return (u8 *)0;
    }
    type = p4_53c0_find_type((u32)id);
    obj = (u8 *)0;
    if (type != (u8 *)0) {
        bytes = count * *(s32 *)(type + 8);
        obj = (u8 *)(*(P4AllocFn_003d53c0 *)0x00960178)((u32)(*(s32 *)(type + 0x2C) + bytes + 0x18), 0x3001B);
        *(s32 *)(obj + 4) = count;
        *(f32 *)(obj + 0xC) = fval;
        *(s32 *)(obj + 8) = flags;
        *(u8 **)(obj + 0) = type;
        *(u8 **)(obj + 0x10) = obj + 0x18;
        if (*(s32 *)(type + 0x2C) > 0) {
            *(u32 *)(obj + 0x14) = *(u32 *)(obj + 0x10) + (u32)(count * *(s32 *)(type + 8));
        } else {
            *(u32 *)(obj + 0x14) = 0;
        }
    }
    if (obj == (u8 *)0) {
        return (u8 *)0;
    }
    (*(P4ReadFn_003d53c0 *)(first + 0x20))(arg0, obj);
    return obj;
}
