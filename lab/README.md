# StarShield PQ-TLS Lab

Docker-based benchmark lab for measuring Post-Quantum TLS deployment challenges
across three deployment modes: Classical (x25519), Hybrid (X25519MLKEM768),
PQ-Only (MLKEM768).

## Structure

```
lab/
├── docker/          — Dockerfile for the lab image (base OQS + iproute2 + tcpdump)
├── shared/          — Reusable helpers (docker, netem, tcpdump, handshake, stats, JSON)
├── experiments/     — One folder per problem, one file per mitigation/scenario
├── results/raw/     — Full per-run data (JSON)
├── results/summary/ — Statistical summary per experiment (JSON)
└── docs/            — Project documents, posters, prior reports, review findings
```

## Requirements

- Docker running
- Python 3.10+

Pull the base OQS image once:

```bash
docker pull openquantumsafe/oqs-ossl3
```

On the first experiment run, the lab automatically builds a derived image
`pq-lab:latest` (base + `iproute2` + `tcpdump`) from [docker/Dockerfile](docker/Dockerfile).
These tools are required for `tc netem` (loss/RTT/MTU) and packet capture.

## Running an experiment

Run each experiment file directly from the project root:

```bash
python lab/experiments/clienthello_and_mtu/single_hybrid_group.py
python lab/experiments/packet_loss/session_resumption.py
python lab/experiments/packet_loss/cert_compression.py
python lab/experiments/handshake_latency/session_resumption.py
python lab/experiments/combined_worst_case/realistic_deployment.py
```

Each run writes `results/raw/<problem>/<mitigation>.json` and
`results/summary/<problem>/<mitigation>.json`.

## Experiments

| Problem | Mitigation / scenario | File |
|---------|-----------------------|------|
| ClientHello Inflation & MTU | Single Hybrid Group (size + fragmentation) | `clienthello_and_mtu/single_hybrid_group.py` |
| Packet Loss Sensitivity | Session Resumption (real PSK) | `packet_loss/session_resumption.py` |
| PQ Certificate Bloat | Certificate Compression (RSA vs ML-DSA) | `packet_loss/cert_compression.py` |
| Handshake Latency (High RTT) | Session Resumption (real PSK) | `handshake_latency/session_resumption.py` |
| Combined Worst-Case | Realistic deployment under loss (KEM + cert) | `combined_worst_case/realistic_deployment.py` |

## Measurement notes

- **Latency** is measured with `openssl s_time` (many handshakes per process),
  which amortises process startup and avoids docker-exec overhead. It forces the
  TLS group via an OpenSSL config and uses `-new` (full) vs `-reuse` (resumption).
- One-off handshakes (ClientHello-size via `-msg`, resumption verification) use
  `docker exec` on a persistent client container; these are not used for timing.
- Session resumption is **real** (`-sess_out`/`-sess_in`, verified `Reused`).
  Note: in TLS 1.3 both full and resumed handshakes are 1-RTT.
- Containers use `--cap-add NET_ADMIN` for `tc netem` and MTU changes.
- See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for the validity scope of these results.
