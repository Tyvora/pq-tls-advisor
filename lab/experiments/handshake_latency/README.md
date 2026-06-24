# Problem: Handshake Latency under High RTT

**Mode:** Classical / Hybrid / PQ-Only TLS 1.3  
**Category:** Latency

## Problem

PQ handshakes involve larger messages. Under high RTT, each additional
byte costs more — making the latency gap between Classical and PQ
disproportionately larger as RTT increases.

## Mitigation Tested

**Session Resumption (PSK)** — reduces the number of round-trips required,
cutting RTT amplification significantly for repeat connections.

## What We Measure

- Full handshake latency at RTT = 0ms / 20ms / 100ms / 300ms
- Session Resumption latency at the same RTT values
- Improvement percentage per mode per RTT level

## Run

```bash
python -m lab.experiments.handshake_latency.session_resumption
```

## Expected Result

At RTT=300ms (satellite), PQ-Only should show the worst baseline latency
and the greatest absolute improvement from Session Resumption.
