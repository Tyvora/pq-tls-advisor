# Problem: Packet Loss Sensitivity & Certificate Bloat

**Mode:** Hybrid TLS 1.3 / PQ-Only TLS 1.3  
**Category:** Network

## Problem

PQ and Hybrid modes send larger TLS flights than Classical. More bytes per
handshake = higher probability that at least one packet is lost = a
retransmission timeout = disproportionately worse performance under loss.

## Mitigations Tested

### 1. Session Resumption (PSK) — `session_resumption.py`

**Real PSK resumption**, not a stub:
- One connection stores a TLS 1.3 ticket (`-sess_out`)
- Reconnects resume via `-sess_in`; we verify OpenSSL reports `Reused`

Measured for Classical / Hybrid / PQ-Only at loss = **0% / 1% / 5%**:
full-handshake latency vs resumed latency, and the improvement %.

### 2. Certificate Compression (RFC 8879) — `cert_compression.py`

**Honest scoping:** all three KEM modes use the same RSA cert, so cert bloat is
a property of the **signature** algorithm, not the KEM. We therefore compare
certificate **types**:

| Cert | Signature |
|------|-----------|
| RSA-2048 | classical |
| ML-DSA-44/65/87 | post-quantum (probed; unsupported ones skipped) |

For each we measure raw DER size, DEFLATE-compressed size (approximates the
RFC 8879 zlib codec), compression %, bloat factor vs RSA, and estimated packet
counts at MTU 1500 / 1280.

## Run

```bash
python lab/experiments/packet_loss/session_resumption.py
python lab/experiments/packet_loss/cert_compression.py
```

## Expected Result

- **Resumption:** large improvement at 1% and 5% loss; PQ-Only benefits most.
- **Cert compression:** PQ certs are several× larger than RSA; compression
  reclaims a meaningful share and cuts the packet count.
