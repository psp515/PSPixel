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
| `pspixel` | The project logo brought to the strip: five glowing dots that breathe in turn on an otherwise dark strip, and comets running along it whose color shifts from blue to orange as they travel. |

## PSPixel

`pspixel` recreates the project logo on the strip and scales by simply
repeating it:

- a **dot of 3 LEDs every 10 LEDs**, centered on the strip (so a 50-LED strip
  has 5 dots, 100 LEDs 10 dots, 144 LEDs 14 dots). A strip shorter than 10
  LEDs gets one dot in the middle. The dots breathe in turn, and the LEDs at a
  dot's edges are dimmer than its center;
- **comets of 5 LEDs** running along the strip, more of them on longer strips
  but not too many: one comet up to 40 LEDs, two from 50, three from 70, four
  from 90, and one more for every further 20 LEDs. They are spread evenly
  around the strip, and a comet's color blends between the colors of the dots
  it passes.

| Strip | Dots | Comets |
|---|---|---|
| 20 LEDs | 2 | 1 |
| 50 LEDs | 5 | 2 |
| 100 LEDs | 10 | 4 |
| 144 LEDs | 14 | 6 |

When the mode starts — after power-up, switching the LEDs on, or picking
`pspixel` — the strip begins dark and a single comet runs the length of it, and each
dot fades in as the comet passes over it. Once it reaches the end, the other comets join
in and the animation runs normally. Changing settings while it's running
doesn't replay this. The warm-up takes as long as one comet lap, so it follows
`speed`: about 10 seconds on a 100-LED strip at `10`, but a couple of minutes
at `1`.

One setting lives under `modes.pspixel`:

```json
"pspixel": {
  "colors": [[59, 130, 246], [124, 92, 245], [179, 76, 224], [224, 82, 159], [242, 135, 74]]
}
```

- `colors` — five dot colors as `[red, green, blue]` values. Dots take them in
  order and start over every five dots. The default is the logo's blue,
  violet, purple, pink and orange. On the [Web UI](../channels/webapi.md) modes
  page each color has its own picker. Colors are corrected for how LEDs show
  them, so the strip looks close to the colors you picked on screen. A wrong
  entry falls back to that color's default, and a list that isn't exactly
  five colors falls back to the whole default palette.

## Shared controls

These apply across modes and are set together with the mode (over
[MQTT](../channels/mqtt.md), or cycled with the [button](../channels/button.md)):

### Brightness

`brightness` runs from **1 to 100** — a simple percentage of full brightness.
`100` is as bright as the strip goes; lower values dim everything evenly.

### Speed

`speed` also runs from **1 to 100**, and controls how fast the animated modes
move. It affects `rainbow`, `runner`, and `blink`; `white` and `static` ignore
it.

| Mode | What speed feels like |
|---|---|
| `runner` | How fast the trail travels. `10` takes about 14 seconds to go once around a 144-LED strip; `100` sweeps it in under 2 seconds. |
| `rainbow` | How fast the rainbow scrolls. `10` is roughly one full color cycle per second; `100` is strobe-fast. |
| `blink` | How fast it flashes. `10` blinks a little slower than once a second; `100` blinks five times a second. |
| `pspixel` | How fast the comets travel, in LEDs per second — same feel as `runner`. The dots breathe at a fixed rate. |

Comfortable everyday values are around **5–20**.

### Color

`color` is a single `[red, green, blue]` value (each 0–255) used by the
color-driven modes — `static` fills the strip with it, `blink` flashes it, and
`runner`'s trail takes it. `white`, `rainbow` and `pspixel` ignore it.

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
