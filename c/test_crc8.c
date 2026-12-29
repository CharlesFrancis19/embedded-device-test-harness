/* Unit check for the C checksum/framing code.
 *
 * Build & run (also driven automatically from the Python test suite):
 *   gcc -std=c11 -Wall -Wextra -o test_crc8 crc8.c test_crc8.c && ./test_crc8
 *
 * Prints "C_CHECK <payload> <crc hex>" lines so the Python suite can
 * cross-verify that the C and Python implementations agree bit-for-bit,
 * plus PASS/FAIL lines for the checks asserted inside C itself.
 */
#include <stdio.h>
#include <string.h>

#include "crc8.h"

static int failures = 0;

static void print_check(const char *payload) {
    printf("C_CHECK %s %02X\n", payload,
           crc8((const uint8_t *)payload, strlen(payload)));
}

static void check_frame(const char *frame, int expected_valid) {
    int valid = frame_is_valid(frame);
    if (valid != expected_valid) {
        printf("FAIL frame_is_valid(\"%s\"): expected %d got %d\n", frame,
               expected_valid, valid);
        failures++;
    }
}

int main(void) {
    /* CRC-8/SMBUS standard check value: crc8("123456789") == 0xF4 */
    uint8_t check = crc8((const uint8_t *)"123456789", 9);
    if (check != 0xF4) {
        printf("FAIL crc8(\"123456789\"): expected F4 got %02X\n", check);
        failures++;
    }

    /* Payloads shared with the Python cross-check. */
    print_check("123456789");
    print_check("PING");
    print_check("STATUS");
    print_check("ARM,AWAY,1234");
    print_check("OK,ARMED_AWAY");
    print_check("READ,PIR");

    /* A frame built with this code path must validate... */
    char frame[64];
    const char *payload = "OK,PONG";
    snprintf(frame, sizeof(frame), "$%s*%02X\n", payload,
             crc8((const uint8_t *)payload, strlen(payload)));
    check_frame(frame, 1);

    /* ...a corrupted checksum must be rejected... */
    frame[strlen(frame) - 2] = (frame[strlen(frame) - 2] == '0') ? '1' : '0';
    check_frame(frame, 0);

    /* ...and a frame with no start marker must be rejected. */
    check_frame("OK,PONG*00\n", 0);

    if (failures == 0) {
        printf("C_TESTS PASSED\n");
        return 0;
    }
    printf("C_TESTS FAILED: %d\n", failures);
    return 1;
}
