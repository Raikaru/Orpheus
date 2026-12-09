#include "adxf_host.h"
/*
 * ADXF file-server device wrappers (retail libadxe code1_004c, 0x0053B220..0x0053B528). kwlnInitSubsystems
 * calls func_0053b220 to register the "ROFS" device with the CRI virtual file system (CVFS), then
 * func_0053b2c0 four times, once per disc volume (VOL, BGM, BTL, ENV), in a loop that repeats until it
 * returns 0, and func_0053b4f8 once to detach the first.
 *
 * Retail opens the volume's CVM image ("CDV:/data.cvm") through the CDV CVFS device (a CD read), then adds
 * it to the ROFS device as a volume (CVFS option calls into the ROFS driver). The host has no CD or ROFS
 * driver: the VFS (vfs.c) already indexes the disc's five CVM containers, so attaching a volume reduces to
 * checking that its image is on the disc (func_0053b318) and detaching to nothing (func_0053b528). The
 * device registration is kept: it goes through the CVFS add-device function (func_00555b10, the CRI lane's)
 * with the host ROFS interface of rofs_host.c.
 *
 * Each retail public function is the same shape: take the SVM lock (func_0053b598, a no-op in retail),
 * call the unlocked body, release (func_0053b5a0, a no-op).
 */
#include <stdio.h>
#include <string.h>

#include "p4pc/gmem.h"
#include "vfs.h"
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation is p3dup_<name>. */
int func_0053b278();
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation of each is p3dup_<name>. */
int func_0053b2a0(void);
int func_0053b4f8(const char *name);

extern void func_0053b598(void);
extern void func_0053b5a0(void);
extern int func_00555b10(char *name, uint32_t interface, int arg);
extern int func_00555d70(const char *name);
#define p4_rofs_name ((char *)P4_G2H(0x007C1AD8u)) /* D_007C1AD8: "ROFS", retail rodata */

#define ADXF_ERR_PRM (-3)

/* 0x0053B250: registers the "ROFS" device with its interface. */
int func_0053b250(void)
{
    return func_00555b10(p4_rofs_name, p4_fn_h2g_sig((const void *)func_0056c888, "p"), 0);
}

/* 0x0053B2A0: removes the "ROFS" device. */
int p3dup_func_0053b2a0(void)
{
    return func_00555d70(p4_rofs_name);
}

/* 0x0053B220: registers the device under the lock. */
int func_0053b220(void)
{
    int result;

    func_0053b598();
    result = func_0053b250();
    func_0053b5a0();
    return result;
}

/* 0x0053B278: removes the device under the lock. */
int p3dup_func_0053b278(void)
{
    int result;

    func_0053b598();
    result = func_0053b2a0();
    func_0053b5a0();
    return result;
}

/* 0x0053B318: attaches volume `name` (VOL, BGM, BTL, ENV) from the CVM image path `image` ("CDV:/data.cvm") to the
 * ROFS device. -3 for a null argument or the ROFS device itself (retail's checks); the host returns 0 when
 * the image is on the disc and -1 when it is not (kwlnInitSubsystems then asks again). */
int func_0053b318(const char *name, const char *image, void *arg)
{
    const char *base;
    long long size;
    int isDir;
    static char reported[16];

    (void)arg;
    if (name == NULL || image == NULL) {
        return ADXF_ERR_PRM;
    }
    if (strcmp(name, p4_rofs_name) == 0) {
        return ADXF_ERR_PRM;
    }
    base = strrchr(image, '/');
    base = base != NULL ? base + 1 : (strchr(image, ':') != NULL ? strchr(image, ':') + 1 : image);
    if (vfs_stat(base, &isDir, &size) != 0 || isDir) {
        if (reported[(unsigned char)name[0] & 15] == 0) {
            reported[(unsigned char)name[0] & 15] = 1;
            fprintf(stderr, "p4pc: ADXF volume %s: image %s is not on the disc\n", name, image);
        }
        return -1;
    }
    /* The mount (retail 0x004f8740): the volume becomes a CVFS device of its own name, so "VOL:NAME" is
     * served by the ROFS interface; a name over 8 characters is refused. */
    if (strlen(name) > 8) {
        return -1;
    }
    func_00555b10((char *)name, p4_fn_h2g_sig((const void *)func_0056c8b8, "p"), 0);
    return 0;
}

/* 0x0053B2C0: func_0053b318 under the lock. */
int func_0053b2c0(const char *name, const char *dir, void *arg)
{
    int result;

    func_0053b598();
    result = func_0053b318(name, dir, arg);
    func_0053b5a0();
    return result;
}

/* 0x0053B528: detaches a volume: the VFS keeps all volumes, so nothing is released. */
void func_0053b528(const char *name)
{
    (void)name;
}

/* 0x0053B4F8: func_0053b528 under the lock. */
int p3dup_func_0053b4f8(const char *name)
{
    func_0053b598();
    func_0053b528(name);
    func_0053b5a0();
    return 0;
}
