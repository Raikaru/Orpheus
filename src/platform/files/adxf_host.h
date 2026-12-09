#ifndef P4PC_PLATFORM_FILES_ADXF_HOST_H
#define P4PC_PLATFORM_FILES_ADXF_HOST_H

#include <stddef.h>
#include <stdint.h>

/* PC-speed VFS window handles. Accepted reads remain busy until the next
 * scheduler frame boundary; CRI/ROFS callers retain their normal publication
 * steps. Volume 0 is the main volume and volume 1 is BTL. */
typedef struct {
    signed char used;
    signed char stat;
    short pad;
    int fd;
    long long base;
    long long size;
    long long pos;
    int completion_alarm;
} P4AdxfHandle;
void p4pc_cdvd_set_dir(const char *dir, int volume);
const char *p4pc_cdvd_dir(int volume);
const char *p4pc_cdvd_dir_of_blob(const void *blob, int *volume);
void *func_0053c910(const char *name, int mode);
void func_0053cdd0(void *handle);
int func_0053d9e0(void *handle);
int func_0053d968(void *handle);
int func_0053d380(void *handle, int sectors, void *buffer);
int func_0053db90(void *handle);
void *func_0056c888(void);
void *func_0056c8b8(void);
void func_00566778(void);
int func_005667d0(const char *fname);
int func_005668b8(const char *fname, int *size);
int func_00566cb8(const char *fname);
void *func_005665d0(const char *fname, void *dir, int rw);
void func_005666e0(void *handle);
int p4only_func_004f85c0(void *handle, int pos, int type);
int func_00565d78(void *handle);
int func_00566708(void *handle, int sectors, void *buffer);
void func_00566750(void *handle);
int func_0056c9b8(void *handle);
int func_00566050(void *handle);
int func_0056ca38(const char *dirname);
int func_00566c20(const char *name, void *info, int count);
int func_0056cbb8(void *handle, int option, int a, int b);
void p4pc_adxf_cancel(P4AdxfHandle *h);
void func_0053b5d0(int command, int phase, int a, int b, int c);
int func_0053b5a8(int bytes);
int func_0053b6b0(unsigned int ptid, void *ptinfo);
int p4pc_adxf_resolve_name(const char *name, const void *blob, char *out, size_t cap);
void *p4pc_rofs_open_window(const char *fname, void *dir, int start, int length);
void p4pc_rofs_close_window(void *handle);
int func_0053dbf8(unsigned int ptid, int member);
int func_0053dd98(int ptid, int member, char *name, int *dir, int *start, int *length);
void *func_0053df28(int ptid);
void *func_0053ccc0(int ptid, int member);
int p3dup_func_0053dbc8(void *handle);
int p4pc_adxf_read(P4AdxfHandle *h, int sectors, void *buffer);
int p3dup_func_0053d3d8(void *handle, int sectors, void *buffer);
int func_0053c198(void);
int func_0053bef0(int ptid, int parent, int member, const char *fname, void *dir, int start, int length,
                  unsigned char *ptinfo, unsigned char *work, int work_size, int type);
int func_0053bc38(int ptid, const char *fname, void *dir, unsigned char *ptinfo, unsigned char *work, int work_size);
int func_0053b8d0(int ptid, const char *fname, void *dir, unsigned char *ptinfo);
int func_0053b868(int ptid, const char *fname, void *dir, unsigned char *ptinfo);
int func_0053c2f0(int ptid);
int func_0053c2a0(int ptid);
int func_0053c268(int ptid);
int func_0053b250(void);
int func_0053b2a0(void);
int func_0053b220(void);
int func_0053b278(void);
int func_0053b318(const char *name, const char *image, void *arg);
int func_0053b2c0(const char *name, const char *dir, void *arg);
void func_0053b528(const char *name);
int func_0053b4f8(const char *name);
#endif
