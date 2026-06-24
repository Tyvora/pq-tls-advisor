# Limitations & Validity Scope

These results come from a controlled single-host Docker lab. They are valid for
**relative comparison** across deployment modes and mitigations, not as absolute
real-world numbers. Known limitations:

## Environment
- **Single host.** Client and server are containers on one machine over a Docker
  bridge network (loopback-class path), not a real WAN.
- **Network emulation is one-directional.** `tc netem` is applied on the server's
  egress only, so delay/loss affect the server→client direction. Reported "RTT"
  is the added one-way delay per round trip.
- **Self-signed certificates.** Handshakes complete but cert verification returns
  code 18 (self-signed); this does not affect the timings or sizes we report.

## Measurement method
- **Latency via `openssl s_time`** measures handshake throughput (handshakes per
  fixed window) using repeated `openssl s_client` processes. Absolute latencies
  include OpenSSL process/connection overhead; relative comparisons are valid.
- **Packet capture shows GSO/TSO-aggregated sizes.** On the virtual interface,
  tcpdump `max_pkt_len` (~6–7 KB) reflects segment-offload aggregation, NOT real
  on-wire MTU-sized packets. The analytical `est_segments` (from the measured
  ClientHello size) is the trustworthy fragmentation metric.
- **Loss latency is high-variance.** Packet loss is stochastic; we average many
  windows (12×8 s for loss experiments) but per-sample variance stays large
  because a single lost packet incurs a fixed TCP retransmission timeout.
- **std_dev is the sample standard deviation (n-1).**

## Cryptography
- **ML-KEM and ML-DSA come from the OpenSSL 3.5 default provider** (native), not
  the OQS provider. Names used: `x25519`, `X25519MLKEM768`, `MLKEM768`,
  `MLDSA44/65/87`.
- **Session tickets are reused across the resumption loop.** `s_time -reuse`
  establishes one session and reuses it; ticket anti-replay is not exercised.

## Scope
- We measure KEM key-exchange and certificate **size/latency** effects only. We
  do NOT test middlebox behaviour, real CDN/edge, QUIC, or certificate-chain
  validation against a real CA. The remaining catalogued problems stay
  literature-documented in the knowledge base, not lab-measured.
