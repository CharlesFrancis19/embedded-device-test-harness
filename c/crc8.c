#include "crc8.h"

#include <string.h>

uint8_t crc8(const uint8_t *data, size_t len) {
    uint8_t crc = 0x00;
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; bit++) {
            if (crc & 0x80) {
                crc = (uint8_t)((crc << 1) ^ 0x07);
            } else {
                crc = (uint8_t)(crc << 1);
            }
        }
    }
    return crc;
}

static int hex_value(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

int frame_is_valid(const char *frame) {
    if (frame == NULL || frame[0] != '$') return 0;
    const char *star = strrchr(frame, '*');
    if (star == NULL) return 0;
    int hi = hex_value(star[1]);
    int lo = hex_value(star[2]);
    if (hi < 0 || lo < 0) return 0;
    uint8_t expected = (uint8_t)((hi << 4) | lo);
    size_t payload_len = (size_t)(star - (frame + 1));
    uint8_t actual = crc8((const uint8_t *)(frame + 1), payload_len);
    return actual == expected;
}
