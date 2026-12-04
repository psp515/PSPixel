"""
Quick helper (runs ON the device, MicroPython): renders a single animation
mode on the strip with the settings below, without starting the app (no
Wi-Fi, MQTT, Web UI or config.json). Prints free memory and average render
time every few seconds. Needs `src/` already on the device.

Usage:
    mpremote run helpers/mode_tester.py

Stop with Ctrl-C, the strip is turned off on exit.
"""
import gc
import sys
import time

if "src" not in sys.path:
    sys.path.append("src")

import machine
import neopixel

from animations.registry import MODES, load
from defaults import DEFAULTS

MODE = None
PARAMS = None
COUNT = 100
PIN = 0
BRIGHTNESS = 50
SPEED = 10
COLOR = [255, 120, 0]
SECONDS = 0
REPORT_MS = 3000


def build_params(mode):
    params = dict(DEFAULTS["modes"].get(mode, {}))
    if PARAMS:
        params.update(PARAMS)
    return params


class TestMode:
    on = True
    brightness = BRIGHTNESS
    speed = SPEED
    color = COLOR

    def __init__(self, mode, params):
        self.current = mode
        self._params = params

    def limits(self, name):
        limits = DEFAULTS["leds"][name]
        return (limits["min"], limits["max"])

    def params(self, name=None):
        return self._params


def main():
    mode = MODE or DEFAULTS["mode"]["current"]
    if mode not in MODES:
        print("unknown mode", mode, "- available:", ", ".join(MODES))
        return
    params = build_params(mode)
    np = neopixel.NeoPixel(machine.Pin(PIN), COUNT)
    gc.collect()
    before = gc.mem_free()
    anim = load(mode)(TestMode(mode, params), params)
    gc.collect()
    print("mode", mode, "params", params, "leds", COUNT)
    print("free memory", gc.mem_free(), "(load + init used", before - gc.mem_free(), "bytes)")

    frame = 0
    render_us = 0
    frames = 0
    started = time.ticks_ms()
    last_report = started
    try:
        while True:
            t0 = time.ticks_us()
            anim.render(np.buf, COUNT, frame)
            render_us += time.ticks_diff(time.ticks_us(), t0)
            frames += 1
            np.write()
            frame += 1
            now = time.ticks_ms()
            if time.ticks_diff(now, last_report) >= REPORT_MS:
                print(
                    "frame", frame,
                    "avg render", render_us // frames, "us",
                    "budget", anim.interval_ms * 1000, "us",
                    "free", gc.mem_free(),
                )
                render_us = 0
                frames = 0
                last_report = now
            if SECONDS and time.ticks_diff(now, started) >= SECONDS * 1000:
                break
            time.sleep_ms(anim.interval_ms)
    except KeyboardInterrupt:
        pass
    finally:
        np.fill((0, 0, 0))
        np.write()
        print("stopped")


main()
