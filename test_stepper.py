# -*- coding: utf-8 -*-
'''Tests for the stepper stage link (stepper_link.py) and how fluoro_web.py
follows it. No hardware: a FakeBoard plays the part of the Arduino running
firmware/fluoro_stepper - it takes goals, steps toward them a few steps per
read, streams position reports, and can be "jogged" like its buttons.

    python3 test_stepper.py          # exits non-zero if anything fails
'''
import re
import sys
import threading
import time

import numpy as np

import fluoro_web as f
import stepper_link as sl

PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print("  %-58s %s%s" % (name, "PASS" if ok else "FAIL",
                            "" if ok else "   <- " + str(detail)))


def wait_for(cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


class FakeBoard(object):
    '''The sketch's behaviour over a fake serial port.'''

    def __init__(self, axes="x", speed=40, boot=True, newline=True):
        self.axes = [c in axes for c in "xyz"]
        self.speed = speed          # steps per read() call
        self.nl = b"\n" if newline else b""
        self.pos = [0, 0, 0]
        self.target = [0, 0, 0]
        self.writes = []
        self.out = bytearray()
        self.lock = threading.Lock()
        self.closed = False
        self.fail = False
        if boot:
            self._say(b"<Arduino is ready>")
            self._say(b"<axes " + axes.encode() + b">")
            self._report()

    def _say(self, msg):
        self.out += msg + self.nl

    def _report(self):
        self._say(("<%d %d %d>" % tuple(self.pos)).encode())

    @property
    def in_waiting(self):
        return len(self.out)

    def read(self, n):
        if self.fail:
            raise IOError("device disconnected")
        with self.lock:
            moved = False
            for a in range(3):
                d = self.target[a] - self.pos[a]
                if d:
                    self.pos[a] += max(-self.speed, min(self.speed, d))
                    moved = True
            if moved:
                self._report()
            if not self.out:
                data = b""
            else:
                data = bytes(self.out[:n])
                del self.out[:n]
        if not data or moved:
            time.sleep(0.01)    # like the real stage: reports come ~every 50 ms
        return data

    def write(self, data):
        with self.lock:
            self.writes.append(data)
            m = re.match(rb"<(-?\d+) (-?\d+) (-?\d+)>", data)
            if m:
                for a in range(3):
                    if self.axes[a]:
                        self.target[a] = int(m.group(a + 1))
            elif data.startswith(b"<?>"):
                self._say(b"<axes " + bytes(c for c, on in zip(b"xyz", self.axes) if on) + b">")
                self._report()

    def jog(self, axis, steps):
        '''A held jog button: the stage moves, the goal is dropped.'''
        with self.lock:
            self.pos[axis] += steps
            self.target[axis] = self.pos[axis]
            self._report()

    def close(self):
        self.closed = True


def make_link(board, **kw):
    positions = []
    link = sl.StepperLink(lambda cm, axes: positions.append(cm), port="fake",
                          opener=lambda path: board, log=lambda *a: None, **kw)
    return link, positions


print("\n1. Units")
check("5 cm on X is 100 steps at 20 steps/cm", sl.cm_to_steps(0, 5.0) == 100)
check("steps -> cm round trip", abs(sl.steps_to_cm(1, sl.cm_to_steps(1, -12.35)) + 12.35) < 0.05)


print("\n2. The link on its own")
board = FakeBoard(axes="x")
link, positions = make_link(board)
link.start()
check("connects on the boot messages", wait_for(lambda: link.connected))
check("learns the wired axes from <axes x>", wait_for(lambda: link.axes == (True, False, False)))
check("drives only X", link.driven_axes() == (0,))
check("goal is sent as steps", link.send_goal_cm((5.0, 3.0, None))
      and board.writes[-1] == b"<100 0 0>\n", board.writes[-1:])
check("goal is pending while the stage moves",
      link.pending_goal()[0] == 5.0 and link.pending_goal()[1] is None)
check("position streams in until the stage arrives",
      wait_for(lambda: positions and positions[-1][0] == 5.0), positions[-3:])
check("several reports on the way (the picture moves with it)",
      len([p for p in positions if 0 < p[0] < 5.0]) >= 2, positions)
check("goal is cleared on arrival", wait_for(lambda: link.pending_goal()[0] is None))
board.jog(0, -60)
check("a jog button's move is reported", wait_for(lambda: positions[-1][0] == 2.0), positions[-1:])
link.send_goal_cm((10.0, None, None))
time.sleep(0.02)
board.jog(0, -500)      # the button takes over mid-move
check("a button overriding a goal clears it",
      wait_for(lambda: link.pending_goal()[0] is None))
board.fail = True
check("a dropped port reads as disconnected", wait_for(lambda: not link.connected))
check("no goals go to a disconnected stage", link.send_goal_cm((1.0, 0, 0)) is False)
check("the port is closed", board.closed)
link.stop()

print("\n3. Odd input")
board = FakeBoard(axes="xyz", boot=False, newline=False)
link, positions = make_link(board)
link.handle_message("garbage")
link.handle_message("1 2")
link.handle_message("a b c")
check("ignores malformed messages", not positions and not link.connected)
link.handle_message(" 20 -40 60 ")
check("accepts the original sketch's <x y z> (no newline)",
      positions[-1] == (1.0, -2.0, 3.0) and link.connected, positions)
buf_board = FakeBoard(axes="x", boot=False)
buf_board.out += b"junk<Arduino is re"
link3, pos3 = make_link(buf_board)
t = threading.Thread(target=link3._serve, args=(buf_board,), daemon=True)
t.start()
time.sleep(0.05)
buf_board.out += b"ady>\n<axes x>\n<4"
time.sleep(0.05)
buf_board.out += b"0 0 0>\n"
check("reassembles messages split across reads",
      wait_for(lambda: pos3 and pos3[-1] == (2.0, 0.0, 0.0)), pos3)
link3.stop()

silent = FakeBoard(axes="x", boot=False)
sl.READY_WAIT_SEC, saved = 0.05, sl.READY_WAIT_SEC
link4, pos4 = make_link(silent)
t = threading.Thread(target=link4._serve, args=(silent,), daemon=True)
t.start()
check("asks <?> when the board did not reset",
      wait_for(lambda: b"<?>\n" in silent.writes) and wait_for(lambda: link4.connected))
link4.stop()
sl.READY_WAIT_SEC = saved


print("\n4. The simulator follows the stage")
master = np.zeros((1275, 867), np.uint8)
f.set_master_size(master)
with f.state_lock:
    f.state.update(pos_x_cm=0.0, pos_y_cm=0.0, pos_z_cm=0.0)
board = FakeBoard(axes="x", speed=20)
f.stepper = sl.StepperLink(f.on_stage_position, f.on_stage_status, port="fake",
                           opener=lambda path: board, log=lambda *a: None).start()
check("state shows the stage connected", wait_for(lambda: f.state["stepper"]))


def pos():
    with f.state_lock:
        return f.state["pos_x_cm"], f.state["pos_y_cm"], f.state["pos_z_cm"]


with f.state_lock:
    f._pan_locked(0, 1)
    x_right_after = f.state["pos_x_cm"]
check("an X tap goes to the stage, not straight to the picture",
      x_right_after == 0.0 and board.writes[-1] == b"<100 0 0>\n", board.writes[-1:])
seen = set()
wait_for(lambda: seen.add(pos()[0]) or pos()[0] == 5.0)
check("the picture follows the stage to X 5", pos()[0] == 5.0, pos())
check("and passes through in-between positions", len([x for x in seen if 0 < x < 5]) >= 2, seen)

with f.state_lock:
    f._pan_locked(0, 1)
    f._pan_locked(0, 1)
check("quick taps add up (goal 15, not 10)", board.writes[-1] == b"<300 0 0>\n", board.writes[-2:])
check("... and the stage gets there", wait_for(lambda: pos()[0] == 15.0), pos())

(X_LO, X_HI), _ = f.travel_limits(f.MASTER_SIZE, 0.0)
with f.state_lock:
    f._pan_locked(0, 1)
check("a goal past the anatomy's edge stops at it (X %.2f)" % X_HI,
      wait_for(lambda: abs(pos()[0] - X_HI) < 0.06), pos())

with f.state_lock:
    f._pan_locked(1, 1)
check("Y (not on the stage) still moves the picture at once", pos()[1] == 5.0, pos())

board.jog(0, -500)
check("the jog button moves the picture (X to -10)",
      wait_for(lambda: abs(pos()[0] - (sl.steps_to_cm(0, board.pos[0]))) < 0.06
               and pos()[0] < -9), pos())
board.jog(0, -5000)
check("a stage past the anatomy's edge shows the edge (X %.2f)" % X_LO,
      wait_for(lambda: abs(pos()[0] - X_LO) < 1e-9), pos())

client = f.app.test_client()
r = client.post("/api/position", json={"x": 2.5, "y": -10})
check("/api/position sends X to the stage, sets Y now",
      r.status_code == 200 and r.get_json()["pos_y_cm"] == -10.0
      and board.writes[-1].startswith(b"<50 "), (r.status_code, board.writes[-1:]))
check("... and X follows the stage", wait_for(lambda: pos()[0] == 2.5), pos())

board.fail = True
check("unplugged: state says so", wait_for(lambda: not f.state["stepper"]))
with f.state_lock:
    f._pan_locked(0, 1)
check("unplugged: taps move the picture directly again", pos()[0] == 5.0, pos())
f.stepper.stop()


print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
sys.exit(1 if FAILED else 0)
