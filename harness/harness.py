"""Host-side test harness for the simulated embedded device.

Responsibilities a real HIL harness has:
- speak the wire protocol correctly (framing + checksum on every frame),
- fail loudly and precisely when the device misbehaves (bad checksum,
  timeout, error response) — each failure becomes a defect note,
- run named test cases and collect pass/fail results for the report.
"""
import time
from dataclasses import dataclass, field

from device.protocol import FrameError, build_frame, parse_frame

DEFAULT_TIMEOUT = 1.0
BATTERY_MIN_PERCENT = 20  # below this the panel must be flagged in QC


class HarnessError(Exception):
    """Base class for device behaviour the harness counts as a defect."""


class ChecksumDefect(HarnessError):
    pass


class TimeoutDefect(HarnessError):
    pass


class DeviceErrorResponse(HarnessError):
    pass


@dataclass
class CaseResult:
    name: str
    passed: bool
    note: str = ""


@dataclass
class CaseSuite:
    results: list = field(default_factory=list)

    def record(self, name, passed, note=""):
        self.results.append(CaseResult(name, passed, note))

    @property
    def passed_count(self):
        return sum(1 for r in self.results if r.passed)

    @property
    def failed_count(self):
        return len(self.results) - self.passed_count


class DeviceHarness:
    def __init__(self, transport, timeout=DEFAULT_TIMEOUT):
        self.transport = transport
        self.timeout = timeout

    # -- protocol level --------------------------------------------------
    def send_command(self, payload: str) -> str:
        """Send a command payload, return the OK response payload.

        Raises ChecksumDefect / TimeoutDefect / DeviceErrorResponse —
        each maps to a defect category in the test report.
        """
        self.transport.write_frame(build_frame(payload))
        deadline = time.monotonic() + self.timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutDefect(
                    f"no response to {payload!r} within {self.timeout:.1f}s"
                )
            frame = self.transport.read_frame(timeout=remaining)
            if frame is None:
                raise TimeoutDefect(
                    f"no response to {payload!r} within {self.timeout:.1f}s"
                )
            try:
                response = parse_frame(frame)
            except FrameError as exc:
                raise ChecksumDefect(f"bad frame from device: {exc}") from exc
            if response.startswith("ERR"):
                raise DeviceErrorResponse(
                    f"device answered {response!r} to {payload!r}"
                )
            return response

    # -- functional helpers ------------------------------------------------
    def status(self) -> dict:
        response = self.send_command("STATUS")
        fields = {}
        for part in response.split(",")[1:]:
            if "=" in part:
                key, _, value = part.partition("=")
                fields[key] = value
            else:
                fields["MODE"] = part
        return fields

    def arm(self, mode="AWAY", pin="1234"):
        return self.send_command(f"ARM,{mode},{pin}")

    def disarm(self, pin="1234"):
        return self.send_command(f"DISARM,{pin}")

    def read_sensor(self, sensor):
        return self.send_command(f"READ,{sensor}").split(",", 1)[1]

    # -- diagnostics ---------------------------------------------------------
    def check_battery(self, suite: CaseSuite, name="Battery above QC threshold"):
        level = int(self.read_sensor("BATT"))
        ok = level >= BATTERY_MIN_PERCENT
        suite.record(name, ok,
                     "" if ok else f"DEFECT: battery at {level}% "
                                   f"(threshold {BATTERY_MIN_PERCENT}%)")
        return ok

    def check_sensor_not_stuck(self, suite: CaseSuite, sensor="PIR",
                               name="PIR sensor not stuck"):
        """Drive the sensor both ways via the bench simulator and confirm
        the reported reading follows. A reading that never changes is
        the classic stuck-sensor manufacturing defect."""
        self.send_command(f"SIM,{sensor},ACTIVE")
        first = self.read_sensor(sensor)
        self.send_command(f"SIM,{sensor},IDLE")
        second = self.read_sensor(sensor)
        ok = (first, second) == ("ACTIVE", "IDLE")
        suite.record(name, ok,
                     "" if ok else f"DEFECT: {sensor} reading stuck — "
                                   f"stayed {first!r}/{second!r} while "
                                   f"driven ACTIVE then IDLE")
        return ok

    # -- case runner ---------------------------------------------------------
    def run_case(self, suite: CaseSuite, name, fn):
        try:
            fn()
        except HarnessError as exc:
            suite.record(name, False, f"DEFECT: {exc}")
            return False
        except AssertionError as exc:
            suite.record(name, False, f"DEFECT: assertion failed: {exc}")
            return False
        suite.record(name, True)
        return True
