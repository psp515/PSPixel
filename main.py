import asyncio
import gc
import sys

if "lib" not in sys.path:
    sys.path.append("lib")
if "src" not in sys.path:
    sys.path.append("src")

import tls_reserve

tls_reserve.reserve()
gc.threshold(20000)

from application import main  # noqa: E402

gc.collect()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    finally:
        asyncio.new_event_loop()
