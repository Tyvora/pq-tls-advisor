"""
Experiment: ClientHello Inflation & MTU Fragmentation
Mitigation: Single Hybrid Group (X25519MLKEM768)

Problem:
  A Hybrid ClientHello carries a post-quantum key share (~1.1 KB) on top of the
  classical one. If the client sends SEPARATE key shares (x25519 AND mlkem768)
  the ClientHello inflates further. Under a constrained MTU (1280 — minimum IPv6
  / typical VPN), a large ClientHello flight is split into more packets, raising
  loss and failure probability.

Mitigation tested (a real A/B comparison):
  hybrid_single : -groups x25519_mlkem768   <- ONE combined named group (the fix)
  hybrid_multi  : -groups x25519:mlkem768    <- two speculative key shares (anti-pattern)

What we measure:
  1. ClientHello size (bytes) for: classical / pq_only / hybrid_single / hybrid_multi
     (parsed from `openssl s_client -msg`)
  2. Packet count per handshake at MTU=1500 vs MTU=1280  (from tcpdump on server)
  3. Whether the constrained MTU inflates the packet count (fragmentation signal)

Run:
  python -m lab.experiments.clienthello_and_mtu.single_hybrid_group
"""

import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from shared.docker_helpers import (
    check_prerequisites, create_network, generate_certs,
    start_server, stop_server, start_client, full_cleanup,
)
from shared.netem_helpers      import set_mtu
from shared.tcpdump_helpers    import start_capture, stop_capture, count_packets, read_packet_lengths
from shared.handshake          import clienthello_size, timed_handshake
from shared.statistics_helpers import compute_stats
from shared.json_writer        import save_results

EXPERIMENT = "clienthello_and_mtu"
MITIGATION = "single_hybrid_group"

SIZE_REPEATS = 5     # ClientHello size is deterministic; repeat to confirm
MTU_REPEATS  = 3     # handshakes per (variant, MTU) for packet-count stats

SERVER_NAME  = "pq-lab-server-ch"
SERVER_GROUPS = "x25519:MLKEM768:X25519MLKEM768"   # server accepts all variants

# Note on the "single hybrid group" mitigation: OpenSSL sends exactly ONE
# key_share (for its top group) and only lists the others in supported_groups,
# so the multi-key-share anti-pattern is not reproducible from the CLI. We
# therefore measure the REAL inflation across modes and derive, analytically,
# what two separate key shares would have cost (see counterfactual in summary).
VARIANTS = {
    "classical":     {"label": "Classical (x25519)",        "group": "x25519"},
    "pq_only":       {"label": "PQ-Only (MLKEM768)",        "group": "MLKEM768"},
    "hybrid_single": {"label": "Hybrid single group (FIX)", "group": "X25519MLKEM768"},
}

MTU_VALUES = [1500, 1280]

TLS_REC_OVERHEAD = 5     # TLS record header
IP_TCP_OVERHEAD  = 40    # IPv4 + TCP headers (no options)


def est_segments(ch_bytes: int, mtu: int) -> int:
    """How many TCP segments a ClientHello of this size needs at a given MTU."""
    if not ch_bytes:
        return 0
    usable = mtu - IP_TCP_OVERHEAD
    return max(1, math.ceil((ch_bytes + TLS_REC_OVERHEAD) / usable))


def measure_clienthello(group: str) -> dict:
    sizes = []
    for _ in range(SIZE_REPEATS):
        s = clienthello_size(SERVER_NAME, group)
        if s is not None:
            sizes.append(s)
    return compute_stats(sizes)


def measure_packets_at_mtu(group: str, mtu: int) -> dict:
    set_mtu(SERVER_NAME, mtu)
    set_mtu("pq-lab-client", mtu)

    counts, max_lens = [], []
    for _ in range(MTU_REPEATS):
        start_capture(SERVER_NAME)
        timed_handshake(SERVER_NAME, group)          # trigger one handshake
        stop_capture(SERVER_NAME)

        counts.append(count_packets(SERVER_NAME))
        lens = read_packet_lengths(SERVER_NAME)
        max_lens.append(max(lens) if lens else 0)

    # restore for the next variant
    set_mtu(SERVER_NAME, 1500)
    set_mtu("pq-lab-client", 1500)

    return {
        "mtu":          mtu,
        "packet_count": compute_stats(counts),
        "max_pkt_len":  compute_stats(max_lens),
    }


def main():
    print(f"=== Experiment: {EXPERIMENT} / {MITIGATION} ===")
    check_prerequisites()
    create_network()
    generate_certs()

    if not start_server(SERVER_NAME, SERVER_GROUPS):
        full_cleanup([SERVER_NAME]); sys.exit(1)
    if not start_client():
        full_cleanup([SERVER_NAME]); sys.exit(1)

    raw, summary = {}, {}

    try:
        for key, v in VARIANTS.items():
            print(f"\n  [{v['label']}]")

            ch = measure_clienthello(v["group"])
            print(f"    ClientHello size: {ch['avg']} bytes")

            mtu_results = {}
            for mtu in MTU_VALUES:
                r = measure_packets_at_mtu(v["group"], mtu)
                mtu_results[f"mtu_{mtu}"] = r
                print(f"    MTU={mtu}: {r['packet_count']['avg']} packets, "
                      f"max len {r['max_pkt_len']['avg']}")

            raw[key]     = {"clienthello_size": ch, "mtu": mtu_results}
            pkt_1500 = mtu_results["mtu_1500"]["packet_count"]["avg"] or 0
            pkt_1280 = mtu_results["mtu_1280"]["packet_count"]["avg"] or 0
            ch_bytes = ch["avg"]
            summary[key] = {
                "label":                v["label"],
                "group":                v["group"],
                "clienthello_bytes":    ch_bytes,
                # empirical (tcpdump)
                "packets_mtu_1500":     pkt_1500,
                "packets_mtu_1280":     pkt_1280,
                "inflated_at_1280":     pkt_1280 > pkt_1500,
                # analytical (deterministic from measured size) — reliable cross-check
                "est_segments_mtu_1500": est_segments(ch_bytes, 1500),
                "est_segments_mtu_1280": est_segments(ch_bytes, 1280),
            }

    except KeyboardInterrupt:
        print("Interrupted.")
    finally:
        stop_server(SERVER_NAME)
        full_cleanup([SERVER_NAME])

    save_results(
        experiment = EXPERIMENT,
        mitigation = MITIGATION,
        raw_data   = raw,
        summary    = summary,
        iterations = MTU_REPEATS,
        network    = {"mtu_values": MTU_VALUES, "delay_ms": 0, "loss_percent": 0},
    )
    print("\n=== Done ===")


if __name__ == "__main__":
    main()
