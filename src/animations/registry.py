MODES = {
    "off": ("animations.off", "Off"),
    "white": ("animations.white", "White"),
    "static": ("animations.static", "Static"),
    "blink": ("animations.blink", "Blink"),
    "rainbow": ("animations.rainbow", "Rainbow"),
    "runner": ("animations.runner", "Runner"),
    "pspixel": ("animations.pspixel", "PSPixel"),
    "fairy": ("animations.fairy", "Fairy"),
}


def load(name):
    module, cls = MODES[name]
    return getattr(__import__(module, None, None, (cls,)), cls)
