# FluoroSim

A real-time **fluoroscopy simulator** built on OpenCV. It turns a live camera feed into a fluoroscopy-style image: the camera's view is composited over X-ray anatomy, panned and zoomed to the camera's position, and cut to a flat-panel field, with an optional foot-pedal trigger. It is for training and demonstration.

Originally presented at **SIR 2018** (Society of Interventional Radiology).

Based on the OpenCV [`video_threaded.py`](https://github.com/opencv/opencv/tree/master/samples/python) multithreaded video-processing sample.

> **Run `fluoro_web.py`.** It is the simulator: the Pi runs it (through
> `launch_fluoro.sh`), and all current work happens there.
> `fluoro_simulator (3).py` is the original standalone script, kept for
> reference (see **The original standalone script** near the end). It hasn't
> changed since June 2026 and has none of the newer features.

## What it does

The simulator captures frames from one or two USB cameras and, in real time:

- **Composites each frame over anatomy by attenuation.** The anatomy image (`frontal_master.png`) darkens wherever an object shows up in the camera's view, the way the object would absorb X-rays: bone reads darker than tissue, and an instrument darkest of all.
- **Pans and zooms the anatomy to the camera's position** (X, Y and Z in cm), set from the on-screen controls, the keys, the web panel or the stepper stage that moves the camera.
- **Cuts the picture to a flat-panel field**, as on GE's OEC display.
- **Gates capture on a foot pedal** in Pedal mode: frames are taken only while the pedal is held, and the fluoro time counts the beam-on time.
- **Shows a lateral view** beside the frontal one when a second camera is attached, against `lateral_master.png`.
- **Records sessions** for playback in the Library tab. On a provisioned Pi, finished recordings upload to the customer's portal library.
- **Serves a web control panel** for a phone, tablet or browser, reachable remotely through the customer portal.

The on-screen UI is styled after GE's OEC C-arm display, in fullscreen and windowed layouts (see **Fullscreen and windowed layouts**).

## Requirements

- **Python 3**
- [OpenCV](https://pypi.org/project/opencv-python/) (`cv2`), [NumPy](https://pypi.org/project/numpy/) and [Flask](https://pypi.org/project/Flask/)
- A **USB webcam** (two for the lateral view)
- **Linux** (a Raspberry Pi) for the full setup: camera roles by USB port, the touch panel and mirror monitor, and auto-start. It also runs on **Windows** for development; see **Running on Windows**.
- [pyserial](https://pypi.org/project/pyserial/), only for the stepper stage

Install dependencies:

```bash
pip install opencv-python numpy flask
```

## Usage

```bash
python fluoro_web.py [<camera number>]
```

This opens the `FLUORO` window (fullscreen; press `4` for a normal window) and serves the web control panel on port 5000. Leave out the camera number to let the simulator find its cameras. On the Pi, `launch_fluoro.sh` starts it, normally as a service (see **Running as a service**). Every option is listed under **Command-line options** below.

## Keyboard shortcuts

| Key       | Action                                              |
|-----------|-----------------------------------------------------|
| `ESC`     | Exit                                                |
| `Space`   | Toggle pedal mode (require pedal to capture frames) |
| `b`       | The foot pedal types `b`; hold it to capture        |
| `2` / `5` | Toggle the anatomy overlay (off = full raw video)   |
| `3`       | Fullscreen                                          |
| `4`       | Windowed mode                                       |
| `6`       | Toggle histogram equalization                       |
| `7`       | Toggle the HUD (on-screen text display)             |
| `a` / `d` | Pan X − / +                                         |
| `w` / `s` | Pan Y − / +                                         |
| `q` / `e` | Zoom in / out (Z − / +)                             |

> When **pedal mode** is on, frames are only captured while the pedal is held (or the `b` key is pressed). When it's off, the simulator captures continuously.
>
> With the overlay **off**, the simulator shows the full raw video with the bright/white areas intact (nothing removed).

## Running on Windows

FluoroSim is built for the Pi, but it runs on a Windows PC for development:

```bash
pip install opencv-python numpy flask
python fluoro_web.py
```

- Cameras open through DirectShow, Windows' own camera system. (V4L2, which
  the Pi uses, exists only on Linux.)
- Finding cameras by USB port needs Linux, so on Windows the simulator opens
  camera 0, or the number you give it. If camera 0 is the laptop's own camera,
  try `python fluoro_web.py 1`. For the same reason `--list-cameras` shows no
  cameras, saved camera roles have no effect, and the lateral view isn't offered.
- A camera another app is using (OBSBOT Center, Teams, Zoom, the Camera app)
  usually won't open, so close those first. If no camera opens at all, check
  that *Settings → Privacy & security → Camera → Let desktop apps access your
  camera* is on.
- The pedal (`b`) works. With no X server to ask whether it is still held, the
  key's repeats are timed instead.
- Linux-only: the touch-panel layout and mirror monitor (`displays.py`), the
  service, and finding the stepper stage automatically. `--stepper COM3` names
  a Windows serial port (with `pip install pyserial`), but that hasn't been
  tried.

## Features and options

### Web control panel

Alongside the `FLUORO` window, `fluoro_web.py` serves a small web page so the simulation can be controlled from a phone, tablet, or any browser on the same network — handy for operating the demo from a tablet while the monitor shows the fluoro view. It has:

- A **live preview** (MJPEG stream) of the processed feed.
- On/off **toggles** mirroring the keyboard shortcuts (Overlay, Equalize, HUD, Pedal mode and Record), plus the direction pad, the Z rocker and the Lateral view switch. They stay in sync whether you use the web page, the screen or the keyboard.
- **Fullscreen / Windowed** buttons that control both the `FLUORO` window on the computer **and** the live preview in your browser, plus **Stop / Start**: Stop puts the simulator in standby (camera released, `FLUORO` window closed) while the web server keeps running, so Start can bring it back remotely.

### Command-line options

```bash
python fluoro_web.py [<camera number>] [--port 5000] [--host 0.0.0.0] [--no-window] [--http]
                     [--screen WxH[+X+Y]] [--stepper PORT | --no-stepper]
```

- `<camera number>` — open this camera and nothing else.
  Omit it (the normal case on the Pi) to let the simulator discover its cameras
  and assign them by port — see **Two cameras** below.
- `--port` — web server port (default `5000`).
- `--host` — address to serve on (default `0.0.0.0`; `127.0.0.1` = this machine
  only, as on tunneled Pis).
- `--no-window` — run web-only, without the on-screen `FLUORO` window.
- `--http` — force plain HTTP even if a TLS cert is present.
- `--screen` — compose the fullscreen UI natively at the display's resolution,
  and optionally where that display sits; `launch_fluoro.sh` passes it (see
  **Touch panel and a mirror monitor**).
- `--list-cameras` — print the attached cameras, their USB ports and which view
  each one drives, then exit.
- `--main <port>` / `--lateral <port>` — bind a view to a USB port and save it.
- `--stepper PORT` / `--no-stepper` — name the stepper stage's serial port, or
  never look for one (see **Stepper stage**).

Then open `https://<this-machine-ip>:<port>/` in a browser (or `http://…` if running without a cert).

### Two cameras: main and lateral view

The simulator drives two views, mirroring a C-arm's frontal and lateral
projections. With two cameras attached, a **Lateral view** button appears on the
web panel, the on-screen control bar and the `CONTROLS` panel; it is dimmed and
unpressable whenever fewer than two are attached.

Selecting it puts **both projections on screen side by side**, each with its own
flat-panel field - a square cut to a slightly larger circle, so each corner is
one round arc meeting the straight sides in a point, as on GE's OEC display -
captioned `FRONTAL` and `LATERAL` down the outer edges (in the black bars beside
the fields) so the two can never be confused. `APERTURE_SHAPE` in
`fluoro_web.py` switches both fields to a plain square (`"square"`) or an image
intensifier's round one (`"circle"`). Both cameras stay open together while the split
view is on, so toggling it never interrupts the frontal image; turning it off
closes the lateral camera again rather than hold USB bandwidth it is not using.
If one camera drops out, its half shows that half's "no camera" screen and the
other keeps running.

Which camera plays which role is decided by the **USB port it is plugged into**,
not by its `/dev/videoN` number — Linux hands those out in probe order, so they
shuffle between boots and replugs, while the port is a property of the bench.
Ports come from V4L2's `bus_info`. To see what is attached:

```bash
python fluoro_web.py --list-cameras
```

```
Cameras attached: 2
  main     usb-3f980000.usb-1.4           /dev/video0   HD Pro Webcam C920
  lateral  usb-3f980000.usb-1.2           /dev/video2   HD Pro Webcam C920
```

(That is a Pi 3. On a Pi 5 the ports read like `usb-xhci-hcd.0-1`.) Only USB
cameras count: the Pi's own codec and ISP video nodes are skipped.

With nothing saved, the roles follow port order: first port = main, second =
lateral. To pin them to specific ports (saved to
`~/.config/fluorosim/cameras.json`, so it survives replugs and reboots):

```bash
python fluoro_web.py --main usb-3f980000.usb-1.2 --lateral usb-3f980000.usb-1.4
```

Cameras are re-inventoried every few seconds (`CAMERA_SCAN_SEC`), so plugging a
second camera in offers the lateral view without a restart, and unplugging it
returns to the main view on its own. A single camera always drives the main
view, even if it sits in the port assigned to the lateral role.

#### The anatomy backgrounds

The two views composite against `frontal_master.png` and `lateral_master.png`
next to the script: frontal and lateral projections of the same torso,
shoulders to proximal femurs, each 867 × 1275. They are in fluoro polarity
(white air, dark bone) and load as-is: `MASTER_INVERT` is off, and
`MASTER_GAMMA` / `MASTER_SOFTEN` are at their neutral values.

To swap in different images, keep the two the **same pixel dimensions**, because
the cm → pixel pan/zoom calibration (`PX_PER_CM`, `ORIGIN_PX`) is expressed in
the frontal master's pixels. A mismatch is logged at startup, and the two views
will not pan alike. Both go through the same tone mapping, so supply them in the
same polarity. Retune `PX_PER_CM` and `ORIGIN_PX` if the new frontal image has a
different scale or crop.

If `lateral_master.png` is missing, the simulator builds an obvious placeholder
instead: a plain light field captioned `LATERAL MASTER / PLACEHOLDER - NO IMAGE
YET`, repeated often enough that any pan position lands on a caption.

#### Frame rate

The attenuation composite is the expensive part of a frame and split screen runs
it twice, so each half is composited at `SPLIT_WORK_MAX_W` (480px) wide and
scaled into place rather than at the camera's full resolution. Measured on the
Pi 3 B+ in the bench unit: **18.7 fps single view, 13.6 fps split** — both
inside the 7.5–15 pulses/sec range real fluoroscopy runs at. Raise
`SPLIT_WORK_MAX_W` for a sharper split at a lower rate, or lower it for the
reverse.

A Pi 5 runs the same pipeline about 11× faster: 4.6 ms a frame single view and
6.4 ms split (50 and 75 ms on the Pi 3), so on a Pi 5 the processing no
longer limits the frame rate.

### Touch panel and a mirror monitor

The fullscreen UI is laid out for the touch panel (the 1024×600 WIMAXIT).
`displays.py` finds it by its EDID name, so it can go in either of a Pi 5's
HDMI ports, and `launch_fluoro.sh` passes its size and position to
`--screen`. The panel's touch cable must go to one of the Pi's USB ports: the
HDMI cable carries the picture only.

Plug a monitor into the other HDMI port and it shows the same picture as the
panel. `fluorosim-mirror.service` notices the new monitor within a second and
runs `wl-mirror` fullscreen on it, scaled to fit. Unplugging the monitor stops
the mirror, and the panel is unaffected either way. The monitor is only ever a
picture of the panel, so everything you operate stays on the panel:

- **Touch** is mapped to the panel (a marked block in `~/.config/labwc/rc.xml`).
  Without it, a second monitor would stretch the touch area across both
  screens and taps would land in the wrong place.
- **The mouse pointer** cannot leave the panel: while mirroring, the monitor is
  moved far away from the panel in the desktop layout, so there is no edge to
  cross onto it.
- **Keyboard focus, and so the foot pedal,** goes back to the simulator when
  the mirror window opens (a labwc window rule in the same block); otherwise
  the new mirror window would take it and the pedal would stop working.

Settings go in `~/.config/fluorosim/display.conf`, and both are optional:

```
TOUCH_DISPLAY=WIMAXIT   # matched against each output's name, make and model
MIRROR=on               # off = a second monitor stays an ordinary desktop
```

`python3 displays.py status` shows what is attached and which output is the
panel.

### Fullscreen and windowed layouts

**Fullscreen**, in the same GE style, stacks the image between a header strip -
the overlapping tabs, a Fullscreen | Windowed switch and Stop - and a control bar
of slate cards: the round toggles, the readout, a small direction pad with the
Z rocker, and the Lateral view switch. **Windowed** is modelled on GE's OEC
C-arm display: the image fills a square window on the left - the field alone,
with the logo and small corner notes - and a touch panel fills the rest:

- angled, overlapping **tabs** (Fluoro / Remote / Library) on a black header;
- glossy round **toggles**: Overlay, Equalize, HUD, Pedal and Rec;
- a **readout** of the camera position (X, Y, Z in cm) and the **fluoro time**
  (mm:ss), with a Reset button;
- a **direction pad** for X/Y panning, a **rocker** for Z, and **Lateral view**;
- **Fullscreen / Windowed** options and **Stop simulator**.

Pan and zoom go in 5 cm steps and stop at the anatomy's edges - X/Y where the
field reaches the edge of the master image, Z+ at the widest field that still
fits inside it whole - so the readout stops where the picture does; zooming out
draws X/Y in with the field. Positions posted to `/api/position` are clamped
the same way.

The fluoro time counts beam-on time - in Pedal mode while the pedal is held,
and all the time frames are being taken with Pedal mode off - until it is reset
(also `POST /api/action/fluoro_reset`). The pedal only types `b`, so whether it
is still held between the key's repeats is asked of the X server (the key's
real state, through libX11); without X, the repeats are timed instead. In Pedal
mode the image's corner note reads a steady PEDAL MODE.

All on-screen text is set in Nunito Sans (Raspberry Pi OS's own desktop font),
falling back to Nimbus Sans, Liberation Sans, DejaVu Sans and finally OpenCV's
own font.

### No camera attached

A missing camera never stops the app. The simulator starts as usual — web panel,
`FLUORO` window, tab bar, Remote Access and Library all work — and shows a black
**NO CAMERA CONNECTED** screen where the video would be; the web panel adds a
banner under the preview. The camera index is retried every few seconds
(`CAMERA_RETRY_SEC`), so plugging a camera in picks it up automatically with no
restart, and a camera that is unplugged while running drops back to the same
placeholder instead of freezing. With the lateral view selected the screen reads
**NO LATERAL CAMERA CONNECTED** instead. Recording is unavailable without a
camera: an in-progress recording is closed cleanly and the Record toggle
switches itself off (switching views mid-recording does not end it — the
recording continues, scaled to the size the file was opened at).

### Stepper stage (moving the camera)

The camera can sit on a stepper-driven stage run by an Arduino (Uno/Nano) on
USB. The sketch is `firmware/fluoro_stepper/fluoro_stepper.ino`; the Pi side is
`stepper_link.py`. Two things move the stage:

- **Jog buttons wired to the Arduino**: hold one and that axis runs.
- **The simulator's own controls**: the D-pad, the Z rocker, the keys, the web panel
  and `POST /api/position`. These send the stage a goal and leave the picture alone.

In both cases the board reports its position about 20 times a second while it
moves, and each report pans the anatomy background. The picture therefore moves
with the camera, and the X/Y/Z readout shows where the camera actually is. A
held button wins over a goal from the simulator. Axes the board doesn't drive
(it announces which are wired) are still moved directly by the simulator's
controls, as before. With no board attached, nothing changes. The simulator
looks for it on `/dev/ttyACM*` / `/dev/ttyUSB*` every few seconds, so it can be
plugged in at any time. `--stepper /dev/ttyACM0` names the port and
`--no-stepper` turns this off. `/api/state` has `"stepper": true` while it is
connected.

Serial protocol (115200 baud, one `<...>` message per line):

| Direction | Message | Meaning |
|-----------|---------|---------|
| board → Pi | `<Arduino is ready>` | the board has (re)started |
| board → Pi | `<axes xz>` | which axes are wired |
| board → Pi | `<x y z>` | position in steps (streamed while moving, once when stopped) |
| Pi → board | `<x y z>` | go to this position (steps) |
| Pi → board | `<?>` | report axes and position now |

Setup:

1. Set the pins, per-axis range and button type at the top of the sketch, then
   upload it with the Arduino IDE. The older `Arduino_Stepper.ino` from the
   OBSBOT GUI won't work: it reports nothing while it moves and blocks during
   moves. Only X is wired so far (EN 4, DIR 2, STEP 3, buttons 10/11).
2. Install pyserial on the Pi (`sudo apt install python3-serial`;
   `provision_pi.py` now includes it). The Pi user must be in `dialout`.
3. Calibrate `STEPS_PER_CM` in `stepper_link.py` (currently a placeholder of
   20). Jog the stage, read the step count from the board, measure how far the
   camera actually moved, and divide steps by cm. If the picture pans the wrong
   way, flip that axis in `STEPS_SIGN`.

There is no homing switch. Step 0 is wherever the stage is when the board
starts, and opening the serial port resets an Uno/Nano. Park the camera at the
centre mark before starting the simulator.

### Tests

```bash
python3 test_cameras.py
python3 test_stepper.py
```

`test_stepper.py` drives the stage link and the simulator's position against a
simulated board: goals, streamed reports, jog buttons overriding goals, edge
stops, unplugging. It takes a few seconds.

Covers camera discovery, the port-based main/lateral role assignment, the
Lateral view gate, the on-screen and web buttons, and live switching inside the
real capture loop. Camera hardware is stubbed, so it runs on a bench with
nothing plugged in — which is when the no-camera paths matter most. The first
section runs the discovery filter against the machine's real `/dev` and prints
what it found, so it is worth running on the Pi with cameras attached to confirm
each one is seen on the port you expect. Takes about 20 seconds; exits non-zero
on failure.

### HTTPS (self-signed cert)

Some browsers force `https://`. If `cert.pem` and `key.pem` are present next to the script, the panel is served over HTTPS automatically. Generate a self-signed cert (valid ~2 years) with:

```bash
openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem \
    -days 825 -subj "/CN=FluoroSim" \
    -addext "subjectAltName=IP:<your-lan-ip>,DNS:localhost,IP:127.0.0.1"
```

The browser will show a one-time "not private" warning for the self-signed cert — click through to proceed. `cert.pem` and `key.pem` are git-ignored, so the private key is never committed; each machine generates its own.

> **Fullscreen note:** the panel forces OpenCV's X11/XWayland Qt backend (`QT_QPA_PLATFORM=xcb`) so the Fullscreen/Windowed controls can actually toggle the `FLUORO` window — the native Wayland backend ignores those calls.

## Running as a service (auto-start, crash recovery)

`pi_setup/fluorosim.service` is a systemd **user** unit that runs `launch_fluoro.sh`
under supervision: the simulator starts automatically at boot (once the desktop
session is up) and restarts itself within a few seconds if it crashes. A deliberate
quit (`ESC` on the `FLUORO` window) stays stopped — only crashes trigger a
restart. The web panel's **Stop** only puts the simulator in standby; **Start**
brings it back.

Install on a new machine:

```bash
mkdir -p ~/.config/systemd/user
cp pi_setup/fluorosim.service pi_setup/fluorosim-mirror.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now fluorosim.service fluorosim-mirror.service
```

`fluorosim-mirror.service` is the second-monitor mirror (see **Touch panel and
a mirror monitor**); it idles when there is only one display.

Manage it with `systemctl --user {start,stop,restart,status} fluorosim`. The
app's output goes to `launch.log` in this directory (via `launch_fluoro.sh`),
not the journal. Auto-start at boot assumes the machine logs the user into the
desktop automatically (standard Raspberry Pi OS autologin).

The `FluoroSim.desktop` shortcut runs `systemctl --user restart fluorosim.service`,
so the desktop button (re)launches the supervised service in any state — stopped,
running, or wedged.

## Remote access: customer portal + Cloudflare Tunnel

Customer devices are reachable from anywhere through a per-device Cloudflare
Tunnel and a sign-in portal:

- **`portal/`** — the multi-tenant portal (Flask). Customers sign in through
  Cloudflare Access and open their own Pi's panel at
  `https://sim-<device-id>.<device-domain>/`. Admins assign devices to
  customer emails at `/admin`. Deployment runbook: `portal/README.md`.
- **`pi_setup/`** — bench provisioning for new Pis (`provision_pi.py`) and the
  canonical `fluorosim.service`. Manufacturing checklist: `pi_setup/README.md`.

On tunneled customer devices, `launch_fluoro.sh` starts the panel with
`--host 127.0.0.1 --http`: port 5000 is unreachable from the LAN, the local
`cloudflared` is the only way in, and Cloudflare Access enforces the sign-in
at the edge (the panel itself has no auth). For a LAN-only demo machine, run
`python3 fluoro_web.py` directly — it still binds `0.0.0.0:5000` by default.

## The original standalone script

`fluoro_simulator (3).py` is the simulator as it was before `fluoro_web.py`:
one camera, no web panel and no anatomy masters. It is kept for reference and
is no longer updated.

```bash
python "fluoro_simulator (3).py" [<camera number>]
```

- It converts each frame to grayscale, applies an inverted background
  subtraction (`absdiff` + `bitwise_not`) and blends the `skel.jpg` overlay
  (an AP lumbar spine X-ray) into the background. `skel.jpg` must be next to
  the script, or it raises a `FileNotFoundError`.
- Its keys match the table above, except that `1` toggles the background
  subtraction and there is no pan or zoom.
- It opens the camera the same way: V4L2 on Linux, DirectShow on Windows.

## Notes

- Tuning knobs live near the top of `fluoro_web.py`: the field shape (`APERTURE_*`), the anatomy tone mapping (`MASTER_*`), the pan/zoom calibration (`PX_PER_CM`, `ORIGIN_PX`) and the attenuation model (`ATTEN_GAMMA`, `ILLUM_*`).
- The `FLUORO` window opens full-screen by default; use `4` to drop into a normal window.
- This is a demonstration/training tool and is **not** a medical device.
