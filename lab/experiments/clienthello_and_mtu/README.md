# Problem: ClientHello Inflation & MTU Fragmentation

**Mode:** Hybrid TLS 1.3  
**Category:** MTU / Fragmentation

## Problem

A Hybrid ClientHello carries a post-quantum key share (~1.1 KB) on top of the
classical X25519 one. If the client offers **separate** key shares
(`x25519` AND `mlkem768`) instead of one combined group, the ClientHello
inflates further. On a constrained MTU (1280 — minimum IPv6 / typical VPN),
a large ClientHello flight is split into more packets, raising loss and
handshake-failure probability.

## Mitigation Tested — a real A/B comparison

| Variant | `-groups` | Meaning |
|---------|-----------|---------|
| `hybrid_single` | `x25519_mlkem768` | **The fix** — one combined named group |
| `hybrid_multi`  | `x25519:mlkem768` | Anti-pattern — two speculative key shares |
| `classical`     | `x25519`          | Baseline |
| `pq_only`       | `mlkem768`        | Reference |

## What We Measure

1. **ClientHello size (bytes)** for each variant — parsed from `openssl s_client -msg`
2. **Packet count per handshake** at MTU=1500 vs MTU=1280 (tcpdump on server)
3. **Fragmentation signal** — does the 1280 MTU inflate the packet count?

## Run

```bash
python lab/experiments/clienthello_and_mtu/single_hybrid_group.py
```

## Expected Result

`hybrid_single` ClientHello should be smaller than `hybrid_multi`, and should
need fewer packets at MTU=1280 — demonstrating the mitigation.
