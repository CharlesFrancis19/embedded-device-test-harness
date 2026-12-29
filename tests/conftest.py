"""Fixtures: a simulated device on a fresh transport per test."""
import pytest

from device.simulated_device import SimulatedDevice
from device.transport import PipeTransport, PtyTransport
from harness.harness import DeviceHarness


@pytest.fixture()
def rig():
    host_end, device_end = PipeTransport.pair()
    device = SimulatedDevice(device_end)
    device.start()
    harness = DeviceHarness(host_end)
    yield harness, device
    device.stop()


@pytest.fixture()
def harness(rig):
    return rig[0]


@pytest.fixture()
def pty_rig():
    host_end, device_end = PtyTransport.pair()
    device = SimulatedDevice(device_end)
    device.start()
    harness = DeviceHarness(host_end, timeout=2.0)
    yield harness, device
    device.stop()
