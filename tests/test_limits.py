from animations.base import Animation
from animations.blink import BLINK_MAX_MS, Blink
from defaults import DEFAULTS
from state import StateManager


def make_mode(speed=10, brightness=50, leds=None):
    state = StateManager(
        {
            "leds": leds if leds is not None else {},
            "mode": {"current": "static", "speed": speed, "brightness": brightness, "on": True},
            "modes": {"static": {}},
        }
    )
    return state.mode


def test_default_limits():
    assert DEFAULTS["leds"]["speed"] == {"min": 5, "max": 70}
    assert DEFAULTS["leds"]["brightness"] == {"min": 10, "max": 100}


def test_mode_limits_fall_back_to_defaults():
    mode = make_mode()

    assert mode.limits("speed") == (5, 70)
    assert mode.limits("brightness") == (10, 100)


def test_mode_limits_read_config():
    mode = make_mode(leds={"speed": {"min": 20, "max": 40}, "brightness": {"max": 60}})

    assert mode.limits("speed") == (20, 40)
    assert mode.limits("brightness") == (10, 60)


def test_speed_maps_1_to_min_and_100_to_max():
    assert Animation(make_mode(speed=1), {}).speed == 5
    assert Animation(make_mode(speed=100), {}).speed == 70
    assert 5 < Animation(make_mode(speed=50), {}).speed < 70


def test_brightness_maps_1_to_min_and_100_to_max():
    assert Animation(make_mode(brightness=1), {}).brightness == 10
    assert Animation(make_mode(brightness=100), {}).brightness == 100
    assert Animation(make_mode(brightness=50), {}).brightness == 54


def test_custom_limits_change_the_mapping():
    leds = {"speed": {"min": 1, "max": 100}, "brightness": {"min": 30, "max": 60}}

    assert Animation(make_mode(speed=37, leds=leds), {}).speed == 37
    assert Animation(make_mode(brightness=1, leds=leds), {}).brightness == 30
    assert Animation(make_mode(brightness=100, leds=leds), {}).brightness == 60


def test_apply_brightness_uses_mapped_value():
    anim = Animation(make_mode(brightness=1), {})
    buffer = bytearray([255] * 3)

    anim.apply_brightness(buffer, 1)

    assert buffer[0] == 255 * ((10 * 255) // 100 + 1) >> 8


def test_blink_fastest_uses_max_speed():
    assert Blink(make_mode(speed=100), {}).interval_ms == BLINK_MAX_MS - 70 * 5
