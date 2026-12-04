from animations.base import MAX_SPEED, Animation
from animations.blink import BLINK_MAX_MS, BLINK_MIN_MS, Blink
from state import StateManager


def make_mode(speed):
    state = StateManager(
        {
            "mode": {"current": "static", "speed": speed, "on": True},
            "modes": {"static": {}},
        }
    )
    return state.mode


def test_max_speed_is_70():
    assert MAX_SPEED == 70


def test_speed_scales_so_100_matches_old_70():
    assert Animation(make_mode(100), {}).speed == 70
    assert Animation(make_mode(50), {}).speed == 35
    assert Animation(make_mode(1), {}).speed == 1


def test_blink_fastest_is_slower_than_floor_and_slowest_is_slower_still():
    fast = Blink(make_mode(100), {})
    slow = Blink(make_mode(1), {})

    assert fast.interval_ms == BLINK_MAX_MS - 70 * 5
    assert fast.interval_ms > BLINK_MIN_MS
    assert slow.interval_ms > fast.interval_ms
