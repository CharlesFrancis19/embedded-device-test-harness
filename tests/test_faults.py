"""Fault-injection tests: the harness must DETECT device defects.

Each test injects a fault through the device's test backdoor and then
verifies the harness surfaces it — a harness that passes a faulty
device is worse than no harness at all.
"""
import pytest

from harness.harness import (
    CaseSuite,
    ChecksumDefect,
    DeviceHarness,
    TimeoutDefect,
)


def test_corrupt_checksum_is_detected(harness):
    harness.send_command("INJECT,BADCRC")
    with pytest.raises(ChecksumDefect):
        harness.send_command("PING")


def test_silent_device_causes_timeout(rig):
    base_harness, _device = rig
    fast = DeviceHarness(base_harness.transport, timeout=0.3)
    fast.send_command("INJECT,SILENT")
    with pytest.raises(TimeoutDefect):
        fast.send_command("PING")
    # device recovers for the following command
    assert fast.send_command("PING") == "OK,PONG"


def test_stuck_pir_sensor_is_flagged(harness):
    suite = CaseSuite()
    harness.send_command("INJECT,STUCK,PIR")
    assert harness.check_sensor_not_stuck(suite) is False
    assert suite.failed_count == 1
    assert "stuck" in suite.results[0].note.lower()


def test_healthy_pir_sensor_passes_stuck_check(harness):
    suite = CaseSuite()
    assert harness.check_sensor_not_stuck(suite) is True
    assert suite.passed_count == 1


def test_low_battery_is_flagged(harness):
    suite = CaseSuite()
    harness.send_command("INJECT,LOWBATT")
    assert harness.check_battery(suite) is False
    assert "8%" in suite.results[0].note


def test_healthy_battery_passes_check(harness):
    suite = CaseSuite()
    assert harness.check_battery(suite) is True


def test_faults_can_be_cleared(harness):
    suite = CaseSuite()
    harness.send_command("INJECT,LOWBATT")
    harness.send_command("INJECT,CLEAR")
    assert harness.check_battery(suite) is True
    assert int(harness.read_sensor("BATT")) == 96
