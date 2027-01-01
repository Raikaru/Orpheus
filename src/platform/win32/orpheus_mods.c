/* orpheus-mods.exe: the mod tool of Orpheus (docs/FIRST-MOD.md) on Windows.
 *
 * The tool is plain files: its own Python sources and data, and CPython's Windows "embeddable package" from python.org (unchanged, signed by
 * the Python Software Foundation), all in the folder orpheus-mods-files beside this program (tools/p3/orpheus_mods/win_tool.py puts them
 * there). Nothing is packed into this program and nothing is unpacked when it starts: it loads python312.dll from that folder and calls
 * Py_Main on boot.py with the arguments it was given, so the console, the exit code and Ctrl+C are Python's own. Nobody needs Python
 * installed, and an installed one is not used.
 *
 * -I: the player's PYTHON* variables, user packages and registry entries are not read (python312._pth says the same of the search path);
 * -B: no __pycache__ is written into the player's folder.
 * The DLLs come from the tool's folder and System32 only, never from this program's own folder: that is the game's folder, where mod loaders
 * leave DLLs of their own (version.dll, say, which python312.dll imports). */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#define PATH_CAP 32768
/* a program folder of this many characters or more: the longest path below it (40 more, and what the loader appends) passes MAX_PATH */
#define DEEP (MAX_PATH - 64)
#define TOOL_FOLDER L"orpheus-mods-files"
#define PYTHON_DLL L"python312.dll" /* the version win_tool.py pins: it refuses a starter that names another */

typedef int (*py_main_fn)(int, wchar_t **);

int _dowildcard = 0; /* the arguments as they were written: the C runtime expands no * or ? (python.exe does not either) */

/* stderr as UTF-8 (a terminal or a script); nothing to do without one. */
static void say(const wchar_t *text)
{
    char utf8[1024];
    int bytes = WideCharToMultiByte(CP_UTF8, 0, text, -1, utf8, (int)sizeof utf8, NULL, NULL);
    DWORD written;

    if (bytes > 1) {
        WriteFile(GetStdHandle(STD_ERROR_HANDLE), utf8, (DWORD)(bytes - 1), &written, NULL);
    }
}

int wmain(int argc, wchar_t **argv)
{
    static wchar_t self[PATH_CAP], full[PATH_CAP], path[PATH_CAP + 8];
    DWORD n = GetModuleFileNameW(NULL, self, PATH_CAP);
    wchar_t *name, **args;
    wchar_t code[12];
    HMODULE python;
    py_main_fn run;
    int i;

    /* absolute, with single backslashes and no . or .. (the \\?\ form below is taken as it is written) */
    n = n > 0 && n < PATH_CAP ? GetFullPathNameW(self, PATH_CAP, full, NULL) : 0;
    name = n > 0 && n < PATH_CAP ? wcsrchr(full, L'\\') : NULL;
    if (name == NULL || (size_t)(name - full) + 64 > PATH_CAP) {
        say(L"orpheus-mods: cannot find its own folder\n");
        return 2;
    }
    name[1] = L'\0';
    /* A deep folder: LoadLibrary, and Python where Windows' long paths are off (the default), open its files only when the path is written
     * \\?\C:\... (\\?\UNC\server\share\... on a share). Other folders are left as they are. */
    if (name - full < DEEP || wcsncmp(full, L"\\\\?\\", 4) == 0) {
        wcscpy(path, full);
    } else if (full[0] == L'\\' && full[1] == L'\\') {
        wcscpy(path, L"\\\\?\\UNC\\");
        wcscat(path, full + 2);
    } else {
        wcscpy(path, L"\\\\?\\");
        wcscat(path, full);
    }
    name = path + wcslen(path);
    wcscpy(name, TOOL_FOLDER L"\\" PYTHON_DLL);
    python = LoadLibraryExW(path, NULL, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    run = python != NULL ? (py_main_fn)(void *)GetProcAddress(python, "Py_Main") : NULL;
    if (run == NULL) {
        DWORD why = GetLastError();

        say(L"orpheus-mods: cannot load " TOOL_FOLDER L"\\" PYTHON_DLL L": Windows error ");
        say(_ultow(why, code, 10));
        say(L"\n");
        return 2;
    }
    wcscpy(name, TOOL_FOLDER L"\\boot.py");

    /* orpheus-mods ARGS -> orpheus-mods -I -B <folder>\boot.py ARGS */
    args = malloc(((size_t)argc + 5) * sizeof *args);
    if (args == NULL) {
        say(L"orpheus-mods: out of memory\n");
        return 2;
    }
    args[0] = argc > 0 ? argv[0] : L"orpheus-mods";
    args[1] = L"-I";
    args[2] = L"-B";
    args[3] = path;
    for (i = 1; i < argc; i++) {
        args[i + 3] = argv[i];
    }
    n = (DWORD)(argc > 0 ? argc : 1) + 3;
    args[n] = NULL;
    return run((int)n, args);
}
