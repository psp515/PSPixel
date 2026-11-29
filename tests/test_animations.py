from animations.base import WIPE_INTERVAL_MS
from animations.blink import BLINK_MIN_MS, Blink
from animations.pspixel import PSPixel
from animations.rainbow import Rainbow
from animations.runner import Runner
from animations.static import Static
from animations.white import White
from state import StateManager


def make_mode(color=None, brightness=100, speed=10):
    state = StateManager(
        {
            "mode": {
                "current": "static",
                "brightness": brightness,
                "speed": speed,
                "on": True,
                "color": color or [255, 255, 255],
                "direction": "forward",
            },
            "modes": {
                "static": {},
                "white": {},
                "blink": {},
                "rainbow": {},
                "runner": {"length": 5},
                "pspixel": {},
            },
        }
    )
    return state.mode


def render_until_wipe_done(anim, count):
    buffer = bytearray(count * 3)
    for frame in range(anim.wipe_frames(count) + 1):
        anim.render(buffer, count, frame)
    return buffer


def test_static_first_frame_is_dark():
    mode = make_mode(color=[10, 20, 30])
    anim = Static(mode, mode.params("static"))
    buffer = bytearray(12)

    anim.render(buffer, 4, 0)

    assert buffer == bytearray(12)
    assert anim.interval_ms == WIPE_INTERVAL_MS


def test_static_wipe_fills_from_start():
    mode = make_mode(color=[10, 20, 30])
    anim = Static(mode, mode.params("static"))
    count = 20
    buffer = bytearray(count * 3)

    anim.render(buffer, count, 10)

    assert bytes(buffer[0:3]) == bytes([20, 10, 30])
    assert 0 < buffer[21] < 20
    assert bytes(buffer[-3:]) == bytes(3)


def test_static_after_wipe_full_color_and_slow_interval():
    mode = make_mode(color=[10, 20, 30])
    anim = Static(mode, mode.params("static"))

    buffer = render_until_wipe_done(anim, 4)

    assert bytes(buffer) == bytes([20, 10, 30] * 4)
    assert anim.interval_ms == 500


def test_white_ignores_mode_color():
    mode = make_mode(color=[10, 20, 30])
    anim = White(mode, mode.params("white"))

    buffer = render_until_wipe_done(anim, 2)

    assert bytes(buffer) == bytes([255] * 6)


def test_blink_alternates_lit_and_dark_on_even_odd_frames():
    mode = make_mode(color=[10, 20, 30], speed=100)
    anim = Blink(mode, mode.params("blink"))
    count = 4
    buffer = bytearray(count * 3)

    anim.render(buffer, count, 0)
    assert bytes(buffer) == bytes([20, 10, 30] * count)

    anim.render(buffer, count, 1)
    assert bytes(buffer) == bytes(count * 3)


def test_blink_interval_scales_with_speed_and_has_a_floor():
    fast = Blink(make_mode(speed=100), {})
    slow = Blink(make_mode(speed=1), {})

    assert fast.interval_ms == BLINK_MIN_MS
    assert slow.interval_ms > fast.interval_ms


def test_rainbow_first_frame_is_dark_then_fills():
    mode = make_mode()
    anim = Rainbow(mode, mode.params("rainbow"))
    count = 8
    buffer = bytearray(count * 3)

    anim.render(buffer, count, 0)
    assert buffer == bytearray(count * 3)

    buffer = render_until_wipe_done(anim, count)
    assert any(buffer)
    for i in range(count):
        assert any(buffer[i * 3 : i * 3 + 3])


def test_rainbow_scrolls_after_wipe():
    mode = make_mode()
    anim = Rainbow(mode, mode.params("rainbow"))
    count = 8
    done = anim.wipe_frames(count)
    first = bytearray(count * 3)
    second = bytearray(count * 3)

    anim.render(first, count, done)
    anim.render(second, count, done + 1)

    assert bytes(first) != bytes(second)


def test_runner_enters_from_start_without_wrapping():
    mode = make_mode(color=[255, 255, 255], speed=100)
    anim = Runner(mode, mode.params("runner"))
    count = 10
    buffer = bytearray(count * 3)

    anim.render(buffer, count, 1)

    assert any(buffer[0:9])
    assert bytes(buffer[9:]) == bytes(count * 3 - 9)


def test_runner_trail_middle_is_brightest_and_symmetric():
    mode = make_mode(color=[255, 255, 255], speed=100)
    anim = Runner(mode, mode.params("runner"))
    count = 12
    buffer = bytearray(count * 3)

    anim.render(buffer, count, 2)

    levels = [buffer[i * 3] for i in range(count)]
    assert levels[6] == 0
    assert levels[3] == levels[4] == max(levels)
    assert levels[2] == levels[5]
    assert 0 < levels[2] < levels[3]


def test_runner_moves_sub_pixel_between_frames():
    mode = make_mode(color=[255, 255, 255], speed=50)
    anim = Runner(mode, mode.params("runner"))
    count = 12
    first = bytearray(count * 3)
    second = bytearray(count * 3)

    anim.render(first, count, 2)
    anim.render(second, count, 3)

    assert bytes(first) != bytes(second)
    assert 0 < second[3 * 3] < 255


def test_runner_wraps_after_first_pass():
    mode = make_mode(color=[255, 255, 255], speed=100)
    anim = Runner(mode, mode.params("runner"))
    count = 12
    buffer = bytearray(count * 3)

    anim.render(buffer, count, 5)

    assert any(buffer[0:3])
    assert any(buffer[-3:])


def pspixel(count, **params):
    anim = PSPixel(make_mode(speed=100), params)
    anim._prepare(count)
    return anim


PSPIXEL_RUNNING = 100


def pspixel_warmup(count, frame, **params):
    anim = PSPixel(make_mode(speed=100), params)
    buffer = bytearray(count * 3)
    anim.render(buffer, count, frame)
    return [tuple(buffer[i * 3 : i * 3 + 3]) for i in range(count)]


def pspixel_frame(count, frame=0, **params):
    return pspixel_warmup(count, PSPIXEL_RUNNING + frame, **params)


def lit(pixel):
    return sum(pixel) > 0


def red_share(grb):
    g, r, b = grb
    return r * 1000 // (g + r + b)


def test_pspixel_places_a_dot_every_10_leds():
    assert pspixel(50)._dots == [5, 15, 25, 35, 45]
    assert pspixel(100)._dots == [5 + 10 * k for k in range(10)]
    assert pspixel(144)._dots == [7 + 10 * k for k in range(14)]
    assert pspixel(20)._dots == [5, 15]


def test_pspixel_short_strip_gets_one_centered_dot():
    assert pspixel(5)._dots == [2]
    assert pspixel(9)._dots == [4]


def test_pspixel_comet_count_steps_at_3_5_7_segments():
    comets = {20: 1, 30: 1, 40: 1, 50: 2, 60: 2, 70: 3, 90: 4, 100: 4, 144: 6, 300: 14}

    for count, expected in comets.items():
        assert pspixel(count)._comets == expected, count


def test_pspixel_dot_is_3_leds_with_dark_gaps():
    pixels = pspixel_frame(100)

    for center in (5, 15, 35, 85):
        assert not lit(pixels[center - 2])
        assert lit(pixels[center - 1]) and lit(pixels[center]) and lit(pixels[center + 1])
        assert not lit(pixels[center + 2])
        assert sum(pixels[center]) > sum(pixels[center - 1])


def test_pspixel_comet_is_5_leds_long():
    pixels = pspixel_frame(30, 4)

    assert not lit(pixels[7])
    assert all(lit(pixels[i]) for i in range(8, 12))
    assert not lit(pixels[12]) and not lit(pixels[13])


def test_pspixel_comet_is_dim_at_both_ends():
    pixels = pspixel_frame(30, 4)
    levels = [sum(pixels[i]) for i in range(8, 12)]

    assert max(levels) > levels[0]
    assert max(levels) > levels[-1]


def test_pspixel_colors_cycle_every_5_dots():
    pixels = pspixel_frame(100)

    assert pixels[5] == pixels[55]
    assert pixels[15] == pixels[65]
    assert pixels[5] != pixels[15]


def test_pspixel_default_dot_colors_are_distinct_on_leds():
    pixels = pspixel_frame(50)
    shares = [red_share(pixels[c]) for c in (5, 15, 25, 35, 45)]

    assert all(later - earlier >= 100 for earlier, later in zip(shares, shares[1:]))
    g, r, b = pixels[5]
    assert b * 100 // (g + r + b) >= 70


def test_pspixel_custom_colors_drive_dots():
    colors = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0], [0, 255, 255]]

    pixels = pspixel_frame(50, colors=colors)

    g, r, b = pixels[5]
    assert r > 0 and g == 0 and b == 0
    g, r, b = pixels[15]
    assert g > 0 and r == 0 and b == 0
    g, r, b = pixels[25]
    assert b > 0 and r == 0 and g == 0


def test_pspixel_custom_colors_drive_comets():
    pixels = pspixel_frame(30, 4, colors=[[0, 255, 0]] * 5)
    comet = pixels[8:12]

    assert all(lit(p) for p in comet)
    assert all(r == 0 and b == 0 for g, r, b in comet)


def test_pspixel_comet_color_blends_between_neighbor_dots():
    colors = [[255, 0, 0], [0, 0, 255], [0, 0, 255], [0, 0, 255], [0, 0, 255]]

    pixels = pspixel_frame(30, 4, colors=colors)

    g, r, b = pixels[8]
    assert r > 0 and b > 0 and g == 0
    assert red_share(pixels[8]) > red_share(pixels[11])


def test_pspixel_invalid_colors_fall_back_to_defaults():
    defaults = pspixel_frame(50)

    assert pspixel_frame(50, colors="red") == defaults
    assert pspixel_frame(50, colors=[[255, 0, 0]] * 4) == defaults
    mixed = pspixel_frame(50, colors=[[255, 0, 0], "x", [1, 2], [0, 0, 300], [True, 0, 0]])
    assert mixed[15] == defaults[15]
    assert mixed[25] == defaults[25]
    assert mixed[45] == defaults[45]
    g, r, b = mixed[35]
    assert b > 0 and r == 0 and g == 0


def test_pspixel_starts_with_all_leds_off():
    assert not any(lit(p) for p in pspixel_warmup(50, 0))


def test_pspixel_warmup_runs_a_single_comet_without_wrapping():
    pixels = pspixel_warmup(50, 4)

    assert all(lit(pixels[i]) for i in range(8, 12))
    assert not any(lit(p) for p in pixels[33:37])
    assert not any(lit(p) for p in pixels[46:50])


def test_pspixel_warmup_lights_dots_only_after_comet_passes():
    pixels = pspixel_warmup(50, 4)

    assert lit(pixels[5])
    assert not any(lit(p) for p in pixels[14:17])
    assert not any(lit(p) for p in pixels[24:27])


def test_pspixel_warmup_fades_dot_in_while_comet_passes():
    anim = pspixel(50)

    assert anim._reveal(15, 15 * 256) == 0
    assert 0 < anim._reveal(15, 17 * 256) < anim._reveal(15, 19 * 256) < 256
    assert anim._reveal(15, 20 * 256) == 256
    assert anim._reveal(15, 40 * 256) == 256


def test_pspixel_warmup_dot_brightens_gradually():
    levels = []
    for frame in range(40, 60):
        anim = PSPixel(make_mode(speed=10), {})
        buffer = bytearray(150)
        anim.render(buffer, 50, frame)
        levels.append(sum(buffer[15 * 3 : 15 * 3 + 3]))
    steps = [later - earlier for earlier, later in zip(levels, levels[1:])]

    assert max(steps) < max(levels) // 2


def test_pspixel_runs_normally_after_first_lap():
    pixels = pspixel_warmup(50, 17)

    assert all(lit(pixels[c]) for c in (5, 15, 25, 35, 45))


def test_pspixel_comet_moves_between_frames():
    assert pspixel_frame(50, 2) != pspixel_frame(50, 3)


def test_pspixel_dots_pulse_over_time():
    assert pspixel_frame(50, 0)[15] != pspixel_frame(50, 20)[15]


def test_pspixel_dot_at_peak_outshines_comet():
    dot_peak = max(sum(pspixel_frame(30, f)[25]) for f in range(0, 120, 5))
    comet_peak = max(sum(p) for p in pspixel_frame(30, 4)[8:12])

    assert comet_peak > 0
    assert dot_peak > comet_peak


def test_pspixel_ignores_mode_color():
    warm = PSPixel(make_mode(color=[255, 0, 0], speed=100), {})
    cold = PSPixel(make_mode(color=[0, 0, 255], speed=100), {})
    a = bytearray(150)
    b = bytearray(150)
    warm.render(a, 50, 2)
    cold.render(b, 50, 2)

    assert a == b


def test_pspixel_applies_brightness():
    full = PSPixel(make_mode(brightness=100, speed=100), {})
    dim = PSPixel(make_mode(brightness=20, speed=100), {})
    a = bytearray(150)
    b = bytearray(150)
    full.render(a, 50, 2)
    dim.render(b, 50, 2)

    assert sum(b) < sum(a)


def test_pspixel_tiny_strip_does_not_crash():
    for count in (1, 2, 5, 9):
        pixels = pspixel_frame(count, 3)
        assert len(pixels) == count


def test_pspixel_registered_with_defaults():
    from animations.registry import MODES, load
    from defaults import DEFAULTS

    assert "pspixel" in MODES
    assert load("pspixel") is PSPixel
    assert DEFAULTS["modes"]["pspixel"] == {
        "colors": [[59, 130, 246], [124, 92, 245], [179, 76, 224], [224, 82, 159], [242, 135, 74]],
    }


def test_registry_import_does_not_load_animation_modules():
    import subprocess
    import sys

    code = (
        "import sys; sys.path[:0] = ['src', 'lib']; "
        "import animations.registry; "
        "print(sorted(m for m in sys.modules if m.startswith('animations.')))"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)

    assert out.stdout.strip() == "['animations.registry']"


def test_registry_load_returns_class_for_every_mode():
    from animations.base import Animation
    from animations.registry import MODES, load

    for name in MODES:
        assert issubclass(load(name), Animation)
