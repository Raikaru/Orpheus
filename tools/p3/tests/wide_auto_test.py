#!/usr/bin/env python3
"""wide_auto_test.py : v0.4.0's "Match the window" (and a hand-written N:M) on a shape that is neither 4:3 nor 16:9 left black and stale squares beside the
4:3 middle. The game has only its 16:9 and 4:3 layouts: both take the nearer one, the presenter's bars do the rest, and the log says which
(wide_auto_test.c, 32 and 64 bit). Run from anywhere; needs clang."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]


def read(name):
    return (ROOT / name).read_text(encoding='utf-8', errors='replace').replace('\r\n', '\n')


def piece(text, head):
    if text.count('\n' + head) != 1:
        return ''   # a tree without the repair is tested too (and is red)
    at = text.index('\n' + head)
    return text[at + 1:text.index('\n}\n', at) + 3]


context = read('src/render/p4gl_context.c')
cut = piece(context, 'static int firstShape(') + piece(context, 'static void updateAspect(SDL_Window *window)\n{')
bad = 0
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / 'cut.inc').write_text(cut, encoding='utf-8', newline='\n')
    for bits in ('-m32', '-m64'):
        exe = str(Path(tmp) / ('wide' + bits))
        subprocess.run(['clang', bits, '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-Wno-unused-variable',
                        '-Wno-unused-but-set-variable', '-I' + tmp, '-I' + str(ROOT / 'include'), '-I' + str(ROOT / 'src/platform/config'),
                        str(ROOT / 'tools/p3/tests/wide_auto_test.c'), str(ROOT / 'src/platform/config/p3_widescreen.c'), '-o', exe, '-lm'], check=True)
        for case in range(int(subprocess.run([exe], capture_output=True, text=True, check=True).stdout)):
            got = subprocess.run([exe, str(case)], capture_output=True, text=True)
            print(got.stdout.split('\n', 1)[1], end='')
            want = got.stdout.split('\n', 1)[0]
            said = re.findall(r'^p3pc: picture shape .*: the (16:9|4:3) layout', got.stderr, re.M)
            log_ok = said == ([] if want == '-' else [want])
            if not log_ok:
                print('FAIL case %d (%d bit): the log says %s, want %s' % (case, 32 if bits == '-m32' else 64, said, want))
            bad += got.returncode != 0 or not log_ok
print('wide auto: one of the game\'s two layouts, and the log says which' if not bad else 'wide auto FAILED (%d cases)' % bad)
sys.exit(1 if bad else 0)
