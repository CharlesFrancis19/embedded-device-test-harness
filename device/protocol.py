"""Serial-style wire protocol shared by the simulated device and the harness.

Frame format (UART-style, ASCII, line terminated):

    $<PAYLOAD>*<CRC>\n

- PAYLOAD is a comma-separated command/response, e.g. ``ARM,AWAY,1234``
  or ``OK,ARMED_AWAY``.
- CRC is a CRC-8/SMBUS checksum (polynomial 0x07, init 0x00) of the
  payload bytes, written as two uppercase hex digits.

The same checksum is implemented in C in ``c/crc8.c`` and cross-checked
by the test suite, mirroring how firmware and test tooling must agree
on framing on real hardware.
"""


def crc8(data: bytes) -> int:
    """CRC-8/SMBUS: poly 0x07, init 0x00, no reflection, xorout 0x00."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def build_frame(payload: str) -> bytes:
    checksum = crc8(payload.encode("ascii"))
    return f"${payload}*{checksum:02X}\n".encode("ascii")


class FrameError(Exception):
    """Raised when a frame is malformed or its checksum does not match."""


def parse_frame(frame: bytes) -> str:
    """Validate a frame and return its payload. Raises FrameError."""
    try:
        text = frame.decode("ascii").strip()
    except UnicodeDecodeError as exc:
        raise FrameError(f"frame is not ASCII: {frame!r}") from exc
    if not text.startswith("$"):
        raise FrameError(f"frame missing start marker '$': {text!r}")
    if "*" not in text:
        raise FrameError(f"frame missing checksum separator '*': {text!r}")
    payload, _, crc_hex = text[1:].rpartition("*")
    if len(crc_hex) != 2:
        raise FrameError(f"checksum must be 2 hex digits: {text!r}")
    try:
        expected = int(crc_hex, 16)
    except ValueError as exc:
        raise FrameError(f"checksum is not hex: {text!r}") from exc
    actual = crc8(payload.encode("ascii"))
    if actual != expected:
        raise FrameError(
            f"checksum mismatch: frame says {expected:02X}, "
            f"computed {actual:02X} for payload {payload!r}"
        )
    return payload
