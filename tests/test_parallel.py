"""Caching, sharding and parallel execution must not change any answer."""
import pytest

from benchmarks import cache
from benchmarks.baseline import suite as baseline
from benchmarks.parallel import parse_shard, pmap, read_shards, shard, write_shard
from benchmarks.sim import Sim
from mutation.mutation_engine import apply


def test_shards_partition_the_work():
    items = list(range(23))
    parts = [shard(items, (i, 4)) for i in range(1, 5)]
    assert sorted(sum(parts, [])) == items
    with pytest.raises(ValueError):
        parse_shard("5/4")


def test_merge_refuses_a_missing_shard(tmp_path):
    write_shard(tmp_path, "x", (1, 2), [{"id": "a"}])
    with pytest.raises(RuntimeError):
        read_shards(tmp_path, "x", ["a", "b"])
    write_shard(tmp_path, "x", (2, 2), [{"id": "b"}])
    assert [r["id"] for r in read_shards(tmp_path, "x", ["b", "a"])] == ["b", "a"]


def test_cache_reuses_only_identical_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE", tmp_path)
    monkeypatch.setattr(cache, "ENABLED", True)
    calls = []
    work = lambda: calls.append(1) or len(calls)
    assert [cache.cached("k", ["a"], work), cache.cached("k", ["a"], work), cache.cached("k", ["b"], work)] == [1, 1, 2]


def test_parallel_map_keeps_order():
    assert list(pmap(abs, range(-20, 0), jobs=2)) == list(range(20, 0, -1))


@pytest.mark.parametrize("design,mutant", [("pulse_pipeline", "P03"), ("pulse_fifo", "F08")])
def test_sharded_run_finds_the_same_first_failure(design, mutant, tmp_path):
    sim = Sim(design, apply(design, mutant, tmp_path), f"{mutant}-shard")
    tests = baseline.build(design, 3, n=60)
    checkers = ["functional", "pulse"]
    serial = sim.run({"s": tests}, checkers)["suites"]["s"]["first_failure"]
    for n in (2, 3, 5):
        sharded = sim.run_sharded(tests, checkers, n)["first_failure"]
        assert {c: f and f.get("test") for c, f in sharded.items()} == \
               {c: (serial.get(c) or {}).get("test") for c in checkers}
