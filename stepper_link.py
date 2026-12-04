# -*- coding: utf-8 -*-
'''The serial link to the camera stage: the Arduino running
firmware/fluoro_stepper, which drives the stepper motors that move the camera.

The stage is the source of truth for where the camera is. Its jog buttons move
it on their own; the simulator's controls (direction pad, Z rocker, keys, the
web panel, POST /api/position) send it a goal instead of moving the picture
themselves. Either way the board streams its position back while it moves
(every 50 ms), and each report pans the anatomy background, so the picture
moves with the camera rather than jumping ahead of it.

Protocol (see the sketch for the board's side): messages are <...>.
    board -> us:  <Arduino is ready>   <axes xz>   <x y z>  (position, steps)
    us -> board:  <x y z>  (goal, steps)    <?>  (report now)

This module knows nothing about the simulator's state; fluoro_web.py hands it
callbacks. Without pyserial or without a board plugged in it simply waits and
retries, and the simulator runs exactly as it does with no stage.
'''
from __future__ import print_function

import glob
import re
import threading
import time

# ── Calibration ───────────────────────────────────────────────────────────────
# Motor steps per centimetre the camera moves, per axis (X, Y, Z). PLACEHOLDER
# values: jog the stage a known number of steps (the step count is printed in
# the log on each report), measure how far the camera moved, and set
# steps / cm here. The board's own range (X_RANGE etc. in the sketch) is in
# steps; the simulator separately stops the picture at the anatomy's edges.
STEPS_PER_CM = (20.0, 20.0, 20.0)
# Flip an axis's sign if the picture pans the wrong way as the stage moves.
STEPS_SIGN = (1, 1, 1)

BAUD = 115200
# Where to look for the board when no port is given. Uno/Nano/clones show up
# as ttyACM (native USB) or ttyUSB (CH340/FTDI). The Pi's own UARTs (ttyAMA,
# ttyS) are left alone.
PORT_GLOBS = ("/dev/ttyACM*", "/dev/ttyUSB*")
# Retry interval while no board is attached or after it drops off.
RETRY_SEC = 3.0
# Opening the port resets an Uno/Nano; its bootloader takes ~1.5 s before the
# sketch says "ready". If nothing at all has arrived by then, ask with <?>.
READY_WAIT_SEC = 2.5
# A goal the stage has not reached (or reported progress on) for this long is
# forgotten, so a stuck or overridden move cannot hold the controls hostage.
GOAL_TIMEOUT_SEC = 10.0
# Axes assumed when the board does not say: the original sketch never did.
DEFAULT_AXES = "xyz"

_MESSAGE = re.compile(rb"<([^<>]*)>")


def cm_to_steps(axis, cm):
    return int(round(cm * STEPS_PER_CM[axis] * STEPS_SIGN[axis]))


def steps_to_cm(axis, steps):
    return steps / (STEPS_PER_CM[axis] * STEPS_SIGN[axis])


def _open_serial(path):
    import serial  # pyserial (apt: python3-serial); imported here so it stays optional
    return serial.Serial(path, BAUD, timeout=0.1)


class StepperLink(object):
    '''Talks to the stage on its own thread.

    on_position(cm, axes) is called on every position report: cm is (x, y, z)
    in centimetres, axes a (bool, bool, bool) of which axes the stage drives -
    the others are not the stage's and should be left as they are.
    on_status(connected) is called when the stage appears or drops off.
    '''

    def __init__(self, on_position, on_status=None, port="auto",
                 opener=_open_serial, log=print):
        self.on_position = on_position
        self.on_status = on_status or (lambda connected: None)
        self.port = port
        self.opener = opener
        self.log = log
        self.connected = False      # a valid message came in on the open port
        self.axes = tuple(c in DEFAULT_AXES for c in "xyz")
        self.steps = None           # last reported position, in steps
        self._lock = threading.Lock()
        self._ser = None
        self._goal = [None, None, None]       # cm, per axis: a move in flight
        self._goal_dist = [None, None, None]  # steps still to go, last report
        self._goal_at = 0.0
        self._stop = threading.Event()
        self._thread = None

    # ── Called by the simulator ──────────────────────────────────────────────
    def start(self):
        self._thread = threading.Thread(target=self._run, name="stepper",
                                        daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()

    def driven_axes(self):
        '''The axes (0, 1, 2) the stage drives right now; () when it is not
        connected, so every control falls back to moving the picture itself.'''
        if not self.connected:
            return ()
        return tuple(a for a in range(3) if self.axes[a])

    def send_goal_cm(self, goal):
        '''Send the stage to goal: (x, y, z) cm, None for an axis to leave
        where it is. Returns False if there is no stage to send it to.'''
        with self._lock:
            if self._ser is None or not self.connected:
                return False
            here = self.steps or (0, 0, 0)
            out = []
            for a in range(3):
                if goal[a] is None or not self.axes[a]:
                    out.append(here[a])
                    continue
                target = cm_to_steps(a, goal[a])
                out.append(target)
                self._goal[a] = goal[a]
                self._goal_dist[a] = abs(target - here[a])
            self._goal_at = time.monotonic()
            return self._write_locked(("<%d %d %d>\n" % tuple(out)).encode("ascii"))

    def pending_goal(self):
        '''Per axis, the goal (cm) the stage is still driving to, else None.'''
        with self._lock:
            if time.monotonic() - self._goal_at > GOAL_TIMEOUT_SEC:
                self._goal = [None, None, None]
            return list(self._goal)

    # ── Incoming messages ────────────────────────────────────────────────────
    def handle_message(self, msg):
        '''One message from the board, without its < >.'''
        msg = msg.strip()
        if msg == "Arduino is ready":
            self._set_connected()
            return
        if msg.startswith("axes"):
            letters = msg[4:].strip().lower()
            self.axes = tuple(c in letters for c in "xyz")
            self.log("stepper: stage drives %s"
                     % (" ".join(c.upper() for c in letters) or "no axes"))
            self._set_connected()
            return
        parts = msg.split()
        if len(parts) != 3:
            return
        try:
            steps = tuple(int(p) for p in parts)
        except ValueError:
            return
        self._set_connected()
        with self._lock:
            self.steps = steps
            for a in range(3):
                goal = self._goal[a]
                if goal is None:
                    continue
                dist = abs(cm_to_steps(a, goal) - steps[a])
                if dist == 0 or dist >= self._goal_dist[a]:
                    # Arrived - or no closer: stopped at the board's range,
                    # or a button took over and is moving it elsewhere.
                    self._goal[a] = None
                else:
                    self._goal_dist[a] = dist
                    self._goal_at = time.monotonic()
        self.on_position(tuple(steps_to_cm(a, steps[a]) for a in range(3)),
                         self.axes)

    def _set_connected(self):
        if not self.connected:
            self.connected = True
            self.log("stepper: stage connected on %s" % self.port_in_use)
            self.on_status(True)

    # ── The serial thread ───────────────────────────────────────────────────
    port_in_use = None

    def _candidates(self):
        if self.port and self.port != "auto":
            return [self.port]
        found = []
        for pattern in PORT_GLOBS:
            found.extend(sorted(glob.glob(pattern)))
        return found

    def _run(self):
        said_waiting = False
        failed = set()
        while not self._stop.is_set():
            ports = self._candidates()
            if not ports:
                if not said_waiting:
                    self.log("stepper: no stage attached - the controls move "
                             "the picture directly until one is plugged in")
                    said_waiting = True
                self._stop.wait(RETRY_SEC)
                continue
            for path in ports:
                try:
                    ser = self.opener(path)
                except ImportError:
                    self.log("stepper: pyserial is not installed "
                             "(sudo apt install python3-serial) - stage disabled")
                    return
                except Exception as e:  # busy, permissions, gone again
                    if path not in failed:
                        self.log("stepper: cannot open %s: %s" % (path, e))
                        failed.add(path)
                    continue
                failed.discard(path)
                said_waiting = False
                self.port_in_use = path
                try:
                    self._serve(ser)
                except Exception as e:
                    if self.connected:
                        self.log("stepper: lost the stage on %s: %s" % (path, e))
                finally:
                    self._drop(ser)
                if self._stop.is_set():
                    return
            self._stop.wait(RETRY_SEC)

    def _serve(self, ser):
        '''Read messages until the port fails. A port that never says anything
        we understand is given up on after a while (it is not the stage).'''
        with self._lock:
            self._ser = ser
        opened = time.monotonic()
        asked = False
        buf = b""
        while not self._stop.is_set():
            if not self.connected:
                waited = time.monotonic() - opened
                if waited > READY_WAIT_SEC and not asked:
                    with self._lock:
                        self._write_locked(b"<?>\n")
                    asked = True
                if waited > 3 * READY_WAIT_SEC:
                    return
            data = ser.read(getattr(ser, "in_waiting", 0) or 1)
            if not data:
                continue
            buf += data
            end = 0
            for m in _MESSAGE.finditer(buf):
                self.handle_message(m.group(1).decode("ascii", "replace"))
                end = m.end()
            buf = buf[end:]
            if len(buf) > 256:      # garbage with no message in it
                buf = buf[-64:]

    def _write_locked(self, data):
        try:
            self._ser.write(data)
            return True
        except Exception as e:
            self.log("stepper: write failed: %s" % e)
            return False

    def _drop(self, ser):
        with self._lock:
            self._ser = None
            self._goal = [None, None, None]
        try:
            ser.close()
        except Exception:
            pass
        if self.connected:
            self.connected = False
            self.log("stepper: stage disconnected")
            self.on_status(False)
