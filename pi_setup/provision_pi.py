#!/usr/bin/env python3
"""One-shot bench provisioning for a FluoroSim Raspberry Pi.

Registers this Pi with the ReSuture portal, which creates its Cloudflare
Tunnel + DNS + Access gate and returns a single-tunnel token; then installs
cloudflared with that token and enables the FluoroSim user service.

Run as the desktop user (it uses sudo where needed):

    python3 provision_pi.py --portal https://portal.<device-domain> \
        --provision-token <PROVISION_TOKEN> \
        --cf-client-id <SERVICE_TOKEN_ID> --cf-client-secret <SERVICE_TOKEN_SECRET> \
        [--device-id abc123]

The three secrets come from the portal operator (see portal/README.md):
PROVISION_TOKEN from /etc/resuture-portal.env, and the Access service-token
pair from Zero Trust -> Access -> Service Auth. None of them persist on the
Pi; the only credential left behind is the tunnel token inside the cloudflared
service, which is scoped to this one device's tunnel.

Idempotent: re-running re-issues the same device's tunnel token and refreshes
the local services.
"""

import argparse
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request

CLOUDFLARED_DEB = ("https://github.com/cloudflare/cloudflared/releases/latest/"
                   "download/cloudflared-linux-{arch}.deb")
DEVICE_ID_FILE = "/etc/fluorosim/device-id"
PORTAL_URL_FILE = "/etc/fluorosim/portal-url"
CLAIM_SECRET_FILE = "/etc/fluorosim/claim-secret"
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Cloudflare's Browser Integrity Check answers Python-urllib's default
# User-Agent with 403 (error 1010) - the portal and the device hostname alike -
# so every request this script makes identifies itself as the bench tool.
USER_AGENT = "resuture-provision-pi/1.0"


def log(msg):
    print("\033[92m[provision]\033[0m %s" % msg)


def fail(msg):
    print("\033[91m[provision] ERROR:\033[0m %s" % msg, file=sys.stderr)
    sys.exit(1)


def run(cmd, **kwargs):
    log("$ " + " ".join(cmd))
    subprocess.run(cmd, check=True, **kwargs)


# ── Device id ─────────────────────────────────────────────────────────────────

def default_device_id():
    """Last 6 hex chars of the Pi's CPU serial — stable across re-imaging and
    short enough for a sticker. Falls back to random if unreadable."""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                m = re.match(r"Serial\s*:\s*([0-9a-fA-F]+)", line)
                if m:
                    return m.group(1)[-6:].lower()
    except OSError:
        pass
    return secrets.token_hex(3)


# ── cloudflared ───────────────────────────────────────────────────────────────

def install_cloudflared():
    if shutil.which("cloudflared"):
        log("cloudflared already installed")
        return
    machine = platform.machine()
    arch = "arm64" if machine == "aarch64" else "armhf" if machine.startswith("arm") else "amd64"
    deb = "/tmp/cloudflared.deb"
    url = CLOUDFLARED_DEB.format(arch=arch)
    log("downloading %s" % url)
    urllib.request.urlretrieve(url, deb)
    run(["sudo", "dpkg", "-i", deb])
    os.remove(deb)


# From apt, not pip: Raspberry Pi OS refuses system-wide pip installs, and
# apt's OpenCV is the build the sim runs on. ffmpeg transcodes recordings for
# the Library auto-upload; wl-mirror and wlr-randr mirror the touch panel onto
# a second monitor (displays.py). python3-serial talks to the stepper stage
# that moves the camera (stepper_link.py).
APT_PACKAGES = ["python3-opencv", "python3-numpy", "python3-flask", "ffmpeg",
                "wl-mirror", "wlr-randr", "python3-serial"]


def install_packages():
    run(["sudo", "apt-get", "update"])
    run(["sudo", "apt-get", "install", "-y"] + APT_PACKAGES)


# ── Portal registration ───────────────────────────────────────────────────────

def register_with_portal(args, device_id):
    req = urllib.request.Request(
        args.portal.rstrip("/") + "/api/provision",
        data=json.dumps({"device_id": device_id, "notes": args.notes}).encode(),
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Authorization": "Bearer %s" % args.provision_token,
            "CF-Access-Client-Id": args.cf_client_id,
            "CF-Access-Client-Secret": args.cf_client_secret,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        fail("portal rejected provisioning (HTTP %d): %s" % (e.code, e.read().decode()[:500]))
    except urllib.error.URLError as e:
        fail("cannot reach the portal at %s: %s" % (args.portal, e.reason))


# ── Services ──────────────────────────────────────────────────────────────────

def install_tunnel_service(tunnel_token):
    # `cloudflared service install` writes /etc/systemd/system/cloudflared.service
    # itself. If a previous install exists, refresh it.
    if os.path.exists("/etc/systemd/system/cloudflared.service"):
        run(["sudo", "cloudflared", "service", "uninstall"])
    run(["sudo", "cloudflared", "service", "install", tunnel_token])
    run(["sudo", "systemctl", "enable", "--now", "cloudflared"])


USER_UNITS = ["fluorosim.service", "fluorosim-mirror.service"]


def install_fluorosim_service():
    unit_dir = os.path.expanduser("~/.config/systemd/user")
    os.makedirs(unit_dir, exist_ok=True)
    for unit in USER_UNITS:
        shutil.copy(os.path.join(REPO_DIR, "pi_setup", unit),
                    os.path.join(unit_dir, unit))
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", "--now"] + USER_UNITS)
    install_desktop_shortcut()


def install_desktop_shortcut():
    """The FluoroSim desktop button. The repo copy names the bench Pi's home
    directory; .desktop files cannot expand ~, so it is rewritten here."""
    with open(os.path.join(REPO_DIR, "FluoroSim.desktop"), encoding="utf-8") as fh:
        text = fh.read().replace("/home/benknapp95/fluoro_simulator", REPO_DIR)
    desktop = os.path.expanduser("~/Desktop")
    os.makedirs(desktop, exist_ok=True)
    path = os.path.join(desktop, "FluoroSim.desktop")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(path, 0o755)
    log("desktop shortcut: %s" % path)
    # Let the user services run without an interactive login.
    run(["sudo", "loginctl", "enable-linger", os.environ.get("USER", "")])


def write_etc_file(path, content, mode="644", owner=None):
    run(["sudo", "mkdir", "-p", os.path.dirname(path)])
    subprocess.run(
        ["sudo", "tee", path],
        input=content + "\n", text=True, check=True,
        stdout=subprocess.DEVNULL,
    )
    run(["sudo", "chmod", mode, path])
    if owner:
        run(["sudo", "chown", "%s:%s" % (owner, owner), path])


def write_identity_files(device_id, portal_url, claim_secret):
    write_etc_file(DEVICE_ID_FILE, device_id)
    write_etc_file(PORTAL_URL_FILE, portal_url)
    if claim_secret:
        # The Remote Access tab (fluoro_web.py, running as the desktop user)
        # presents this to the portal's /api/device endpoints; nobody else on
        # the box needs to read it.
        write_etc_file(CLAIM_SECRET_FILE, claim_secret, mode="600",
                       owner=os.environ.get("USER", ""))
    else:
        log("WARNING: portal did not return a claim secret — on-device "
            "registration stays disabled until this Pi is re-provisioned "
            "against an updated portal")


# ── Verification ──────────────────────────────────────────────────────────────

def verify(hostname):
    """The hostname must answer with a redirect to the Access login — that
    proves both the tunnel is up AND the gate is in front of it."""
    url = "https://%s/" % hostname
    log("verifying %s (waiting for the tunnel to connect)" % url)
    deadline = time.time() + 120
    while time.time() < deadline:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT},
                                         method="GET")
            opener = urllib.request.build_opener(_NoRedirect())
            resp = opener.open(req, timeout=10)
            code = resp.getcode()
        except urllib.error.HTTPError as e:
            code = e.code
        except urllib.error.URLError:
            time.sleep(5)
            continue
        if code in (301, 302, 303, 307):
            log("OK — %s redirects to the Cloudflare Access login" % hostname)
            return True
        if code == 200:
            fail("%s answered 200 WITHOUT an Access login — the hostname is "
                 "publicly reachable ungated. Do not ship this device; check "
                 "the Access application in the Cloudflare dashboard." % hostname)
        time.sleep(5)
    log("WARNING: %s did not answer within 2 minutes. The tunnel may still be "
        "connecting; check `systemctl status cloudflared` and retry." % url)
    return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--portal", required=True, help="https://portal.<device-domain>")
    p.add_argument("--provision-token", required=True)
    p.add_argument("--cf-client-id", required=True,
                   help="Access service token id (CF-Access-Client-Id)")
    p.add_argument("--cf-client-secret", required=True,
                   help="Access service token secret")
    p.add_argument("--device-id", default=None,
                   help="override the id derived from the CPU serial")
    p.add_argument("--notes", default="", help="free-text note shown in /admin")
    args = p.parse_args()

    if os.geteuid() == 0:
        fail("run as the desktop user, not root (sudo is used where needed)")

    device_id = (args.device_id or default_device_id()).lower()
    log("device id: %s" % device_id)

    install_packages()
    install_cloudflared()

    result = register_with_portal(args, device_id)
    hostname = result["hostname"]
    log("registered with portal: %s%s"
        % (hostname, " (existing device, token re-issued)" if result.get("existing") else ""))

    install_tunnel_service(result["tunnel_token"])
    install_fluorosim_service()
    write_identity_files(device_id, args.portal.rstrip("/"),
                         result.get("claim_secret"))
    verify(hostname)

    print()
    log("─" * 60)
    log("Device ID : %s   (put this on the sticker)" % device_id)
    log("Panel URL : https://%s/" % hostname)
    log("Status    : unassigned — the customer can self-register on the")
    log("            device's Remote Access tab, or assign at %s/admin" % args.portal.rstrip("/"))
    log("─" * 60)


if __name__ == "__main__":
    main()
