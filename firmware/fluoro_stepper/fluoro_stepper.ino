// fluoro_stepper.ino - the camera stage controller for the FluoroSim.
//
// Drives up to three stepper axes (X, Y, Z) that move the camera, from two
// sources at once:
//   * jog buttons wired to this board - held, the axis runs at full speed;
//   * the simulator (fluoro_web.py, over USB serial) - it sends a position and
//     the stage drives there.
// Either way the board streams its position back, and the simulator pans the
// anatomy background to match, so the picture moves while the camera moves.
//
// Serial protocol, 115200 8N1. Every message sits between < and >; the board
// ends each of its own with a newline.
//   Board -> simulator
//     <Arduino is ready>   once at boot (opening the port resets an Uno/Nano)
//     <axes x>             which axes are wired (e.g. "x", "xy", "xyz"), at
//                          boot and in reply to <?>
//     <x y z>              position in steps: every REPORT_MS while any axis
//                          moves, once more when all have stopped, and in
//                          reply to <?>. Unwired axes report 0.
//   Simulator -> board
//     <x y z>              go to this position (steps); each wired axis is
//                          clamped to its range, unwired axes are ignored
//     <?>                  report the axes and the position now
//
// A held button wins: it drops whatever target the simulator had set on that
// axis, and the stage stays where the button left it.
//
// There is no homing switch: step 0 is wherever the stage sits when the board
// starts (power-up, or the reset the simulator causes when it opens the port).
// Park the camera at the centre mark before starting.

// ---- Wiring. -1 = not fitted; that axis is skipped everywhere. ------------
//                    EN   DIR  STEP  BTN+  BTN-
#define X_PINS         4,   2,   3,   10,   11
#define Y_PINS        -1,  -1,  -1,   -1,   -1
#define Z_PINS        -1,  -1,  -1,   -1,   -1

// Travel either side of step 0, per axis (steps). Calibrate on the NAVIS rig.
#define X_RANGE     1000
#define Y_RANGE     1000
#define Z_RANGE     1000

// The buttons: TTP223-style touch pads drive their output HIGH while touched
// (INPUT, active HIGH). For plain push buttons to GND use INPUT_PULLUP + LOW.
#define BUTTON_MODE    INPUT
#define BUTTON_ACTIVE  HIGH
// A press must read steady this long before it counts (contact bounce).
#define DEBOUNCE_MS    15

// Speed: one step every STEP_INTERVAL_US per axis (320 us = the old sketch's
// 2 x 160 us delay, ~3100 steps/s). STEP_PULSE_US is the STEP high time.
#define STEP_INTERVAL_US  320
#define STEP_PULSE_US     10
// Position report rate while moving (ms). 50 = 20 updates a second.
#define REPORT_MS         50

#define LEDPIN 13

struct Axis {
  int en, dir, step, btnPlus, btnMinus;
  long range;
  char name;
  long pos;                 // steps from 0
  long target;              // where the stage is heading
  unsigned long lastStepUs;
  int jog;                  // debounced button state: +1, -1 or 0
  int jogRaw;
  unsigned long jogSinceMs;
};

Axis axes[3] = {
  {X_PINS, X_RANGE, 'x'},
  {Y_PINS, Y_RANGE, 'y'},
  {Z_PINS, Z_RANGE, 'z'},
};

bool wasMoving = false;
unsigned long lastReportMs = 0;

char rx[32];
int rxLen = -1;             // -1 = waiting for '<'

bool fitted(const Axis &a) { return a.step >= 0 && a.dir >= 0; }

void setup() {
  for (int i = 0; i < 3; i++) {
    Axis &a = axes[i];
    a.pos = a.target = 0;
    a.lastStepUs = 0;
    a.jog = a.jogRaw = 0;
    a.jogSinceMs = 0;
    if (!fitted(a)) continue;
    pinMode(a.step, OUTPUT);
    pinMode(a.dir, OUTPUT);
    if (a.en >= 0) {
      pinMode(a.en, OUTPUT);
      digitalWrite(a.en, LOW);          // LOW = driver enabled
    }
    if (a.btnPlus >= 0) pinMode(a.btnPlus, BUTTON_MODE);
    if (a.btnMinus >= 0) pinMode(a.btnMinus, BUTTON_MODE);
  }

  Serial.begin(115200);

  pinMode(LEDPIN, OUTPUT);              // blink: the board has reset
  digitalWrite(LEDPIN, HIGH);
  delay(200);
  digitalWrite(LEDPIN, LOW);
  delay(200);
  digitalWrite(LEDPIN, HIGH);

  Serial.println("<Arduino is ready>");
  sendAxes();
  sendPosition();
}

void loop() {
  readSerial();

  unsigned long nowUs = micros();
  unsigned long nowMs = millis();
  bool moving = false;

  for (int i = 0; i < 3; i++) {
    Axis &a = axes[i];
    if (!fitted(a)) continue;

    updateJog(a, nowMs);
    if (a.jog != 0) {
      // Held: keep the target one step ahead, inside the range. On release
      // the target is wherever the stage got to, so it simply stops.
      a.target = constrain(a.pos + a.jog, -a.range, a.range);
    }

    if (a.pos != a.target) {
      moving = true;
      if (nowUs - a.lastStepUs >= STEP_INTERVAL_US) {
        a.lastStepUs = nowUs;
        stepOnce(a, a.target > a.pos ? 1 : -1);
      }
    }
  }

  if (moving) {
    if (!wasMoving || nowMs - lastReportMs >= REPORT_MS) {
      sendPosition();
      lastReportMs = nowMs;
    }
  } else if (wasMoving) {
    sendPosition();                     // the final, resting position
  }
  wasMoving = moving;
}

// +1 while BTN+ is held, -1 while BTN- is held, 0 for neither (or both).
void updateJog(Axis &a, unsigned long nowMs) {
  bool plus = a.btnPlus >= 0 && digitalRead(a.btnPlus) == BUTTON_ACTIVE;
  bool minus = a.btnMinus >= 0 && digitalRead(a.btnMinus) == BUTTON_ACTIVE;
  int raw = plus == minus ? 0 : (plus ? 1 : -1);
  if (raw != a.jogRaw) {
    a.jogRaw = raw;
    a.jogSinceMs = nowMs;
  }
  if (a.jog != a.jogRaw && nowMs - a.jogSinceMs >= DEBOUNCE_MS) {
    a.jog = a.jogRaw;
    if (a.jog != 0) a.target = a.pos;   // a press drops the simulator's target
  }
}

void stepOnce(Axis &a, int direction) {
  digitalWrite(a.dir, direction > 0 ? HIGH : LOW);
  digitalWrite(a.step, HIGH);
  delayMicroseconds(STEP_PULSE_US);
  digitalWrite(a.step, LOW);
  a.pos += direction;
}

// Collect one <...> message at a time without blocking the stepping.
void readSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '<') {
      rxLen = 0;
    } else if (rxLen < 0) {
      // noise outside a message
    } else if (c == '>') {
      rx[rxLen] = '\0';
      handleMessage(rx);
      rxLen = -1;
    } else if (rxLen < (int)sizeof(rx) - 1) {
      rx[rxLen++] = c;
    } else {
      rxLen = -1;                       // too long: drop it
    }
  }
}

void handleMessage(const char *msg) {
  if (msg[0] == '?') {
    sendAxes();
    sendPosition();
    return;
  }
  long t[3];
  if (sscanf(msg, "%ld %ld %ld", &t[0], &t[1], &t[2]) != 3) return;
  digitalWrite(LEDPIN, !digitalRead(LEDPIN));
  for (int i = 0; i < 3; i++) {
    Axis &a = axes[i];
    if (!fitted(a) || a.jog != 0) continue;   // a held button wins
    a.target = constrain(t[i], -a.range, a.range);
  }
}

void sendAxes() {
  Serial.print("<axes ");
  for (int i = 0; i < 3; i++) {
    if (fitted(axes[i])) Serial.print(axes[i].name);
  }
  Serial.println(">");
}

void sendPosition() {
  Serial.print("<");
  Serial.print(axes[0].pos);
  Serial.print(" ");
  Serial.print(axes[1].pos);
  Serial.print(" ");
  Serial.print(axes[2].pos);
  Serial.println(">");
}
