from animations.base import Animation

FRAME_MS = 30
SUBPIXELS = 256

PALETTE = (
    (59, 130, 246),
    (124, 92, 245),
    (179, 76, 224),
    (224, 82, 159),
    (242, 135, 74),
)
COLORS = len(PALETTE)

SEGMENT = 10
DOT_RADIUS = 1
COMET_LENGTH = 5
COMET_PEAK = 160
DOT_FADE = COMET_LENGTH

PULSE_STEPS = 64
PULSE_RISE = 29
PULSE_RATE = 145
PULSE_OFFSET = 9
PULSE_MIN = 128


def is_color(color):
    if not isinstance(color, (list, tuple)) or len(color) != 3:
        return False
    for value in color:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
    return True


def gamma(value):
    value = max(0, min(255, int(value)))
    return value * value // 255


def read_palette(colors):
    if not isinstance(colors, list) or len(colors) != COLORS:
        colors = PALETTE
    palette = []
    for i in range(COLORS):
        color = colors[i] if is_color(colors[i]) else PALETTE[i]
        palette.append((gamma(color[0]), gamma(color[1]), gamma(color[2])))
    return palette


def mix(a, b, part, whole):
    return (
        a[0] + (b[0] - a[0]) * part // whole,
        a[1] + (b[1] - a[1]) * part // whole,
        a[2] + (b[2] - a[2]) * part // whole,
    )


def build_pulse():
    pulse = bytearray(PULSE_STEPS)
    for step in range(PULSE_STEPS):
        if step <= PULSE_RISE:
            t = step * 255 // PULSE_RISE
        else:
            t = (PULSE_STEPS - step) * 255 // (PULSE_STEPS - PULSE_RISE)
        eased = t * t >> 8
        pulse[step] = PULSE_MIN + ((255 - PULSE_MIN) * eased >> 8)
    return pulse


class PSPixel(Animation):
    interval_ms = FRAME_MS
    segmenting_compatible = False

    def __init__(self, mode, params):
        super().__init__(mode, params)
        self._palette = read_palette(params.get("colors"))
        self._speed = max(1, mode.speed * SUBPIXELS * FRAME_MS // 1000)
        self._pulse = build_pulse()
        self._gradient = None

    def _prepare(self, count):
        segments = max(1, count // SEGMENT)
        if count < SEGMENT:
            first = count // 2
        else:
            first = (count - segments * SEGMENT) // 2 + SEGMENT // 2
        self._dots = [first + n * SEGMENT for n in range(segments)]
        self._gradient = self._build_gradient(count)
        self._blank = bytes(count * 3)
        self._comets = max(1, (segments - 1) // 2)
        self._comet_length = min(COMET_LENGTH, count)
        self._loop = count * SUBPIXELS
        self._comet_gap = self._loop // self._comets

    def _dot_color(self, n):
        return self._palette[n % COLORS]

    def _gradient_color(self, pos):
        dots = self._dots
        if pos <= dots[0]:
            return self._dot_color(0)
        if pos >= dots[-1]:
            return self._dot_color(len(dots) - 1)
        n = (pos - dots[0]) // SEGMENT
        return mix(self._dot_color(n), self._dot_color(n + 1), pos - dots[n], SEGMENT)

    def _build_gradient(self, count):
        gradient = bytearray(count * 3)
        for pos in range(count):
            r, g, b = self._gradient_color(pos)
            gradient[pos * 3] = r
            gradient[pos * 3 + 1] = g
            gradient[pos * 3 + 2] = b
        return gradient

    def _add(self, buffer, pos, r, g, b, scale):
        i = pos * 3
        buffer[i] = min(255, buffer[i] + (g * scale >> 8))
        buffer[i + 1] = min(255, buffer[i + 1] + (r * scale >> 8))
        buffer[i + 2] = min(255, buffer[i + 2] + (b * scale >> 8))

    def _reveal(self, center, head):
        passed = head - center * SUBPIXELS
        return max(0, min(256, passed * 256 // (DOT_FADE * SUBPIXELS)))

    def _draw_dots(self, buffer, count, frame, head=None):
        phase = frame * PULSE_RATE >> 8
        for n, center in enumerate(self._dots):
            reveal = 256 if head is None else self._reveal(center, head)
            if reveal == 0:
                break
            k = n % COLORS
            level = self._pulse[(phase + k * PULSE_OFFSET) % PULSE_STEPS] * reveal >> 8
            r, g, b = self._palette[k]
            for d in range(-DOT_RADIUS, DOT_RADIUS + 1):
                pos = center + d
                if 0 <= pos < count:
                    scale = level * (DOT_RADIUS + 1 - abs(d)) // (DOT_RADIUS + 1)
                    self._add(buffer, pos, r, g, b, scale)

    def _comet_brightness(self, distance):
        span = self._comet_length * SUBPIXELS
        half = span // 2
        if distance <= half:
            return distance * COMET_PEAK // half
        return (span - distance) * COMET_PEAK // half

    def _draw_comet(self, buffer, count, head, wrap):
        gradient = self._gradient
        for k in range(self._comet_length):
            pos = head // SUBPIXELS - k
            if pos < 0 and not wrap:
                break
            pos %= count
            scale = self._comet_brightness(k * SUBPIXELS + head % SUBPIXELS)
            i = pos * 3
            self._add(buffer, pos, gradient[i], gradient[i + 1], gradient[i + 2], scale)

    def _draw_warmup(self, buffer, count, frame, head):
        self._draw_dots(buffer, count, frame, head)
        self._draw_comet(buffer, count, head, False)

    def _draw_running(self, buffer, count, frame, travelled):
        self._draw_dots(buffer, count, frame)
        lead = travelled % self._loop
        for c in range(self._comets):
            head = (lead + c * self._comet_gap) % self._loop
            self._draw_comet(buffer, count, head, True)

    def render(self, buffer, count, frame):
        if self._gradient is None:
            self._prepare(count)
        buffer[:] = self._blank
        travelled = frame * self._speed
        if travelled < self._loop:
            self._draw_warmup(buffer, count, frame, travelled)
        else:
            self._draw_running(buffer, count, frame, travelled)
        self.apply_brightness(buffer, count)
