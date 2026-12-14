#!/usr/bin/env python3
'''A stand-in for the stage Arduino, for testing without one attached.

It opens a virtual serial port (a Linux pseudo-terminal), links it at
/tmp/fake-arduino, and prints every message the simulator sends, decoded.
It answers the way Arduino/ArduinoSerial.py expects: "<Arduino is ready>"
until the first command, then "<x y z>" with the new position after each
command (it moves there at once - no stepping).

    python3 Arduino/fake_arduino.py                 # leave it running
    python3 fluoro_web.py --arduino /tmp/fake-arduino   # in another terminal

or, for the running service (until the next reboot):

    systemctl --user set-environment ARDUINO_PORT=/tmp/fake-arduino
    systemctl --user restart fluorosim
    ...
    systemctl --user unset-environment ARDUINO_PORT
    systemctl --user restart fluorosim

Options:  --link PATH         where to put the port (default /tmp/fake-arduino)
          --log FILE          also write the messages to FILE
          --quiet             don't answer (only listen)
          --steps-per-cm N    to show Y and Z in cm (default 20, stepper_link.STEPS_PER_CM)

The message format (ArduinoSerial.sendToArduino):  <x y z X_COM Y_COM Z_COM>
y and z are the simulator's Y and Z positions in motor steps (they follow
every control); x is never driven (X only pans the camera) - it repeats the
x last reported. The commands are s = send position back, h = home,
i / j = jog - / +.
Linux only (it needs a pseudo-terminal).
'''
import argparse
import os
import re
import select
import signal
import sys
import time
import tty

COMMANDS = {"s": "report", "h": "home", "i": "jog -", "j": "jog +",
            "x": "-", "y": "-", "z": "-"}
MESSAGE = re.compile(rb"<([^<>]*)>")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--link", default="/tmp/fake-arduino")
    ap.add_argument("--log")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--steps-per-cm", type=float, default=20.0)
    opt = ap.parse_args()

    master, slave = os.openpty()
    tty.setraw(slave)               # no echo: the app must not read its own messages back
    os.set_blocking(master, False)
    port = os.ttyname(slave)
    if os.path.islink(opt.link) or os.path.exists(opt.link):
        os.remove(opt.link)
    os.symlink(port, opt.link)
    log = open(opt.log, "a", buffering=1) if opt.log else None

    def say(line):
        stamp = time.strftime("%H:%M:%S") + ".%03d" % (time.time() % 1 * 1000)
        print(stamp, line, flush=True)
        if log:
            log.write(stamp + " " + line + "\n")

    def send(text):
        try:
            os.write(master, text.encode())
        except BlockingIOError:     # nobody has the port open yet and the buffer is full
            pass

    # systemctl stop / kill send SIGTERM: clean up the link as for Ctrl+C, so
    # it is never left pointing at a /dev/pts another program gets later
    def on_term(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, on_term)
    say("fake Arduino on %s (-> %s); Ctrl+C to stop" % (opt.link, port))
    pos = [0, 0, 0]
    buf = b""
    commands = 0
    last_ready = 0.0
    try:
        while True:
            if not opt.quiet and commands == 0 and time.time() - last_ready > 1.0:
                send("<Arduino is ready>\n")   # until the app speaks (it reads this once at start)
                last_ready = time.time()
            ready, _, _ = select.select([master], [], [], 0.2)
            if not ready:
                continue
            try:
                data = os.read(master, 4096)
            except OSError:
                continue
            buf += data
            while True:
                m = MESSAGE.search(buf)
                if not m:
                    stray = buf[:buf.find(b"<")] if b"<" in buf else buf
                    if stray.strip() and b"<" not in buf:
                        say("stray bytes: %r" % stray)
                        buf = b""
                    break
                if buf[:m.start()].strip():
                    say("stray bytes: %r" % buf[:m.start()])
                buf = buf[m.end():]
                commands += 1
                raw = m.group(0).decode("utf-8", "replace")
                parts = m.group(1).decode("utf-8", "replace").split()
                try:
                    tx, ty, tz = (int(v) for v in parts[:3])
                except ValueError:
                    say("RECV %-28s  (not three numbers)" % raw)
                    continue
                cmds = (parts[3:6] + ["?", "?", "?"])[:3]
                moved = [a for a, old, new in zip("XYZ", pos, (tx, ty, tz)) if old != new]
                say("RECV %-28s  x %d  y %d (Y %.2f cm)  z %d (Z %.2f cm)  cmd X %s Y %s Z %s%s" % (
                    raw, tx, ty, ty / opt.steps_per_cm, tz, tz / opt.steps_per_cm,
                    *(COMMANDS.get(c, c) for c in cmds),
                    ("  moves " + "".join(moved)) if moved else ""))
                pos = [tx, ty, tz]          # the sketch moves to the targets first,
                for axis, c in enumerate(cmds):
                    if c == "h":            # then homes the axes asked to
                        pos[axis] = 0
                if not opt.quiet:
                    reply = "<%d %d %d>" % tuple(pos)
                    send(reply + "\n")
                    say("SEND %s" % reply)
    except KeyboardInterrupt:
        pass
    finally:
        say("stopped after %d message(s)" % commands)
        if os.path.islink(opt.link) and os.readlink(opt.link) == port:
            os.remove(opt.link)


if __name__ == "__main__":
    if not sys.platform.startswith("linux"):
        sys.exit("fake_arduino.py needs Linux (a pseudo-terminal)")
    main()
