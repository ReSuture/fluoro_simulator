# -*- coding: utf-8 -*-
'''Tests for the OBSBOT gimbal following the X position (fluoro_web.py
gimbal_follow_step). No hardware: a FakeMover plays the part of
Camera/MoveCamera.py - it can be busy, unplugged and reconnected.

    python3 test_gimbal.py          # exits non-zero if anything fails
'''
import sys

import fluoro_web as f

PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print("  %-58s %s%s" % (name, "PASS" if ok else "FAIL",
                            "" if ok else "   <- " + str(detail)))


class FakeMover(object):
    '''MoveCamera's interface: ensureSetup() -> connection, moveCameraTo -> rc.'''

    def __init__(self):
        self.gen = 1            # 0 = unplugged; changes on each reconnect
        self.setups = 0
        self._setup_gen = 0
        self.rc = []            # return codes to give next (default 0)
        self.sent = []          # angles the camera took (or was asked for)
        self.cameraAngle = (0, 0)

    def ensureSetup(self):
        if self.gen and self.gen != self._setup_gen:
            self.setups += 1
            self._setup_gen = self.gen
        return self.gen

    def moveCameraTo(self, location):
        self.cameraAngle = tuple(location)
        self.sent.append(location[0])
        return self.rc.pop(0) if self.rc else 0


def set_x(x):
    with f.state_lock:
        f.state["pos_x_cm"] = float(x)
        f.state["pos_y_cm"] = 0.0
        f.state["pos_z_cm"] = 0.0


def step(m, sent, times=1):
    for _ in range(times):
        sent = f.gimbal_follow_step(m, sent)
    return sent


print("1. The pan angle for X")
check("X 0 -> 0 degrees", f.gimbal_pan_for(0) == 0)
check("X+ turns the camera right (negative angle)", f.gimbal_pan_for(5) < 0)
A5 = f.GIMBAL_DEG_PER_CM * 5    # the angle for 5 cm
check("X 5 cm -> -%g degrees" % A5, abs(f.gimbal_pan_for(5) + A5) < 1e-9, f.gimbal_pan_for(5))
check("X- turns it left", f.gimbal_pan_for(-5) > 0)
check("kept inside +-%g degrees" % f.GIMBAL_MAX_DEG,
      f.gimbal_pan_for(1000) == -f.GIMBAL_MAX_DEG and f.gimbal_pan_for(-1000) == f.GIMBAL_MAX_DEG)
check("the limit is +-10 degrees", f.GIMBAL_MAX_DEG == 10.0, f.GIMBAL_MAX_DEG)
check("at the limit, more X does not turn it further",
      f.gimbal_pan_for(15) == f.gimbal_pan_for(60) == -f.GIMBAL_MAX_DEG)

print("\n2. Following the position")
m = FakeMover()
set_x(0)
sent = step(m, None)
check("first look sends the angle for X", m.sent == [0.0], m.sent)
check("the camera's settings are applied once", m.setups == 1, m.setups)
sent = step(m, sent, 5)
check("nothing more is sent while X stays put", m.sent == [0.0], m.sent)
set_x(5)
sent = step(m, sent)
check("X moved -> the new angle is sent", m.sent[-1] == -A5, m.sent)
set_x(5.1)
n = len(m.sent)
sent = step(m, sent)
check("a change under %.1f degree is not sent" % f.GIMBAL_MIN_STEP_DEG, len(m.sent) == n, m.sent)

print("\n3. Busy, unplugged, reconnected")
set_x(-5)
m.rc = [-2, -2]                 # the camera says busy twice
n = len(m.sent)
sent = step(m, sent)
check("refused (busy) -> not counted as sent", sent[0] != A5, sent)
sent = step(m, sent, 3)
check("... and tried again until it is taken", sent[0] == A5 and len(m.sent) == n + 3, m.sent[n:])
m.gen = 0                        # unplugged
n = len(m.sent)
sent = step(m, sent, 3)
check("no camera -> nothing sent", len(m.sent) == n and sent is None, (m.sent[n:], sent))
m.gen = 2                        # plugged back in (a new connection)
sent = step(m, sent)
check("camera back -> the current angle is sent again", m.sent[-1] == A5 and sent == (A5, 2), sent)
check("... and its settings are applied again", m.setups == 2, m.setups)
m.gen = 3                        # dropped and back between two looks
n = len(m.sent)
sent = step(m, sent)
check("a reconnect alone (X unchanged) resends", len(m.sent) == n + 1, m.sent[n:])
m.rc = [-101]                    # a model without gimbal angle control
set_x(10)
n = len(m.sent)
sent = step(m, sent, 3)
check("not supported -> tried once, not every look", len(m.sent) == n + 1, m.sent[n:])

print("\n4. Every control moves it, not just the keyboard")
client = f.app.test_client()
m = FakeMover()
set_x(0)
sent = step(m, None)
r = client.post("/api/pan/xp")
sent = step(m, sent)
check("web D-pad X+ -> camera turns right", r.status_code == 200 and m.sent[-1] < 0, (r.status_code, m.sent))
with f.state_lock:
    x_after_web = f.state["pos_x_cm"]
f.apply_button("pan", "xm")
sent = step(m, sent)
with f.state_lock:
    x_now = f.state["pos_x_cm"]
check("touch D-pad X- -> the angle follows", m.sent[-1] == f.gimbal_pan_for(x_now) and x_now < x_after_web,
      (x_now, m.sent))
r = client.post("/api/position", json={"x": -10, "y": 0})
sent = step(m, sent)
with f.state_lock:
    x_now = f.state["pos_x_cm"]
check("typed position -> the angle follows", r.status_code == 200 and m.sent[-1] == f.gimbal_pan_for(x_now) > 0,
      (x_now, m.sent))
check("w/s no longer pan the gimbal (X drives it)",
      ord('w') not in f.HARDWARE_KEYS and ord('s') not in f.HARDWARE_KEYS)
check("a/d still go to the stage, q/e to the zoom",
      f.HARDWARE_KEYS.get(ord('a'), ("",))[0] == "moveX" and f.HARDWARE_KEYS.get(ord('q'), ("",))[0] == "moveZoom")

print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
sys.exit(1 if FAILED else 0)
