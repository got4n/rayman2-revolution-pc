#!/usr/bin/env python3
# The units of the game are built in processes, one for each core: most of the work on a unit is Python (hostify,
# ptr32, the passes on its LLVM IR), which threads run one at a time. REVO_POOL=threads runs them in threads, as
# before (to debug a unit).
from __future__ import annotations

import concurrent.futures as cf
import os


def run(fn, items, jobs: int | None = None, initializer=None, initargs: tuple = ()) -> list:
    """fn(item) for each item, in order. fn and the items go to other processes: fn is a module's function (or a
    functools.partial of one), and whatever it needs from the module's globals that main() sets is given again by
    initializer(*initargs)."""
    items = list(items)
    jobs = jobs or os.cpu_count() or 1
    if os.environ.get("REVO_POOL") == "threads" or jobs == 1 or len(items) < 2:
        if initializer:
            initializer(*initargs)
        if os.environ.get("REVO_POOL") == "threads" and jobs > 1:
            with cf.ThreadPoolExecutor(jobs) as ex:
                return list(ex.map(fn, items))
        return [fn(i) for i in items]
    with cf.ProcessPoolExecutor(min(jobs, len(items)), initializer=initializer, initargs=initargs) as ex:
        return list(ex.map(fn, items, chunksize=1))
