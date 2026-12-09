/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native CVFS, CRI's file-system layer (subsystem "stm", nadx.h): the handles through which ADXSTM and ADXF read files, and the table of the
 * devices (ROFS volumes, the disc) that serve them.
 *
 * A device is registered by name with a function that returns its interface (a table of function words: +4 entry the error function, +8 file
 * size by name, +16 open, +20 close, +24 seek, +28 tell, +32 request a read, +44 transfer state, +96 whether a device name must be prefixed to a
 * path); the table holds 32 devices (a 12-byte upper-case name each). A file name is `DEVICE:path`; without a device the default device is
 * taken (a one-letter device name is a drive letter and is dropped). An open file is a handle of the pool of 40: the interface, and the
 * device's own handle for the file. Every operation on a handle goes through the interface slot; a NULL handle or an empty slot reports an
 * error through the user's error function (cvFsError) and does nothing.
 * Guest memory: the pool, the device table, the default device name and the error function are retail data (see the NADX_CVFS_* addresses). */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_CVFS_ERROBJ 0x007A08A8u   /* cvfs_errobj: the user error function's object (cvFsCallUsrErrFn takes its address) */
#define NADX_CVFS_POOL 0x00997518u     /* cvfs_obj[40]: {interface, device handle} */
#define NADX_CVFS_TABLE 0x00997658u    /* cvfs_tbl[32]: {interface, name[12]} */
#define NADX_CVFS_DEFDEV 0x00997858u   /* cvfs_defdev[9] */
#define NADX_CVFS_PATHBUF 0x00997868u  /* a scratch path */
#define NADX_CVFS_MSG 0x007C0000u      /* the message strings of the error reports */
#define CVFS_HANDLES 40
#define CVFS_DEVICES 32
#define NAME_MAX_CVFS 297

typedef struct {
    uint32_t vtbl; /* the device's interface */
    uint32_t obj;  /* the device's handle for the file; 0: the slot is free */
} CvfsHandle;

typedef struct {
    uint32_t vtbl;
    char name[12];
} CvfsDevice;

_Static_assert(sizeof(CvfsHandle) == 8 && sizeof(CvfsDevice) == 16, "CVFS layouts");

extern int32_t func_005558e8(void *obj, const char *msg, void *hn);   /* cvFsCallUsrErrFn */
extern void *func_00555c78(const char *name);                          /* getDevice */
extern void func_00555d10(char *s);                                    /* toUpperStr */
extern void func_00556330(char *devbuf);                               /* getDefDev: the default device's name into devbuf */
extern int32_t func_00523ac8(char *buf, const char *fmt, ...);        /* the retail sprintf */

static const char *msg(uint32_t off)
{
    return (const char *)P4_G2H(NADX_CVFS_MSG + off);
}

/* cvFsError(msg) */
int32_t func_00555918(const char *text)
{
    return func_005558e8(P4_GPTR(void, NADX_CVFS_ERROBJ), text, NULL);
}

static void report(uint32_t off)
{
    p3nat_cover("CVFS: an error was reported");
    func_00555918(msg(off));
}

/* A word of a device interface as a function: NULL when empty. */
static void *slot(uint32_t iface, uint32_t byte_off, uint32_t sig)
{
    uint32_t fn = iface ? *(uint32_t *)((uint8_t *)P4_G2H(iface) + byte_off) : 0;

    return fn ? p4_fn_g2h_sig(fn, sig) : NULL;
}

/* ---------------------------------------------------------------- device table */

/* addDevice(name, getif): upper-case the name, ask the device function for its interface and enter it in the first free table slot (a name
 * that is there already keeps its entry). Returns the interface, 0 when the table is full. */
int32_t func_00555ba0(char *name, int32_t getif)
{
    CvfsDevice *tbl = P4_GPTR(CvfsDevice, NADX_CVFS_TABLE);
    uint32_t iface;
    int i;

    func_00555d10(name);
    iface = ((uint32_t(*)(void))p4_fn_g2h_sig((uint32_t)getif, P4_SIG(0, 0, 0, 0, 0, 0, 0, 0)))();
    if (func_00555c78(name) != NULL)
        return (int32_t)iface;
    for (i = 0; i < CVFS_DEVICES && tbl[i].name[0] != 0; i++)
        ;
    if (i == CVFS_DEVICES)
        return 0;
    tbl[i].vtbl = iface;
    memcpy(tbl[i].name, name, strlen(name) + 1);
    return (int32_t)iface;
}

/* cvFsAddDev(name, getif): register a device and hand it the error function. */
int32_t func_00555b10(char *name, int32_t getif)
{
    uint32_t iface;
    void (*entry_err)(uint32_t, void *);

    if (name == NULL) {
        report(0x3990);
        return 0;
    }
    if (getif == 0) {
        report(0x39b8);
        return 0;
    }
    iface = (uint32_t)func_00555ba0(name, getif);
    if (iface == 0) {
        report(0x39e0);
        return 0;
    }
    entry_err = slot(iface, 4, P4_SIG(2, 0, 0, 0, 0, 0, 0, 0));
    if (entry_err)
        entry_err(p4_fn_h2g_sig(func_005558e8, "ippp"), NULL);
    return 0;
}

/* The buffer of the default device's name. */
int32_t func_00555f90(void)
{
    return (int32_t)NADX_CVFS_DEFDEV;
}

/* isNeedDevName(device): whether paths on the device are prefixed with its name (asks the device: slot +96 with 100). */
int32_t func_005576b0(const char *devname)
{
    void *dev = func_00555c78(devname);
    int32_t (*need)(int32_t, int32_t, int32_t, int32_t);

    if (dev == NULL)
        return 0;
    need = slot(P4_H2G(dev), 96, P4_SIG(4, 0, 0, 0, 0, 0, 0, 0));
    return need ? need(0, 100, 0, 0) : 0;
}

/* The path as the device wants it: `device:path` when it needs the prefix. Returns whether it did (the device name defaults to the default
 * device's). */
int32_t func_00557700(char *devname, char *path)
{
    int32_t need;
    char *scratch = P4_GPTR(char, NADX_CVFS_PATHBUF);

    if (devname == NULL)
        devname = P4_GPTR(char, func_00555f90());
    need = func_005576b0(devname);
    if (need == 1) {
        strcpy(scratch, path);
        func_00523ac8(path, msg(0x45b8), devname, scratch);
    }
    return need;
}

/* cvFsOpen's name split: `device:path` into devbuf (upper-cased) and filebuf. A name without a colon is all path; a colon at index 1 is a drive
 * letter and is dropped with its path kept whole. */
int32_t func_005561e8(char *devbuf, char *filebuf, const char *name)
{
    int32_t i = 0, n;

    if (name == NULL)
        return 0;
    if (name[0] != ':') {
        if (name[0] == 0) {
            devbuf[0] = 0;
            memcpy(filebuf, devbuf, strlen(devbuf) + 1);
            devbuf[0] = 0;
            return 0;
        }
        for (;;) {
            devbuf[i] = name[i];
            i++;
            if (i >= NAME_MAX_CVFS || name[i] == ':' || name[i] == 0)
                break;
        }
    }
    if (name[i] == 0) {
        /* no device in the name */
        devbuf[i] = 0;
        memcpy(filebuf, devbuf, strlen(devbuf) + 1);
        devbuf[0] = 0;
        return 0;
    }
    devbuf[i] = 0;
    i++;
    if (i == 2) {
        devbuf[0] = 0;
        i = 0;
    }
    for (n = i; n < NAME_MAX_CVFS && name[n] != 0; n++)
        filebuf[n - i] = name[n];
    filebuf[n - i] = 0;
    func_00555d10(devbuf);
    return 0;
}

/* variousProc(devbuf, filebuf, name): the interface of the device that serves a split name. With no device in the name the default device is
 * used; a device that wants prefixed paths gets one. Falls back to the default device when the named one does not exist (the path is then the
 * whole name). NULL when there is none. */
int32_t func_00555fa0(char *devbuf, char *filebuf, const char *name)
{
    void *dev;

    if (devbuf[0] == 0) {
        func_00556330(devbuf);
        if (devbuf[0] == 0)
            return 0;
    }
    func_00557700(devbuf, filebuf);
    dev = func_00555c78(devbuf);
    if (dev != NULL)
        return (int32_t)P4_H2G(dev);
    func_00556330(devbuf);
    dev = func_00555c78(devbuf);
    if (dev == NULL)
        return 0;
    strcpy(filebuf, name);
    return (int32_t)P4_H2G(dev);
}

/* allocCvFsHn: the first free handle of the pool, NULL when all 40 are open. */
int32_t func_00556170(void)
{
    CvfsHandle *pool = P4_GPTR(CvfsHandle, NADX_CVFS_POOL);
    int i;

    for (i = 0; i < CVFS_HANDLES && pool[i].obj != 0; i++)
        ;
    return i == CVFS_HANDLES ? 0 : (int32_t)P4_H2G(&pool[i]);
}

/* A handle goes back to the pool. */
void func_005561d8(void *hn)
{
    CvfsHandle *h = hn;

    h->vtbl = 0;
    h->obj = 0;
}

/* cvFsOpen(name, a1, a2): split the name, find the device, take a handle and let the device open the file (a1 and a2 go to the device: the
 * directory list and the access mode). Returns the handle, 0 on any failure after reporting it. */
int32_t func_00556048(const char *name, void *a1, int32_t a2)
{
    char devbuf[304], filebuf[304];
    CvfsHandle *h;
    uint32_t iface;
    int32_t (*open)(const char *, void *, int32_t);

    if (name == NULL) {
        report(0x3a80);
        return 0;
    }
    func_005561e8(devbuf, filebuf, name);
    if (filebuf[0] == 0) {
        report(0x3a80);
        return 0;
    }
    h = P4_G2H((uint32_t)func_00556170());
    if (h == NULL) {
        report(0x3aa0);
        return 0;
    }
    iface = (uint32_t)func_00555fa0(devbuf, filebuf, name);
    h->vtbl = iface;
    if (iface == 0) {
        func_005561d8(h);
        report(0x3ae8);
        return 0;
    }
    open = slot(iface, 16, P4_SIG(3, 0, 1, 1, 0, 0, 0, 0));
    if (open == NULL) {
        func_005561d8(h);
        report(0x3b08);
        return 0;
    }
    h->obj = (uint32_t)open(filebuf, a1, a2);
    if (h->obj == 0) {
        func_005561d8(h);
        report(0x3b20);
        return 0;
    }
    return (int32_t)P4_H2G(h);
}

/* The operations on an open handle: through the interface slot, with the device's own handle. */
int32_t func_00556398(void *hn)   /* cvFsClose */
{
    CvfsHandle *h = hn;
    void (*close)(uint32_t);

    if (h == NULL) {
        report(0x3b38);
        return 0;
    }
    close = slot(h->vtbl, 20, P4_SIG(1, 0, 0, 0, 0, 0, 0, 0));
    if (close == NULL) {
        report(0x3b58);
        return 0;
    }
    close(h->obj);
    func_005561d8(h);
    return 0;
}

int32_t func_00556410(void *hn)   /* cvFsTell */
{
    CvfsHandle *h = hn;
    int32_t (*tell)(uint32_t);

    if (h == NULL) {
        report(0x3b70);
        return 0;
    }
    tell = slot(h->vtbl, 28, P4_SIG(1, 0, 0, 0, 0, 0, 0, 0));
    if (tell == NULL) {
        report(0x3b90);
        return 0;
    }
    return tell(h->obj);
}

int32_t func_00556478(void *hn, int32_t off, int32_t whence)   /* cvFsSeek */
{
    CvfsHandle *h = hn;
    int32_t (*seek)(uint32_t, int32_t, int32_t);

    if (h == NULL) {
        report(0x3ba8);
        return 0;
    }
    seek = slot(h->vtbl, 24, P4_SIG(3, 0, 0, 0, 0, 0, 0, 0));
    if (seek == NULL) {
        report(0x3bc8);
        return 0;
    }
    return seek(h->obj, off, whence);
}

int32_t func_005564e0(void *hn, int32_t nsct, void *buf)   /* cvFsReqRd */
{
    CvfsHandle *h = hn;
    int32_t (*reqrd)(uint32_t, int32_t, void *);

    if (h == NULL) {
        report(0x3be0);
        return 0;
    }
    reqrd = slot(h->vtbl, 32, P4_SIG(3, 0, 0, 0, 1, 0, 0, 0));
    if (reqrd == NULL) {
        report(0x3c00);
        return 0;
    }
    return reqrd(h->obj, nsct, buf);
}

int32_t func_00556668(void *hn)   /* cvFsGetStat: 3 (error) when there is no handle or slot */
{
    CvfsHandle *h = hn;
    int32_t (*getstat)(uint32_t);

    if (h == NULL) {
        report(0x3c90);
        return 3;
    }
    getstat = slot(h->vtbl, 44, P4_SIG(1, 0, 0, 0, 0, 0, 0, 0));
    if (getstat == NULL) {
        report(0x3cb0);
        return 3;
    }
    return getstat(h->obj);
}

/* The size in bytes of a file by name, from its device (slot +8 with the path part of the name). */
int32_t func_005566d0(const char *name)
{
    char devbuf[304], filebuf[304];
    uint32_t iface;
    int32_t (*fsize)(const char *);

    if (name == NULL) {
        report(0x3cd0);
        return 0;
    }
    func_005561e8(devbuf, filebuf, name);
    if (filebuf[0] == 0) {
        report(0x3cd0);
        return 0;
    }
    iface = (uint32_t)func_00555fa0(devbuf, filebuf, name);
    if (iface == 0)
        report(0x3d20);
    fsize = slot(iface, 8, P4_SIG(1, 0, 1, 0, 0, 0, 0, 0));
    if (fsize == NULL) {
        report(0x3d48);
        return 0;
    }
    return fsize(filebuf);
}
