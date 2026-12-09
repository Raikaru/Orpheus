"""genpages.py N [PFX] [timeout]: N unrolled 'look at the page, shot, Cross' blocks for a probe route (a `shot` name cannot be computed in a route).
leaves for ^done when no page or choice comes within the timeout and for ^ctl when control is back."""
import sys
n = int(sys.argv[1]); pfx = sys.argv[2] if len(sys.argv) > 2 else "P"; to = sys.argv[3] if len(sys.argv) > 3 else "900"
for i in range(1, n + 1):
    print("wait msg_ready or choice_ready or control timeout=%s else=done" % to)
    print("goto ctl if control")
    print("shot %s%02d" % (pfx, i))
    print("log PAGE %s%02d" % (pfx, i))
    print("press cross")
    print("sleep 24")
