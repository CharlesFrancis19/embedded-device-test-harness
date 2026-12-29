# Embedded Device Test Harness

A hardware-in-the-loop **style** automated test harness for an embedded
security device (alarm panel), with the device simulated in software so
the full rig runs anywhere — the same structure used on a real bench:
a device under test on a serial link, a host harness speaking the wire
protocol, sensor simulation, fault injection, and a filed test report.

## What it does

- **Simulated device** (`device/simulated_device.py`) — a security
  panel with arm/disarm state (AWAY/STAY), door and PIR sensors, a
  battery gauge and alarm behaviour, running the same request/response
  loop firmware runs over a UART.
- **Serial-style protocol** (`device/protocol.py`) — ASCII frames
  `$<PAYLOAD>*<CRC>\n` with a CRC-8/SMBUS checksum on every frame.
- **Two transports** (`device/transport.py`) — an in-process pipe for
  fast deterministic tests, and a real POSIX **PTY** transport so the
  link behaves like a physical UART (raw mode, no echo).
- **Host harness** (`harness/harness.py`) — sends commands, validates
  every response frame, and converts device misbehaviour into defect
  categories: checksum defects, timeouts, error responses. Includes
  diagnostics such as a **stuck-sensor check** (drive the sensor both
  ways and confirm the reading follows) and a **battery QC check**.
- **Fault injection** — the device exposes a test backdoor
  (`INJECT,BADCRC`, `INJECT,SILENT`, `INJECT,STUCK,PIR`,
  `INJECT,LOWBATT`) so the suite can prove the harness *detects*
  defects instead of passing faulty units.
- **C component** (`c/`) — the CRC-8 and frame validation mirrored in
  C (`crc8.c`) with its own unit check (`test_crc8.c`); the Python
  suite compiles it with gcc and cross-verifies both implementations
  agree bit-for-bit, including the CRC-8/SMBUS catalogue check value
  `crc8("123456789") == 0xF4`.
- **Test report** (`harness/report.py`) — every run can be filed as a
  Markdown bench record: per-case pass/fail plus a defect list.
  `run_bench.py` produces `reports/bench_report.md`.

## Test results

Verified locally (Python 3.12, pytest 9, gcc 13):

```
30 passed
  - protocol: framing, checksum rejection, C unit checks, C/Python cross-check
  - functional: arm/disarm flows, PIN rejection, alarm on door/PIR while armed,
    sensor reads, full session over the PTY transport
  - fault injection: corrupt checksum detected, silent device timeout,
    stuck PIR flagged, low battery flagged, fault clearing
  - reporting: pass/fail recording, report rendering and file output
```

## Running

```bash
pip install -r requirements.txt
python -m pytest        # full suite (compiles the C check automatically)
python run_bench.py     # bench session -> reports/bench_report.md
```

Build the C unit check by hand:

```bash
cd c && gcc -std=c11 -Wall -Wextra -o test_crc8 crc8.c test_crc8.c && ./test_crc8
```

## Protocol example

```
Host:    $ARM,AWAY,1234*<CRC>
Panel:   $OK,ARMED_AWAY*<CRC>
Host:    $STATUS*<CRC>
Panel:   $OK,ARMED_AWAY,DOOR=CLOSED,PIR=IDLE,BATT=96*<CRC>
```
