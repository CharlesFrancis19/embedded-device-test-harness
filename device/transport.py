"""Transports between the harness (host) and the simulated device.

Two implementations of the same interface, mirroring real bench setups:

- ``PipeTransport``  — an in-process pair of queues. Fast and
  deterministic; used by most of the test suite.
- ``PtyTransport``   — a real POSIX pseudo-terminal pair. The device end
  is a genuine serial-like file descriptor, so framing, buffering and
  line discipline behave like a physical UART link.

Both ends expose ``write_frame(bytes)`` and ``read_frame(timeout)``.
Frames are newline-terminated.
"""
import os
import pty
import queue
import select
import tty


class PipeTransport:
    """One end of an in-process pipe; create linked pairs with .pair()."""

    def __init__(self):
        self._inbox = queue.Queue()
        self._peer = None
        self._closed = False

    @classmethod
    def pair(cls):
        a, b = cls(), cls()
        a._peer, b._peer = b, a
        return a, b

    def write_frame(self, data: bytes):
        if self._peer is not None:
            self._peer._inbox.put(data)

    def read_frame(self, timeout=None):
        try:
            return self._inbox.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self):
        self._closed = True


class PtyTransport:
    """Serial-like transport over a POSIX pseudo-terminal.

    ``PtyTransport.pair()`` returns (host_end, device_end). The device
    end wraps the PTY slave fd, like firmware attached to a UART.
    """

    def __init__(self, fd):
        self._fd = fd
        self._buffer = b""
        os.set_blocking(fd, False)

    @classmethod
    def pair(cls):
        master_fd, slave_fd = pty.openpty()
        # Raw mode on the slave: no echo, no canonical buffering, no
        # \n -> \r\n translation — the link must behave like a UART.
        tty.setraw(slave_fd)
        return cls(master_fd), cls(slave_fd)

    def write_frame(self, data: bytes):
        os.write(self._fd, data)

    def read_frame(self, timeout=None):
        deadline = None if timeout is None else timeout
        while b"\n" not in self._buffer:
            ready, _, _ = select.select([self._fd], [], [], deadline)
            if not ready:
                return None
            chunk = os.read(self._fd, 4096)
            if not chunk:
                return None
            self._buffer += chunk
        line, _, rest = self._buffer.partition(b"\n")
        self._buffer = rest
        return line + b"\n"

    def close(self):
        try:
            os.close(self._fd)
        except OSError:
            pass
