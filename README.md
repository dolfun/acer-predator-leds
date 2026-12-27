# Acer Predator LEDs

Control the RGB LEDs of the Acer Predator Helios 16 laptop (PH16-72) on Linux.

| LED Region | Interface |
| --- | --- |
| Base logo | WMI |
| Infinity mirror | WMI |
| Cover logo | USB |
| Keyboard | USB |
| MagKey (WASD) | USB |

## Setup

Requires `dkms`, kernel headers (6.12+) and `uv`.

```sh
# Kernel module
sudo dkms install ./kernel
sudo modprobe predator-leds

# Access to the USB LEDs
sudo cp udev/70-predator-leds.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger --action=add --subsystem-match=hidraw

# Server
cd server
uv sync
uv run uvicorn predator_leds.main:app --port 5337

# Or a systemd service, starts at boot (run from the repo root)
# Clone the repo in home or change path in the service file
UV_PROJECT_ENVIRONMENT=venv uv sync --project server
systemctl --user enable --now "$PWD/systemd/predator-leds.service"
sudo loginctl enable-linger "$USER"
```

## API

Interactive docs are at: <http://localhost:5337/docs>

## Web UI

Open <http://localhost:5337>, or <https://dolfun.github.io/acer-predator-leds/> with the server running.

## Protocols

All bytes are in hex.

### WMI

The firmware exposes these methods under the GUID `7A4DDFE7-5B5D-40B4-8595-4408E0CC7F56`, instance 0.
They return 0 on success.

| Method | ID | Input | Used by |
| --- | --- | --- | --- |
| `SetGamingLED` | 2 | 16 bytes | Infinity mirror |
| `SetGamingRgbKb` | 6 | 8 bytes | Infinity mirror |
| `SetGamingLEDBehavior` | 10 | 8 bytes | Base logo |
| `SetGamingLEDColor` | 12 | 8 bytes | Base logo |
| `SetGamingKBBacklight` | 20 | 16 bytes | Infinity mirror |

The inputs below use these placeholders:

| Placeholder | Meaning | Values |
| --- | --- | --- |
| `EF` | Effect | listed for each LED |
| `R G B` | Color | `00` to `ff` each |
| `BR` | Brightness | `00` to `64` (0 to 100%) |
| `SP` | Speed | `01` (slowest) to `05` (fastest) |

#### Base logo

Every change takes two calls, in this order:

```text
SetGamingLEDColor     01 R  G  B  BR SP 00 00
SetGamingLEDBehavior  01 00 EF 00 00 00 00 00
```

| Effect | `EF` | Notes |
| --- | --- | --- |
| Static | `01` | `SP` is always `01` |
| Breathing | `03` | |
| Neon | `04` | `R G B` is always `00 00 00` |

The kernel module takes the same values as 6 bytes, written to `/dev/predator-base-logo`:

```text
EF R G B BR SP
```

#### Infinity mirror

It has 7 zones. Left and right are as seen from behind the laptop.

**Static** gives each zone its own color. It takes 9 calls, in this order:

```text
SetGamingLED          10 00 00 00 00 00 ff ff ff ff ff ff 55 15 00 00
SetGamingKBBacklight  00 00 BR 00 00 00 00 00 03 02 00 00 00 00 00 00
SetGamingRgbKb        00 R  G  B  08 ZZ 00 00    (once per zone)
```

`ZZ` selects the zone. From left to right: `01`, `02`, `04`, `08`, `10`, `20`, `40`.

**Dynamic** effects run on the whole mirror and take a single call:

```text
SetGamingKBBacklight  EF SP BR 00 DR 00 G  B  03 02 00 00 00 00 00 00
```

`DR` is the direction, `01` for right and `02` for left. Only wave uses it, the others send `01`.
The color can't be chosen, `G B` is fixed for each effect:

| Effect | `EF` | `G B` |
| --- | --- | --- |
| Breathing | `01` | `ae c7` |
| Neon | `02` | `00 00` |
| Wave | `03` | `00 00` |
| Snake | `09` | `ae c7` |
| Lightning | `0a` | `ae c7` |
| Stack | `0b` | `ae c7` |
| Motion point | `0c` | `ae c7` |
| Zoom | `0d` | `ae c7` |

The kernel module takes both modes as 25 bytes, written to `/dev/predator-infinity-mirror`:

```text
EF BR SP DR, then R G B for each zone from left to right
```

- Static: `EF`, `SP` and `DR` are `00`
- Dynamic: all colors are `00 00 00`

### USB

These LEDs take 8-byte packets, sent as HID feature reports (report ID 0) about 60 ms apart.
The last byte of each packet, `CS`, is a checksum: `ff` minus the sum of the first 7 bytes, keeping only the lowest byte.

#### Cover logo

USB ID `0d62:ba51`, interface 0. It has 3 zones. Left and right are as seen from behind the laptop.

| Placeholder | Meaning | Values |
| --- | --- | --- |
| `EF` | Effect | listed below |
| `R G B` | Color | `00` to `ff` each |
| `BR` | Brightness | `00` to `64` (0 to 100%) |
| `SP` | Speed | `09` (slowest) to `01` (fastest), odd values only |

**Static** with a color per zone takes 4 packets, in this order:

```text
08 01 01 05 BR 01 00 CS
14 01 ZZ R  G  B  03 CS    (once per zone)
```

`ZZ` selects the zone. From left to right: `01`, `02`, `03`.

**Static rainbow** takes 2 packets:

```text
14 01 00 00 00 00 03 CS
08 00 01 09 BR 08 01 CS
```

**Dynamic** effects run on the whole logo and take 2 packets:

```text
14 EF 00 R  G  B  XX CS
08 00 EF SP BR YY DR CS
```

| Effect | `EF` | `R G B` | `XX` | `YY` | `DR` |
| --- | --- | --- | --- | --- | --- |
| Breathing | `02` | any | `02` | `00` | `04` |
| Breathing, rainbow | `02` | `00 00 00` | `03` | `08` | `04` |
| Wave | `03` | `00 00 00` | `02` | `08` | `01` up-left, `02` up-right, `03` right, `04` down |
| Snake | `05` | any | `02` | `00` | `01` right, `02` down |
| Snake, rainbow | `05` | `00 00 00` | `03` | `08` | `01` right, `02` down |
| Neon | `08` | `00 00 00` | `02` | `08` | `03` |

#### Keyboard

USB ID `05af:666a`, interface 3. WASD (MagKey) is a separate zone in the same device.

| Placeholder | Meaning | Values |
| --- | --- | --- |
| `EF` | Effect | listed below |
| `R G B` | Color | `00` to `ff` each |
| `BR` | Brightness | `00` to `32` (0 to 100%) |
| `SP` | Speed | `01` (fastest) to `09` (slowest) |

Every sequence starts with these 3 packets, shown as `START` below:

```text
88 00 00 00 00 00 00 CS
b1 00 00 00 00 00 00 CS
08 02 00 00 00 00 00 CS
```

**Effects** on the whole keyboard first make WASD follow the other keys, then set the effect:

```text
START
08 02 40 0a 32 00 00 CS
14 00 01 00 00 00 00 CS
START
08 02 EF SP BR XX DR CS
14 00 00 R  G  B  00 CS
```

| Effect | `EF` | `R G B` |
| --- | --- | --- |
| Static | `01` | any, `SP` is always `0a` |
| Breathing | `02` | any |
| Wave | `03` | `00 00 00` |
| Snake | `05` | any |
| Ripple | `06` | any |
| Neon | `08` | `00 00 00` |
| Rain drop | `0a` | any |
| Lightning | `12` | any |
| Fireball | `27` | any |
| Snow | `28` | any |
| Heartbeat | `29` | any |
| Dazzling | `2a` | `ff ff ff` |
| Matrix | `2b` | any |

- `XX` is `00`. For effects that take a color, `e0` with the color `00 00 00` makes them change colors on their own.
- `DR` is the direction, only used by wave: `01` right, `02` left, `03` up, `04` down, `05` clockwise, `06` counter-clockwise. The others send `00`.

**Per-key** colors are sent as 64-byte packets, without a checksum, through the interrupt endpoint (a plain write to the hidraw device).
Each one holds 16 LEDs of 4 bytes: `00 R G B`.

```text
START
12 00 00 08 00 00 00 CS
(8 color packets for all keys except WASD)
08 02 33 05 BR 08 01 CS
START
08 02 4f 0a BR 00 00 CS
14 00 01 00 00 00 00 CS
13 00 00 08 00 00 00 CS
(1 color packet for WASD)
08 02 4f 05 BR 08 01 CS
```

- The position of each key is in [`keys.csv`](server/predator_leds/keys.csv): `payload_index` is the packet, `byte_index` the offset in it.
- WASD have 3 LEDs each, in the order W, A, S, D.
