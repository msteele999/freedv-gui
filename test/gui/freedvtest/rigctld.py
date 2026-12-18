"""A radio for FreeDV to control during tests: Hamlib's rigctld serving its
"Dummy" rig, which FreeDV reaches as a "NET rigctl" radio.

    with Rigctld() as radio:
        # FreeDV set up with /Hamlib/RigNameStr = Rigctld.RIG_NAME and
        # /Hamlib/SerialPort = radio.address
        ...
        assert radio.frequency() == 14236000
"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time


class RigctldError(Exception):
    pass


def find_rigctld():
    """Returns where rigctld is: $RIGCTLD, on the PATH or (with Hamlib having
    been built along with FreeDV) in the build folder. None if it isn't."""
    candidates = [os.environ.get("RIGCTLD"), shutil.which("rigctld"),
                  os.path.join(os.getcwd(), "external", "dist", "bin", "rigctld")]
    for candidate in candidates:
        if candidate and os.access(candidate, os.X_OK):
            return candidate
    return None


class _NoReply(RigctldError):
    pass


class Rigctld:
    """Runs rigctld for the duration of a "with" block."""

    RIG_NAME = "Hamlib NET rigctl"

    def __init__(self):
        self._process = None
        self.port = None
        self._log_file = None
        self._diagnostics = []

    @property
    def address(self):
        return "127.0.0.1:%d" % self.port

    def __enter__(self):
        program = find_rigctld()
        if program is None:
            raise RigctldError("rigctld was not found")

        # A port that's free now is one that it can have.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        try:
            self.start(program)
        except Exception:
            # __exit__ isn't called if __enter__ fails. Preserve that failure
            # while also collecting a failed child's status and output.
            try:
                self.stop()
            except Exception as error:
                self._diagnostics.append("cleanup failed: %s" % error)
            self._print_diagnostics()
            raise
        return self

    def start(self, program=None):
        """Starts rigctld (again, after stop())."""
        # A regular temporary file cannot fill a pipe and stall the child.
        # Read it only after the process exits, so seeking cannot disturb its
        # shared output-file offset. Keep only a bounded tail for diagnostics.
        try:
            self._log_file = tempfile.TemporaryFile()
        except OSError as error:
            self._diagnostics.append("output capture unavailable: %s" % error)
            self._log_file = None
        self._process = subprocess.Popen(
            # (Some versions don't answer whether the radio's transmitting
            # unless told how it's keyed.)
            [program or find_rigctld(), "-m", "1", "-P", "RIG", "-T", "127.0.0.1", "-t", str(self.port)],
            stdout=self._log_file if self._log_file is not None else subprocess.DEVNULL,
            stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 15
        while True:
            try:
                self.command("f")
                return
            except (OSError, RigctldError):
                if self._process.poll() is not None:
                    raise RigctldError("rigctld exited with code %d" % self._process.returncode)
                if time.monotonic() > deadline:
                    self.stop()
                    raise RigctldError("rigctld did not start listening")
                time.sleep(0.2)

    def stop(self):
        """Stops rigctld, as if the radio had been turned off or unplugged."""
        if self._process is not None:
            before = self._process.poll()
            if before is None:
                self._process.kill()
            self._diagnostics.append("port=%s exit_before_cleanup=%r" % (self.port, before))
            # Diagnostic cleanup must not add an unbounded wait.
            self._process.wait(timeout=5)
            status = self._process.returncode
            self._diagnostics.append(
                "port=%s exit_after_cleanup=%r" % (self.port, status))
            self._process = None
        if self._log_file is not None:
            try:
                self._log_file.seek(0, os.SEEK_END)
                size = self._log_file.tell()
                self._log_file.seek(max(0, size - 32768))
                self._diagnostics.append("rigctld output (last 32768 bytes of %d):\n%s" % (
                    size, self._log_file.read(32768).decode(errors="replace")))
            except OSError as error:
                self._diagnostics.append("output capture could not be read: %s" % error)
            finally:
                try:
                    self._log_file.close()
                except OSError as error:
                    self._diagnostics.append("output capture could not be closed: %s" % error)
                self._log_file = None
        self._diagnostics = self._diagnostics[-8:]

    def _print_diagnostics(self):
        print("----- rigctld failure diagnostics -----\n%s\n-------------------------" %
              "\n".join(self._diagnostics), file=sys.stderr, flush=True)

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.stop()
        except Exception as error:
            if exc_type is None:
                self._print_diagnostics()
                raise
            # Never replace an assertion/protocol failure with diagnostic cleanup.
            self._diagnostics.append("cleanup failed: %s" % error)
        if exc_type is not None:
            self._print_diagnostics()
        return False

    def command(self, text):
        """Sends rigctld a command of its own (see its manual), separately
        from FreeDV's connection to it, and returns the lines of its reply."""
        # It doesn't always take kindly to a second visitor straight away,
        # and can be slow to answer while FreeDV's asking it things too (its
        # stand-in radio takes its time over each question).
        for attempt in range(5):
            try:
                return self._command(text)
            except (OSError, _NoReply):
                if attempt == 4:
                    raise
                time.sleep(0.3)

    def _command(self, text):
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as connection:
            connection.sendall(text.encode() + b"\n")
            connection.settimeout(3)
            reply = b""
            try:
                while not reply.endswith(b"\n") or (text[0].isupper() and b"RPRT" not in reply):
                    data = connection.recv(4096)
                    if not data:
                        break
                    reply += data
                    if not text[0].isupper():
                        # Replies to queries are complete once nothing more arrives.
                        connection.settimeout(0.3)
            except socket.timeout:
                pass
        lines = reply.decode(errors="replace").split()
        if not lines:
            raise _NoReply("No reply from rigctld to '%s'" % text)
        if lines[0] == "RPRT" and lines[-1] != "0":
            raise RigctldError("rigctld replied '%s' to '%s'" % (" ".join(lines), text))
        return lines

    def frequency(self):
        """Returns the frequency that the radio is on, in Hz."""
        return int(float(self.command("f")[0]))

    def set_frequency(self, frequency_hz):
        """Changes frequency, as turning the radio's dial would."""
        self.command("F %d" % frequency_hz)

    def mode(self):
        return self.command("m")[0]

    def transmitting(self):
        return self.command("t")[0] != "0"
