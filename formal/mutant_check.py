"""Do the behavioural (a_*) properties alone catch a mutant? Inductive invariants (i_*),
which refer to implementation state, are stripped so they cannot inflate the result."""
import re
import shutil
import subprocess
from pathlib import Path

from formal.run_formal import ROOT, sby_config


def behavioural_props(design, work):
    text = (ROOT / "formal" / "properties" / f"{design}_props.svh").read_text()
    # drop every i_* assertion statement (label up to the terminating semicolon)
    text = re.sub(r"\bi_\w+\s*:\s*assert[^;]*;", ";", text)
    out = Path(work) / f"{design}_props.svh"
    out.write_text(text)
    return out


def catches(design, rtl, work):
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    cfg = work / "p.sby"
    cfg.write_text(sby_config(design, "bmc", rtl, behavioural_props(design, work)))
    p = subprocess.run(["sby", "-f", "-d", str(work / "run"), str(cfg)], capture_output=True, text=True)
    if "DONE (FAIL" in p.stdout:
        return True
    if p.returncode:
        raise RuntimeError(p.stdout[-2000:])
    return False
