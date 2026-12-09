/* tools/p3/audit_bounds.py: forced into every unit of the census compile (not of the build).
 * Retail's K_Assert is a fault; the decomp calls it as an ordinary function, so clang keeps the path after a failed `K_ASSERT(index < N, line)` and reports the
 * access that follows it. Declared noreturn (unprototyped, so it fits every prototype the headers give it) that path is dead, as it is in the game. */
void K_Assert() __attribute__((noreturn));
