"""
Experiment: Packet Loss Sensitivity
Mitigation: Session Resumption (PSK, RFC 8446)

Problem:
  PQ and Hybrid modes send larger TLS flights than Classical. More bytes on the
  wire means a higher chance that at least one packet is lost, and every loss
  costs a retransmission timeout. So loss hurts PQ/Hybrid more than Classical.

Mitigation tested (REAL resumption):
  A first connection stores a TLS 1.3 session ticket (-sess_out). Reconnects
  use it (-sess_in) and resume via PSK, skipping the large key-exchange flight.
  We verify OpenSSL actually reports "Reused".

What we measure, for Classical / Hybrid / PQ-Only, at loss = 0% / 1% / 5%:
  - Full-handshake latency distribution
  - Resumed-handshake latency distribution
  - Improvement % and how it grows with loss

Run:
  python -m lab.experiments.packet_loss.session_resumption
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from shared.docker_helpers     import (
    check_prerequisites, create_network, generate_certs,
    start_server, stop_server, start_client, full_cleanup,
)
from shared.netem_helpers      import apply_netem, clear_netem
from shared.handshake          import measure_latency, resumption_verified, STIME_RUNS, STIME_DURATION
from shared.statistics_helpers import compute_full_stats
from shared.json_writer        import save_results

EXPERIMENT = "packet_loss"
MITIGATION = "session_resumption"

MODES = {
    "classical": {"label": "Classical TLS 1.3", "group": "x25519"},
    "hybrid":    {"label": "Hybrid TLS 1.3",    "group": "X25519MLKEM768"},
    "pq_only":   {"label": "PQ-Only TLS 1.3",   "group": "MLKEM768"},
}

LOSS_PROFILES = [
    {"loss_percent": 0, "delay_ms": 20, "label": "Stable (0% loss)"},
    {"loss_percent": 1, "delay_ms": 20, "label": "Low Loss (1%)"},
    {"loss_percent": 5, "delay_ms": 20, "label": "High Loss (5%)"},
]


def run_profile(server_name: str, group: str, profile: dict) -> dict:
    print(f"    loss={profile['loss_percent']}%  delay={profile['delay_ms']}ms")
    apply_netem(server_name, delay_ms=profile["delay_ms"], loss_percent=profile["loss_percent"])

    full_times, full_fails = measure_latency(server_name, group, "full")
    res_times, res_fails = measure_latency(server_name, group, "resume")
    verified = resumption_verified(server_name, group)

    clear_netem(server_name)

    full_stats = compute_full_stats(full_times, full_fails)
    res_stats  = compute_full_stats(res_times, res_fails)

    improvement = None
    if full_stats["avg"] and res_stats["avg"]:
        improvement = round((full_stats["avg"] - res_stats["avg"]) / full_stats["avg"] * 100, 1)

    return {
        "loss_percent":        profile["loss_percent"],
        "delay_ms":            profile["delay_ms"],
        "full_handshake":      full_stats,
        "session_resumption":  res_stats,
        "resumption_verified": verified,
        "improvement_pct":     improvement,
    }


def main():
    print(f"=== Experiment: {EXPERIMENT} / {MITIGATION} ===")
    check_prerequisites()
    create_network()
    generate_certs()
    if not start_client():
        full_cleanup([]); sys.exit(1)

    raw, summary = {}, {}
    server_names = [f"pq-lab-server-{m}" for m in MODES]

    try:
        for mode_key, mode in MODES.items():
            server_name = f"pq-lab-server-{mode_key}"
            print(f"\n  [{mode['label']}]")
            if not start_server(server_name, mode["group"]):
                continue

            profiles = [run_profile(server_name, mode["group"], p) for p in LOSS_PROFILES]
            stop_server(server_name)

            raw[mode_key] = profiles
            summary[mode_key] = {
                "label":    mode["label"],
                "profiles": profiles,
                "max_improvement_pct": max((p["improvement_pct"] or 0 for p in profiles), default=0),
            }

    except KeyboardInterrupt:
        print("Interrupted.")
    finally:
        full_cleanup(server_names)

    save_results(
        experiment = EXPERIMENT,
        mitigation = MITIGATION,
        raw_data   = raw,
        summary    = summary,
        iterations = STIME_RUNS,
        network    = {"loss_profiles_pct": [p["loss_percent"] for p in LOSS_PROFILES],
                      "delay_ms": 20, "method": "openssl s_time",
                      "s_time_runs": STIME_RUNS, "s_time_window_s": STIME_DURATION},
    )
    print("\n=== Done ===")


if __name__ == "__main__":
    main()
