<div align="center">

# ⚡ PulseGuard

### Catches the timing bugs that ordinary tests walk right past

**Smart verification for pulse-based (superconducting) digital logic**

[![verify](https://github.com/katepallewarprathmesh-sketch/PulseGuard/actions/workflows/ci.yml/badge.svg)](https://github.com/katepallewarprathmesh-sketch/PulseGuard/actions/workflows/ci.yml)
![SystemVerilog](https://img.shields.io/badge/SystemVerilog-RTL%20%2B%20SVA-1f6feb)
![Python](https://img.shields.io/badge/Python-cocotb-3776ab)
![Formal](https://img.shields.io/badge/Formal-SymbiYosys-8a2be2)
![License](https://img.shields.io/badge/License-Apache%202.0-green)

</div>

---

## 🤔 What is this?

Superconducting computers don't store information as steady high and low voltages. They send **tiny pulses**.
So it's not enough for a circuit to give the *right answer*. The pulse has to arrive **at the right moment**,
**exactly once**, and **in the right order**.

**PulseGuard is an automatic inspector for that.** It watches every pulse and raises a flag the moment one is
early, late, missing, duplicated or out of order.

### See the difference

One circuit was deliberately broken so that its output arrives **one tick too early**:

```text
Expected:   input ▮ . . . . . ▮ output
Broken:     input ▮ . . . . ▮ . output      ← one tick early

Conventional scoreboard:  ✅ PASS            (right data, so it looks fine)
PulseGuard:               ❌ TIMING_WINDOW   (bug caught!)
```

---

## 🏆 Results at a glance

| | What PulseGuard achieves |
|:---:|---|
| 🎯 | **All 180 real bugs caught** on the three core circuits (a standard scoreboard testbench misses some) |
| 🌊 | **Handles timing jitter** with zero false alarms, where a fixed-timing scoreboard rejects a correct design |
| 📦 | **Scales up:** on a 64-entry FIFO, **88% fewer tests** and **77% faster regression** |
| 🚦 | On a 16-way arbiter, **76% fewer tests** and **50% faster regression** |
| 🔍 | **Bug reports shrunk automatically**, typically from 16 input pulses to just 3 |
| 📐 | **Mathematical proofs pass** on all eight designs |
| ⚡ | **The core experiment suite runs 3× faster** (9× with a warm cache), [measured](docs/performance.md) |

<sub>"Fewer tests" is to reach the same coverage; speed is for the saved, optimised suite, measured on a 2-core virtual machine.
Details: <a href="reports/REPORT.md">core report</a> · <a href="reports/EXTENSIONS.md">jitter, scaling and baselines</a>.</sub>

## 🥊 Head-to-head on eight designs

PulseGuard against a functional scoreboard and a **cycle-exact scoreboard** (timing-window aware where the design jitters):

| Measure | Result |
|:--|:--|
| 🎯 Defects caught, same number of clock ticks | **98.3%** with PulseGuard · 94.4% with a functional scoreboard on random tests |
| 🛡️ Fewer bugs slipping through | **69% fewer** missed defects than that functional baseline |
| 🧠 Smarter tests help other checkers too | A cycle-exact scoreboard rises from **97.3% to 98.3%** on PulseGuard's tests |
| ⚡ Short suite | **96.6%**, while a cycle-exact scoreboard on random tests of the same length catches 94.7% |
| ⏩ Time to reach the same coverage | **35%** of random testing, across all eight designs |
| 🗄️ Hardest designs | FIFO closes in **62%** of the time, 16-way arbiter in **65%** (medians) |
| 🧬 Defects injected | **525**, including 148 intermittent and state-dependent interface faults |
| 📄 Raw evidence | [CSV data](reports/data) · [run logs](reports/logs) · seeds for every test |

<sub>Two modes: a <b>short</b> suite for fast coverage, and a <b>full</b> suite that continues up to the random suite's length.
Six seeds per design. Every table is in the <a href="reports/PRIORITIES.md">side-by-side report</a>.</sub>

## 📈 Reaches full coverage sooner

![Coverage convergence of the earlier guided generator on six designs](reports/coverage_convergence_all.png)

<sub>Orange: PulseGuard's guided tests. Grey: random testing. Further left and higher is better.</sub>

---

## ⚙️ How it works

```mermaid
flowchart LR
    A["🎲 Smart test<br/>generator"] --> B["🔌 Circuit<br/>under test"]
    B --> C["👀 Pulse<br/>monitor"]
    C -->|"all good"| D["📊 Coverage<br/>tracker"]
    D -->|"what is still untested?"| A
    C -->|"bug found"| E["✂️ Trace<br/>minimizer"]
    E --> F["📋 Short, repeatable<br/>bug report"]
```

## ✨ Five superpowers

| Feature | In plain words |
|---|---|
| ⏱️ **Pulse-aware checking** | Checks *when* each pulse arrives, not only *what* it says |
| 🧠 **Coverage-guided testing** | Picks the tests that explore something new |
| 🧬 **Mutation testing** | Plants bugs on purpose to prove the checker finds them |
| ✂️ **Trace minimization** | Cuts a long failing test down to the few pulses that matter |
| 📐 **Formal verification** | Proves key safety rules mathematically, for every possible input |

## 🔧 Three circuit families, eight designs

| Circuit | Think of it as | What gets checked |
|---|---|---|
| **Pulse pipeline** | A conveyor belt | Nothing lost or copied, arrival exactly on time |
| **Pulse FIFO** | A queue at a counter | First in, first out, with no overflow surprises |
| **Pulse arbiter** | A traffic signal | One winner at a time, and everyone gets a turn |

Plus five harder versions: **pipeline, FIFO and arbiter with timing jitter**, a **64-entry FIFO** and a **16-way arbiter**.

<sub>The circuits are behavioural (digital) models of pulse logic, written in SystemVerilog.</sub>

## ♻️ Reproducible by anyone

Every push re-runs the whole experiment in GitHub Actions, checks the results against the committed ones,
and publishes them as a downloadable **benchmark artifact** with tool versions and file checksums.

---

## 🚀 Try it

**You need:** Python 3.11+ and the free [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build/releases).

```sh
git clone https://github.com/katepallewarprathmesh-sketch/PulseGuard.git
cd PulseGuard

python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export PATH="$PATH:/path/to/oss-cad-suite/bin"

make test       # run the test suite
make formal     # run the mathematical proofs
make regress    # sharded, multi-process regression
make all        # reproduce everything (about 100 minutes on 2 cores)
```

## 🗂️ Project map

```text
PulseGuard/
├── rtl/            the eight designs
├── models/         how each circuit should behave
├── verification/   testbench, checkers, assertions
├── formal/         mathematical proofs
├── generator/      smart test creation
├── covtools/       coverage tracking
├── mutation/       automatic bug planting
├── debug/          failure capture and shrinking
├── benchmarks/     head-to-head comparison
├── reports/        measured results
└── docs/           architecture and methodology
```

📚 **Go deeper:** [Architecture](docs/architecture.md) · [Methodology](docs/verification_methodology.md) · [Benchmarking](docs/benchmarking.md) · [Performance](docs/performance.md) · [Full report](reports/REPORT.md) · [Side-by-side](reports/PRIORITIES.md)

---

<div align="center">

**Built by [Prathmesh Katepallewar](https://github.com/katepallewarprathmesh-sketch)**

⭐ *If PulseGuard helped you, give it a star!*

</div>
