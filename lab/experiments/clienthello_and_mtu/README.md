# Problem: ClientHello Inflation & MTU Fragmentation

**Mode:** Hybrid TLS 1.3  
**Category:** MTU / Fragmentation

## Problem
A Hybrid ClientHello carries a post-quantum key share (~1.1 KB) on top of the
classical X25519 one. Under a constrained MTU (1280 — minimum IPv6 / typical
VPN) a large ClientHello is split into more packets, raising loss/failure risk.

## What We Measure (Classical / PQ-Only / Hybrid single group)
1. ClientHello size in bytes (`openssl s_client -msg`)
2. Empirical packet count per handshake at MTU=1500 vs 1280 (tcpdump on server)
3. Analytical segment count derived from the measured size (the reliable metric)

## Notes
- We do **not** test a "multiple separate key shares" anti-pattern: OpenSSL
  sends exactly one key_share (for its top group) and lists the rest in
  supported_groups, so it is not reproducible from the CLI.
- The tcpdump `max_pkt_len` (~6–7 KB) is a GSO/TSO aggregation artifact on the
  virtual interface, **not** real on-wire packet size. Use `est_segments`
  (analytical, deterministic from the ClientHello size) as the fragmentation
  indicator.

## Findings
ClientHello ~379 B (Classical) vs ~1557 B (Hybrid) = **~4× inflation**. The
Hybrid ClientHello needs **2 segments at MTU=1280** while Classical fits in 1.

## Run
```bash
python lab/experiments/clienthello_and_mtu/single_hybrid_group.py
```
