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
| 🎯 | **100% of injected bugs caught** (115 of 115), compared with 94–97% for a conventional testbench |
| 🧪 | **68% fewer test runs** to reach the same coverage (median) |
| 🚀 | **37% faster regression** using its saved, optimised test suite |
| 📈 | **40% faster coverage closure**, totalled across all three circuits |
| 🔍 | **Bug reports shrunk automatically**, typically from 16 input pulses to just 3 |
| 📐 | **Mathematical proofs pass** on all three circuits |

<sub>Measured against a directed + random testbench on the same circuits. Timings were taken on a 2-core virtual machine.
Method and raw data: <a href="reports/REPORT.md">full report</a>.</sub>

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

## 🔧 Three circuits, fully verified

| Circuit | Think of it as | What gets checked |
|---|---|---|
| **Pulse pipeline** | A conveyor belt | Nothing lost or copied, arrival exactly on time |
| **Pulse FIFO** | A queue at a counter | First in, first out, with no overflow surprises |
| **Pulse arbiter** | A traffic signal | One winner at a time, and everyone gets a turn |

<sub>The circuits are behavioural (digital) models of pulse logic, written in SystemVerilog.</sub>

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
make all        # reproduce everything (about 30 minutes on 2 cores)
```

## 🗂️ Project map

```text
PulseGuard/
├── rtl/            the three circuits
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

📚 **Go deeper:** [Architecture](docs/architecture.md) · [Methodology](docs/verification_methodology.md) · [Benchmarking](docs/benchmarking.md) · [Full report](reports/REPORT.md)

---

<div align="center">

**Built by [Prathmesh Katepallewar](https://github.com/katepallewarprathmesh-sketch)**

⭐ *If PulseGuard helped you, give it a star!*

</div>
