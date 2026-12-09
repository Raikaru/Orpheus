/* Persona 4 retail addresses that survive in port code (tools/p3/check_literals.py reviews every one).
 *
 * Izanagi's port code names retail data by absolute guest address. Persona 3 has the same layout idea (one image at 0x00100000) and none of the
 * same addresses, so a Persona 4 address left in port code is a read or a write into whatever Persona 3 keeps there. Each such literal is one of:
 *
 *   - retargeted: the Persona 3 address, found by evidence (an identical-twin function, a data twin from tools/p3/data, a byte-identical string
 *     or table), recorded in config/p3_literals.tsv;
 *   - a number that is not an address (a mask, a size, a range check), recorded there as `const`;
 *   - P3_PORT_KEY(a): a Persona 4 number the port itself uses as the key of its own host table (the libm coefficient table of ee_dlibm.c); no
 *     retail memory is read or written through it;
 *   - P3_NO_COUNTERPART(a4): Persona 4 data with no Persona 3 counterpart. It is a logged failure: the first use of each site logs a TRAP line
 *     (and stops the run unless P4PC_TRAP_CONTINUE=1, like every other trap), and then yields the guest address of a zeroed port-owned scratch
 *     block, so a read sees zeros and a write cannot reach Persona 3 memory.
 *   - P3_NO_COUNTERPART_SOFT(a4): the same for diagnostics and capture tooling (state dumps, walk scripts, the diag area), which only observe the
 *     game: the first use of each site logs one line and the run goes on (no stop).
 *   - P3_NO_MATCH(a4): a Persona 4 address used only as a compare key (a draw callback, an ordering-table queue): Persona 3 has no such object, so the
 *     key is 0xFFFFFFFF and never matches. A compile-time constant; the code that depends on a family of keys calls p3_note_no_counterpart() once.
 */
#ifndef P4PC_P3_ADDR_H
#define P4PC_P3_ADDR_H

#include <stdint.h>

#define P3_ADDR_STR2(x) #x
#define P3_ADDR_STR(x) P3_ADDR_STR2(x)

/* `site` names the use ("file:line"); the log carries it with the Persona 4 address. */
uint32_t p3_no_counterpart(uint32_t p4_addr, const char *site);

/* Guest address of the scratch block for a Persona 4 address that has no Persona 3 counterpart (logged failure). */
#define P3_NO_COUNTERPART(a4) p3_no_counterpart((uint32_t)(a4), __FILE__ ":" P3_ADDR_STR(__LINE__))

uint32_t p3_no_counterpart_soft(uint32_t p4_addr, const char *site);
#define P3_NO_COUNTERPART_SOFT(a4) p3_no_counterpart_soft((uint32_t)(a4), __FILE__ ":" P3_ADDR_STR(__LINE__))

/* Logs once per `what` that a family of Persona 4 compare keys has no Persona 3 counterpart (see P3_NO_MATCH). */
void p3_note_no_counterpart(const char *what);
#define P3_NO_MATCH(a4) ((uint32_t)(0xFFFFFFFFu + 0u * (uint32_t)(a4)))

/* A Persona 4 number used as the key of port-owned host storage (never an address of retail memory). */
#define P3_PORT_KEY(a) (a)

#endif /* P4PC_P3_ADDR_H */
