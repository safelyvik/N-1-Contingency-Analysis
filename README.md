# ⚡ N-1 Contingency Analysis Engine

> Automated security assessment for transmission networks using AC power flow simulation.

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python)](https://www.python.org/)
[![pandapower](https://img.shields.io/badge/pandapower-2.x-orange)](https://pandapower.readthedocs.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Power Systems](https://img.shields.io/badge/Domain-Power%20Systems-yellow)]()

---

## 📋 Overview

This tool performs **automated N-1 contingency analysis** on a synthetic 5-bus, 110 kV transmission network. It systematically trips each transmission line one at a time, solves an **AC power flow** for each contingency, and reports any resulting thermal overloads or convergence failures — giving operators a clear picture of network vulnerabilities.

Built for transmission network operators who need a fast, scriptable, and interpretable security assessment tool.

---

## 🏗️ Network Topology

```
Bus 0 (Slack / Generator @ 110 kV)
  │
  ├─── L0 (30 km) ──► Bus 1 – Load A (60 MW + 20 MVAr)
  │                       │
  │                    L2 (20 km)
  │                       │
  ├─── L1 (25 km) ──► Bus 2 – Junction
  │                       │
  │                    L5 (18 km)
  │                       │
  └─── L3 (35 km) ──► Bus 4 – Transfer
                          │
                       L4 (15 km)
                          │
                       Bus 3 – Load B (45 MW + 15 MVAr)
```

| Line | Route         | Length | Thermal Limit |
|------|---------------|--------|---------------|
| L0   | Bus 0 → Bus 1 | 30 km  | 0.30 kA       |
| L1   | Bus 0 → Bus 2 | 25 km  | 0.35 kA       |
| L2   | Bus 1 → Bus 3 | 20 km  | 0.25 kA       |
| L3   | Bus 0 → Bus 4 | 35 km  | 0.30 kA       |
| L4   | Bus 4 → Bus 3 | 15 km  | 0.22 kA       |
| L5   | Bus 2 → Bus 3 | 18 km  | 0.20 kA       |

> Thermal limits on L4 and L5 are deliberately tight to expose N-1 vulnerabilities.

---

## 🚀 Features

- **Automated N-1 sweep** — trips every line in sequence and restores it after each test
- **AC power flow** via pandapower with reactive limit enforcement
- **Three severity tiers**: `MODERATE` (>100%), `HIGH` (>110%), `CRITICAL` (>120%)
- **Islanding / divergence detection** — catches `LoadflowNotConverged` exceptions
- **Clean tabular report** sorted by severity and loading percentage
- **Base-case guard** — aborts if the intact grid already has overloads

---

## 🛠️ Installation

### Prerequisites

- Python 3.9 or higher
- pip

### Setup

```bash
# Clone the repository
git clone https://github.com/safelyvik/N-1-Contingency-Analysis.git
cd N-1-Contingency-Analysis

# (Recommended) Create a virtual environment
python -m venv .venv
source .venv/bin/activate      # macOS / Linux
# .venv\Scripts\activate       # Windows

# Install dependencies
pip install pandapower pandas
```

---

## ▶️ Usage

```bash
python n1_contingency_analysis.py
```

### Sample Output

```
╔═══════════════════════════════════════════════════════════════╗
║       AUTOMATED N-1 CONTINGENCY ANALYSIS ENGINE             ║
║       5-Bus Synthetic Transmission Network                  ║
╚═══════════════════════════════════════════════════════════════╝

  Grid created: 5 buses, 6 lines, 1 generator(s), 2 loads

=================================================================
  BASE-CASE POWER FLOW RESULTS
=================================================================
  Converged        : True
  Max Line Loading : 78.34 %
  ✓  Base grid is SECURE – no lines exceed 100 % loading.

=================================================================
  N-1 CONTINGENCY ANALYSIS  –  6 contingencies
=================================================================
  [1/6]  Trip L0: Bus0→Bus1      →  🔴 L2: Bus1→Bus3 @ 134.7%  [CRITICAL]
  [2/6]  Trip L1: Bus0→Bus2      →  ✓ Secure
  ...

=================================================================
  N-1 VULNERABILITY REPORT
=================================================================
  Tripped Line    Overloaded Line   Loading (%)   Severity
  L0: Bus0→Bus1   L2: Bus1→Bus3       134.70      CRITICAL
  ...

  Total vulnerabilities : X
    CRITICAL            : X
    HIGH                : X
    MODERATE            : X
    Collapse / Island   : X
```

---

## 📁 Project Structure

```
N-1-Contingency-Analysis/
│
├── n1_contingency_analysis.py    # Main analysis engine
├── README.md                     # This file
└── .venv/                        # Virtual environment (not tracked)
```

---

## 🔧 How It Works

The analysis follows four steps:

1. **Build Grid** (`build_5bus_grid`) — constructs the 5-bus network with buses, generator, loads, and lines using `pandapower`.

2. **Base Case** (`run_base_case`) — runs an AC power flow on the intact system to confirm it is secure before any contingency.

3. **Contingency Loop** (`run_n1_contingency`) — for each line `i`:
   - Sets `in_service = False`
   - Solves AC power flow (`pp.runpp`)
   - Records any line loading > 100% with severity classification
   - Restores `in_service = True`

4. **Report** (`print_report`) — sorts all violations by severity and prints a summary DataFrame.

---

## 📐 Technical Details

| Parameter         | Value                    |
|-------------------|--------------------------|
| Voltage Level     | 110 kV                   |
| Network Type      | AC (full Newton-Raphson) |
| Conductor         | ACSR-type (`r=0.0596 Ω/km`, `x=0.354 Ω/km`) |
| Q-limit Enforce   | Yes (`enforce_q_lims=True`) |
| Generator         | 80 MW, PV-controlled, ±50 MVAr |
| Total Load        | 105 MW + 35 MVAr         |

---

## 🤝 Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you'd like to change.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

*Built as part of an automated power systems analysis toolchain.*
