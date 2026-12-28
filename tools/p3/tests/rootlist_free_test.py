#!/usr/bin/env python3
"""Two places where the game reads a block it has just freed, both on the way through a fusion. Retail and a player's build read what the free left there;
with the heap check's filling each was a wild pointer and the program crashed (found on a long climb, in the game's own code):
  1. the fusion root menu finishes by looking at its list node after the sequence manager freed it (Velvet Room, Fuse Personas, Normal Spread);
  2. the fusion effect's pool lives inside one of its own contexts and reads its second context after freeing the first (the end of every fusion).

Real code: nmSequence.c, nmlist.c and the functions cut out of fclCombine.c and fclCombineEffect.c (the files do not compile by themselves), with the
"fusion-free" rows of config/mirror_fixes_late.txt. Without the rows the test has to fail, and with either one taken out too. 32 bit.
  rootlist_free_test.py [--before]      from the repository root; P4_DECOMP or ./decomp"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[3]
here = Path(__file__).resolve().parent
dec = Path(os.environ.get('P4_DECOMP', root / 'decomp'))
read = lambda p: p.read_text(encoding='utf-8', errors='surrogateescape')
MENU = 'src/Event/Fcl/fclCombine.c'
EFF = 'src/Event/Fcl/fclCombineEffect.c'
UNITS = ['src/nmSequence.c', 'src/nmlist.c', MENU, EFF]
HEAD = '#include "nmSequence.h"\n#include "Event/Fcl/fclCombineTypes.h"\nextern NmContext* gFclCombineContext;\n'
rows = [r for r in (l.rstrip('\r').split('\t') for l in read(root / 'config/mirror_fixes_late.txt').split('\n')) if len(r) > 3 and r[3].startswith('fusion-free:')]
assert len(rows) == 2, 'rootlist_free_test: a fusion-free row is gone'
un = lambda s: s.replace('\\n', '\n').replace('\\t', '\t')
FLAGS = [os.environ.get('CC', 'clang'), '-m32', '-std=gnu89', '-O1', '-g', '-w', '-fno-strict-aliasing', '-ferror-limit=0', '-Wno-error=incompatible-pointer-types',
         '-Wno-int-conversion', '-Wno-return-mismatch', '-Wno-implicit-function-declaration', '-ffunction-sections', '-fdata-sections', '-fms-extensions',
         '-fno-builtin', '-I' + str(root / 'include'), '-I' + str(dec / 'include'), '-I' + str(dec / 'src')]


def build(tmp, name, use):
    objs = []
    for unit in UNITS:
        text = read(dec / unit).replace('\r\n', '\n')
        if unit == MENU:
            start = text.index('s32 fclCombineRootListIsDone(FclListRef* list)\n{')
            text = HEAD + text[start:text.index('\n}\n', start) + 3]
        if unit == EFF:
            head = '#include "nmSequence.h"\n#include "Yajima/y_misc_internal.h"\nvoid fclCmbEffItemCreateCallback(void); void fclCmbEffItemDestroyCallback(void);\n'
            parts = []
            for sig in ('FclCmbEffPool *fclCmbEffPoolCreate(void)\n{', 'void fclCmbEffPoolDestroy(FclCmbEffPool *pool)\n{'):
                start = text.index(sig)
                parts.append(text[start:text.index('\n}\n', start) + 3])
            text = head + ''.join(parts)
        for r in use:
            # the generator pastes fclCombine.c into fclFacility.c (config/unity_parts.txt), so the menu's row names that unit
            if (unit == MENU and r[0] == 'src/Event/Fcl/fclFacility.c') or unit == r[0] == EFF:
                assert text.count(un(r[1])) == 1, 'rootlist_free_test: the row does not fit'
                text = text.replace(un(r[1]), un(r[2]))
        c = Path(tmp, name + '-' + Path(unit).name)
        c.write_text(text.replace('typedef int (*code)(...);', 'typedef int (*code)();'), encoding='utf-8', errors='surrogateescape')
        objs.append(str(c)[:-2] + '.o')
        subprocess.run(FLAGS + ['-I' + str((dec / unit).parent), '-c', str(c), '-o', objs[-1]], check=True, cwd=root)
    exe = str(Path(tmp, name))
    subprocess.run(FLAGS + [str(here / 'rootlist_free_test.c')] + objs + ['-no-pie', '-Wl,--gc-sections,--allow-multiple-definition', '-o', exe], check=True, cwd=root)
    return subprocess.run([exe], timeout=60, stdout=subprocess.PIPE, encoding='utf-8')


with tempfile.TemporaryDirectory() as tmp:
    r = build(tmp, 'before', [])
    print('without the rows: rc %d\n%s' % (r.returncode, r.stdout.strip()))
    if '--before' in sys.argv:
        sys.exit(r.returncode != 0)
    if r.returncode == 0:
        sys.exit('rootlist_free_test: the test does not see the faults')
    for i, row in enumerate(rows):
        r = build(tmp, 'without%d' % i, [x for x in rows if x is not row])
        print('without row %d (%s): rc %d' % (i + 1, row[0].split('/')[-1], r.returncode))
        if r.returncode == 0:
            sys.exit('rootlist_free_test: nothing misses this row')
    r = build(tmp, 'after', rows)
    print('with the rows: rc %d\n%s' % (r.returncode, r.stdout.strip()))
    sys.exit(r.returncode != 0)
