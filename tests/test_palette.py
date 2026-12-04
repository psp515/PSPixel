from animations.palette import gamma, hex_color, is_color


def test_hex_color_parses_with_and_without_hash():
    assert hex_color("#ff8000") == (255, 128, 0)
    assert hex_color("00FF7f") == (0, 255, 127)


def test_hex_color_rejects_invalid_values():
    for value in ("", "#fff", "#ff80001", "#gg0000", "red", None, 123, [255, 0, 0]):
        assert hex_color(value) is None, value


def test_gamma_clamps_and_squares():
    assert gamma(0) == 0
    assert gamma(255) == 255
    assert gamma(128) == 64
    assert gamma(-5) == 0
    assert gamma(300) == 255


def test_is_color_accepts_rgb_triples_only():
    assert is_color([1, 2, 3])
    assert is_color((1, 2.5, 3))
    assert not is_color([1, 2])
    assert not is_color([True, 0, 0])
    assert not is_color("red")
