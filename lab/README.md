# StarShield PQ-TLS Lab

Docker-based benchmark lab for measuring Post-Quantum TLS deployment challenges.

## Structure

```
lab/
├── config/          — Deployment modes and network profiles (YAML)
├── shared/          — Reusable helpers (Docker, netem, tcpdump, handshake, stats, JSON)
├── experiments/     — One folder per problem, one file per mitigation
├── results/raw/     — Full per-run data (JSON)
├── results/summary/ — Statistical summary per experiment (JSON)
└── docs/            — Project documents, posters, prior reports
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
```

Each run writes `results/raw/<problem>/<mitigation>.json` and
`results/summary/<problem>/<mitigation>.json`.

## Experiments

| Problem | Mitigation | File |
|---------|-----------|------|
| ClientHello Inflation & MTU | Single Hybrid Group (vs multi key-share) | `clienthello_and_mtu/single_hybrid_group.py` |
| Packet Loss Sensitivity | Session Resumption (real PSK) | `packet_loss/session_resumption.py` |
| PQ Certificate Bloat | Certificate Compression (RSA vs ML-DSA) | `packet_loss/cert_compression.py` |
| Handshake Latency (High RTT) | Session Resumption (real PSK) | `handshake_latency/session_resumption.py` |

## Measurement notes

- Handshakes run inside a **persistent client container** via `docker exec`, so
  timing is not polluted by per-handshake container startup. Absolute numbers
  include a small constant exec overhead; relative comparisons are valid.
- Session resumption is **real** (`-sess_out`/`-sess_in`, verified `Reused`).
- Containers use `--cap-add NET_ADMIN` for `tc netem` and MTU changes.
