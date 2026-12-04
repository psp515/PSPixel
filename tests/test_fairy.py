from animations.fairy import (
    BREATH_MIN,
    DEFAULT_COLORS,
    FADE_FRAMES,
    MAX_COLORS,
    STARTUP_FRAMES,
    Fairy,
    read_palette,
)
from animations.palette import gamma, hex_color
from animations.registry import load
from state import StateManager

SETTLED = STARTUP_FRAMES + FADE_FRAMES


def make_mode(brightness=100, speed=10):
    state = StateManager(
        {
            "mode": {
                "current": "fairy",
                "brightness": brightness,
                "speed": speed,
                "on": True,
                "color": [255, 255, 255],
                "direction": "forward",
            },
            "modes": {"fairy": {}},
        }
    )
    return state.mode


def frame_pixels(count, frame, speed=10, **params):
    anim = Fairy(make_mode(speed=speed), params)
    buffer = bytearray(count * 3)
    anim.render(buffer, count, frame)
    return [(buffer[i * 3 + 1], buffer[i * 3], buffer[i * 3 + 2]) for i in range(count)]


def lit(pixel):
    return sum(pixel) > 0


def default_palette():
    return [tuple(gamma(c) for c in hex_color(text)) for text in DEFAULT_COLORS]


def test_registry_loads_fairy():
    assert load("fairy") is Fairy


def test_default_colors_are_red_green_blue_orange():
    assert DEFAULT_COLORS == ["#ff0000", "#00ff00", "#0000ff", "#ff8000"]


def test_read_palette_applies_gamma_to_hex_colors():
    assert read_palette(["#ff0000", "#808080"]) == [(255, 0, 0), (64, 64, 64)]


def test_read_palette_skips_invalid_entries():
    assert read_palette(["#ff0000", "nope", 12, "#00ff00"]) == [(255, 0, 0), (0, 255, 0)]


def test_read_palette_falls_back_to_defaults():
    for colors in (None, "red", [], ["bad", "#12"]):
        assert read_palette(colors) == default_palette(), colors


def test_read_palette_limits_color_count():
    assert len(read_palette(["#ffffff"] * (MAX_COLORS + 3))) == MAX_COLORS


def test_first_frame_is_dark():
    assert not any(lit(p) for p in frame_pixels(50, 0))


def test_startup_lights_leds_in_scattered_order():
    pixels = frame_pixels(100, STARTUP_FRAMES // 2)
    lit_count = sum(1 for p in pixels if lit(p))
    assert 10 < lit_count < 90
    first_half = sum(1 for p in pixels[:50] if lit(p))
    second_half = sum(1 for p in pixels[50:] if lit(p))
    assert first_half > 0 and second_half > 0


def test_all_leds_lit_after_startup():
    assert all(lit(p) for p in frame_pixels(100, SETTLED))


def test_led_fades_in_over_several_frames():
    anim = Fairy(make_mode(), {})
    count = 60
    buffer = bytearray(count * 3)
    anim.render(buffer, count, 0)
    i = max(range(count), key=lambda k: anim._start[k])
    start = anim._start[i]
    levels = []
    for frame in range(start, start + FADE_FRAMES + 1):
        anim.render(buffer, count, frame)
        levels.append(max(buffer[i * 3 : i * 3 + 3]))
    assert levels[0] == 0
    assert 0 < levels[FADE_FRAMES // 2] < levels[-1]


def test_colors_repeat_along_strip():
    pixels = frame_pixels(8, SETTLED)
    reds = [0, 4]
    greens = [1, 5]
    blues = [2, 6]
    for i in reds:
        assert pixels[i][0] > 0 and pixels[i][1] == 0 and pixels[i][2] == 0
    for i in greens:
        assert pixels[i][1] > 0 and pixels[i][0] == 0 and pixels[i][2] == 0
    for i in blues:
        assert pixels[i][2] > 0 and pixels[i][0] == 0 and pixels[i][1] == 0
    orange = pixels[3]
    assert orange[0] > orange[1] > 0 and orange[2] == 0


def test_custom_colors_cycle_with_their_own_length():
    colors = ["#ff0000", "#00ff00", "#0000ff", "#ff8000", "#ffff00"]
    pixels = frame_pixels(10, SETTLED, colors=colors)
    yellow = pixels[4]
    assert yellow[0] > 0 and yellow[0] == yellow[1] and yellow[2] == 0
    assert pixels[5][0] > 0 and pixels[5][1] == 0


def test_breathing_stays_between_min_and_full():
    anim = Fairy(make_mode(speed=50), {"colors": ["#ffffff"]})
    count = 30
    buffer = bytearray(count * 3)
    floor = 255 * BREATH_MIN >> 8
    for frame in range(SETTLED, SETTLED + 200):
        anim.render(buffer, count, frame)
        for value in buffer:
            assert floor <= value <= 255


def test_leds_breathe_out_of_sync():
    anim = Fairy(make_mode(speed=50), {"colors": ["#ffffff"]})
    count = 30
    buffer = bytearray(count * 3)
    anim.render(buffer, count, SETTLED)
    levels = {buffer[i * 3] for i in range(count)}
    assert len(levels) > 5


def test_leds_change_between_frames():
    assert frame_pixels(30, SETTLED) != frame_pixels(30, SETTLED + 5)


def test_speed_changes_breathing_tempo():
    slow = [frame_pixels(20, SETTLED + k, speed=1)[0] for k in range(10)]
    fast = [frame_pixels(20, SETTLED + k, speed=100)[0] for k in range(10)]
    assert len(set(fast)) > len(set(slow))


def test_brightness_scales_output():
    count = 10
    full = bytearray(count * 3)
    dim = bytearray(count * 3)
    Fairy(make_mode(brightness=100), {"colors": ["#ffffff"]}).render(full, count, SETTLED)
    Fairy(make_mode(brightness=1), {"colors": ["#ffffff"]}).render(dim, count, SETTLED)
    assert max(dim) * 4 < max(full)


def test_defaults_ship_fairy_colors():
    from defaults import DEFAULTS

    assert DEFAULTS["modes"]["fairy"]["colors"] == DEFAULT_COLORS
