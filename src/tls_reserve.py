import gc

SIZE = 45000

_block = None


def reserve():
    global _block
    if _block is None:
        gc.collect()
        try:
            _block = bytearray(SIZE)
        except MemoryError:
            return False
    return True


def release():
    global _block
    _block = None
    gc.collect()
