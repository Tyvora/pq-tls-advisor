# Problem: Packet Loss Sensitivity (+ Certificate Bloat)

**Mode:** Hybrid / PQ-Only TLS 1.3  
**Category:** Network

## Question
Does packet loss hurt PQ/Hybrid handshakes more than Classical, and do
Session Resumption / Certificate Compression mitigate it?

## Experiments

### 1. Session Resumption under loss — `session_resumption.py`
Real PSK resumption (`-sess_out` / `-sess_in`, verified `Reused`). Measures full
vs resumed handshake latency for Classical / Hybrid / PQ-Only at loss =
0% / 1% / 5% (20 ms base RTT), via `openssl s_time` (12×8 s windows).

**Finding:** loss raises latency for all modes by a similar factor; the three are
statistically indistinguishable — the per-connection TCP retransmission timeout
dominates and is largely size-independent. Resumption's benefit under loss is
within measurement noise: in TLS 1.3 resumption saves bytes/CPU, not a round-trip.

### 2. Certificate Bloat & Compression — `cert_compression.py`
All KEM modes share the same RSA cert, so cert bloat is a property of the
**signature** algorithm, not the KEM. We compare cert types: RSA-2048 vs
ML-DSA-44/65/87 (probed; unsupported skipped). For each: raw DER size,
DEFLATE-compressed size, compression %, bloat vs RSA, estimated packets.

**Finding:** PQ certs are ~5–9.5× larger than RSA. Certificate Compression
(RFC 8879) helps RSA (~5%) but is **useless for PQ (~0.5%)** because PQ
signatures are high-entropy — so compression does **not** solve PQ cert bloat.

## Run
```bash
python lab/experiments/packet_loss/session_resumption.py
python lab/experiments/packet_loss/cert_compression.py
```
