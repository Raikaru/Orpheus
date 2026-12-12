# The x64 build's guards over the rewritten mirror and the port's objects (tools/p3/x64_guards.py, docs/p3/WINDOWS.md "x64 guards"): the rewriter's census
# (config/port64w_census.txt), no fused multiply-add (config/no_fma.json), the undefined behaviour the matching C leaves in the mirror (config/uninit_expected.txt,
# config/fall_off_allow.txt) and the CRT boundary (config/crt_host_adapters.json). They run before p3pc links, after every object exists, and skip themselves when
# nothing they read has changed.
#
#   P3_X64_GUARDS    ON (default): run them; OFF: not at all
#   P3_CENSUS_CHECK  off | report (default: the counts move with every change of the mirror, the ABI table or the rewriter; a reviewer refreshes the baseline with
#                    `python tools/p3/gen_x64_config.py --build <build dir>`) | fail
#   P3_NOFMA_GUARD   fail (default: no fused instruction today) | warn
#   P3_UB_GUARD      fail (default: the findings of the first run are allowlisted) | warn
#   P3_CRT_GUARD     off | report (default: one finding today, asinf has no native body) | fail
if(P4_PORT64)
  option(P3_X64_GUARDS "run the x64 census, no-FMA, UB and CRT guards before p3pc links (tools/p3/x64_guards.py)" ON)
  # Android (arm64): its own census baseline (the NDK's clang 18: the counts that read the layout oracle depend on the compiler's major), and the UB guard only warns until its allowlist
  # (config/uninit_expected.txt, written for the Windows build's clang) has been reviewed against this compiler: the no-FMA guard, which is the one that matters on AArch64, fails.
  set(P3_CENSUS_BASELINE "${CMAKE_SOURCE_DIR}/config/port64w_census.txt")
  set(P3_UB_GUARD_DEFAULT "fail")
  if(P4_ANDROID64)
    set(P3_CENSUS_BASELINE "${CMAKE_SOURCE_DIR}/config/port64android_census.txt")
    set(P3_UB_GUARD_DEFAULT "warn")
  elseif(P4_LINUX64)
    # Linux x86-64: its own census baseline (the image's clang 19, LP64: the layout oracle's counts and the 64-bit-word rules differ from win64's), reviewed row by row against win64's and Android's (docs/platform/linux.md);
    # the UB guard warns until config/uninit_expected.txt (written for llvm-mingw's clang 23) has been reviewed against this compiler, like Android's; the no-FMA guard fails.
    set(P3_CENSUS_BASELINE "${CMAKE_SOURCE_DIR}/config/port64l_census.txt")
    set(P3_UB_GUARD_DEFAULT "warn")
  endif()
  set(P3_CENSUS_CHECK "report" CACHE STRING "rewriter rule counts against the target's baseline (config/port64w_census.txt, config/port64android_census.txt, config/port64l_census.txt): off | report | fail")
  set(P3_NOFMA_GUARD "fail" CACHE STRING "fused multiply-add in the port's objects: fail | warn")
  set(P3_UB_GUARD "${P3_UB_GUARD_DEFAULT}" CACHE STRING "uninitialised reads and bodies that fall off their end in the mirror: fail | warn")
  set(P3_CRT_GUARD "report" CACHE STRING "the mirror's CRT and host externals: off | report | fail")
  if(P3_X64_GUARDS)
    file(GENERATE OUTPUT "${P4_GEN}/guard-mirror-objects.txt" CONTENT "$<JOIN:${P4_PORT64_OBJS},\n>\n")
    file(GENERATE OUTPUT "${P4_GEN}/guard-native-objects.txt"
      CONTENT "$<JOIN:$<TARGET_OBJECTS:p3port>;$<TARGET_OBJECTS:p3portee>;${P4RW_RAW_OBJS2};${P4RWC_OBJS2},\n>\n")
    file(GENERATE OUTPUT "${P4_GEN}/guard-definitions.txt"
      CONTENT "$<JOIN:$<TARGET_OBJECTS:p3port>;$<TARGET_OBJECTS:p3portee>;$<TARGET_OBJECTS:p3pc>;${P4RW_OBJECTS},\n>\n")
    add_custom_command(TARGET p3pc PRE_LINK
      COMMAND "${P4_PYTHON}" "${CMAKE_SOURCE_DIR}/tools/p3/x64_guards.py"
              --gen "${P4_GEN}" --units-dir "${P4_G64}/units" --decomp "${P4_DECOMP}" --clang "${P4_CLANG}" --nm "${P4_NM}" --objdump "${P4_OBJDUMP}"
              --mirror-objects "${P4_GEN}/guard-mirror-objects.txt" --native-objects "${P4_GEN}/guard-native-objects.txt" --definitions "${P4_GEN}/guard-definitions.txt"
              ${P4_HOST_LIB_ARGS} --census "${P3_CENSUS_CHECK}" --census-baseline "${P3_CENSUS_BASELINE}" --nofma "${P3_NOFMA_GUARD}" --ub "${P3_UB_GUARD}" --crt "${P3_CRT_GUARD}"
              --stamp "${P4_GEN}/x64-guards.ok"
      VERBATIM COMMENT "x64 guards: census, no-FMA, UB, CRT")
    set_property(TARGET p3pc APPEND PROPERTY LINK_DEPENDS "${CMAKE_SOURCE_DIR}/tools/p3/x64_guards.py" "${P3_CENSUS_BASELINE}"
      "${CMAKE_SOURCE_DIR}/config/no_fma.json" "${CMAKE_SOURCE_DIR}/config/uninit_expected.txt" "${CMAKE_SOURCE_DIR}/config/fall_off_allow.txt")
  endif()
endif()
