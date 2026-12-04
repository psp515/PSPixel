HEX_DIGITS = "0123456789abcdef"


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


def hex_color(text):
    if not isinstance(text, str):
        return None
    if text.startswith("#"):
        text = text[1:]
    if len(text) != 6:
        return None
    text = text.lower()
    for char in text:
        if char not in HEX_DIGITS:
            return None
    return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
