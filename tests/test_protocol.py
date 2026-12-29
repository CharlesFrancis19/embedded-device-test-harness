"""Protocol tests: framing, checksum, and the C cross-check."""
import subprocess
from pathlib import Path

import pytest

from device.protocol import FrameError, build_frame, crc8, parse_frame

C_DIR = Path(__file__).resolve().parent.parent / "c"


def test_crc8_standard_check_value():
    # CRC-8/SMBUS catalogue check value for the ASCII string "123456789"
    assert crc8(b"123456789") == 0xF4


def test_frame_roundtrip():
    frame = build_frame("STATUS")
    assert frame.startswith(b"$STATUS*")
    assert frame.endswith(b"\n")
    assert parse_frame(frame) == "STATUS"


def test_parse_frame_rejects_corrupted_checksum():
    frame = bytearray(build_frame("PING"))
    frame[-2] = ord("0") if frame[-2] != ord("0") else ord("1")
    with pytest.raises(FrameError):
        parse_frame(bytes(frame))


def test_parse_frame_rejects_missing_start_marker():
    with pytest.raises(FrameError):
        parse_frame(b"PING*00\n")


def test_device_rejects_bad_checksum_frame(rig):
    harness, _device = rig
    bad = bytearray(build_frame("PING"))
    bad[-2] = ord("0") if bad[-2] != ord("0") else ord("1")
    harness.transport.write_frame(bytes(bad))
    frame = harness.transport.read_frame(timeout=1.0)
    assert frame is not None, "device did not respond to bad frame"
    assert parse_frame(frame) == "ERR,BADFRAME"


@pytest.fixture(scope="module")
def c_binary(tmp_path_factory):
    out = tmp_path_factory.mktemp("cbuild") / "test_crc8"
    result = subprocess.run(
        ["gcc", "-std=c11", "-Wall", "-Wextra", "-o", str(out),
         str(C_DIR / "crc8.c"), str(C_DIR / "test_crc8.c")],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, f"gcc failed:\n{result.stderr}"
    return out


def test_c_unit_checks_pass(c_binary):
    result = subprocess.run([str(c_binary)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout
    assert "C_TESTS PASSED" in result.stdout


def test_c_and_python_crc8_agree(c_binary):
    result = subprocess.run([str(c_binary)], capture_output=True, text=True)
    checked = 0
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "C_CHECK":
            payload, c_crc = parts[1], int(parts[2], 16)
            assert crc8(payload.encode("ascii")) == c_crc, (
                f"CRC mismatch for {payload!r}: C={c_crc:02X} "
                f"Python={crc8(payload.encode('ascii')):02X}"
            )
            checked += 1
    assert checked >= 5, "C program reported too few cross-check payloads"
