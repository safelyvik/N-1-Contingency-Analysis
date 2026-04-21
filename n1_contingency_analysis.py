"""
N-1 Contingency Analysis for a 5-Bus Synthetic Transmission Network
====================================================================

Performs automated security assessment by systematically tripping each
transmission line and checking for thermal overloads on the remaining
network.  Uses pandapower AC power flow and reports all vulnerabilities.

Author : Automated Power Systems Toolchain
Date   : 2026-04-19
"""

import pandapower as pp
import pandas as pd

# ──────────────────────────────────────────────────────────────────────
# 1. BUILD THE SYNTHETIC 5-BUS GRID
# ──────────────────────────────────────────────────────────────────────

def build_5bus_grid() -> pp.pandapowerNet:
    """
    Construct a 5-bus, 110 kV test network:

        Bus 0 (Slack / Generator)
          │
          ├── Line 0 ──► Bus 1 (Load 1)
          │                │
          │          Line 2 ▼
          │               Bus 3 (Load 2)
          │                │
          │          Line 4 ▼
          ├── Line 1 ──► Bus 2
          │
          └── Line 3 ──► Bus 4 ── Line 4 ──► Bus 3

    Thermal ratings (max_i_ka) are deliberately tight on certain
    corridors to expose N-1 vulnerabilities.
    """
    net = pp.create_empty_network(name="5-Bus Contingency Test Grid")

    # --- Buses (all 110 kV) ---
    bus0 = pp.create_bus(net, vn_kv=110, name="Bus 0 – Slack")
    bus1 = pp.create_bus(net, vn_kv=110, name="Bus 1 – Load A")
    bus2 = pp.create_bus(net, vn_kv=110, name="Bus 2 – Junction")
    bus3 = pp.create_bus(net, vn_kv=110, name="Bus 3 – Load B")
    bus4 = pp.create_bus(net, vn_kv=110, name="Bus 4 – Transfer")

    # --- External Grid (slack reference) ---
    pp.create_ext_grid(net, bus=bus0, vm_pu=1.02, name="Grid Connection")

    # --- Generator on Bus 0 ---
    pp.create_gen(net, bus=bus0, p_mw=80, vm_pu=1.02, name="Gen-1",
                  controllable=True, max_p_mw=200, min_p_mw=0,
                  max_q_mvar=50, min_q_mvar=-50)

    # --- Loads ---
    pp.create_load(net, bus=bus1, p_mw=60, q_mvar=20, name="Load A")
    pp.create_load(net, bus=bus3, p_mw=45, q_mvar=15, name="Load B")

    # --- Transmission Lines ---
    # Using standard overhead line type for 110 kV
    # We create lines with specific parameters and tight thermal limits

    # Line 0 : Bus 0 → Bus 1  (main feeder to Load A)
    pp.create_line_from_parameters(
        net, from_bus=bus0, to_bus=bus1, length_km=30,
        r_ohm_per_km=0.0596, x_ohm_per_km=0.354, c_nf_per_km=10.1,
        max_i_ka=0.30, name="L0: Bus0→Bus1"
    )

    # Line 1 : Bus 0 → Bus 2
    pp.create_line_from_parameters(
        net, from_bus=bus0, to_bus=bus2, length_km=25,
        r_ohm_per_km=0.0596, x_ohm_per_km=0.354, c_nf_per_km=10.1,
        max_i_ka=0.35, name="L1: Bus0→Bus2"
    )

    # Line 2 : Bus 1 → Bus 3  (parallel path to Load B)
    pp.create_line_from_parameters(
        net, from_bus=bus1, to_bus=bus3, length_km=20,
        r_ohm_per_km=0.0596, x_ohm_per_km=0.354, c_nf_per_km=10.1,
        max_i_ka=0.25, name="L2: Bus1→Bus3"
    )

    # Line 3 : Bus 0 → Bus 4
    pp.create_line_from_parameters(
        net, from_bus=bus0, to_bus=bus4, length_km=35,
        r_ohm_per_km=0.0596, x_ohm_per_km=0.354, c_nf_per_km=10.1,
        max_i_ka=0.30, name="L3: Bus0→Bus4"
    )

    # Line 4 : Bus 4 → Bus 3  (alternative supply to Load B)
    pp.create_line_from_parameters(
        net, from_bus=bus4, to_bus=bus3, length_km=15,
        r_ohm_per_km=0.0596, x_ohm_per_km=0.354, c_nf_per_km=10.1,
        max_i_ka=0.22, name="L4: Bus4→Bus3"
    )

    # Line 5 : Bus 2 → Bus 3  (tie-line for redundancy)
    pp.create_line_from_parameters(
        net, from_bus=bus2, to_bus=bus3, length_km=18,
        r_ohm_per_km=0.0596, x_ohm_per_km=0.354, c_nf_per_km=10.1,
        max_i_ka=0.20, name="L5: Bus2→Bus3"
    )

    return net


# ──────────────────────────────────────────────────────────────────────
# 2. BASE-CASE POWER FLOW
# ──────────────────────────────────────────────────────────────────────

def run_base_case(net: pp.pandapowerNet) -> bool:
    """Run AC power flow on the intact grid and report status."""
    pp.runpp(net, enforce_q_lims=True)

    max_loading = net.res_line.loading_percent.max()
    print("=" * 65)
    print("  BASE-CASE POWER FLOW RESULTS")
    print("=" * 65)
    print(f"  Converged        : {net.converged}")
    print(f"  Max Line Loading : {max_loading:.2f} %")
    print()

    # Summary table
    base_df = net.res_line[["loading_percent"]].copy()
    base_df.insert(0, "Line Name", net.line["name"].values)
    base_df.columns = ["Line", "Loading (%)"]
    print(base_df.to_string(index=True))
    print()

    if max_loading > 100:
        print("  ⚠  WARNING: Base case already has overloaded lines!")
        return False
    else:
        print("  ✓  Base grid is SECURE – no lines exceed 100 % loading.")
        return True


# ──────────────────────────────────────────────────────────────────────
# 3. N-1 CONTINGENCY LOOP
# ──────────────────────────────────────────────────────────────────────

def run_n1_contingency(net: pp.pandapowerNet) -> pd.DataFrame:
    """
    Trip each line one at a time, solve AC power flow, and record any
    thermal violations on the remaining network.

    Returns
    -------
    pd.DataFrame  with columns:
        Tripped Line, Overloaded Line, Loading (%), Severity
    """
    records: list[dict] = []

    total_lines = len(net.line)
    print("=" * 65)
    print(f"  N-1 CONTINGENCY ANALYSIS  –  {total_lines} contingencies")
    print("=" * 65)

    for idx in net.line.index:
        line_name = net.line.at[idx, "name"]

        # --- Trip the line ---
        net.line.at[idx, "in_service"] = False

        try:
            pp.runpp(net, enforce_q_lims=True)

            if not net.converged:
                records.append({
                    "Tripped Line": line_name,
                    "Overloaded Line": "—",
                    "Loading (%)": None,
                    "Severity": "NON-CONVERGENT"
                })
                print(f"  [{idx+1}/{total_lines}]  Trip {line_name:<20s}  →  "
                      f"⚠ Power flow did NOT converge")
            else:
                # Identify overloaded lines (only among in-service lines)
                active_mask = net.line["in_service"]
                loading = net.res_line.loc[active_mask, "loading_percent"]
                overloaded = loading[loading > 100.0]

                if overloaded.empty:
                    print(f"  [{idx+1}/{total_lines}]  Trip {line_name:<20s}  →  "
                          f"✓ Secure")
                else:
                    for ol_idx, ol_pct in overloaded.items():
                        ol_name = net.line.at[ol_idx, "name"]

                        if ol_pct > 120:
                            severity = "CRITICAL"
                        elif ol_pct > 110:
                            severity = "HIGH"
                        else:
                            severity = "MODERATE"

                        records.append({
                            "Tripped Line": line_name,
                            "Overloaded Line": ol_name,
                            "Loading (%)": round(ol_pct, 2),
                            "Severity": severity
                        })
                        print(f"  [{idx+1}/{total_lines}]  Trip {line_name:<20s}  →  "
                              f"🔴 {ol_name} @ {ol_pct:.1f}%  [{severity}]")

        except pp.LoadflowNotConverged:
            records.append({
                "Tripped Line": line_name,
                "Overloaded Line": "—",
                "Loading (%)": None,
                "Severity": "VOLTAGE COLLAPSE / ISLAND"
            })
            print(f"  [{idx+1}/{total_lines}]  Trip {line_name:<20s}  →  "
                  f"💥 LOAD FLOW DIVERGED (possible islanding)")

        finally:
            # --- Restore the line for the next iteration ---
            net.line.at[idx, "in_service"] = True

    print()
    return pd.DataFrame(records)


# ──────────────────────────────────────────────────────────────────────
# 4. REPORT
# ──────────────────────────────────────────────────────────────────────

def print_report(report: pd.DataFrame) -> None:
    """Pretty-print the vulnerability summary."""
    print("=" * 65)
    print("  N-1 VULNERABILITY REPORT")
    print("=" * 65)

    if report.empty:
        print("\n  ✅  The network is fully N-1 secure.  No overloads detected.\n")
        return

    # Sort by severity then loading
    severity_order = {"VOLTAGE COLLAPSE / ISLAND": 0, "NON-CONVERGENT": 1,
                      "CRITICAL": 2, "HIGH": 3, "MODERATE": 4}
    report["_sort"] = report["Severity"].map(severity_order)
    report = report.sort_values(["_sort", "Loading (%)"],
                                ascending=[True, False]).drop(columns="_sort")
    report = report.reset_index(drop=True)

    print()
    print(report.to_string(index=False))
    print()

    # Summary stats
    n_total = len(report)
    n_critical = (report["Severity"] == "CRITICAL").sum()
    n_high = (report["Severity"] == "HIGH").sum()
    n_moderate = (report["Severity"] == "MODERATE").sum()
    n_collapse = (report["Severity"].isin(
        ["VOLTAGE COLLAPSE / ISLAND", "NON-CONVERGENT"])).sum()

    print(f"  Total vulnerabilities : {n_total}")
    print(f"    CRITICAL            : {n_critical}")
    print(f"    HIGH                : {n_high}")
    print(f"    MODERATE            : {n_moderate}")
    print(f"    Collapse / Island   : {n_collapse}")
    print()


# ──────────────────────────────────────────────────────────────────────
# 5. MAIN
# ──────────────────────────────────────────────────────────────────────

def main():
    print()
    print("╔═══════════════════════════════════════════════════════════════╗")
    print("║       AUTOMATED N-1 CONTINGENCY ANALYSIS ENGINE             ║")
    print("║       5-Bus Synthetic Transmission Network                  ║")
    print("╚═══════════════════════════════════════════════════════════════╝")
    print()

    # Build the grid
    net = build_5bus_grid()
    print(f"  Grid created: {net.bus.shape[0]} buses, "
          f"{net.line.shape[0]} lines, "
          f"{net.gen.shape[0]} generator(s), "
          f"{net.load.shape[0]} loads\n")

    # Base case
    base_ok = run_base_case(net)
    print()

    if not base_ok:
        print("  ⛔  Aborting: base case has pre-existing overloads.\n")
        return

    # N-1 contingency sweep
    report = run_n1_contingency(net)

    # Final report
    print_report(report)


if __name__ == "__main__":
    main()
