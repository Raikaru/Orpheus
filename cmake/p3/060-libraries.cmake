if(P4_WIN32 OR P4_WIN64)
  set(P4_WIN_PREFIX "${P4_WIN32_PREFIX}")
  if(P4_WIN64)
    set(P4_WIN_PREFIX "${P4_WIN64_PREFIX}")
  endif()
  # SDL3 and FFmpeg were built for the target by ci/win32/build_deps.sh (shared: DLLs next to the exe, import libraries here).
  find_library(P4_SDL3_LIB NAMES SDL3 PATHS "${P4_WIN_PREFIX}/lib" NO_DEFAULT_PATH REQUIRED)
  set(P4_LIBM_LIB "")
  find_library(P4_AVCODEC_LIB NAMES avcodec PATHS "${P4_WIN_PREFIX}/lib" NO_DEFAULT_PATH REQUIRED)
  find_library(P4_AVUTIL_LIB NAMES avutil PATHS "${P4_WIN_PREFIX}/lib" NO_DEFAULT_PATH REQUIRED)
  find_library(P4_SWSCALE_LIB NAMES swscale PATHS "${P4_WIN_PREFIX}/lib" NO_DEFAULT_PATH REQUIRED)
  find_path(P4_FFMPEG_INC libavcodec/avcodec.h PATHS "${P4_WIN_PREFIX}/include" NO_DEFAULT_PATH REQUIRED)
  include_directories(SYSTEM "${P4_WIN_PREFIX}/include")
  # Names the host provides for gen_port's tables step: the UCRT and mingw-w64 runtime, SDL3 and FFmpeg, from their import libraries.
  # Win32 API imports (`_name@N`, `__imp__name`) are always host.
  execute_process(COMMAND "${CMAKE_C_COMPILER}" -print-file-name=libucrt.a OUTPUT_VARIABLE P4_UCRT_LIB OUTPUT_STRIP_TRAILING_WHITESPACE)
  execute_process(COMMAND "${CMAKE_C_COMPILER}" -print-file-name=libmingwex.a OUTPUT_VARIABLE P4_MINGWEX_LIB OUTPUT_STRIP_TRAILING_WHITESPACE)
  execute_process(COMMAND "${CMAKE_C_COMPILER}" -print-file-name=libmingw32.a OUTPUT_VARIABLE P4_MINGW32_LIB OUTPUT_STRIP_TRAILING_WHITESPACE)
  # Every library the exe links by name must be listed here, or its functions become trap stubs that shadow them.
  execute_process(COMMAND "${CMAKE_C_COMPILER}" -print-file-name=libwinpthread.a OUTPUT_VARIABLE P4_WINPTHREAD_LIB OUTPUT_STRIP_TRAILING_WHITESPACE)
  execute_process(COMMAND "${CMAKE_C_COMPILER}" -print-libgcc-file-name OUTPUT_VARIABLE P4_BUILTINS_LIB OUTPUT_STRIP_TRAILING_WHITESPACE)
  set(P4_HOST_LIB_ARGS --host-lib "${P4_UCRT_LIB}" --host-lib "${P4_MINGWEX_LIB}" --host-lib "${P4_MINGW32_LIB}"
    --host-lib "${P4_BUILTINS_LIB}" --host-lib "${P4_WINPTHREAD_LIB}" --host-lib "${P4_SDL3_LIB}" --host-lib "${P4_AVCODEC_LIB}"
    --host-lib "${P4_SWSCALE_LIB}" --host-lib "${P4_AVUTIL_LIB}")
  set(P4_GEN_TOOL_ARGS --coff --nm "${P4_NM}" --objdump "${P4_OBJDUMP}")
  if(P4_WIN64)
    # x86-64 COFF has no symbol prefix; the tables are the 64-bit model's (--ptr64, with the ABI table: 075-port64.cmake)
    set(P4_GEN_TOOL_ARGS --ptr64 --coff64 --nm "${P4_NM}" --objdump "${P4_OBJDUMP}")
    # (not kernel32 and the other system import libraries as host libraries: the PS2 kernel's CreateThread, ExitThread, GetThreadId ... would be taken for
    # the Win32 functions of those names; the port's own Win32 calls are `__imp_` references, which the tables step treats as the host's)
    list(APPEND P4_HOST_LIB_ARGS --host-name __ImageBase)
    # Win32 functions the port calls through plain (not `__imp_`) references, because their headers do not declare them dllimport
    foreach(_p4_w32 CreateToolhelp32Snapshot Module32First Module32Next RtlCaptureStackBackTrace)
      list(APPEND P4_HOST_LIB_ARGS --host-name ${_p4_w32})
    endforeach()
  endif()
  # tools/p3/p4rw_bind.py: the same COFF reading, objcopy for the symbol renames, the host libraries' names instead of the Linux libc's
  set(P4_RW_BIND_ARGS --coff --nm "${P4_NM}" --objcopy "${P4_OBJCOPY}" ${P4_HOST_LIB_ARGS})
  if(P4_WIN64)
    set(P4_RW_BIND_ARGS --coff64 --nm "${P4_NM}" --objcopy "${P4_OBJCOPY}" ${P4_HOST_LIB_ARGS})
  endif()
  # The loader exe links the ps2ram section; every exe that maps PS2 memory calls this.
  function(p4_ps2_exe target)
    if(P4_PS2RAM_SRC)
      target_sources(${target} PRIVATE "${P4_PS2RAM_SRC}")
    endif()
    target_link_options(${target} PRIVATE ${P4_PS2RAM_LINK_FLAGS})
  endfunction()
  # DLLs the exe loads, next to it.
  file(GLOB P4_WIN32_DLLS "${P4_WIN_PREFIX}/bin/*.dll")
  foreach(dll IN LISTS P4_WIN32_DLLS)
    get_filename_component(dllname "${dll}" NAME)
    list(APPEND P4_DLL_COPIES "${CMAKE_BINARY_DIR}/${dllname}")
    add_custom_command(OUTPUT "${CMAKE_BINARY_DIR}/${dllname}"
      COMMAND "${CMAKE_COMMAND}" -E copy_if_different "${dll}" "${CMAKE_BINARY_DIR}/${dllname}"
      DEPENDS "${dll}" VERBATIM)
  endforeach()
  add_custom_target(p4_dlls ALL DEPENDS ${P4_DLL_COPIES})
elseif(P4_ANDROID64)
  # SDL3 and FFmpeg for the ABI, built by ci/android/build_deps.sh into P4_ANDROID_PREFIX/<abi> (shared libraries; the Java side of SDL is packaged by android/). Host names for the tables
  # step: bionic's libc, libm, libdl and liblog stubs of the NDK sysroot, the compiler runtime, SDL3 and FFmpeg.
  set(P4_ANDROID_PREFIX "/android-cache/deps" CACHE PATH "ci/android/build_deps.sh output (per-ABI subdirectories)")
  set(P4_ABI_PREFIX "${P4_ANDROID_PREFIX}/${ANDROID_ABI}")
  # the NDK toolchain re-roots find_* under its sysroot: NO_CMAKE_FIND_ROOT_PATH keeps these absolute
  find_library(P4_SDL3_LIB NAMES SDL3 PATHS "${P4_ABI_PREFIX}/lib" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
  set(P4_LIBM_LIB "")
  find_library(P4_AVCODEC_LIB NAMES avcodec PATHS "${P4_ABI_PREFIX}/lib" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
  find_library(P4_AVUTIL_LIB NAMES avutil PATHS "${P4_ABI_PREFIX}/lib" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
  find_library(P4_SWSCALE_LIB NAMES swscale PATHS "${P4_ABI_PREFIX}/lib" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
  find_path(P4_FFMPEG_INC libavcodec/avcodec.h PATHS "${P4_ABI_PREFIX}/include" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
  include_directories(SYSTEM "${P4_ABI_PREFIX}/include")
  set(P4_HOST_LIB_ARGS)
  foreach(lib c m dl log)
    execute_process(COMMAND "${CMAKE_C_COMPILER}" --target=${CMAKE_C_COMPILER_TARGET} -print-file-name=lib${lib}.so
      OUTPUT_VARIABLE P4_NDK_${lib} OUTPUT_STRIP_TRAILING_WHITESPACE)
    list(APPEND P4_HOST_LIB_ARGS --host-lib "${P4_NDK_${lib}}")
  endforeach()
  list(APPEND P4_HOST_LIB_ARGS --host-lib "${P4_SDL3_LIB}" --host-lib "${P4_AVCODEC_LIB}" --host-lib "${P4_SWSCALE_LIB}" --host-lib "${P4_AVUTIL_LIB}"
    --host-name atexit --host-name at_quick_exit --host-name pthread_atfork) # bionic's libc_nonshared.a defines these, libc.so exports none
  # the compiler runtime's 64-bit helpers (__udivti3 for the EE float integer path ...), which the clang driver links statically into libmain
  execute_process(COMMAND "${CMAKE_C_COMPILER}" --target=${CMAKE_C_COMPILER_TARGET} -print-libgcc-file-name OUTPUT_VARIABLE P4_BUILTINS_LIB OUTPUT_STRIP_TRAILING_WHITESPACE)
  list(APPEND P4_HOST_LIB_ARGS --host-lib "${P4_BUILTINS_LIB}")
  # Native crash traces use the NDK unwinder, linked by the clang driver.
  execute_process(COMMAND "${CMAKE_C_COMPILER}" --target=${CMAKE_C_COMPILER_TARGET} -print-file-name=libunwind.a
    OUTPUT_VARIABLE P4_NDK_UNWIND OUTPUT_STRIP_TRAILING_WHITESPACE)
  list(APPEND P4_HOST_LIB_ARGS --host-lib "${P4_NDK_UNWIND}")
  get_filename_component(P4_NDK_BIN "${CMAKE_C_COMPILER}" DIRECTORY)
  set(P4_NM "${P4_NDK_BIN}/llvm-nm" CACHE FILEPATH "nm for the target objects")
  set(P4_OBJDUMP "${P4_NDK_BIN}/llvm-objdump" CACHE FILEPATH "objdump for the target objects")
  set(P4_OBJCOPY "${P4_NDK_BIN}/llvm-objcopy" CACHE FILEPATH "objcopy for the target objects (tools/p3/p4rw_bind.py renames the library's symbols)")
  set(P4_CLANG "${CMAKE_C_COMPILER}" CACHE FILEPATH "clang the 64-bit mirror's rewrite and layout oracle run (tools/port64/unit64.py)")
  set(P4_GEN_TOOL_ARGS --ptr64 --arm64 --pic --nm "${P4_NM}" --objdump "${P4_OBJDUMP}")
  set(P4_RW_BIND_ARGS --nm "${P4_NM}" --objcopy "${P4_OBJCOPY}" ${P4_HOST_LIB_ARGS})
  function(p4_ps2_exe target)
  endfunction()
else()
  # Host SDL3 for the pad and window and FFmpeg for the movie picture decode. The build is 32-bit, so the libraries come from the
  # i386 multiarch directory (NO_DEFAULT_PATH); the headers are the shared /usr/include copy.
  find_library(P4_SDL3_LIB NAMES SDL3 PATHS /usr/lib/i386-linux-gnu /usr/lib32 NO_DEFAULT_PATH REQUIRED)
  find_library(P4_LIBM_LIB NAMES libm.so.6 PATHS /usr/lib/i386-linux-gnu /usr/lib32 NO_DEFAULT_PATH REQUIRED)
  find_library(P4_AVCODEC_LIB NAMES avcodec PATHS /usr/lib/i386-linux-gnu /usr/lib32 NO_DEFAULT_PATH REQUIRED)
  find_library(P4_AVUTIL_LIB NAMES avutil PATHS /usr/lib/i386-linux-gnu /usr/lib32 NO_DEFAULT_PATH REQUIRED)
  find_library(P4_SWSCALE_LIB NAMES swscale PATHS /usr/lib/i386-linux-gnu /usr/lib32 NO_DEFAULT_PATH REQUIRED)
  find_path(P4_FFMPEG_INC libavcodec/avcodec.h PATHS /usr/include/i386-linux-gnu /usr/include REQUIRED)
  set(P4_HOST_LIB_ARGS --host-lib "${P4_LIBC32}" --host-lib "${P4_LIBM_LIB}" --host-lib "${P4_SDL3_LIB}"
    --host-lib "${P4_AVCODEC_LIB}" --host-lib "${P4_SWSCALE_LIB}" --host-lib "${P4_AVUTIL_LIB}")
  # dev: more host libraries the mirror may call (a sanitizer runtime archive: -DP3_HOST_EXTRA_LIBS=/path/libclang_rt.ubsan_standalone-i386.a, docs/p3/bug-classes.md class 22)
  set(P3_HOST_EXTRA_LIBS "" CACHE STRING "dev: extra host libraries (a ';'-separated list of files) for the tables step")
  foreach(_p3_hl IN LISTS P3_HOST_EXTRA_LIBS)
    list(APPEND P4_HOST_LIB_ARGS --host-lib "${_p3_hl}")
  endforeach()
  set(P3_HOST_EXTRA_NAMES "" CACHE STRING "dev: extra host function names (a ';'-separated list) that a port source calls and the linker supplies (ld --wrap: __real_H_Malloc)")
  foreach(_p3_hn IN LISTS P3_HOST_EXTRA_NAMES)
    list(APPEND P4_HOST_LIB_ARGS --host-name "${_p3_hn}")
  endforeach()
  set(P4_GEN_TOOL_ARGS)
  set(P4_RW_BIND_ARGS)
  function(p4_ps2_exe target)
  endfunction()
endif()
set(P4_FFMPEG_LIBS ${P4_AVCODEC_LIB} ${P4_SWSCALE_LIB} ${P4_AVUTIL_LIB})
