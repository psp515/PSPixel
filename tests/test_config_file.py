import json
from pathlib import Path

from defaults import DEFAULTS

CONFIG = Path(__file__).resolve().parent.parent / "config.json"


def key_paths(node, prefix=""):
    paths = set()
    for key, value in node.items():
        path = prefix + "." + key if prefix else key
        if isinstance(value, dict) and value:
            paths |= key_paths(value, path)
        else:
            paths.add(path)
    return paths


def test_config_json_has_every_default_key():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))

    assert key_paths(config) == key_paths(DEFAULTS)
