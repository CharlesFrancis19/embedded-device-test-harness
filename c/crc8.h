#ifndef CRC8_H
#define CRC8_H

#include <stddef.h>
#include <stdint.h>

/* CRC-8/SMBUS: poly 0x07, init 0x00, no reflection, xorout 0x00.
 * Must stay bit-identical to device/protocol.py:crc8 in Python. */
uint8_t crc8(const uint8_t *data, size_t len);

/* Validate a "$<payload>*<CRC>\n" frame. Returns 1 if well-formed and
 * the checksum matches, 0 otherwise. */
int frame_is_valid(const char *frame);

#endif /* CRC8_H */
