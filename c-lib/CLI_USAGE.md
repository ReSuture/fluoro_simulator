# OBSBOT CLI Usage

## Syntax

```
obsbot-cli <command> [args] [--sn <SN>]
```

- `<command>` is required.
- Most commands accept `--sn <SN>` (or a positional `SN`) to target a device.
  If omitted, the first detected device is used.

## Commands

```
list                                               List connected devices
info [SN] [--sn <SN>]                               Show basic info for a device
status [SN] [--sn <SN>]                             Show basic status fields
scan [--mdns <on|off>] [--wait <N>]                 Trigger a manual scan
status-callback [--seconds <N>] [--sn <SN>]         Print status updates
event-callback [--seconds <N>] [--sn <SN>]          Print event notifications
device-status <run|sleep|privacy|1|3|4> [--sn <SN>]  Set run/sleep/privacy
gimbal-angle <pitch> <yaw> [roll] [--sn <SN>]       Set gimbal motor angles
gimbal-speed <pitch> <pan> [roll] [--sn <SN>]       Set gimbal speed
boot-preset <id> <name> <zoom> <yaw> <pitch> <roll> [roi_cx roi_cy roi_alpha] [--sn <SN>]
preset-add <id> <name> <zoom> <yaw> <pitch> <roll> [roi_cx roi_cy roi_alpha] [--sn <SN>]
ai-enable [--work-mode <N>] [--sub-mode <N>] [--track-mode <N>] [--sn <SN>]
ai-disable [--sn <SN>]
ai-tracking-type <type> [--sn <SN>]
zoom-absolute <zoom> [--sn <SN>]
zoom-absolute-speed <zoom_ratio> <zoom_speed> [--sn <SN>]
fov <86|78|65|enum> [--sn <SN>]
media-mode <mode> [--bg-mode <mode>] [--sn <SN>]
hdr <on|off|mode> [--sn <SN>]
face-focus <on|off> [--sn <SN>]
manual-focus <value> [--auto <0|1>] [--sn <SN>]
white-balance <type> <param> [--sn <SN>]
take-photos <operation> [param] [--sn <SN>]
download-file <mini_path> <path> [--index <N>] [--file-type <N>] [--wait <N>] [--sn <SN>]
```

## Examples

```
./build/obsbot-cli list
./build/obsbot-cli info --sn 12345678901234
./build/obsbot-cli status 12345678901234
./build/obsbot-cli status-callback --seconds 8 --sn 12345678901234
./build/obsbot-cli scan --mdns on --wait 5
./build/obsbot-cli gimbal-angle 0 -45 90 --sn 12345678901234
./build/obsbot-cli gimbal-speed -45 60 60 --sn 12345678901234
./build/obsbot-cli device-status sleep --sn 12345678901234
./build/obsbot-cli zoom-absolute 1.5 --sn 12345678901234
./build/obsbot-cli fov 86 --sn 12345678901234
./build/obsbot-cli hdr on --sn 12345678901234
./build/obsbot-cli download-file ./thumb.jpg ./image.jpg --index 0 --file-type 16 --wait 15 --sn 12345678901234
```

## Exit codes

- `0` success
- `1` invalid usage
- `2` device not found
- `3` unsupported command for device type
- `4` command failed
- `5` timeout (download-file)

## Global options

- `--sn <SN>`: target a specific device serial number.
- `--seconds <N>`: duration for callbacks (status/event).
## Scan command

### `scan [--mdns <on|off>] [--wait <N>]`

- `--mdns`: enable/disable mDNS network discovery (default `off`)
- `--wait`: seconds to wait before listing devices (default `3`)


## Callback commands

### `status-callback [--seconds <N>]`

- `--seconds`: how long to listen (default `5`)

### `event-callback [--seconds <N>]`

- `--seconds`: how long to listen (default `5`)

## Device status

### `device-status <run|sleep|privacy|1|3|4>`

- `run` / `1`: normal mode
- `sleep` / `3`: sleep mode
- `privacy` / `4`: privacy mode

## Gimbal command arguments

### `gimbal-angle <pitch> <yaw> [roll]`

- `pitch` (degrees): valid range `-90` to `90`
- `yaw` (degrees): valid range `-180` to `180`
- `roll` (degrees): valid range `-180` to `180` (not used by the SDK right now)

### `gimbal-speed <pitch> <pan> [roll]`

- `pitch` (deg/sec): valid range `-90` to `90`
- `pan` (deg/sec): valid range `-180` to `180`
- `roll` (deg/sec): valid range `-180` to `180` (not used by the SDK right now)

## Preset command arguments

### `boot-preset <id> <name> <zoom> <yaw> <pitch> <roll> [roi_cx roi_cy roi_alpha]`

- `id`: preset ID (integer)
- `name`: preset name (max 63 chars)
- `zoom`: zoom level (normalized, typically `1.0`–`2.0`)
- `yaw`, `pitch`, `roll`: degrees
- `roi_cx`, `roi_cy`, `roi_alpha`: tail air ROI values (optional)

### `preset-add <id> <name> <zoom> <yaw> <pitch> <roll> [roi_cx roi_cy roi_alpha]`

Same args as `boot-preset`. The command adds a preset and triggers it.

## AI command arguments

### `ai-enable`

- `--work-mode <N>`: `Device::AiWorkModeType` for Tiny2 series
- `--sub-mode <N>`: `Device::AiSubModeType` for Tiny2 series
- `--track-mode <N>`: `Device::AiTrackModeType` for Tail series

### `ai-tracking-type <type>`

- `type`: `standard`, `headroom`, `motion`, or a numeric `Device::AiVerticalTrackType`

## Zoom commands

### `zoom-absolute <zoom>`

- `zoom`: normalized zoom (valid range `1.0`–`2.0`)

### `zoom-absolute-speed <zoom_ratio> <zoom_speed>`

- `zoom_ratio`: integer ratio used by the SDK (see vendor docs)
- `zoom_speed`: integer speed used by the SDK

## FOV command

### `fov <86|78|65|enum>`

- `86`, `78`, `65` map to `FovType86`, `FovType78`, `FovType65`
- `enum`: numeric `Device::FovType`

## Media mode

### `media-mode <mode> [--bg-mode <mode>]`

- `mode`: numeric `Device::MediaMode`
- `--bg-mode`: optional numeric `Device::MediaBgMode` (only meaningful when
  media mode is background)

## HDR

### `hdr <on|off|mode>`

- `on` -> `DevWdrModeDol2TO1`
- `off` -> `DevWdrModeNone`
- `mode` -> numeric `Device::DevWdrMode`

## Face focus

### `face-focus <on|off>`

- `on` enables face focus
- `off` disables face focus

## Manual focus

### `manual-focus <value> [--auto <0|1>]`

- `value`: focus value (integer)
- `--auto`: set auto focus flag (0/1)

## White balance

### `white-balance <type> <param>`

- `type`: numeric `Device::DevWhiteBalanceType`
- `param`: device-specific parameter (integer)

## Take photos (Tail series)

### `take-photos <operation> [param]`

- `operation`: `0` stop, `1` normal, `2` burst
- `param`: burst count or `>0xFFFF` to continue until stop

## Download file

### `download-file <mini_path> <path> [--index <N>] [--file-type <N>] [--wait <N>]`

- `mini_path`: thumbnail save path
- `path`: full image/video save path
- `--index`: image index (default `0`)
- `--file-type`: numeric `Device::FileType` (default `DownloadImage0` = 16)
- `--wait`: max seconds to wait for callback (default `10`)


