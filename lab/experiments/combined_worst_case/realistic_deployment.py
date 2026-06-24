"""
Experiment: Combined Worst-Case (Realistic Deployment Cost under Loss)

Why this experiment exists:
  The other experiments ISOLATE variables — the packet-loss experiment reuses the
  same RSA certificate for every mode, so it understates PQ's real cost. But a real
  PQ-Only deployment pays BOTH penalties at once: a large ML-KEM ClientHello AND a
  large ML-DSA certificate. This experiment measures the COMBINED, realistic cost.

Three realistic deployment profiles:
  Classical  : x25519           + RSA-2048    (today's standard — small everything)
  Hybrid     : X25519MLKEM768   + RSA-2048    (transition — big KEM, classical cert)
  PQ-Only    : MLKEM768         + ML-DSA-65   (full PQ — big KEM AND big cert)

The gradient shows WHERE the cost comes from: Hybrid isolates the KEM penalty,
PQ-Only adds the certificate penalty on top.

What we measure:
  Full-handshake latency (openssl s_time) under packet loss = 0% / 1% / 5%
  (20 ms base RTT). Headline number = PQ-Only latency / Classical latency.

Run:
  python lab/experiments/combined_worst_case/realistic_deployment.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from shared.docker_helpers     import (
    check_prerequisites, create_network, init_cert_volume, generate_cert,
    start_server, stop_server, start_client, full_cleanup,
)
from shared.netem_helpers      import apply_netem, clear_netem
from shared.handshake          import measure_latency
from shared.statistics_helpers import compute_full_stats
from shared.json_writer        import save_results

EXPERIMENT = "combined_worst_case"
MITIGATION = "realistic_deployment"

# Heavier sampling than the default (6x5s): loss latency is high-variance, so we
# average many more windows to get stable, trustworthy means.
RUNS   = 12   # s_time windows per condition
WINDOW = 8    # seconds per window (each averages ~50+ handshakes under loss)

# Each profile = a realistic (KEM, certificate) pairing.
PROFILES = {
    "classical": {"label": "Classical (x25519 + RSA-2048)",
                  "group": "x25519",          "cert_type": "rsa",     "sig": "rsa:2048"},
    "hybrid":    {"label": "Hybrid (X25519MLKEM768 + RSA-2048)",
                  "group": "X25519MLKEM768",  "cert_type": "rsa",     "sig": "rsa:2048"},
    "pq_only":   {"label": "PQ-Only (MLKEM768 + ML-DSA-65)",
                  "group": "MLKEM768",        "cert_type": "mldsa65", "sig": "MLDSA65"},
}

LOSS_PROFILES = [
    {"loss_percent": 0, "delay_ms": 20, "label": "Stable (0%)"},
    {"loss_percent": 1, "delay_ms": 20, "label": "Low loss (1%)"},
    {"loss_percent": 5, "delay_ms": 20, "label": "High loss (5%)"},
]


def run_profile(server_name: str, group: str, loss: dict) -> dict:
    apply_netem(server_name, delay_ms=loss["delay_ms"], loss_percent=loss["loss_percent"])
    times, fails = measure_latency(server_name, group, "full", runs=RUNS, duration=WINDOW)
    clear_netem(server_name)
    return compute_full_stats(times, fails)


def main():
    print(f"=== Experiment: {EXPERIMENT} / {MITIGATION} ===")
    check_prerequisites()
    create_network()

    # Generate both certificate types once into the shared volume.
    init_cert_volume()
    if not generate_cert("rsa", "rsa:2048"):
        print("ERROR: RSA cert generation failed."); sys.exit(1)
    if not generate_cert("mldsa65", "MLDSA65"):
        print("ERROR: ML-DSA cert generation failed (PQ signatures unsupported?)."); sys.exit(1)
    print("  Certificates ready: RSA-2048 + ML-DSA-65")

    if not start_client():
        full_cleanup([]); sys.exit(1)

    raw, summary = {}, {}
    server_names = [f"pq-lab-server-{k}" for k in PROFILES]

    try:
        for key, prof in PROFILES.items():
            srv = f"pq-lab-server-{key}"
            print(f"\n  [{prof['label']}]")
            if not start_server(srv, prof["group"], cert_type=prof["cert_type"]):
                continue

            profiles = []
            for loss in LOSS_PROFILES:
                stats = run_profile(srv, prof["group"], loss)
                profiles.append({"loss_percent": loss["loss_percent"], "latency": stats})
                print(f"    loss={loss['loss_percent']}%  ->  {stats['avg']} ms")
            stop_server(srv)

            raw[key] = profiles
            summary[key] = {
                "label":     prof["label"],
                "group":     prof["group"],
                "cert_type": prof["cert_type"],
                "profiles":  profiles,
            }

    except KeyboardInterrupt:
        print("Interrupted.")
    finally:
        full_cleanup(server_names)

    # Headline comparison: PQ-Only vs Classical latency ratio at each loss level.
    comparison = []
    if "classical" in summary and "pq_only" in summary:
        for i, loss in enumerate(LOSS_PROFILES):
            c = summary["classical"]["profiles"][i]["latency"]["avg"]
            p = summary["pq_only"]["profiles"][i]["latency"]["avg"]
            ratio = round(p / c, 2) if c else None
            comparison.append({"loss_percent": loss["loss_percent"],
                               "classical_ms": c, "pq_only_ms": p, "pq_vs_classical_x": ratio})
            print(f"  >> loss={loss['loss_percent']}%: PQ-Only is {ratio}x Classical "
                  f"({p} ms vs {c} ms)")
    summary["comparison_pq_vs_classical"] = comparison

    save_results(
        experiment = EXPERIMENT,
        mitigation = MITIGATION,
        raw_data   = raw,
        summary    = summary,
        iterations = RUNS,
        network    = {"loss_profiles_pct": [l["loss_percent"] for l in LOSS_PROFILES],
                      "delay_ms": 20, "method": "openssl s_time",
                      "s_time_runs": RUNS, "s_time_window_s": WINDOW},
    )
    print("\n=== Done ===")


if __name__ == "__main__":
    main()
