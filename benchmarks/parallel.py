"""Multiprocessing and sharding helpers. JOBS=n overrides the worker count."""
import json
import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def default_jobs():
    if os.environ.get("JOBS"):
        return max(1, int(os.environ["JOBS"]))
    mem_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    return max(1, min(os.cpu_count() or 1, round(mem_gb)))      # about 1 GB per worker


def pmap(fn, items, jobs=None):
    """Ordered map over worker processes; yields results as soon as they can be in order."""
    items, jobs = list(items), jobs or default_jobs()
    if jobs == 1 or len(items) < 2:
        yield from map(fn, items)
        return
    with ProcessPoolExecutor(jobs, mp_context=mp.get_context("spawn")) as pool:
        yield from pool.map(fn, items)


def parse_shard(text):
    """'2/4' -> (2, 4)."""
    i, n = (int(x) for x in text.split("/"))
    if not 1 <= i <= n:
        raise ValueError(f"bad shard {text}")
    return i, n


def shard(items, spec):
    """Round-robin share of `items` for shard spec (i, n)."""
    i, n = spec
    return list(items)[i - 1::n]


def write_shard(folder, name, spec, rows):
    path = Path(folder) / f"{name}-{spec[0]}of{spec[1]}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows))


def read_shards(folder, name, order):
    """Merge all shard files of an experiment into plan order; refuses incomplete sets."""
    rows = {}
    for path in Path(folder).glob(f"{name}-*of*.json"):
        rows.update({r["id"]: r for r in json.loads(path.read_text())})
    missing = [i for i in order if i not in rows]
    if missing:
        raise RuntimeError(f"{name}: {len(missing)} mutants missing from shards, e.g. {missing[:5]}")
    return [rows[i] for i in order]
