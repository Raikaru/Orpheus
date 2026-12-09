/* Retail formatter entry shared by ordinary and guest-mask varargs callers. */
#ifndef P4PC_EE_STDIO_H
#define P4PC_EE_STDIO_H
#include <stdarg.h>
#include <stddef.h>
#include <stdio.h>
int p4pc_ee_vsnprintf(char *, size_t, const char *, unsigned, va_list);
int p4pc_ee_vfprintf(FILE *, const char *, unsigned, va_list);
/* The game's debug TTY (printf / scePrintf): the formatter above on stdout, flushed; with P4PC_TTY_FLIP=1 each line is stamped "[f<flip>] " (ee_printf.c). */
int p4pc_tty_vprintf(const char *, unsigned, va_list);
#endif
