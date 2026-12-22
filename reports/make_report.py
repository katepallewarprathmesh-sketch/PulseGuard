"""Turn reports/results.json into reports/REPORT.md and two plots. No hand-entered numbers."""
import json
import statistics as st
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
NAMES = {"baseline": "A. Baseline", "baseline_equal_budget": "A'. Baseline cut to guided test count",
         "baseline_stim+pulse_checker": "Ablation: baseline tests + pulse checker",
         "guided_stim+functional_checker": "Ablation: guided tests + functional scoreboard",
         "pulseguard": "B. PulseGuard", "pulseguard_frozen": "B (saved, pruned suite)"}


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]) + "\n"


def main():
    R = json.loads((HERE / "results.json").read_text())
    designs = list(R["coverage"])
    seeds = [str(s) for s in R["seeds"]]
    muts = R["mutants"]
    valid = [m for m in muts if m["equivalence"] == "non_equivalent"]
    unknown = [m for m in muts if m["equivalence"] == "unknown"]
    equiv = [m for m in muts if m["equivalence"] == "equivalent"]

    def score(cfg, group, s):
        return 100 * sum(m["runs"][s][cfg] is not None for m in group) / len(group)

    scores = {c: [score(c, valid, s) for s in seeds] for c in NAMES}
    mscore = {c: st.mean(v) for c, v in scores.items()}
    gain_pp = mscore["pulseguard"] - mscore["baseline"]

    reg = R["regression"]
    tot = lambda who, f: sum(reg[d][who][f] for d in designs)
    live_ratio = 100 * tot("pulseguard", "wall_s") / tot("baseline", "wall_s")
    wall_ratio = 100 * tot("pulseguard_frozen", "wall_s") / tot("baseline", "wall_s")
    loop_ratio = 100 * tot("pulseguard", "check_and_sim_s") / tot("baseline", "check_and_sim_s")

    exec_rows, exec_ratios = [], []
    for d in designs:
        rows = R["coverage"][d]["per_seed"]
        b = st.median(r["base_tests"] for r in rows)
        g = st.median(r["guided_tests"] for r in rows)
        ratios = [r["guided_tests"] / r["base_tests"] for r in rows]
        exec_ratios += ratios
        exec_rows.append([d, st.median(r["goal_bins"] for r in rows), b, g, f"{100*st.median(ratios):.0f}%",
                          f"{st.mean(len(r['only_base']) for r in rows):.1f}",
                          f"{st.mean(len(r['only_guided']) for r in rows):.1f}"])
    exec_ratio = 100 * st.median(exec_ratios)

    close_rows, cb, cg, cgen = [], 0, 0, 0
    for d in designs:
        rows = R["closure"][d]
        b = sum(r["base_s"] for r in rows)
        s_ = sum(r["guided_sim_s"] for r in rows)
        g = sum(r["guided_gen_s"] for r in rows)
        cb, cg, cgen = cb + b, cg + s_, cgen + g
        n = len(rows)
        close_rows.append([d, f"{b/n:.3f}", f"{s_/n:.3f}", f"{g/n:.3f}", f"{100*(s_+g)/b:.0f}%"])
    close_ratio = 100 * (cg + cgen) / cb

    swaps = [m for m in valid if m["class"] == "swap_order"]
    order_pg = st.mean(score("pulseguard", swaps, s) for s in seeds)
    order_base = st.mean(score("baseline", swaps, s) for s in seeds)

    mins = [m["minimized"] for m in muts if m["minimized"]]
    all_repro = all(m["reproduced"] and m["passes_on_golden"] for m in mins)

    S = json.loads((HERE / "systematic.json").read_text())
    sv = [m for m in S["mutants"] if m["equivalence"] == "non_equivalent"]
    sscore = {c: st.mean(100 * sum(m["runs"][str(s)][c] is not None for m in sv) / len(sv) for s in S["seeds"])
              for c in NAMES}
    sgain = sscore["pulseguard"] - sscore["baseline"]

    verdict = lambda ok: "**Met**" if ok else "**NOT met**"
    summary = [
        ["Regression wall time, saved suite (incl. simulator start-up)", "≤70% of baseline", f"{wall_ratio:.0f}%", verdict(wall_ratio <= 70)],
        ["Same, but regenerating the suite every run", "≤70% of baseline", f"{live_ratio:.0f}%", verdict(live_ratio <= 70)],
        ["Mutation detection", "+20 pp", f"{gain_pp:+.1f} pp ({mscore['baseline']:.1f}% → {mscore['pulseguard']:.1f}%)", verdict(gain_pp >= 20)],
        ["Mutation detection, mechanical mutant set", "+20 pp", f"{sgain:+.1f} pp ({sscore['baseline']:.1f}% → {sscore['pulseguard']:.1f}%)", verdict(sgain >= 20)],
        ["Test executions for equal coverage (median)", "≤70%", f"{exec_ratio:.0f}%", verdict(exec_ratio <= 70)],
        ["Coverage closure time (sim + generation)", "≤75%", f"{close_ratio:.0f}%", verdict(close_ratio <= 75)],
        ["Failure reproduction", "Automated", f"{sum(m['reproduced'] and m['passes_on_golden'] for m in mins)}/{len(mins)} reduced traces fail on mutant and pass on golden", verdict(all_repro)],
        ["Injected pulse-ordering defects", "100%", f"{order_pg:.0f}% (baseline {order_base:.0f}%), n={len(swaps)}", verdict(order_pg == 100)],
    ]

    # plots
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    for ax, d in zip(axes, designs):
        c = R["coverage"][d]["curve_seed1"]
        ax.plot(range(1, len(c["baseline"]) + 1), c["baseline"], label="baseline (random)")
        ax.plot(range(1, len(c["guided"]) + 1), c["guided"], label="coverage-guided")
        ax.set_xscale("log"); ax.set_title(d); ax.set_xlabel("tests executed (log)")
    axes[0].set_ylabel("coverage bins hit"); axes[0].legend()
    fig.tight_layout(); fig.savefig(HERE / "coverage_convergence.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.barh([NAMES[c] for c in NAMES][::-1], [mscore[c] for c in NAMES][::-1], color="#4472a8")
    for i, c in enumerate(list(NAMES)[::-1]):
        ax.text(mscore[c] + 0.5, i, f"{mscore[c]:.1f}%", va="center")
    ax.set_xlim(0, 108); ax.set_xlabel(f"mutation score, mean of {len(seeds)} seeds ({len(valid)} non-equivalent mutants)")
    fig.tight_layout(); fig.savefig(HERE / "mutation_scores.png", dpi=130); plt.close(fig)

    env = R["environment"]
    out = ["# PulseGuard benchmark report", "",
           "Generated by `reports/make_report.py` from `reports/results.json`. Behavioural RTL abstraction only: "
           "these numbers say nothing about Josephson-junction physics or silicon.", "",
           "## Targets vs. measured", table(["Metric", "Target", "Measured", "Status"], summary),
           "Runtime and closure verdicts are totals over the three designs; see the per-design tables below. "
           "The saved suite is generated once (`python -m generator.freeze`), so its runtime excludes generation.",
           "",
           "**Correction:** the first version of this report gave coverage closure time as about 2,600–2,800%. "
           "That was a harness bug (timing runs stopped after one test). It is fixed and covered by a test.", "",
           "## Mutation score", "![scores](mutation_scores.png)", "",
           f"{len(muts)} mutants: {len(valid)} proven non-equivalent, {len(equiv)} proven equivalent "
           f"({', '.join(m['id'] for m in equiv)}; excluded), {len(unknown)} unresolved.", "",
           table(["Configuration", "Mean", "Min", "Max"] + designs,
                 [[NAMES[c], f"{mscore[c]:.1f}%", f"{min(scores[c]):.1f}%", f"{max(scores[c]):.1f}%"]
                  + [f"{st.mean(score(c, [m for m in valid if m['design']==d], s) for s in seeds):.0f}%" for d in designs]
                  for c in NAMES]),
           "Formal property suite alone (BMC depth 30, behavioural `a_*` assertions only): "
           f"{sum(m['formal_detects'] for m in valid)}/{len(valid)} non-equivalent mutants caught.", "",
           "### Mutants missed by at least one configuration"]
    rows = []
    for m in valid:
        hit = {c: sum(m["runs"][s][c] is not None for s in seeds) for c in NAMES}
        if min(hit.values()) < len(seeds):
            rows.append([m["id"], m["class"], f"`{m['mutated'].splitlines()[0]}`".replace("|", "\\|")]
                        + [f"{hit[c]}/{len(seeds)}" for c in NAMES])
    out += [table(["ID", "Class", "Mutated line", "A", "A'", "A+pulse", "G+func", "B"], rows)]

    out += ["## Second experiment: mechanically generated mutants",
            f"Fixed operators at every site (`mutation/systematic.py`, committed before the first run). "
            f"{len(S['mutants'])} mutants, {len(sv)} proven non-equivalent, "
            f"{sum(m['equivalence']=='equivalent' for m in S['mutants'])} equivalent.",
            table(["Configuration", "Mutation score"], [[NAMES[c], f"{sscore[c]:.1f}%"] for c in NAMES]),
            "Baseline misses: " + ", ".join(f"{m['id']} ({m['op']}, {m['design']} line {m['line']})" for m in sv
                                            if m["runs"]["1"]["baseline"] is None) + ". "
            f"Formal `a_*` properties alone caught {sum(m['formal_detects'] for m in sv)}/{len(sv)}.", ""]

    det = []
    for c in NAMES:
        v = [m["runs"][s][c] for m in valid for s in seeds if m["runs"][s][c] is not None]
        det.append([NAMES[c], f"{st.mean(v):.2f}", max(v)])
    out += ["## Tests executed until first detection (detected mutants only)",
            table(["Configuration", "Mean", "Worst"], det),
            "## Regression runtime (golden RTL, median of %d runs, seed %s)" % (R["reps"], seeds[0]),
            table(["Design", "Approach", "Tests", "Ticks", "Wall s", "Sim+check s (incl. gen)", "Generation s"],
                  [[d, w, int(reg[d][w]["tests"]), int(reg[d][w]["ticks"]), f"{reg[d][w]['wall_s']:.3f}",
                    f"{reg[d][w]['check_and_sim_s']:.3f}", f"{reg[d][w]['gen_s']:.3f}"]
                   for d in designs for w in ("baseline", "pulseguard", "pulseguard_frozen")]),
            f"Totals: wall {tot('baseline','wall_s'):.2f} s → {tot('pulseguard_frozen','wall_s'):.2f} s saved suite ({wall_ratio:.0f}%), {tot('pulseguard','wall_s'):.2f} s regenerating ({live_ratio:.0f}%); "
            f"excluding process start-up {loop_ratio:.0f}%. Verilator build time is identical for both and excluded.", "",
            f"## Coverage efficiency ({R['coverage_seeds']} seeds)", "![coverage](coverage_convergence.png)", "",
            "Goal = bins that both approaches hit within their budget (200 tests max).", "",
            table(["Design", "Goal bins", "Baseline tests", "Guided tests", "Ratio", "Bins only baseline", "Bins only guided"], exec_rows),
            "### Closure time, measured in simulator (mean s per seed)",
            table(["Design", "Baseline", "Guided sim", "Guided generation", "Ratio"], close_rows),
            "## Failure-trace minimization",
            table(["Mutant", "Failure", "Pulses", "Ticks", "Replays", "Seconds", "Reproduces", "Passes golden"],
                  [[m["id"], m["minimized"]["kind"], f"{m['minimized']['pulses_before']} → {m['minimized']['pulses_after']}",
                    f"{m['minimized']['ticks_before']} → {m['minimized']['ticks_after']}", m["minimized"]["replays"],
                    f"{m['minimized']['seconds']:.2f}", m["minimized"]["reproduced"], m["minimized"]["passes_on_golden"]]
                   for m in muts if m["minimized"]]),
            f"Median reduction: {st.median(m['pulses_before'] for m in mins)} → "
            f"{st.median(m['pulses_after'] for m in mins)} input pulses, "
            f"{st.median(m['ticks_before'] for m in mins)} → {st.median(m['ticks_after'] for m in mins)} ticks.", "",
            "## Configuration",
            table(["Item", "Value"], [[k, v] for k, v in env.items()]),
            f"Simulation seeds: {seeds}. Coverage seeds: 1–{R['coverage_seeds']}. Test seed = run_seed×1,000,000 + index. "
            f"Baseline: 5 directed + {R['random_tests']} random tests. Total experiment time {R['total_seconds']:.0f} s.", "",
            "Limitations: see `docs/benchmarking.md`.", ""]
    (HERE / "REPORT.md").write_text("\n".join(out))
    print(table(["Metric", "Target", "Measured", "Status"], summary))
    print(table(["cfg", "mean"], [[c, f"{v:.2f}"] for c, v in mscore.items()]))


if __name__ == "__main__":
    main()
