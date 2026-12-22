"""SQLite storage of per-test coverage hits."""
import sqlite3
from models.pulse_reference import simulate


class CoverageDB:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS tests(id INTEGER PRIMARY KEY, design TEXT, approach TEXT,
              run_seed INTEGER, position INTEGER, name TEXT, test_seed INTEGER);
          CREATE TABLE IF NOT EXISTS hits(test_id INTEGER, bin TEXT);""")

    def record(self, design, approach, run_seed, suite):
        for pos, t in enumerate(suite):
            cur = self.db.execute(
                "INSERT INTO tests(design,approach,run_seed,position,name,test_seed) VALUES(?,?,?,?,?,?)",
                (design, approach, run_seed, pos, t["name"], t["seed"]))
            self.db.executemany("INSERT INTO hits VALUES(?,?)",
                                [(cur.lastrowid, b) for b in sorted(simulate(design, t["stim"]).cov)])
        self.db.commit()

    def bins(self, design, approach, run_seed):
        q = ("SELECT DISTINCT bin FROM hits JOIN tests ON tests.id=test_id "
             "WHERE design=? AND approach=? AND run_seed=?")
        return {r[0] for r in self.db.execute(q, (design, approach, run_seed))}
