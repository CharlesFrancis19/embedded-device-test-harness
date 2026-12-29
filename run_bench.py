"""Run a full bench session against the simulated device and write a
test report to reports/bench_report.md.

Usage:  python run_bench.py
This is the same flow the pytest suite verifies, presented the way it
would run on a QA bench: connect, run the case list, file the report.
"""
from device.simulated_device import SimulatedDevice
from device.transport import PipeTransport
from harness.harness import CaseSuite, DeviceHarness
from harness.report import write_report


def main():
    host_end, device_end = PipeTransport.pair()
    device = SimulatedDevice(device_end)
    device.start()
    harness = DeviceHarness(host_end)
    suite = CaseSuite()
    try:
        harness.run_case(suite, "Ping responds",
                         lambda: harness.send_command("PING"))
        harness.run_case(suite, "Arm AWAY with correct PIN",
                         lambda: harness.arm("AWAY"))
        def door_alarm_case():
            harness.send_command("SIM,DOOR,OPEN")
            assert harness.status()["MODE"] == "ALARM", \
                "panel did not enter ALARM"

        harness.run_case(suite, "Door open while armed raises ALARM",
                         door_alarm_case)
        harness.run_case(suite, "Disarm with correct PIN",
                         lambda: harness.disarm())
        harness.check_sensor_not_stuck(suite)
        harness.check_battery(suite)
    finally:
        device.stop()
    path = write_report(suite, "reports/bench_report.md")
    print(f"{suite.passed_count} passed, {suite.failed_count} failed "
          f"-> {path}")


if __name__ == "__main__":
    main()
