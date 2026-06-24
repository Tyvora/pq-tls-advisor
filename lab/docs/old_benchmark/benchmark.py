#!/usr/bin/env python3
"""
PQ-TLS Benchmark
Measures handshake latency for X25519, ML-KEM-768, and Hybrid under 4 network conditions.
Outputs results as CSV + JSON ready for the Decision Advisor tool.
"""

import subprocess
import time
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────
IMAGE       = "openquantumsafe/oqs-ossl3"
NETWORK     = "oqs-bench-net"
SERVER_NAME = "oqs-server"
SERVER_PORT = 4433
CERT_VOLUME = "oqs-bench-certs"
RESULTS_DIR = Path("results")
ITERATIONS  = 50  # handshakes per algorithm per network condition

ALGORITHMS = {
    "x25519": {
        "label": "X25519 (Classical)",
        "groups": "x25519",
        "type":   "classical",
    },
    "mlkem768": {
        "label": "ML-KEM-768 (Post-Quantum)",
        "groups": "mlkem768",
        "type":   "pq",
    },
    "x25519_mlkem768": {
        "label": "X25519 + ML-KEM-768 (Hybrid)",
        "groups": "x25519_mlkem768",
        "type":   "hybrid",
    },
}

NETWORK_CONDITIONS = {
    "stable":     {"delay": "0ms",   "loss": "0%",  "label": "Stable"},
    "high_rtt":   {"delay": "100ms", "loss": "0%",  "label": "High RTT (100ms)"},
    "lossy":      {"delay": "10ms",  "loss": "5%",  "label": "Lossy (5% loss)"},
    "worst_case": {"delay": "100ms", "loss": "5%",  "label": "Worst Case"},
}

# ── Helpers ───────────────────────────────────────────────────────────────────
def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kwargs)

def docker(*args, **kwargs) -> subprocess.CompletedProcess:
    return run(["docker", *args], **kwargs)

def log(msg: str):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# ── Setup ─────────────────────────────────────────────────────────────────────
def check_prerequisites():
    log("Checking prerequisites...")
    if run(["docker", "info"]).returncode != 0:
        print("ERROR: Docker is not running. Start Docker Desktop first.")
        sys.exit(1)
    if docker("image", "inspect", IMAGE).returncode != 0:
        print(f"ERROR: Image '{IMAGE}' not found. Run: docker pull {IMAGE}")
        sys.exit(1)
    log("Prerequisites OK.")

def setup_network():
    docker("network", "rm", NETWORK)
    result = docker("network", "create", NETWORK)
    if result.returncode != 0:
        print(f"ERROR: Could not create Docker network.\n{result.stderr}")
        sys.exit(1)
    log(f"Network '{NETWORK}' created.")

def generate_certs():
    log("Generating self-signed certificates...")
    docker("volume", "rm", "-f", CERT_VOLUME)
    docker("volume", "create", CERT_VOLUME)
    result = docker(
        "run", "--rm",
        "-v", f"{CERT_VOLUME}:/certs",
        IMAGE,
        "openssl", "req", "-x509", "-newkey", "rsa:2048",
        "-keyout", "/certs/key.pem",
        "-out",    "/certs/cert.pem",
        "-days",   "365", "-nodes",
        "-subj",   "/CN=oqs-bench-test"
    )
    if result.returncode != 0:
        print(f"ERROR: Certificate generation failed.\n{result.stderr}")
        sys.exit(1)
    log("Certificates ready.")

# ── Server lifecycle ──────────────────────────────────────────────────────────
def start_server(groups: str):
    docker("rm", "-f", SERVER_NAME)
    result = docker(
        "run", "-d",
        "--name",    SERVER_NAME,
        "--network", NETWORK,
        "-v",        f"{CERT_VOLUME}:/certs",
        IMAGE,
        "openssl", "s_server",
        "-cert",   "/certs/cert.pem",
        "-key",    "/certs/key.pem",
        "-groups", groups,
        "-port",   str(SERVER_PORT),
        "-www",
        "-accept", str(SERVER_PORT),
    )
    if result.returncode != 0:
        print(f"ERROR: Server failed to start.\n{result.stderr}")
        return False
    time.sleep(1.5)
    return True

def stop_server():
    docker("rm", "-f", SERVER_NAME)

def apply_netem(delay: str, loss: str):
    """Apply tc netem inside server container. Skipped if not supported."""
    if delay == "0ms" and loss == "0%":
        return
    cmd = ["tc", "qdisc", "add", "dev", "eth0", "root", "netem"]
    if delay != "0ms":
        cmd += ["delay", delay]
    if loss != "0%":
        cmd += ["loss", loss]
    result = docker("exec", "--privileged", SERVER_NAME, *cmd)
    if result.returncode != 0:
        log(f"  WARNING: netem not applied (needs --privileged). Continuing without network emulation.")

# ── Measurement ───────────────────────────────────────────────────────────────
def measure_single_handshake(groups: str) -> float | None:
    """Returns handshake round-trip time in ms, or None on failure."""
    start = time.perf_counter()
    result = docker(
        "run", "--rm",
        "--network", NETWORK,
        IMAGE,
        "sh", "-c",
        f"echo Q | openssl s_client -connect {SERVER_NAME}:{SERVER_PORT} -groups {groups} -brief 2>&1"
    )
    elapsed_ms = (time.perf_counter() - start) * 1000
    # success = no SSL error in output
    if "SSL handshake has read" in result.stdout or "Verify return code: 0" in result.stdout:
        return elapsed_ms
    return None

def measure_algorithm(algo_key: str, net_key: str) -> dict:
    algo = ALGORITHMS[algo_key]
    net  = NETWORK_CONDITIONS[net_key]
    log(f"  Testing {algo['label']} | {net['label']} ({ITERATIONS} iterations)...")

    times    = []
    failures = 0

    for i in range(ITERATIONS):
        t = measure_single_handshake(algo["groups"])
        if t is not None:
            times.append(t)
        else:
            failures += 1
        if (i + 1) % 10 == 0:
            log(f"    {i + 1}/{ITERATIONS} done  (failures so far: {failures})")

    row = {
        "algorithm":       algo_key,
        "algorithm_label": algo["label"],
        "type":            algo["type"],
        "network":         net_key,
        "network_label":   net["label"],
        "iterations":      ITERATIONS,
        "success":         len(times),
        "failures":        failures,
        "avg_ms":          None,
        "min_ms":          None,
        "max_ms":          None,
        "p95_ms":          None,
        "p99_ms":          None,
    }

    if times:
        times.sort()
        row["avg_ms"] = round(sum(times) / len(times), 2)
        row["min_ms"] = round(times[0], 2)
        row["max_ms"] = round(times[-1], 2)
        row["p95_ms"] = round(times[int(len(times) * 0.95)], 2)
        row["p99_ms"] = round(times[int(len(times) * 0.99)], 2)

    return row

# ── Output ────────────────────────────────────────────────────────────────────
def save_results(results: list[dict]) -> tuple[Path, Path]:
    RESULTS_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    csv_path  = RESULTS_DIR / f"benchmark_{ts}.csv"
    json_path = RESULTS_DIR / f"benchmark_{ts}.json"

    if results:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
        log(f"CSV  → {csv_path}")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    log(f"JSON → {json_path}")

    return csv_path, json_path

def print_summary(results: list[dict]):
    print("\n" + "=" * 68)
    print("  BENCHMARK SUMMARY")
    print("=" * 68)
    for r in results:
        if r["avg_ms"] is None:
            print(f"  {r['algorithm_label']} | {r['network_label']}: ALL FAILED ({r['failures']} errors)")
            continue
        print(
            f"\n  {r['algorithm_label']} | {r['network_label']}\n"
            f"    avg={r['avg_ms']}ms  p95={r['p95_ms']}ms  p99={r['p99_ms']}ms\n"
            f"    min={r['min_ms']}ms  max={r['max_ms']}ms  "
            f"success={r['success']}/{r['iterations']}"
        )
    print("=" * 68 + "\n")

# ── Cleanup ───────────────────────────────────────────────────────────────────
def cleanup():
    log("Cleaning up containers, network, volume...")
    docker("rm", "-f", SERVER_NAME)
    docker("network", "rm", NETWORK)
    docker("volume", "rm", CERT_VOLUME)

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    log("=== PQ-TLS Benchmark Starting ===")
    check_prerequisites()
    setup_network()
    generate_certs()

    all_results = []

    try:
        for algo_key in ALGORITHMS:
            for net_key in NETWORK_CONDITIONS:
                algo = ALGORITHMS[algo_key]
                net  = NETWORK_CONDITIONS[net_key]
                log(f"\n{'─' * 50}")
                log(f"{algo['label']}  |  {net['label']}")

                if not start_server(algo["groups"]):
                    continue

                apply_netem(net["delay"], net["loss"])

                row = measure_algorithm(algo_key, net_key)
                all_results.append(row)

                stop_server()

    except KeyboardInterrupt:
        log("Interrupted by user.")
    finally:
        cleanup()

    if all_results:
        save_results(all_results)
        print_summary(all_results)

    log("=== Benchmark Complete ===")


if __name__ == "__main__":
    main()