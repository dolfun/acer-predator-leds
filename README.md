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

Requires `make`, `gcc`, kernel headers (6.12+) and `uv`.

```sh
# Kernel module
cd kernel
make
sudo insmod predator-leds.ko

# Server
cd ../server
uv sync
uv run uvicorn predator_leds.main:app
```

## API

Interactive docs are at: <http://localhost:8000/docs>

An invalid request returns `422`. If the LED can't be reached, it returns `503`.

### `PUT /leds/base-logo`

| effect | color | brightness | speed |
| --- | --- | --- | --- |
| static | #rrggbb | 0-100 | - |
| breathing | #rrggbb | 0-100 | 1-5 |
| neon | - | 0-100 | 1-5 |

All listed fields are required. Speed 5 is the fastest.

Example:

```json
{"effect": "breathing", "color": "#ff00ff", "brightness": 100, "speed": 5}
```

## Protocols

All bytes are in hex.

### WMI

GUID `7A4DDFE7-5B5D-40B4-8595-4408E0CC7F56`, instance 0. Methods return 0 on success.

| Method | ID | Input |
| --- | --- | --- |
| `SetGamingLEDBehavior` | 10 | 8 bytes |
| `SetGamingLEDColor` | 12 | 8 bytes |

### Base logo

```text
/dev/predator-base-logo  EF R  G  B  BR SP
SetGamingLEDColor        01 R  G  B  BR SP 00 00
SetGamingLEDBehavior     01 00 EF 00 00 00 00 00
```

| Effect | `EF` | `R G B` | `BR` | `SP` |
| --- | --- | --- | --- | --- |
| Static | `01` | any | `00`-`64` | `01` |
| Breathing | `03` | any | `00`-`64` | `01`-`05` |
| Neon | `04` | `00 00 00` | `00`-`64` | `01`-`05` |
