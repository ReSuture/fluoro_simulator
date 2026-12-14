# -*- coding: utf-8 -*-
'''Tests for the OBSBOT gimbal following the X position (fluoro_web.py
gimbal_follow_step). No hardware: a FakeMover plays the part of
Camera/MoveCamera.py - it can be busy, unplugged and reconnected.

    python3 test_gimbal.py          # exits non-zero if anything fails
'''
import sys

import numpy as np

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


def set_x(x, z=0.0):
    with f.state_lock:
        f.state["pos_x_cm"] = float(x)
        f.state["pos_y_cm"] = 0.0
        f.state["pos_z_cm"] = float(z)


def step(m, sent, times=1):
    for _ in range(times):
        sent = f.gimbal_follow_step(m, sent)
    return sent


print("1. The pan angle for X (before the anatomy is loaded)")
check("X 0 -> 0 degrees", f.gimbal_pan_for(0) == 0)
check("X+ turns the camera right (negative angle)", f.gimbal_pan_for(5) < 0)
check("X- turns it left", f.gimbal_pan_for(-5) > 0)
check("no anatomy yet: +-%g cm is the full swing" % f.GIMBAL_EDGE_BEFORE_LOAD_CM,
      f.gimbal_pan_for(f.GIMBAL_EDGE_BEFORE_LOAD_CM) == -f.GIMBAL_MAX_DEG)

print("\n2. Scaled to the zoom (the real anatomy's size)")
f.set_master_size(np.zeros((1275, 867), np.uint8))     # frontal_master.png
z_lo, z_hi = f.zoom_limits(f.MASTER_SIZE)
check("the limit is +-10 degrees", f.GIMBAL_MAX_DEG == 10.0, f.GIMBAL_MAX_DEG)
for z, name in ((z_lo, "zoomed right in"), (0.0, "Z 0"), (10.0, "Z +10")):
    (x_lo, x_hi), _ = f.travel_limits(f.MASTER_SIZE, z)
    check("%s: the right edge (X %.1f) -> -10 degrees" % (name, x_hi),
          abs(f.gimbal_pan_for(x_hi, z) + 10) < 1e-6, f.gimbal_pan_for(x_hi, z))
    check("%s: the left edge (X %.1f) -> +10 degrees" % (name, x_lo),
          abs(f.gimbal_pan_for(x_lo, z) - 10) < 1e-6, f.gimbal_pan_for(x_lo, z))
    check("%s: half way -> 5 degrees" % name, abs(f.gimbal_pan_for(x_hi / 2, z) + 5) < 1e-6,
          f.gimbal_pan_for(x_hi / 2, z))
step_in = -f.gimbal_pan_for(f.PAN_STEP_CM, z_lo)
step_0 = -f.gimbal_pan_for(f.PAN_STEP_CM, 0.0)
step_out = -f.gimbal_pan_for(f.PAN_STEP_CM, 10.0)
print("     one 5 cm step: %.2f deg zoomed in, %.2f at Z 0, %.2f at Z +10" % (step_in, step_0, step_out))
check("a D-pad step turns it less when zoomed in", step_in < step_0 < step_out, (step_in, step_0, step_out))
check("zoomed in, a step is under 1 degree", step_in < 1.0, step_in)
check("past the edge it stays at 10 degrees", f.gimbal_pan_for(1000, 0) == -10 and f.gimbal_pan_for(-1000, 0) == 10)
check("zoomed right out (no travel): no full swing for a few mm",
      abs(f.gimbal_pan_for(0.1, z_hi)) < 1.0, f.gimbal_pan_for(0.1, z_hi))
A5 = -f.gimbal_pan_for(5, 0.0)   # the angle for X +5 cm at Z 0 (turns right)
L5 = f.gimbal_pan_for(-5, 0.0)   # ... and for X -5 cm (the edges are not quite symmetric)

print("\n3. Following the position")
m = FakeMover()
set_x(0)
sent = step(m, None)
check("first look sends the angle for X", m.sent == [0.0], m.sent)
check("the camera's settings are applied once", m.setups == 1, m.setups)
sent = step(m, sent, 5)
check("nothing more is sent while X stays put", m.sent == [0.0], m.sent)
set_x(5, z_lo)
sent = step(m, sent)
check("X 5 zoomed right in -> its small angle", abs(m.sent[-1] - f.gimbal_pan_for(5, z_lo)) < 1e-9, m.sent)
n = len(m.sent)
set_x(5, 0.0)
sent = step(m, sent)
check("zooming alone (X unchanged) re-aims the camera", len(m.sent) == n + 1, m.sent[n:])
set_x(5)
sent = step(m, sent)
check("X moved -> the new angle is sent", m.sent[-1] == -A5, m.sent)
set_x(5.1)
n = len(m.sent)
sent = step(m, sent)
check("a change under %g degree is not sent" % f.GIMBAL_MIN_STEP_DEG, len(m.sent) == n, m.sent)

print("\n4. Busy, unplugged, reconnected")
set_x(-5)
m.rc = [-2, -2]                 # the camera says busy twice
n = len(m.sent)
sent = step(m, sent)
check("refused (busy) -> not counted as sent", sent[0] != L5, sent)
sent = step(m, sent, 3)
check("... and tried again until it is taken", sent[0] == L5 and len(m.sent) == n + 3, m.sent[n:])
m.gen = 0                        # unplugged
n = len(m.sent)
sent = step(m, sent, 3)
check("no camera -> nothing sent", len(m.sent) == n and sent is None, (m.sent[n:], sent))
m.gen = 2                        # plugged back in (a new connection)
sent = step(m, sent)
check("camera back -> the current angle is sent again", m.sent[-1] == L5 and sent == (L5, 2), sent)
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

print("\n5. Every control moves it, not just the keyboard")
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
check("q/e still go to the zoom", f.HARDWARE_KEYS.get(ord('q'), ("",))[0] == "moveZoom")
check("a/d no longer send to the stage directly (X drives it)",
      ord('a') not in f.HARDWARE_KEYS and ord('d') not in f.HARDWARE_KEYS)

print("\n6. The Arduino stage follows Y and Z from every control, never X")
from Camera.CameraLocation import CameraLocation
import stepper_link


class FakeSerial(object):
    def __init__(self):
        self.msgs = []

    def sendToArduino(self, x, y, z, X_COM="s", Y_COM="s", Z_COM="s"):
        self.msgs.append((x, y, z))


class FakeManager(object):
    def __init__(self):
        self.ser = FakeSerial()
        self.location = CameraLocation(mappingValue=10)


def set_pos(x, y, z):
    with f.state_lock:
        f.state.update(pos_x_cm=float(x), pos_y_cm=float(y), pos_z_cm=float(z))


hw = FakeManager()
ys = lambda cm: stepper_link.cm_to_steps(1, cm)
zs = lambda cm: stepper_link.cm_to_steps(2, cm)
last = lambda: hw.ser.msgs[-1]
set_pos(0, 0, 0)
st = f.stage_follow_step(hw, None)
check("first look sends Y 0, Z 0", hw.ser.msgs == [(0, 0, 0)], hw.ser.msgs)
st = f.stage_follow_step(hw, st)
check("nothing more while Y and Z stay put", len(hw.ser.msgs) == 1, hw.ser.msgs)
n = len(hw.ser.msgs)
f._handle_key(ord('d'))                       # X+ on the keyboard
f.apply_button("pan", "xp")                   # X+ on the touch D-pad
client.post("/api/pan/xp")                    # X+ on the web panel
st = f.stage_follow_step(hw, st)
check("X moves (keys, touch, web) send nothing", len(hw.ser.msgs) == n, hw.ser.msgs[n:])
f._handle_key(ord('s'))                       # Y+ on the keyboard
st = f.stage_follow_step(hw, st)
with f.state_lock:
    y_now = f.state["pos_y_cm"]
check("keyboard s (Y+) -> Y sent in steps", last()[1] == ys(y_now) != 0, (y_now, last()))
f.apply_button("pan", "ym")                   # Y- on the touch D-pad
st = f.stage_follow_step(hw, st)
check("touch D-pad Y- -> sent", last()[1] == ys(0), last())
r = client.post("/api/pan/zm")                # Z- (zoom in) on the web panel
st = f.stage_follow_step(hw, st)
with f.state_lock:
    z_now = f.state["pos_z_cm"]
check("web Z- -> Z sent in steps", r.status_code == 200 and last()[2] == zs(z_now) != 0, (z_now, last()))
f._handle_key(ord('e'))                       # Z+ on the keyboard
st = f.stage_follow_step(hw, st)
with f.state_lock:
    z_now = f.state["pos_z_cm"]
check("keyboard e (Z+) -> sent", last()[2] == zs(z_now), (z_now, last()))
r = client.post("/api/position", json={"x": 7, "y": -12.5, "z": -10})   # a typed position
st = f.stage_follow_step(hw, st)
check("typed position -> Y and Z sent", last()[1:] == (ys(-12.5), zs(-10)), last())
check("... and x is still never driven", all(msg[0] == 0 for msg in hw.ser.msgs), hw.ser.msgs)
hw.location.x = 4                             # the Arduino reported x 40
set_pos(7, 5, 0)
st = f.stage_follow_step(hw, st)
check("x repeats what the Arduino last reported", last()[0] == 40, last())
check("CameraManager's own Y/Z kept in step",
      (round(hw.location.y * 10), round(hw.location.z * 10)) == last()[1:], (hw.location.y, hw.location.z))
check("Y/Z are %g steps per cm (stepper_link.STEPS_PER_CM)" % stepper_link.STEPS_PER_CM[1],
      ys(1) == round(stepper_link.STEPS_PER_CM[1] * stepper_link.STEPS_SIGN[1]))
hw.ser = None
check("no Arduino -> nothing sent, no error", f.stage_follow_step(hw, st) is None)
check("the camera's pan still follows X", f.gimbal_pan_for(7, 0) < 0)

print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
sys.exit(1 if FAILED else 0)
