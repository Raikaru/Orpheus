"""What orpheus-mods.exe runs (src/platform/win32/orpheus_mods.c; win_tool.py puts its folder together): the tool in this folder, as the
released program. sys.frozen says so, as the freezer of the Linux program does: `play` then looks for p3pc beside orpheus-mods.exe and not
beside these sources (play.py), and `{python}` of --game-planner is a Python on PATH (cli.py)."""
import os
import sys

sys.frozen = True
sys.argv[0] = sys.executable  # orpheus-mods.exe: the program that loaded this Python
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli  # noqa: E402

sys.exit(cli.main())
