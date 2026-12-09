# Cross toolchain for the 64-bit Windows build (x86_64-w64-mingw32, UCRT) with llvm-mingw.
#
#   cmake -S . -B build-win64 -G Ninja -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-win64.cmake \
#         -DP4_WIN64_PREFIX=/opt/p4win64 -DP4_DECOMP=... -DP4_RETAIL=...
#
# P4PC_LLVM_MINGW (environment) is the llvm-mingw directory; /opt/llvm-mingw is the default, and
# a toolchain already on PATH is used when that directory does not exist. P4_WIN64_PREFIX holds
# SDL3 and FFmpeg built by ci/win32/build_deps.sh. See docs/platform/windows.md.
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR AMD64)

if(DEFINED ENV{P4PC_LLVM_MINGW})
  set(_p4_llvm "$ENV{P4PC_LLVM_MINGW}")
else()
  set(_p4_llvm "/opt/llvm-mingw")
endif()
if(EXISTS "${_p4_llvm}/bin")
  set(_p4_bin "${_p4_llvm}/bin/")
else()
  set(_p4_bin "")
endif()

# A Windows host (docs/p3/WINDOWS.md) names the tools with their .exe suffix; CMake does not append it to a full path.
set(_p4_exe "")
if(CMAKE_HOST_WIN32)
  set(_p4_exe ".exe")
endif()

set(_p4_triple x86_64-w64-mingw32)
set(CMAKE_C_COMPILER "${_p4_bin}${_p4_triple}-clang${_p4_exe}")
set(CMAKE_ASM_COMPILER "${_p4_bin}${_p4_triple}-clang${_p4_exe}")
set(CMAKE_RC_COMPILER "${_p4_bin}${_p4_triple}-windres${_p4_exe}")
set(CMAKE_AR "${_p4_bin}llvm-ar${_p4_exe}")
set(CMAKE_RANLIB "${_p4_bin}llvm-ranlib${_p4_exe}")
# gen_port.py reads the objects with these (COFF names and relocations).
set(P4_NM "${_p4_bin}llvm-nm${_p4_exe}" CACHE FILEPATH "nm for the target objects")
set(P4_OBJDUMP "${_p4_bin}llvm-objdump${_p4_exe}" CACHE FILEPATH "objdump for the target objects")
set(P4_OBJCOPY "${_p4_bin}llvm-objcopy${_p4_exe}" CACHE FILEPATH "objcopy for the target objects (tools/p3/p4rw_bind.py renames the library's symbols)")

# tools/port64/unit64.py passes its own --target flags (the 64-bit target and the i386 layout oracle): the plain clang of the toolchain, not a triple wrapper.
set(P4_CLANG "${_p4_bin}clang${_p4_exe}" CACHE FILEPATH "clang the 64-bit mirror's rewrite and layout oracle run (tools/port64/unit64.py)")

set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
