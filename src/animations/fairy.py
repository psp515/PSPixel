import math

from animations.base import Animation
from animations.palette import gamma, hex_color

FRAME_MS = 40
DEFAULT_COLORS = ["#ff0000", "#00ff00", "#0000ff", "#ff8000"]
MAX_COLORS = 8

STARTUP_FRAMES = 1500 // FRAME_MS
FADE_FRAMES = 300 // FRAME_MS

BREATH_STEPS = 64
BREATH_MIN = 64
CYCLE_MASK = BREATH_STEPS * 256 - 1
SPEED_UNIT = 4
RATE_MIN = 4
RATES = 4
PHASE_SCALE = BREATH_STEPS


def read_palette(colors):
    palette = []
    if isinstance(colors, list):
        for text in colors:
            color = hex_color(text)
            if color is not None:
                palette.append((gamma(color[0]), gamma(color[1]), gamma(color[2])))
            if len(palette) == MAX_COLORS:
                break
    if not palette:
        return read_palette(DEFAULT_COLORS)
    return palette


def build_breath():
    breath = bytearray(BREATH_STEPS)
    for step in range(BREATH_STEPS):
        wave = (1 - math.cos(2 * math.pi * step / BREATH_STEPS)) / 2
        breath[step] = BREATH_MIN + int((255 - BREATH_MIN) * wave + 0.5)
    return breath


class Fairy(Animation):
    interval_ms = FRAME_MS
    segmenting_compatible = False

    def __init__(self, mode, params):
        super().__init__(mode, params)
        self._palette = read_palette(params.get("colors"))
        self._step = self.speed * SPEED_UNIT
        self._breath = build_breath()
        self._start = None

    def _prepare(self, count):
        self._start = bytearray(count)
        self._phase = bytearray(count)
        self._rate = bytearray(count)
        seed = 0x2F6B
        for i in range(count):
            seed = (seed * 25173 + 13849) & 0xFFFF
            self._start[i] = (seed >> 8) * STARTUP_FRAMES >> 8
            seed = (seed * 25173 + 13849) & 0xFFFF
            self._phase[i] = seed >> 8
            seed = (seed * 25173 + 13849) & 0xFFFF
            self._rate[i] = RATE_MIN + (seed >> 8) % RATES

    def render(self, buffer, count, frame):
        if self._start is None:
            self._prepare(count)
        base = (frame & CYCLE_MASK) * self._step & CYCLE_MASK
        palette = self._palette
        colors = len(palette)
        breath = self._breath
        start = self._start
        phase = self._phase
        rate = self._rate
        c = 0
        for i in range(count):
            begin = start[i]
            if frame < begin:
                level = 0
            else:
                pos = (base * rate[i] + phase[i] * PHASE_SCALE) & CYCLE_MASK
                level = breath[pos >> 8] + 1
                age = frame - begin
                if age < FADE_FRAMES:
                    level = level * age // FADE_FRAMES
            r, g, b = palette[c]
            j = i * 3
            buffer[j] = g * level >> 8
            buffer[j + 1] = r * level >> 8
            buffer[j + 2] = b * level >> 8
            c += 1
            if c == colors:
                c = 0
        self.apply_brightness(buffer, count)
