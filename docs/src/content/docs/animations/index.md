---
title: Animations
description: "The lighting modes and the shared brightness, speed, colour and direction controls."
---

An **animation** is one lighting mode — a look the strip shows. You pick a
mode, and a few shared controls (brightness, speed, color, direction) tune how
it looks. Everything you choose is saved, so the strip comes back the same
after a power cut.

## Modes

| Mode | What it looks like |
|---|---|
| `off` | Fades the strip smoothly down to black, then stays off. |
| `white` | Solid white. |
| `static` | A solid color of your choosing (see [Color](#color)). Fades in from one end when you switch to it. |
| `blink` | Your chosen color flashing on and off. Speed controls how fast it blinks. |
| `rainbow` | A rainbow that scrolls along the strip. Its speed and direction are adjustable, and it works with [segmenting](#segmenting). |
| `runner` | A short trail of light that chases along the strip, brightest in the middle and fading at the ends. |
| `pspixel` | The project logo on a dark strip: a 3-LED dot every 10 LEDs, breathing in turn in five colors that repeat every five dots, and 5-LED comets whose color blends between the dots they pass — more comets on longer strips (1 up to 40 LEDs, 2 from 50, then one more every 20 LEDs). It starts dark, with a single comet lighting each dot as it passes, then the rest join in. Set the five colors with `modes.pspixel.colors` (pickers on the Web UI modes page); it ignores `color` and doesn't use [segmenting](#segmenting). |
| `fairy` | Christmas-tree fairy lights: every LED takes the next color from a repeating list (red, green, blue, orange by default), and each one gently breathes between about a third and full brightness at its own pace, so the strip looks softly alive. When you switch to it, the lights pop on one by one in a scattered order over about a second and a half. Set the colors with `modes.fairy.colors` — a list of 1 to 8 hex colors like `"#ffff00"` (add or remove pickers on the Web UI modes page). It ignores `color` and doesn't use [segmenting](#segmenting). |

## Shared controls

These apply across modes and are set together with the mode (over
[MQTT](../channels/mqtt.md), or cycled with the [button](../channels/button.md)):

### Brightness

`brightness` runs from **1 to 100**. `100` is as bright as the strip goes;
lower values dim everything evenly. By default `1` is not fully dark but about
10% of full brightness, so the strip never looks off while it's on — see
[Speed and brightness range](#speed-and-brightness-range).

### Speed

`speed` also runs from **1 to 100**, and controls how fast the animated modes
move. It affects `rainbow`, `runner`, `blink`, `pspixel` and `fairy`; `white` and `static` ignore
it. With the default range, `100` is tuned to stay comfortable to watch rather
than strobe-fast — see [Speed and brightness range](#speed-and-brightness-range).

| Mode | What speed feels like |
|---|---|
| `runner` | How fast the trail travels. `10` takes about 14 seconds to go once around a 144-LED strip; `100` sweeps it in about 2 seconds. |
| `rainbow` | How fast the rainbow scrolls. `10` is roughly one full color cycle per second; `100` is about seven cycles a second. |
| `blink` | How fast it flashes. `10` blinks a little slower than once a second; `100` blinks twice a second. |
| `pspixel` | How fast the comets travel — same feel as `runner`, so the first-lap start-up is slower at low speeds. The dots breathe at a fixed rate. |
| `fairy` | How fast the lights breathe. `10` is one slow breath every 2–4 seconds per LED; `100` is about two breaths a second. The start-up always takes the same time. |

Comfortable everyday values are around **5–20**.

### Speed and brightness range

You can change what `1` and `100` mean for speed and brightness, on the Web
UI's configuration page (LEDs card). These are device settings, saved with the
rest of the configuration and kept across restarts. They take effect as soon
as you save, and they can only be changed from the Web UI (not over MQTT, the
button or the remote).

| Setting | Default | What it does |
|---|---|---|
| `leds.speed.min` | `5` | How fast speed `1` runs. Raise it if the slowest setting is too sluggish. |
| `leds.speed.max` | `70` | How fast speed `100` runs. Lower it if the fastest setting is too frantic. |
| `leds.brightness.min` | `10` | How bright brightness `1` is, in percent of full brightness. |
| `leds.brightness.max` | `100` | How bright brightness `100` is. Lower it to cap the strip's brightness (and power draw). |

Values run from 1 to 100, and everything in between is spread evenly. If a
minimum is set higher than its maximum, it is lowered to match.

### Color

`color` is a single `[red, green, blue]` value (each 0–255) used by the
color-driven modes — `static` fills the strip with it, `blink` flashes it, and
`runner`'s trail takes it. `white`, `rainbow`, `pspixel` and `fairy` ignore it.

### Direction

`direction` is either `"forward"` or `"backward"`. `"backward"` mirrors the
strip so animations play from the far end instead of the near end. It affects
every mode except `off`.

## Segmenting

Segmenting splits the strip into repeating blocks, so a pattern repeats every
few LEDs instead of stretching across the whole strip once. Configure it under
`leds.segmenting`:

```json
"segmenting": {"enabled": true, "length": 5}
```

- `enabled` turns it on; `length` is how many LEDs each repeat spans (minimum
  2).
- It only affects modes that repeat sensibly — mainly `rainbow`. Solid fills
  and the single running trail always use the whole strip.
- If `length` ends up as large as the strip, the whole strip is treated as one
  block (no repeat).

:::note
The animation code interface, frame rendering, and how to add a new mode are
in [Animation internals](../contributing/animations.md).
:::
