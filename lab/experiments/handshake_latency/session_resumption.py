"""
Experiment: Handshake Latency under High RTT
Question: does the deployment mode (Classical / Hybrid / PQ-Only) change
handshake latency as RTT grows, and does Session Resumption help?

Hypothesis (NOT supported by our data — see Findings):
  PQ's larger messages make its latency grow faster than Classical as RTT rises.

What we measure, for Classical / Hybrid / PQ-Only at RTT = 0/20/100/300 ms,
via `openssl s_time`:
  - Full-handshake latency
  - Resumed-handshake latency (real PSK; we verify OpenSSL reports "Reused")

Findings:
  - Latency is dominated by RTT and is essentially IDENTICAL across the three
    modes at every RTT level (e.g. ~212 ms for all at 100 ms). PQ's size cost
    does not show up as a latency cost.
  - Resumption gives no meaningful latency gain here: in TLS 1.3 both full and
    resumed handshakes are 1-RTT, so resumption saves bytes/CPU, not a round-trip.

Run:
  python lab/experiments/handshake_latency/session_resumption.py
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

EXPERIMENT = "handshake_latency"
MITIGATION = "session_resumption"

MODES = {
    "classical": {"label": "Classical TLS 1.3", "group": "x25519"},
    "hybrid":    {"label": "Hybrid TLS 1.3",    "group": "X25519MLKEM768"},
    "pq_only":   {"label": "PQ-Only TLS 1.3",   "group": "MLKEM768"},
}

RTT_PROFILES = [
    {"delay_ms": 0,   "label": "Local (0ms)"},
    {"delay_ms": 20,  "label": "Cloud (20ms)"},
    {"delay_ms": 100, "label": "Intercontinental (100ms)"},
    {"delay_ms": 300, "label": "Satellite (300ms)"},
]


def run_profile(server_name: str, group: str, profile: dict) -> dict:
    """بتاخذ اسم السيرفر ونوع الخوارزمية وزمن الدورة الواحده"""
    print(f"    RTT={profile['delay_ms']}ms")
    apply_netem(server_name, delay_ms=profile["delay_ms"], loss_percent=0)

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

            profiles = [run_profile(server_name, mode["group"], p) for p in RTT_PROFILES]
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
        network    = {"rtt_profiles_ms": [p["delay_ms"] for p in RTT_PROFILES],
                      "loss_percent": 0, "method": "openssl s_time",
                      "s_time_runs": STIME_RUNS, "s_time_window_s": STIME_DURATION},
    )
    print("\n=== Done ===")


if __name__ == "__main__":
    main()
