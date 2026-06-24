# Problem: Combined Worst-Case (Realistic Deployment Cost under Loss)

**Mode:** Classical / Hybrid / PQ-Only TLS 1.3  
**Category:** Network (realistic deployment)

## Why
The other experiments isolate variables (the packet-loss test reuses one RSA
cert). A real PQ-Only deployment pays BOTH penalties at once: a large ML-KEM
ClientHello AND a large ML-DSA certificate. This measures the combined cost.

## Profiles (KEM + certificate)
| Profile | KEM | Certificate |
|---------|-----|-------------|
| Classical | x25519 | RSA-2048 |
| Hybrid | X25519MLKEM768 | RSA-2048 |
| PQ-Only | MLKEM768 | ML-DSA-65 |

## What We Measure
Full-handshake latency at loss = 0% / 1% / 5% (20 ms base RTT) via `openssl
s_time` with heavier sampling (12×8 s windows). Headline = PQ-Only ÷ Classical.

## Findings
With reliable sampling the three profiles are **statistically indistinguishable**
under loss (PQ-Only ÷ Classical ≈ 0.96–0.99× at 0/1/5%). Even the full PQ stack
is **not slower** to connect; PQ's cost is in SIZE (bytes), not latency.

## Run
```bash
python lab/experiments/combined_worst_case/realistic_deployment.py
```
