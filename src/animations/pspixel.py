from animations.base import Animation

FRAME_MS = 30
COLORS = 5
PALETTE = (
    (59, 130, 246),
    (124, 92, 245),
    (179, 76, 224),
    (224, 82, 159),
    (242, 135, 74),
)
SEGMENT = 10
DOT_RADIUS = 1
COMET_LENGTH = 5
COMET_PEAK = 160
PULSE_STEPS = 64
PULSE_MASK = PULSE_STEPS - 1
PULSE_PEAK = 29
PULSE_RATE = 145
PULSE_PHASE = 9
PULSE_MIN = 128


class PSPixel(Animation):
    interval_ms = FRAME_MS
    segmenting_compatible = False

    def __init__(self, mode, params):
        super().__init__(mode, params)
        self._palette = self._build_palette(params.get("colors"))
        self._step = max(1, mode.speed * 256 * FRAME_MS // 1000)
        self._pulse = self._build_pulse()
        self._grad = None

    def _build_palette(self, colors):
        if not isinstance(colors, list) or len(colors) != COLORS:
            colors = PALETTE
        palette = []
        for i in range(COLORS):
            color = colors[i]
            if (
                not isinstance(color, (list, tuple))
                or len(color) != 3
                or any(isinstance(c, bool) or not isinstance(c, (int, float)) for c in color)
            ):
                color = PALETTE[i]
            corrected = []
            for c in color:
                c = max(0, min(255, int(c)))
                corrected.append(c * c // 255)
            palette.append(tuple(corrected))
        return palette

    def _build_pulse(self):
        lut = bytearray(PULSE_STEPS)
        for s in range(PULSE_STEPS):
            if s <= PULSE_PEAK:
                t = s * 255 // PULSE_PEAK
            else:
                t = (PULSE_STEPS - s) * 255 // (PULSE_STEPS - PULSE_PEAK)
            eased = t * t >> 8
            lut[s] = PULSE_MIN + ((255 - PULSE_MIN) * eased >> 8)
        return lut

    def _prepare(self, count):
        segments = max(1, count // SEGMENT)
        if count < SEGMENT:
            first = count // 2
        else:
            first = (count - segments * SEGMENT) // 2 + SEGMENT // 2
        self._anchors = [first + k * SEGMENT for k in range(segments)]
        palette = self._palette
        grad = bytearray(count * 3)
        for i in range(count):
            k = (i - first) // SEGMENT
            if k < 0:
                a = b = palette[0]
                local = 0
            elif k >= segments - 1:
                a = b = palette[(segments - 1) % COLORS]
                local = 0
            else:
                a = palette[k % COLORS]
                b = palette[(k + 1) % COLORS]
                local = i - first - k * SEGMENT
            j = i * 3
            grad[j] = a[1] + (b[1] - a[1]) * local // SEGMENT
            grad[j + 1] = a[0] + (b[0] - a[0]) * local // SEGMENT
            grad[j + 2] = a[2] + (b[2] - a[2]) * local // SEGMENT
        self._grad = grad
        self._zeros = bytes(count * 3)
        self._length = min(COMET_LENGTH, count)
        self._span = self._length * 256
        self._half = self._span // 2
        self._comets = max(1, (segments - 1) // 2)
        self._total = count * 256
        self._gap = self._total // self._comets

    def _blend(self, buffer, i, g, r, b):
        v = buffer[i] + g
        buffer[i] = 255 if v > 255 else v
        v = buffer[i + 1] + r
        buffer[i + 1] = 255 if v > 255 else v
        v = buffer[i + 2] + b
        buffer[i + 2] = 255 if v > 255 else v

    def _draw_dots(self, buffer, count, frame):
        step = frame * PULSE_RATE >> 8
        span = DOT_RADIUS + 1
        for n, center in enumerate(self._anchors):
            k = n % COLORS
            level = self._pulse[(step + k * PULSE_PHASE) & PULSE_MASK]
            color = self._palette[k]
            for d in range(-DOT_RADIUS, DOT_RADIUS + 1):
                pos = center + d
                if pos < 0 or pos >= count:
                    continue
                scale = level * (span - abs(d)) // span
                self._blend(
                    buffer,
                    pos * 3,
                    color[1] * scale >> 8,
                    color[0] * scale >> 8,
                    color[2] * scale >> 8,
                )

    def _draw_comets(self, buffer, count, frame):
        grad = self._grad
        span = self._span
        half = self._half
        total = self._total
        lead = frame * self._step % total
        for t in range(self._comets):
            head_fp = (lead + t * self._gap) % total
            head = head_fp >> 8
            frac = head_fp & 255
            for k in range(self._length + 1):
                dist = k * 256 + frac
                if dist >= span:
                    break
                if dist <= half:
                    scale = dist * COMET_PEAK // half
                else:
                    scale = (span - dist) * COMET_PEAK // half
                j = (head - k) % count * 3
                self._blend(
                    buffer,
                    j,
                    grad[j] * scale >> 8,
                    grad[j + 1] * scale >> 8,
                    grad[j + 2] * scale >> 8,
                )

    def render(self, buffer, count, frame):
        if self._grad is None:
            self._prepare(count)
        buffer[:] = self._zeros
        self._draw_dots(buffer, count, frame)
        self._draw_comets(buffer, count, frame)
        self.apply_brightness(buffer, count)
