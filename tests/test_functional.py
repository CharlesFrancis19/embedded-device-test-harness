"""Functional tests against the simulated security panel."""
import pytest

from harness.harness import DeviceErrorResponse


def test_ping(harness):
    assert harness.send_command("PING") == "OK,PONG"


def test_initial_status_is_disarmed(harness):
    status = harness.status()
    assert status["MODE"] == "DISARMED"
    assert status["DOOR"] == "CLOSED"
    assert status["PIR"] == "IDLE"
    assert int(status["BATT"]) >= 20


def test_arm_away_with_correct_pin(harness):
    assert harness.arm("AWAY") == "OK,ARMED_AWAY"
    assert harness.status()["MODE"] == "ARMED_AWAY"


def test_arm_stay_with_correct_pin(harness):
    assert harness.arm("STAY") == "OK,ARMED_STAY"
    assert harness.status()["MODE"] == "ARMED_STAY"


def test_arm_with_wrong_pin_is_rejected(harness):
    with pytest.raises(DeviceErrorResponse):
        harness.arm("AWAY", pin="9999")
    assert harness.status()["MODE"] == "DISARMED"


def test_disarm_after_arm(harness):
    harness.arm("AWAY")
    assert harness.disarm() == "OK,DISARMED"
    assert harness.status()["MODE"] == "DISARMED"


def test_disarm_with_wrong_pin_is_rejected(harness):
    harness.arm("AWAY")
    with pytest.raises(DeviceErrorResponse):
        harness.disarm(pin="0000")
    assert harness.status()["MODE"] == "ARMED_AWAY"


def test_opening_door_while_armed_raises_alarm(harness):
    harness.arm("AWAY")
    harness.send_command("SIM,DOOR,OPEN")
    assert harness.status()["MODE"] == "ALARM"
    harness.disarm()
    assert harness.status()["MODE"] == "DISARMED"


def test_pir_activation_while_armed_raises_alarm(harness):
    harness.arm("AWAY")
    harness.send_command("SIM,PIR,ACTIVE")
    assert harness.status()["MODE"] == "ALARM"


def test_door_open_while_disarmed_does_not_alarm(harness):
    harness.send_command("SIM,DOOR,OPEN")
    status = harness.status()
    assert status["MODE"] == "DISARMED"
    assert status["DOOR"] == "OPEN"


def test_sensor_reads(harness):
    assert harness.read_sensor("DOOR") == "CLOSED"
    assert harness.read_sensor("PIR") == "IDLE"
    assert int(harness.read_sensor("BATT")) == 96


def test_unknown_command_is_an_error(harness):
    with pytest.raises(DeviceErrorResponse):
        harness.send_command("FLY,TO,MOON")


def test_full_session_over_pty_transport(pty_rig):
    """The whole flow must also work over a real PTY (UART-like) link."""
    harness, _device = pty_rig
    assert harness.send_command("PING") == "OK,PONG"
    harness.arm("AWAY")
    harness.send_command("SIM,DOOR,OPEN")
    assert harness.status()["MODE"] == "ALARM"
    harness.disarm()
    assert harness.status()["MODE"] == "DISARMED"
