# Problem: Handshake Latency under High RTT

**Mode:** Classical / Hybrid / PQ-Only TLS 1.3  
**Category:** Latency

## Question
Does the deployment mode change handshake latency as RTT grows, and does
Session Resumption help?

## What We Measure
Full vs resumed handshake latency at RTT = 0 / 20 / 100 / 300 ms for all three
modes, via `openssl s_time`.

## Findings
- Latency is dominated by RTT and is essentially **identical across the three
  modes** at every RTT level (e.g. ~212 ms for all at 100 ms). PQ's size cost
  does **not** appear as a latency cost.
- Resumption gives no meaningful latency gain: in TLS 1.3 both full and resumed
  handshakes are 1-RTT, so resumption saves bytes/CPU, not a round-trip.

## Run
```bash
python lab/experiments/handshake_latency/session_resumption.py
```
