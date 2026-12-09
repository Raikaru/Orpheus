cmake_minimum_required(VERSION 3.20)
project(p3pc C)

# Orpheus: a native Persona 3 FES (SLUS_216.21) port, built like Izanagi builds Persona 4: the decomp's C, mirrored and compiled
# for the host, plus a native platform layer; every function with no native body links to a logged trap.
# docs/p3/M1-REPORT.md says what this tree builds today. Izanagi's Persona 4 build is in the Izanagi repository.
#
# Numbered owner fragments retain command and source order.
file(GLOB _p3_source_modules CONFIGURE_DEPENDS "${CMAKE_CURRENT_LIST_DIR}/cmake/p3/*.cmake")
list(SORT _p3_source_modules)
foreach(_p3_source_module IN LISTS _p3_source_modules)
  include("${_p3_source_module}" NO_POLICY_SCOPE)
endforeach()
unset(_p3_source_module)
unset(_p3_source_modules)
