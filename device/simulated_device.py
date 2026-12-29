"""Simulated embedded security device (alarm panel) under test.

Runs in a thread, reading framed commands from a transport and writing
framed responses — the same loop real firmware runs over a UART. The
simulation includes arm/disarm state, door and PIR sensors, a battery
gauge, and a test backdoor (SIM / INJECT commands) used by the harness
to set up scenarios and inject faults, exactly like a bench rig with
sensor simulators and fault-injection switches.

Commands (request payload -> response payload):
    PING                      -> OK,PONG
    STATUS                    -> OK,<MODE>,DOOR=<state>,PIR=<state>,BATT=<n>
    ARM,<AWAY|STAY>,<PIN>     -> OK,ARMED_<MODE>        | ERR,BADPIN
    DISARM,<PIN>              -> OK,DISARMED            | ERR,BADPIN
    READ,<DOOR|PIR|BATT>      -> OK,<value>
    SIM,<DOOR|PIR>,<value>    -> OK,SIM   (bench control: drive a sensor)
    INJECT,<fault>            -> OK,INJECTED  (BADCRC | STUCK,PIR | LOWBATT | SILENT | CLEAR)
"""
import threading

from device.protocol import FrameError, build_frame, parse_frame

DEFAULT_PIN = "1234"
LOW_BATTERY_PERCENT = 8


class SimulatedDevice:
    def __init__(self, transport, pin=DEFAULT_PIN):
        self.transport = transport
        self.pin = pin
        self.mode = "DISARMED"          # DISARMED | ARMED_AWAY | ARMED_STAY
        self.alarm = False
        self.door = "CLOSED"            # CLOSED | OPEN
        self.pir = "IDLE"               # IDLE | ACTIVE
        self.battery = 96
        self._faults = set()
        self._pir_stuck_value = None
        self._stop = threading.Event()
        self._thread = None

    # -- lifecycle -------------------------------------------------------
    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self.transport.close()

    # -- main loop ---------------------------------------------------------
    def _loop(self):
        while not self._stop.is_set():
            frame = self.transport.read_frame(timeout=0.1)
            if frame is None:
                continue
            response = self._handle(frame)
            if response is not None:
                self.transport.write_frame(response)

    def _handle(self, frame: bytes):
        # Fault injection: SILENT swallows one command with no reply.
        if "SILENT" in self._faults:
            self._faults.discard("SILENT")
            return None
        try:
            payload = parse_frame(frame)
        except FrameError:
            return self._respond("ERR,BADFRAME")
        parts = payload.split(",")
        cmd, args = parts[0], parts[1:]

        if cmd == "PING":
            return self._respond("OK,PONG")
        if cmd == "STATUS":
            return self._respond(
                f"OK,{self._status_word()},DOOR={self.door},"
                f"PIR={self._pir_reading()},BATT={self.battery}"
            )
        if cmd == "ARM" and len(args) == 2:
            mode, pin = args
            if pin != self.pin:
                return self._respond("ERR,BADPIN")
            if mode not in ("AWAY", "STAY"):
                return self._respond("ERR,BADMODE")
            self.mode = f"ARMED_{mode}"
            self.alarm = False
            return self._respond(f"OK,{self.mode}")
        if cmd == "DISARM" and len(args) == 1:
            if args[0] != self.pin:
                return self._respond("ERR,BADPIN")
            self.mode = "DISARMED"
            self.alarm = False
            return self._respond("OK,DISARMED")
        if cmd == "READ" and len(args) == 1:
            return self._respond(f"OK,{self._read(args[0])}")
        if cmd == "SIM" and len(args) == 2:
            return self._simulate(args[0], args[1])
        if cmd == "INJECT" and args:
            return self._inject(args)
        return self._respond("ERR,UNKNOWN")

    # -- helpers -----------------------------------------------------------
    def _status_word(self):
        return "ALARM" if self.alarm else self.mode

    def _pir_reading(self):
        if self._pir_stuck_value is not None:
            return self._pir_stuck_value
        return self.pir

    def _read(self, sensor):
        if sensor == "DOOR":
            return self.door
        if sensor == "PIR":
            return self._pir_reading()
        if sensor == "BATT":
            return str(self.battery)
        return "ERR,BADSENSOR"

    def _simulate(self, sensor, value):
        if sensor == "DOOR" and value in ("OPEN", "CLOSED"):
            self.door = value
            if value == "OPEN" and self.mode == "ARMED_AWAY":
                self.alarm = True
            return self._respond("OK,SIM")
        if sensor == "PIR" and value in ("IDLE", "ACTIVE"):
            self.pir = value
            if value == "ACTIVE" and self.mode == "ARMED_AWAY":
                self.alarm = True
            return self._respond("OK,SIM")
        return self._respond("ERR,BADSIM")

    def _inject(self, args):
        fault = args[0]
        if fault == "CLEAR":
            self._faults.clear()
            self._pir_stuck_value = None
            if self.battery == LOW_BATTERY_PERCENT:
                self.battery = 96
            return self._respond("OK,CLEARED")
        if fault == "STUCK" and len(args) == 2 and args[1] == "PIR":
            self._pir_stuck_value = "ACTIVE"
            return self._respond("OK,INJECTED")
        if fault == "LOWBATT":
            self.battery = LOW_BATTERY_PERCENT
            return self._respond("OK,INJECTED")
        if fault == "BADCRC":
            # Acknowledge cleanly first; the NEXT response goes out corrupt.
            response = self._respond("OK,INJECTED")
            self._faults.add(fault)
            return response
        if fault == "SILENT":
            self._faults.add(fault)
            return self._respond("OK,INJECTED")
        return self._respond("ERR,BADFAULT")

    def _respond(self, payload: str) -> bytes:
        frame = build_frame(payload)
        if "BADCRC" in self._faults:
            # Corrupt the frame on the wire: flip the last checksum digit.
            self._faults.discard("BADCRC")
            text = frame.decode("ascii")
            replacement = "0" if text[-2] != "0" else "1"
            frame = (text[:-2] + replacement + "\n").encode("ascii")
        return frame
