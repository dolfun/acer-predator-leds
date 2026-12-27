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

# Server
cd server
uv sync
uv run uvicorn predator_leds.main:app
```

For development, `bear` generates `compile_commands.json` for clangd:

```sh
cd kernel
make clean
bear -- make
```

## API

Interactive docs are at: <http://localhost:8000/docs>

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
