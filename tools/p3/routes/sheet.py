"""sheet.py TAG NAME,NAME,... OUT.png [COLS]: a contact sheet (half-size frames, COLS wide, default 3) of the shots `remote-TAG_NAME.png` that a probe run brought back to <shots> (docs/p3/INPUT-SCRIPTS.md \"Daily life\"); a missing shot is a black frame."""
import os, sys
from PIL import Image
tag = sys.argv[1]; names = sys.argv[2].split(','); out = sys.argv[3]; cols = int(sys.argv[4]) if len(sys.argv) > 4 else 3
ims = []
for n in names:
    try:
        ims.append(Image.open(os.path.join(os.environ.get('ORPHEUS_SHOTS', os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), 'orpheus-shots')), 'remote-%s_%s.png' % (tag, n))).convert('RGB'))
    except Exception as e:
        ims.append(Image.new('RGB', (640, 448)))
w, h = ims[0].size
rows = (len(ims) + cols - 1) // cols
sheet = Image.new('RGB', (w // 2 * cols, h // 2 * rows))
for i, im in enumerate(ims):
    sheet.paste(im.resize((w // 2, h // 2)), ((i % cols) * (w // 2), (i // cols) * (h // 2)))
sheet.save(out)
